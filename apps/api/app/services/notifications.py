"""Transactional email notifications for tickets and service requests."""

import asyncio
from dataclasses import dataclass
from email.message import EmailMessage
import html
import logging
import smtplib
from uuid import UUID

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.profile import GroupMember, ResolverGroup, UserProfile
from app.models.service_request import ServiceRequest
from app.models.tenant import TenantMembership
from app.models.ticket import Ticket
from app.permissions import APPROVER_ROLES

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class OutboundEmail:
    to: str
    subject: str
    text_body: str
    html_body: str


def _web_base() -> str:
    return get_settings().APP_WEB_URL.rstrip("/")


def _email_only(ticket: Ticket) -> bool:
    """Tickets raised by email: the requester may have no portal login, so they answer by email."""
    return getattr(ticket, "channel", None) == "email"


EMAIL_ONLY_FOOTER = "CVTS Support - reply to this email to reach our team."


def _wrap_html (
        title: str,
        lines: list[str],
        cta_label: str | None = None,
        cta_url: str | None = None,
        footer: str = "CVTS Service Desk automated notification.",
) -> str:
    safe_title = html.escape(title)
    body_html = "".join(
        f"<p style='margin:0 0 12px 0;color:#1f2937;'>{html.escape(line)}</p>"
        for line in lines
    )
    cta_html = ""
    if cta_label and cta_url:
        safe_url = html.escape(cta_url, quote=True)
        safe_label = html.escape(cta_label)
        cta_html = (
            f"<p style='margin:20px 0 0 0;'>"
            f"<a href='{safe_url}' style='display:inline-block; padding:10px 16px;"
            f"background:#1d4ed8;color:#ffffff;text-decoration:none;border-radius:6px;font-weight:600;'>"
            f"{safe_label}</a></p>"
        )
    return (
        "<!doctype html><html><body style='font-family:Arial,sans-serif;background:#f9fafb;padding:24px;'>"
        "<div style='max-width:560px;margin:0 auto;background:#ffffff;border:1px solid #e5e7eb;"
        "border-radius:8px;padding:24px;'>"
        f"<h2 style='margin:0 0 16px 0;font-size:18px;color:#111827;'>{safe_title}</h2>"
        f"{body_html}{cta_html}"
        "<hr style='border:none;border-top:1px solid #e5e7eb;margin:24px 0 12px 0;'/>"
        f"<p style='margin:0;font-size:12px;color:#6b7280;'>{html.escape(footer)}</p>"
        "</div></body></html>"
    )


def _send_smtp_sync(msg: OutboundEmail) -> None:
    s = get_settings()
    email_msg = EmailMessage()
    email_msg["From"] = s.EMAIL_FROM
    email_msg["To"] = msg.to
    email_msg["Subject"] = msg.subject
    email_msg.set_content(msg.text_body)
    email_msg.add_alternative(msg.html_body, subtype="html")

    with smtplib.SMTP(s.SMTP_HOST, s.SMTP_PORT, timeout=15) as server:
        if s.SMTP_USE_TLS:
            server.starttls()
        if s.SMTP_USERNAME and s.SMTP_PASSWORD:
            server.login(s.SMTP_USERNAME, s.SMTP_PASSWORD)
        server.send_message(email_msg)


async def send_email(msg: OutboundEmail) -> None:
    """Deliver a single email using the configured provider. Never raises."""
    s = get_settings()
    provider = (s.EMAIL_PROVIDER or "disabled").strip().lower()
    if provider == "disabled" or not msg.to:
        return 

    try:
        if provider == "log":
            logger.info("EMAIL [to=%s] [subject=%s]\n%s", msg.to, msg.subject, msg.text_body)
            return

        if provider == "smtp":
            await asyncio.to_thread(_send_smtp_sync, msg)
            return

        if provider == "resend":
            if not s.EMAIL_API_KEY:
                logger.warning("EMAIL_PROVIDER=resend but EMAIL_API_KEY is not set; skipping") 
                return
            async with httpx.AsyncClient(timeout=15) as client:
                resp = await client.post(
                    "https://api.resend.com/emails",
                    headers={
                        "Authorization": f"Bearer {s.EMAIL_API_KEY}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "from": s.EMAIL_FROM,
                        "to": [msg.to],
                        "subject": msg.subject,
                        "text": msg.text_body,
                        "html": msg.html_body
                    },   
                )
            if resp.status_code not in (200, 201):
                logger.error("Resend API error (%s): %s", resp.status_code, resp.text[:200])
            return

        logger.warning("Unknown EMAIL_PROVIDER '%s'; skipping email", provider)
    except Exception:
        logger.exception("Failed to send notification email to %s (subject=%s)", msg.to, msg.subject)

