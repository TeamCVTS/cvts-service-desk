"""Unit tests for inbound-email parsing. No database or network needed."""
from email.message import EmailMessage

from app.services.email_parse import clean_title, parse_email, sender_is_ignored, strip_quoted_reply


def _raw(subject="Printer broken", body="The printer on floor 2 is jammed.", sender="Jane Doe <jane@client.co.za>", **headers):
    m = EmailMessage()
    m["From"] = sender
    m["To"] = "support@cvts.example"
    m["Subject"] = subject
    m["Message-ID"] = headers.pop("message_id", "<abc123@client.co.za>")
    for k, v in headers.items():
        m[k.replace("_", "-")] = v
    m.set_content(body)
    return m


def test_basic_new_ticket():
    p = parse_email(_raw().as_bytes())
    assert p.from_email == "jane@client.co.za"
    assert p.from_name == "Jane Doe"
    assert p.title == "Printer broken"
    assert p.message_id == "abc123@client.co.za"
    assert "jammed" in p.body_full
    assert p.ticket_ref is None
    assert not p.automated


def test_ticket_reference_and_reply_prefix():
    p = parse_email(_raw(subject="Re: [Ticket #1042] Logged: VPN down").as_bytes())
    assert p.ticket_ref == 1042
    assert p.title == "Logged: VPN down"


def test_clean_title_strips_prefixes_and_limits_length():
    assert clean_title("RE: Fwd: Re: Hello") == "Hello"
    assert clean_title("") == "(no subject)"
    assert len(clean_title("x" * 500)) == 200


def test_quoted_history_removed_gmail_style():
    body = "Thanks, that fixed it.\n\nOn Mon, 3 Dec 2026 at 09:10, CVTS Support <support@cvts.example> wrote:\n> Please restart.\n> Regards"
    assert strip_quoted_reply(body) == "Thanks, that fixed it."


def test_quoted_history_removed_outlook_style():
    body = "Still broken.\n\nFrom: CVTS Support <support@cvts.example>\nSent: Monday, 3 December 2026 09:10\nTo: Jane\nSubject: Re: [Ticket #7]\n\nPlease restart."
    assert strip_quoted_reply(body) == "Still broken."


def test_quoted_history_removed_original_message_marker():
    body = "Done.\n\n-----Original Message-----\nFrom: x\nOld text"
    assert strip_quoted_reply(body) == "Done."


def test_reply_that_is_only_quote_falls_back_to_full_text():
    raw = _raw(subject="Re: [Ticket #9] x", body="> only quoted text\n> more").as_bytes()
    p = parse_email(raw)
    assert p.body_reply  # never empty when the full text exists


def test_new_ticket_keeps_forwarded_content():
    body = "Please see below.\n\nFrom: boss@client.co.za\nSent: Monday\nTo: me\nSubject: Fire\n\nServer is on fire."
    p = parse_email(_raw(subject="Fwd: Fire", body=body).as_bytes())
    assert "Server is on fire." in p.body_full


def test_automated_messages_are_flagged():
    assert parse_email(_raw(Auto_Submitted="auto-replied").as_bytes()).automated
    assert parse_email(_raw(Precedence="bulk").as_bytes()).automated
    assert parse_email(_raw(sender="Mail Delivery <mailer-daemon@host.net>").as_bytes()).automated
    assert parse_email(_raw(sender="noreply@vendor.com").as_bytes()).automated
    assert parse_email(_raw(subject="Automatic reply: Away").as_bytes()).automated
    assert parse_email(_raw(subject="Undeliverable: Hello").as_bytes()).automated
    assert not parse_email(_raw(Auto_Submitted="no").as_bytes()).automated


def test_html_only_email_becomes_text():
    m = EmailMessage()
    m["From"] = "a@b.com"
    m["Subject"] = "Html"
    m["Message-ID"] = "<h1@b.com>"
    m.set_content("<html><head><style>p{color:red}</style></head><body><p>Hello&nbsp;there</p><div>Second line</div></body></html>", subtype="html")
    p = parse_email(m.as_bytes())
    assert "Hello" in p.body_full and "Second line" in p.body_full
    assert "color:red" not in p.body_full and "<p>" not in p.body_full


def test_attachments_counted_not_imported():
    m = _raw()
    m.add_attachment(b"data", maintype="application", subtype="pdf", filename="a.pdf")
    p = parse_email(m.as_bytes())
    assert p.attachment_count == 1
    assert "jammed" in p.body_full


def test_missing_message_id_gets_stable_synthetic_id():
    m = _raw()
    del m["Message-ID"]
    a = parse_email(m.as_bytes())
    b = parse_email(m.as_bytes())
    assert a.message_id.startswith("synthetic-") and a.message_id == b.message_id


def test_long_body_is_truncated():
    p = parse_email(_raw(body="word " * 10000).as_bytes())
    assert len(p.body_full) < 20_100 and p.body_full.endswith("[Message truncated]")


def test_non_ascii_sender_and_subject():
    p = parse_email(_raw(subject="Hulp nodig \u00e9\u00e8", sender="=?utf-8?q?Fran=C3=A7ois?= <f@x.fr>").as_bytes())
    assert p.from_name == "Fran\u00e7ois" and "Hulp nodig" in p.title


def test_sender_ignore_list():
    rules = "stripe.com, render.com ,Bongi@cvts.co.za,@github.com"
    assert sender_is_ignored("invoice+x@stripe.com", rules)          # domain
    assert sender_is_ignored("a@mail.stripe.com", rules)             # subdomain
    assert sender_is_ignored("no-reply@render.com", rules)
    assert sender_is_ignored("bongi@cvts.co.za", rules)              # exact address, case-insensitive
    assert sender_is_ignored("x@github.com", rules)                  # "@domain" form
    assert not sender_is_ignored("other@cvts.co.za", rules)          # same domain, different address
    assert not sender_is_ignored("a@notstripe.com", rules)           # must not match by suffix alone
    assert not sender_is_ignored("a@stripe.com.evil.io", rules)
    assert not sender_is_ignored("", rules)
    assert not sender_is_ignored("a@stripe.com", "")                 # empty list ignores nothing