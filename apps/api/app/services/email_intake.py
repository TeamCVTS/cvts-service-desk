"""Email-to-ticket intake.

Reads the support mailbox over IMAP (read-only: it never deletes, moves or flags
mail) and turns each new message into a ticket - or, when the subject carries a
"[Ticket #1234]" reference from one of our notification emails, into a reply on
that ticket.

Every message is recorded in public.email_intake_log in the same database
transaction as the ticket it creates, so a message can never create two tickets.
"""
from __future__ import annotations

import asyncio
import imaplib
import logging
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from email import policy
from email.parser import BytesHeaderParser
from email.utils import parseaddr
from uuid import UUID

from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit import AuditWriter
from app.config import get_settings
from app.db import SessionLocal
from app.models.customer import CustomerContact
from app.models.ticket import Ticket, TicketActivity
from app.services.email_parse import ParsedEmail, parse_email, sender_is_ignored
from app.services.notifications import build_ticket_created_emails, send_batch
from app.services.sla_engine import create_ticket_sla, refresh_sla_results

logger = logging.getLogger(__name__)

_MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
MAX_MESSAGE_BYTES = 10 * 1024 * 1024  # bigger messages are logged and skipped


class IntakeError(Exception):
    """Configuration or mailbox problem (safe to show to the operator)."""


@dataclass
class Candidate:
    uid: str
    message_id: str
    sender: str
    subject: str
    size: int


# ------------------------------------------------------------------ IMAP (blocking; run in a thread)
def _connect(s) -> imaplib.IMAP4_SSL:
    imap = imaplib.IMAP4_SSL(s.IMAP_HOST, s.IMAP_PORT, timeout=25)
    try:
        imap.login(s.IMAP_USERNAME, s.IMAP_PASSWORD)
        typ, _ = imap.select(s.IMAP_FOLDER or "INBOX", readonly=True)  # read-only on purpose
        if typ != "OK":
            raise IntakeError(f"Could not open mailbox folder '{s.IMAP_FOLDER}'")
    except imaplib.IMAP4.error as exc:
        _close(imap)
        raise IntakeError(f"IMAP login/select failed: {exc}") from exc
    except Exception:
        _close(imap)
        raise
    return imap


def _close(imap: imaplib.IMAP4_SSL) -> None:
    try:
        imap.close()
    except Exception:
        pass
    try:
        imap.logout()
    except Exception:
        pass


def _imap_date(d: datetime) -> str:
    return f"{d.day:02d}-{_MONTHS[d.month - 1]}-{d.year}"  # locale-proof


def _list_candidates(s) -> list[Candidate]:
    """Cheap pass: headers only for recent mail, so each poll stays small."""
    since = datetime.now(timezone.utc) - timedelta(days=max(1, int(s.INTAKE_LOOKBACK_DAYS)))
    imap = _connect(s)
    try:
        typ, data = imap.uid("SEARCH", None, "SINCE", _imap_date(since))
        if typ != "OK":
            raise IntakeError("Mailbox search failed")
        uids = data[0].split() if data and data[0] else []
        uids = uids[-200:]  # newest 200 at most
        out: list[Candidate] = []
        parser = BytesHeaderParser(policy=policy.default)
        for i in range(0, len(uids), 50):
            chunk = b",".join(uids[i:i + 50]).decode()
            typ, rows = imap.uid(
                "FETCH", chunk,
                "(UID RFC822.SIZE BODY.PEEK[HEADER.FIELDS (MESSAGE-ID FROM SUBJECT)])",
            )
            if typ != "OK":
                continue
            for idx, item in enumerate(rows):
                if not (isinstance(item, tuple) and len(item) >= 2):
                    continue
                meta = item[0].decode("ascii", "replace")
                nxt = rows[idx + 1] if idx + 1 < len(rows) else b""
                if isinstance(nxt, (bytes, bytearray)):
                    meta += " " + bytes(nxt).decode("ascii", "replace")
                uid_m = re.search(r"UID (\d+)", meta)
                if not uid_m:
                    continue
                size_m = re.search(r"RFC822\.SIZE (\d+)", meta)
                headers = parser.parsebytes(bytes(item[1]))
                msg_id = str(headers.get("Message-ID") or "").strip().strip("<>").strip()
                out.append(
                    Candidate(
                        uid=uid_m.group(1),
                        message_id=(msg_id or f"nomid-{uid_m.group(1)}")[:500],
                        sender=parseaddr(str(headers.get("From") or ""))[1].lower(),
                        subject=str(headers.get("Subject") or "")[:500],
                        size=int(size_m.group(1)) if size_m else 0,
                    )
                )
        return out
    finally:
        _close(imap)