async def send_batch(messages: list[OutboundEmail]) -> None:
    """BackgroundTask entrypoint to send a deduplicated list of emails."""
    seen: set[tuple[str, str]] = set()
    for msg in messages:
        clean_to = msg.to.strip()
        if not clean_to:
            continue
        key = (clean_to.lower(), msg.subject)
        if key in seen:
            continue
        seen.add(key)
        await send_email(
            OutboundEmail(
                to=clean_to,
                subject=msg.subject,
                text_body=msg.text_body,
                html_body=msg.html_body
            )
        )

#------------- ------------------------------------------------ Tenant-scoped recipinet helpers
async def resolve_user_email(db: AsyncSession, tenant_id: UUID, user_id: UUID | None) -> str | None:
    if user_id is None:
        return None
    row = await db.execute(
        select(UserProfile.email).where(
            UserProfile.tenant_id == tenant_id,
            UserProfile.user_id == user_id,
            UserProfile.is_active.is_(True),
        )
    )
    return row.scalar_one_or_none()


async def resolve_group_emails(db: AsyncSession, tenant_id: UUID, group_id: UUID | None) -> list[str]:
    """Return active staff emails for a resolver group's lead and members within tenant_id."""
    if group_id is None:
        return []
    grp = (
        await db.execute(
            select(ResolverGroup).where(
                ResolverGroup.tenant_id == tenant_id,
                ResolverGroup.group_id == group_id,
                ResolverGroup.is_active.is_(True),
            )
        )
    ).scalar_one_or_none()
    if grp is None:
        return []

    member_rows = await db.execute(
        select(GroupMember.user_id).where(
            GroupMember.tenant_id == tenant_id,
            GroupMember.group_id == group_id,
        )
    )
    user_ids = {uid for uid in member_rows.scalars().all()}
    if grp.lead_user_id is not None:
        user_ids.add(grp.lead_user_id)
    if not user_ids:
        return []

    emails = await db.execute(
        select(UserProfile.email).where(
            UserProfile.tenant_id == tenant_id,
            UserProfile.user_id.in_(user_ids),
            UserProfile.is_active.is_(True),
        )
    )
    return sorted({e.strip().lower() for e in emails.scalars().all() if e})

async def resolve_approver_emails(
        db: AsyncSession,
        tenant_id: UUID,
        group_id: UUID | None,
        exclude_user_id: UUID | None = None,
) -> list[str]:
    """Resolve group lead (if active approver) or tenant approves, excluding the requester."""
    candidate_ids: set[UUID] = set()


    if group_id is not None:
        lead_id = (
            await db.execute(
                select (ResolverGroup.lead_user_id).where(
                    ResolverGroup.tenant_id == tenant_id,
                    ResolverGroup.group_id == group_id,
                    ResolverGroup.is_active.is_(True),
                )
            )
        ).scalar_one_or_none()
        if lead_id is not None:
            is_approver = (
                await db.execute(
                    select(TenantMembership.membership_id).where(
                        TenantMembership.tenant_id == tenant_id,
                        TenantMembership.user_id == lead_id,
                        TenantMembership.is_active.is_(True),
                        TenantMembership.role.in_(APPROVER_ROLES),
                    )
                )
            ).first()
            if is_approver is not None:
                candidate_ids.add(lead_id)
    if not candidate_ids:
        approver_rows = await db.execute(
            select(TenantMembership.user_id).where(
                TenantMembership.tenant_id == tenant_id,
                TenantMembership.is_active.is_(True),
                TenantMembership.role.in_(APPROVER_ROLES),
            )
        )
        candidate_ids.update(approver_rows.scalars().all())
    if exclude_user_id is not None:
        candidate_ids.discard(exclude_user_id)
    if not candidate_ids:
        return []

    emails = await db.execute(
        select(UserProfile.email).where(
            UserProfile.tenant_id == tenant_id,
            UserProfile.user_id.in_(candidate_ids),
            UserProfile.is_active.is_(True),
        )
    )
    return sorted({e.strip().lower() for e in emails.scalars().all() if e})


