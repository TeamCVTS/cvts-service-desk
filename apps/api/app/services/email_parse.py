"""Turns a raw inbound email into the few fields the service desk needs.

Pure standard library (no database, no network) so it is easy to test.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from datetime import datetime
from email import policy
from email.message import EmailMessage
from email.parser import BytesParser
from email.utils import parseaddr, parsedate_to_datetime
from html import unescape
from html.parser import HTMLParser

MAX_BODY_CHARS = 20_000
MAX_TITLE_CHARS = 200

_TICKET_REF = re.compile(r"\[\s*ticket\s*#\s*(\d+)\s*\]", re.IGNORECASE)
_SUBJECT_PREFIX = re.compile(r"^\s*((re|fw|fwd|aw|wg|sv|vs|antw)\s*:\s*)+", re.IGNORECASE)
_NOREPLY_LOCAL = re.compile(
    r"^(mailer-daemon|postmaster|no-?reply|do-?not-?reply|donotreply|bounce[s]?|notifications?)([+._-].*)?$",
    re.IGNORECASE,
)
_AUTOMATED_SUBJECT = re.compile(
    r"^\s*(automatic reply|auto(-|\s)?reply|out of office|undeliverable|delivery status notification|"
    r"mail delivery failed|returned mail|failure notice)",
    re.IGNORECASE,
)
_WROTE_LINE = re.compile(r"^on\s.+wrote:\s*$", re.IGNORECASE)
_ORIGINAL_MSG = re.compile(r"^-{2,}\s*(original message|forwarded message)\s*-{2,}\s*$", re.IGNORECASE)
_OUTLOOK_FROM = re.compile(r"^(from|van|de)\s*:\s+\S", re.IGNORECASE)
_OUTLOOK_META = re.compile(r"^(sent|date|to|subject|gestuur|aan|onderwerp)\s*:", re.IGNORECASE)


@dataclass
class ParsedEmail:
    message_id: str
    from_email: str
    from_name: str | None
    subject: str
    title: str                # subject without Re:/Fwd: prefixes, ready for a ticket title
    body_full: str            # everything the sender wrote (new tickets)
    body_reply: str           # only the new text, quoted history removed (replies)
    ticket_ref: int | None    # reference found in "[Ticket #1234]", if any
    attachment_count: int
    automated: bool           # auto-replies, bounces, newsletters: never become tickets
    sent_at: datetime | None


# ---------------------------------------------------------------- html -> text
class _HtmlToText(HTMLParser):
    _BLOCK = {"br", "p", "div", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote"}
    _SKIP = {"script", "style", "head", "title"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._skip_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in self._SKIP:
            self._skip_depth += 1
        elif tag in self._BLOCK:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in self._SKIP and self._skip_depth:
            self._skip_depth -= 1
        elif tag in self._BLOCK:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self._skip_depth:
            self.parts.append(data)


def html_to_text(html: str) -> str:
    parser = _HtmlToText()
    try:
        parser.feed(html)
        parser.close()
    except Exception:  # malformed html: fall back to a crude tag strip
        return unescape(re.sub(r"<[^>]+>", " ", html))
    return "".join(parser.parts)


def _tidy(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\xa0", " ")
    lines = [ln.rstrip() for ln in text.split("\n")]
    out: list[str] = []
    blank = 0
    for ln in lines:
        if ln.strip() == "":
            blank += 1
            if blank > 1:
                continue
        else:
            blank = 0
        out.append(ln)
    return "\n".join(out).strip()


def strip_quoted_reply(text: str) -> str:
    """Keeps only the newly written part of a reply (drops quoted history)."""
    lines = text.split("\n")
    keep: list[str] = []
    i = 0
    while i < len(lines):
        ln = lines[i].strip()
        nxt = (lines[i] + " " + lines[i + 1]).strip() if i + 1 < len(lines) else ln
        if _WROTE_LINE.match(ln) or (ln.lower().startswith("on ") and _WROTE_LINE.match(nxt)):
            break
        if _ORIGINAL_MSG.match(ln):
            break
        if re.fullmatch(r"_{5,}", ln):  # Outlook separator line
            break
        if _OUTLOOK_FROM.match(ln) and any(
            _OUTLOOK_META.match(x.strip()) for x in lines[i + 1:i + 4]
        ):
            break
        if ln.startswith(">"):
            i += 1
            continue
        keep.append(lines[i])
        i += 1
    return "\n".join(keep).strip()


# ---------------------------------------------------------------- helpers
def clean_title(subject: str) -> str:
    s = _TICKET_REF.sub("", subject or "")
    s = _SUBJECT_PREFIX.sub("", s).strip()
    s = re.sub(r"\s+", " ", s)
    return (s or "(no subject)")[:MAX_TITLE_CHARS]


def _is_automated(msg: EmailMessage, from_email: str, subject: str) -> bool:
    auto = (msg.get("Auto-Submitted") or "").strip().lower()
    if auto and auto != "no":
        return True
    if (msg.get("Precedence") or "").strip().lower() in {"bulk", "junk", "list", "auto_reply"}:
        return True
    if msg.get("X-Auto-Response-Suppress") or msg.get("List-Id") or msg.get("List-Unsubscribe"):
        return True
    if msg.get_content_type() == "multipart/report":  # bounces / delivery reports
        return True
    local = from_email.split("@", 1)[0] if "@" in from_email else from_email
    if _NOREPLY_LOCAL.match(local):
        return True
    return bool(_AUTOMATED_SUBJECT.match(subject or ""))


def _extract_text(msg: EmailMessage) -> str:
    part = msg.get_body(preferencelist=("plain", "html"))
    if part is None:
        return ""
    try:
        content = part.get_content()
    except Exception:
        payload = part.get_payload(decode=True) or b""
        content = payload.decode(part.get_content_charset() or "utf-8", errors="replace")
    if part.get_content_type() == "text/html":
        content = html_to_text(content)
    return _tidy(content)


def _truncate(text: str) -> str:
    if len(text) <= MAX_BODY_CHARS:
        return text
    return text[:MAX_BODY_CHARS].rstrip() + "\n\n[Message truncated]"


def synthetic_message_id(from_email: str, subject: str, date: str, body: str) -> str:
    digest = hashlib.sha1(f"{from_email}|{subject}|{date}|{body[:200]}".encode("utf-8", "replace")).hexdigest()
    return f"synthetic-{digest}"


def sender_is_ignored(from_email: str, ignore_setting: str) -> bool:
    """True if the sender matches INTAKE_IGNORE_SENDERS (comma-separated).

    An entry with "@" is an exact address (bongi@cvts.co.za); an entry without it is a
    domain, which also covers its subdomains (stripe.com matches mail.stripe.com).
    """
    addr = (from_email or "").strip().lower()
    if not addr:
        return False
    domain = addr.rsplit("@", 1)[-1]
    for raw in (ignore_setting or "").split(","):
        rule = raw.strip().lower()
        if not rule:
            continue
        if "@" in rule and not rule.startswith("@"):
            if addr == rule:
                return True
            continue
        rule = rule.lstrip("@.")
        if rule and (domain == rule or domain.endswith("." + rule)):
            return True
    return False


# ---------------------------------------------------------------- main entry
def parse_email(raw: bytes) -> ParsedEmail:
    msg: EmailMessage = BytesParser(policy=policy.default).parsebytes(raw)  # type: ignore[assignment]

    name, addr = parseaddr(str(msg.get("From") or ""))
    from_email = (addr or "").strip().lower()
    from_name = (name or "").strip() or None
    subject = str(msg.get("Subject") or "").strip()

    body_full = _extract_text(msg)
    body_reply = strip_quoted_reply(body_full) or body_full

    raw_id = str(msg.get("Message-ID") or "").strip().strip("<>").strip()
    message_id = raw_id or synthetic_message_id(from_email, subject, str(msg.get("Date") or ""), body_full)

    ref_match = _TICKET_REF.search(subject)
    try:
        sent_at = parsedate_to_datetime(str(msg.get("Date"))) if msg.get("Date") else None
    except (TypeError, ValueError):
        sent_at = None

    return ParsedEmail(
        message_id=message_id[:500],
        from_email=from_email,
        from_name=from_name,
        subject=subject,
        title=clean_title(subject),
        body_full=_truncate(body_full),
        body_reply=_truncate(body_reply),
        ticket_ref=int(ref_match.group(1)) if ref_match else None,
        attachment_count=sum(1 for _ in msg.iter_attachments()),
        automated=_is_automated(msg, from_email, subject),
        sent_at=sent_at,
    )