def _fetch_raw(s, uids: list[str]) -> dict[str, bytes]:
    imap = _connect(s)
    try:
        out: dict[str, bytes] = {}
        for uid in uids:
            typ, rows = imap.uid("FETCH", uid, "(BODY.PEEK[])")
            if typ != "OK":
                continue
            for item in rows:
                if isinstance(item, tuple) and len(item) >= 2 and isinstance(item[1], (bytes, bytearray)):
                    out[uid] = bytes(item[1])
                    break
        return out
    finally:
        _close(imap)


# ------------------------------------------------------------------ database side
def _own_addresses(s) -> set[str]:
    own = {parseaddr(s.EMAIL_FROM or "")[1].strip().lower(), (s.IMAP_USERNAME or "").strip().lower()}
    return {a for a in own if a}


async def _next_ref(db: AsyncSession, tenant_id: UUID) -> int:
    # Same call the ticket API uses to allocate "#1234" numbers.
    result = await db.execute(text("select public.next_ticket_ref(:tid)"), {"tid": str(tenant_id)})
    return int(result.scalar_one())


async def _find_contact(db: AsyncSession, tenant_id: UUID, email: str) -> CustomerContact | None:
    return (
        await db.execute(
            select(CustomerContact)
            .where(CustomerContact.tenant_id == tenant_id, func.lower(CustomerContact.email) == email)
            .limit(1)
        )
    ).scalars().first()


def _sender_matches(ticket: Ticket, p: ParsedEmail, contact: CustomerContact | None) -> bool:
    if ticket.requester_email and ticket.requester_email.strip().lower() == p.from_email:
        return True
    return bool(contact and ticket.customer_id and contact.customer_id == ticket.customer_id)


def _attachment_note(n: int) -> str:
    if not n:
        return ""
    return f"\n\n[This email had {n} attachment(s). Attachments from email are not imported - ask the sender to use the portal if needed.]"


async def _log_skipped(db: AsyncSession, tenant_id: UUID, c: "Candidate") -> None:
    """Remember a message we deliberately did not turn into a ticket (never downloaded)."""
    await db.execute(
        text(
            "insert into public.email_intake_log "
            "(tenant_id, message_id, from_address, subject, outcome) "
            "values (:t, :m, :f, :s, 'skipped') on conflict do nothing"
        ),
        {"t": str(tenant_id), "m": c.message_id, "f": c.sender[:320], "s": c.subject},
    )


async def _log_outcome(db: AsyncSession, log_id, outcome: str, ticket_id: UUID | None = None) -> None:
    await db.execute(
        text("update public.email_intake_log set outcome = :o, ticket_id = :t where log_id = :l"),
        {"o": outcome, "t": ticket_id, "l": log_id},
    )