# ------------------------------------------------------------------ Ticket email builders
def build_ticket_created_emails(
    ticket: Ticket, group_emails: list[str]
) -> list[OutboundEmail]:
    messages: list[OutboundEmail] = []
    portal_url = f"{_web_base()}/portal/tickets/{ticket.ticket_id}"
    agent_url = f"{_web_base()}/agent/tickets/{ticket.ticket_id}"

    if ticket.requester_email:
        greeting = f"Hi {ticket.requester_name}," if ticket.requester_name else "Hello,"
        lines = [
            greeting,
            f"Your support request has been logged under reference #{ticket.reference}: {ticket.title}.",
            f"Current priority: {ticket.priority.capitalize()}. Our team will review it shortly.",
        ]
        if _email_only(ticket):
            lines.append(
                "To add more information, just reply to this email. "
                "Please keep the ticket number in the subject line."
            )
            messages.append(
                OutboundEmail(
                    to=ticket.requester_email,
                    subject=f"[Ticket #{ticket.reference}] Logged: {ticket.title}",
                    text_body="\n\n".join(lines),
                    html_body=_wrap_html(
                        f"Ticket #{ticket.reference} Logged", lines, footer=EMAIL_ONLY_FOOTER
                    ),
                )
            )
        else:
            messages.append(
                OutboundEmail(
                    to=ticket.requester_email,
                    subject=f"[Ticket #{ticket.reference}] Logged: {ticket.title}",
                    text_body="\n\n".join(lines + [f"View ticket: {portal_url}"]),
                    html_body=_wrap_html(
                        f"Ticket #{ticket.reference} Logged", lines, "View Ticket", portal_url
                    ),
                )
            )
    for recipient in group_emails:
        lines = [
            f"A new {ticket.type} (#{ticket.reference}) has been routed to your queue.",
            f"Title: {ticket.title}",
            f"Priority: {ticket.priority.capitalize()}",
        ]
        messages.append(
            OutboundEmail(
                to=recipient,
                subject=f"[Queue] New Ticket #{ticket.reference}: {ticket.title}",
                text_body="\n\n".join(lines + [f"Open in agent workspace: {agent_url}"]),
                html_body=_wrap_html(
                    f"New Ticket #{ticket.reference}", lines, "Open Ticket", agent_url
                ),
            )
        )

    return messages  

def build_ticket_public_reply_emails(
    ticket: Ticket, reply_body: str, author_name: str
) -> list[OutboundEmail]:
    """Build customer notification for a public reply ONLY. Never pass internal notes here."""
    if not ticket.requester_email:
        return []
    portal_url = f"{_web_base()}/portal/tickets/{ticket.ticket_id}"
    greeting = f"Hi {ticket.requester_name}," if ticket.requester_name else "Hello,"
    lines = [
        greeting,
        f"{author_name} replied to your ticket #{ticket.reference} ({ticket.title}):",
        reply_body,
    ]
    if _email_only(ticket):
        lines.append("To respond, just reply to this email.")
        return [
            OutboundEmail(
                to=ticket.requester_email,
                subject=f"[Ticket #{ticket.reference}] New reply: {ticket.title}",
                text_body="\n\n".join(lines),
                html_body=_wrap_html(
                    f"Update on Ticket #{ticket.reference}", lines, footer=EMAIL_ONLY_FOOTER
                ),
            )
        ]
    return [
        OutboundEmail(
            to=ticket.requester_email,
            subject=f"[Ticket #{ticket.reference}] New reply: {ticket.title}",
            text_body="\n\n".join(lines + [f"Reply in portal: {portal_url}"]),
            html_body=_wrap_html(
                f"Update on Ticket #{ticket.reference}", lines, "View & Reply", portal_url
            ),
        )
    ]