async def _process_one(db: AsyncSession, tenant_id: UUID, p: ParsedEmail, own: set[str]) -> tuple[str, list]:
    """Returns (outcome, emails_to_send_after_commit). Caller commits."""
    s = get_settings()
    claimed = (
        await db.execute(
            text(
                "insert into public.email_intake_log (tenant_id, message_id, from_address, subject) "
                "values (:t, :m, :f, :s) on conflict (tenant_id, message_id) do nothing returning log_id"
            ),
            {"t": str(tenant_id), "m": p.message_id, "f": p.from_email[:320], "s": p.subject[:500]},
        )
    ).scalar_one_or_none()
    if claimed is None:
        return "duplicate", []

    # Auto-replies, bounces, newsletters, our own notifications: never tickets.
    if p.automated or not p.from_email or p.from_email in own:
        await _log_outcome(db, claimed, "skipped")
        return "skipped", []

    contact = await _find_contact(db, tenant_id, p.from_email)
    author = p.from_name or (contact.name if contact else None) or p.from_email

    follow_up_of: int | None = None
    if p.ticket_ref is not None:
        ticket = (
            await db.execute(
                select(Ticket).where(Ticket.tenant_id == tenant_id, Ticket.reference == p.ticket_ref)
            )
        ).scalars().first()
        if ticket is not None and _sender_matches(ticket, p, contact):
            if ticket.status in ("closed", "cancelled"):
                follow_up_of = ticket.reference  # finished tickets stay finished: open a new one
            else:
                db.add(
                    TicketActivity(
                        tenant_id=tenant_id, ticket_id=ticket.ticket_id, kind="public",
                        author_id=None, author_name=author,
                        body=p.body_reply + _attachment_note(p.attachment_count),
                    )
                )
                before = ticket.status
                if before in ("waiting_on_requester", "resolved"):
                    ticket.status = "in_progress"
                    if before == "resolved":
                        ticket.reopened_count += 1
                        ticket.resolved_at = None
                        ticket.closed_at = None
                    db.add(
                        TicketActivity(
                            tenant_id=tenant_id, ticket_id=ticket.ticket_id, kind="system",
                            author_id=None, author_name=author,
                            body="Requester replied by email; status returned to in_progress",
                            before_value=before, after_value="in_progress",
                        )
                    )
                    await db.flush()
                    await refresh_sla_results(db, ticket)
                await AuditWriter(db).record(
                    tenant_id=tenant_id, actor_id=None, entity_type="ticket",
                    entity_id=ticket.ticket_id, action="email_reply",
                    after={"message_id": p.message_id, "from": p.from_email},
                )
                await _log_outcome(db, claimed, "reply", ticket.ticket_id)
                return "reply", []
        # unknown reference or a different sender: fall through and open a new ticket

    description = p.body_full or "(empty message)"
    if follow_up_of is not None:
        description = f"Follow-up to #{follow_up_of}\n\n{description}"
    description += _attachment_note(p.attachment_count)

    ref = await _next_ref(db, tenant_id)
    ticket = Ticket(
        tenant_id=tenant_id, reference=ref, type="incident", title=p.title, description=description,
        status="new", priority="normal", channel="email",
        customer_id=contact.customer_id if contact else None,
        requester_contact_id=contact.contact_id if contact else None,
        requester_name=(contact.name if contact else None) or p.from_name or p.from_email,
        requester_email=p.from_email,
        requester_phone=contact.phone if contact else None,
    )
    db.add(ticket)
    await db.flush()
    await db.refresh(ticket)  # server-set created_at for SLA maths
    await create_ticket_sla(db, ticket)
    db.add(
        TicketActivity(
            tenant_id=tenant_id, ticket_id=ticket.ticket_id, kind="system",
            author_id=None, author_name=author, body=f"Ticket #{ref} created via email",
        )
    )
    await AuditWriter(db).record(
        tenant_id=tenant_id, actor_id=None, entity_type="ticket", entity_id=ticket.ticket_id,
        action="create", after={"reference": ref, "title": ticket.title, "channel": "email",
                                "message_id": p.message_id},
    )
    await _log_outcome(db, claimed, "ticket", ticket.ticket_id)
    emails = build_ticket_created_emails(ticket, []) if s.INTAKE_SEND_ACK else []
    return "ticket", emails


# ------------------------------------------------------------------ entry point
_poll_lock = asyncio.Lock()