def build_ticket_assigned_emails(
    ticket: Ticket, assignee_email: str | None
) -> list[OutboundEmail]:
    if not assignee_email:
        return []
    agent_url = f"{_web_base()}/agent/tickets/{ticket.ticket_id}"
    lines = [
        f"Ticket #{ticket.reference} has been assigned to you.",
        f"Title: {ticket.title}",
        f"Priority: {ticket.priority.capitalize()} | Status: {ticket.status}",
    ]
    return [
        OutboundEmail(
            to=assignee_email,
            subject=f"[Assigned] Ticket #{ticket.reference}: {ticket.title}",
            text_body="\n\n".join(lines + [f"Open ticket: {agent_url}"]),
            html_body=_wrap_html(
                f"Ticket #{ticket.reference} Assigned", lines, "Open Ticket", agent_url
            ),
        )
    ]

def build_ticket_routed_emails(
    ticket: Ticket, group_name: str, reason: str | None, group_emails: list[str]
) -> list[OutboundEmail]:
    agent_url = f"{_web_base()}/agent/tickets/{ticket.ticket_id}"
    messages: list[OutboundEmail] = []
    for recipient in group_emails:
        lines = [
            f"Ticket #{ticket.reference} ({ticket.title}) was routed to {group_name}.",
        ]
        if reason and reason.strip():
            lines.append(f"Reason: {reason.strip()}")
        messages.append(
            OutboundEmail(
                to=recipient,
                subject=f"[Routed] Ticket #{ticket.reference}: {ticket.title}",
                text_body="\n\n".join(lines + [f"Open ticket: {agent_url}"]),
                html_body=_wrap_html(
                    f"Ticket #{ticket.reference} Routed to {group_name}",
                    lines,
                    "Open Ticket",
                    agent_url,
                ),
            )
        )
    return messages

def build_ticket_resolved_emails(ticket: Ticket) -> list[OutboundEmail]:
    if not ticket.requester_email:
        return []
    portal_url = f"{_web_base()}/portal/tickets/{ticket.ticket_id}"
    greeting = f"Hi {ticket.requester_name}," if ticket.requester_name else "Hello,"
    lines = [
        greeting,
        f"Your ticket #{ticket.reference} ({ticket.title}) has been marked as resolved.",
        f"Resolution summary: {ticket.resolution_summary or 'Resolved by support team.'}",
        "Please confirm the resolution or reopen the ticket in the portal if the issue persists.",
    ]
    if _email_only(ticket):
        lines[-1] = "If the issue is not fixed, just reply to this email and we will reopen the ticket."
        return [
            OutboundEmail(
                to=ticket.requester_email,
                subject=f"[Ticket #{ticket.reference}] Resolved: {ticket.title}",
                text_body="\n\n".join(lines),
                html_body=_wrap_html(
                    f"Ticket #{ticket.reference} Resolved", lines, footer=EMAIL_ONLY_FOOTER
                ),
            )
        ]
    return [
        OutboundEmail(
            to=ticket.requester_email,
            subject=f"[Ticket #{ticket.reference}] Resolved: {ticket.title}",
            text_body="\n\n".join(lines + [f"Confirm or reopen: {portal_url}"]),
            html_body=_wrap_html(
                f"Ticket #{ticket.reference} Resolved", lines, "Confirm or Reopen", portal_url
            ),
        )
    ]

# ------------------------------------------------------------------ Service Request builders
def build_sr_created_emails(
    sr: ServiceRequest, approver_emails: list[str]
) -> list[OutboundEmail]:
    messages: list[OutboundEmail] = []
    portal_url = f"{_web_base()}/portal/requests/{sr.request_id}"
    agent_url = f"{_web_base()}/agent/requests/{sr.request_id}"

    if sr.requester_email:
        lines = [
            f"Hi {sr.requester_name},",
            f"Your service request SR-{sr.reference} ({sr.title}) has been submitted.",
            "Approval is required before fulfilment begins."
            if sr.needs_approval
            else "Your request has been queued for fulfilment.",
        ]
        messages.append(
            OutboundEmail(
                to=sr.requester_email,
                subject=f"[SR-{sr.reference}] Submitted: {sr.title}",
                text_body="\n\n".join(lines + [f"Track request: {portal_url}"]),
                html_body=_wrap_html(
                    f"Service Request SR-{sr.reference} Submitted",
                    lines,
                    "View Request",
                    portal_url,
                ),
            )
        )

    if sr.needs_approval:
        for recipient in approver_emails:
            lines = [
                f"Service request SR-{sr.reference} ({sr.title}) submitted by {sr.requester_name} requires approval.",
            ]
            messages.append(
                OutboundEmail(
                    to=recipient,
                    subject=f"[Approval Required] SR-{sr.reference}: {sr.title}",
                    text_body="\n\n".join(lines + [f"Review request: {agent_url}"]),
                    html_body=_wrap_html(
                        f"Approval Required: SR-{sr.reference}",
                        lines,
                        "Review & Decide",
                        agent_url,
                    ),
                )
            )

    return messages


def build_sr_decision_emails(
    sr: ServiceRequest, fulfilment_group_emails: list[str]
) -> list[OutboundEmail]:
    messages: list[OutboundEmail] = []
    portal_url = f"{_web_base()}/portal/requests/{sr.request_id}"
    agent_url = f"{_web_base()}/agent/requests/{sr.request_id}"
    decision_label = (sr.approval_decision or sr.status).capitalize()

    if sr.requester_email:
        lines = [
            f"Hi {sr.requester_name},",
            f"Your service request SR-{sr.reference} ({sr.title}) has been {decision_label.lower()}.",
        ]
        if sr.approval_reason:
            lines.append(f"Comment: {sr.approval_reason}")
        messages.append(
            OutboundEmail(
                to=sr.requester_email,
                subject=f"[SR-{sr.reference}] {decision_label}: {sr.title}",
                text_body="\n\n".join(lines + [f"View request: {portal_url}"]),
                html_body=_wrap_html(
                    f"Service Request SR-{sr.reference} {decision_label}",
                    lines,
                    "View Request",
                    portal_url,
                ),
            )
        )

    if sr.approval_decision == "approved":
        for recipient in fulfilment_group_emails:
            lines = [
                f"Service request SR-{sr.reference} ({sr.title}) has been approved and is ready for fulfilment.",
            ]
            messages.append(
                OutboundEmail(
                    to=recipient,
                    subject=f"[Fulfilment Ready] SR-{sr.reference}: {sr.title}",
                    text_body="\n\n".join(lines + [f"Open request: {agent_url}"]),
                    html_body=_wrap_html(
                        f"SR-{sr.reference} Ready for Fulfilment",
                        lines,
                        "Open Request",
                        agent_url,
                    ),
                )
            )

    return messages


def build_sr_status_emails(
    sr: ServiceRequest, approver_emails: list[str]
) -> list[OutboundEmail]:
    messages: list[OutboundEmail] = []
    portal_url = f"{_web_base()}/portal/requests/{sr.request_id}"
    agent_url = f"{_web_base()}/agent/requests/{sr.request_id}"

    if sr.status == "pending_approval":
        for recipient in approver_emails:
            lines = [
                f"Service request SR-{sr.reference} ({sr.title}) is awaiting approval.",
            ]
            messages.append(
                OutboundEmail(
                    to=recipient,
                    subject=f"[Approval Required] SR-{sr.reference}: {sr.title}",
                    text_body="\n\n".join(lines + [f"Review request: {agent_url}"]),
                    html_body=_wrap_html(
                        f"Approval Required: SR-{sr.reference}",
                        lines,
                        "Review & Decide",
                        agent_url,
                    ),
                )
            )
    elif sr.status in ("fulfilled", "cancelled") and sr.requester_email:
        status_label = "Fulfilled" if sr.status == "fulfilled" else "Cancelled"
        lines = [
            f"Hi {sr.requester_name},",
            f"Your service request SR-{sr.reference} ({sr.title}) is now {status_label.lower()}.",
        ]
        messages.append(
            OutboundEmail(
                to=sr.requester_email,
                subject=f"[SR-{sr.reference}] {status_label}: {sr.title}",
                text_body="\n\n".join(lines + [f"View request: {portal_url}"]),
                html_body=_wrap_html(
                    f"Service Request SR-{sr.reference} {status_label}",
                    lines,
                    "View Request",
                    portal_url,
                ),
            )
        )

    return messages