async def poll_mailbox(*, dry_run: bool = False) -> dict:
    s = get_settings()
    missing = [
        name for name in ("INTAKE_TENANT_ID", "IMAP_HOST", "IMAP_USERNAME", "IMAP_PASSWORD")
        if not str(getattr(s, name, "") or "").strip()
    ]
    if missing:
        raise IntakeError("Missing settings: " + ", ".join(missing))
    try:
        tenant_id = UUID(s.INTAKE_TENANT_ID.strip())
    except ValueError as exc:
        raise IntakeError("INTAKE_TENANT_ID is not a valid UUID") from exc

    if _poll_lock.locked():
        return {"status": "busy"}
    async with _poll_lock:
        try:
            candidates = await asyncio.to_thread(_list_candidates, s)
        except IntakeError:
            raise
        except (OSError, imaplib.IMAP4.error) as exc:
            raise IntakeError(f"Could not reach the mailbox ({type(exc).__name__}): {exc}") from exc

        seen: set[str] = set()
        if candidates:
            try:
                async with SessionLocal() as db:
                    rows = await db.execute(
                        text(
                            "select message_id from public.email_intake_log "
                            "where tenant_id = :t and message_id = any(:ids)"
                        ),
                        {"t": str(tenant_id), "ids": [c.message_id for c in candidates]},
                    )
                    seen = {r[0] for r in rows.all()}
            except DBAPIError as exc:
                raise IntakeError(
                    "Could not read public.email_intake_log - has 0010_email_intake_log.sql "
                    "been run in the Supabase SQL Editor?"
                ) from exc

        pending = [c for c in candidates if c.message_id not in seen]
        pending.sort(key=lambda c: int(c.uid))  # oldest first
        batch = pending[: max(1, int(s.INTAKE_MAX_PER_POLL))]

        if dry_run:
            return {
                "status": "dry_run",
                "mailbox_messages_in_window": len(candidates),
                "would_process": [
                    {
                        "from": c.sender, "subject": c.subject, "bytes": c.size,
                        "ignored_by_sender_list": sender_is_ignored(c.sender, s.INTAKE_IGNORE_SENDERS),
                    }
                    for c in batch
                ],
                "remaining_after_this_poll": max(0, len(pending) - len(batch)),
            }

        result = {"status": "ok", "tickets": 0, "replies": 0, "skipped": 0, "failed": 0,
                  "remaining": max(0, len(pending) - len(batch))}
        if not batch:
            return result

        small = [
            c for c in batch
            if c.size <= MAX_MESSAGE_BYTES and not sender_is_ignored(c.sender, s.INTAKE_IGNORE_SENDERS)
        ]
        try:
            raw = await asyncio.to_thread(_fetch_raw, s, [c.uid for c in small]) if small else {}
        except IntakeError:
            raise
        except (OSError, imaplib.IMAP4.error) as exc:
            raise IntakeError(f"Could not download mail ({type(exc).__name__}): {exc}") from exc
        own = _own_addresses(s)

        for c in batch:
            try:
                async with SessionLocal() as db:
                    if sender_is_ignored(c.sender, s.INTAKE_IGNORE_SENDERS):
                        await _log_skipped(db, tenant_id, c)
                        await db.commit()
                        result["skipped"] += 1
                        continue
                    if c.size > MAX_MESSAGE_BYTES or c.uid not in raw:
                        if c.size <= MAX_MESSAGE_BYTES:
                            result["failed"] += 1  # could not download; retried next poll
                            continue
                        await _log_skipped(db, tenant_id, c)
                        await db.commit()
                        result["skipped"] += 1
                        logger.warning("Intake: skipped oversize message (%s bytes) from %s", c.size, c.sender)
                        continue
                    parsed = parse_email(raw[c.uid])
                    parsed.message_id = c.message_id  # same id the dedupe check used
                    outcome, emails = await _process_one(db, tenant_id, parsed, own)
                    await db.commit()
                if outcome == "ticket":
                    result["tickets"] += 1
                elif outcome == "reply":
                    result["replies"] += 1
                elif outcome == "skipped":
                    result["skipped"] += 1
                if emails:
                    await send_batch(emails)  # never raises
            except Exception:
                result["failed"] += 1
                logger.exception("Intake: failed to process message uid=%s from %s", c.uid, c.sender)
        return result