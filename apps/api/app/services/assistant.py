"""AI ticket-assist provider client.

Mirrors the EMAIL_PROVIDER pattern: a single `suggest()` entrypoint that
dispatches on ASSISTANT_PROVIDER, catches all provider/network errors, and
returns None on failure so the route can respond with a clean 502.

Providers:
  disabled   → returns None immediately (no network call)
  openai     → POST https://api.openai.com/v1/chat/completions (JSON mode)
  anthropic  → POST https://api.anthropic.com/v1/messages
  ollama     → POST {OLLAMA_URL}/api/chat (local)

No SDK dependency — uses httpx, which is already a project dependency
(the same approach notifications.py uses for Resend).
"""

from __future__ import annotations

import json
import logging
from typing import Any

import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)

_TIMEOUT = 120.0
_MAX_TOKENS = 300

_SYSTEM_PROMPT = """You are an IT service-desk assistant helping a support agent \
resolve a ticket. You will receive:
  - the ticket (title, description, priority, status, requester)
  - recent activity on the ticket (what has already been tried)
  - published knowledge-base articles relevant to the ticket
  - other resolved tickets that look similar

Your job: produce a concise, actionable troubleshooting suggestion for the agent.

Rules:
- Ground every step in the provided ticket, activities, or knowledge. If the
  provided context does not support a step, say so or omit it — do not invent
  procedures, URLs, or product names.
- If existing knowledge or past resolutions clearly address the issue, prefer
  those over generic advice.
- Return ONLY a JSON object with this exact shape (no markdown, no prose):
{
  "summary": "one-sentence restatement of the issue in your own words",
  "likely_cause": "best guess at the root cause, or null if unclear",
  "steps": ["step 1", "step 2", "..."],
  "draft_reply": "a short, professional reply the agent could send to the requester, or null"
}
- Keep `summary` under 200 characters. Keep `steps` to 3-7 items.
- `draft_reply` should be polite, first-person ("I"), and invite the requester to confirm."
"""


def _build_user_prompt(context: dict) -> str:
    """Render the retrieval context into a compact prompt for the model."""
    t = context["ticket"]
    lines: list[str] = []
    lines.append("=== TICKET ===")
    lines.append(f"Ref: {t['reference']} | Type: {t['type']} | Status: {t['status']}")
    lines.append(f"Priority: {t['priority']} (impact={t['impact']}, urgency={t['urgency']})")
    lines.append(f"Requester: {t['requester_name'] or 'unknown'}")
    lines.append(f"Title: {t['title']}")
    if t.get("description"):
        lines.append(f"Description: {t['description']}")

    acts = context.get("activities") or []
    if acts:
        lines.append("\n=== RECENT ACTIVITY (oldest first) ===")
        for a in acts:
            who = a.get("author_name") or a.get("kind") or "system"
            lines.append(f"[{a.get('kind')}] {who}: {a.get('body') or ''}")

    kbs = context.get("kb_articles") or []
    if kbs:
        lines.append("\n=== RELEVANT KNOWLEDGE ===")
        for k in kbs:
            lines.append(f"- {k['title']}")
            if k.get("summary"):
                lines.append(f"  Summary: {k['summary']}")
            if k.get("body"):
                lines.append(f"  Body: {k['body']}")

    sims = context.get("similar_tickets") or []
    if sims:
        lines.append("\n=== SIMILAR RESOLVED TICKETS ===")
        for s in sims:
            lines.append(f"- #{s['reference']} {s['title']}")
            if s.get("resolution_summary"):
                lines.append(f"  Resolution: {s['resolution_summary']}")

    return "\n".join(lines)


def _parse_json_response(raw: str) -> dict[str, Any] | None:
    """Tolerant JSON extraction — models sometimes wrap in ```json fences."""
    text = raw.strip()
    if text.startswith("```"):
        # strip opening fence (``` or ```json)
        first_nl = text.find("\n")
        if first_nl != -1:
            text = text[first_nl + 1 :]
        if text.endswith("```"):
            text = text[:-3].rstrip()
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        # Last resort: find the first {...} block
        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end == -1 or end <= start:
            logger.warning("assistant: model returned non-JSON: %r", raw[:200])
            return None
        try:
            data = json.loads(text[start : end + 1])
        except json.JSONDecodeError:
            logger.warning("assistant: could not parse JSON from model: %r", raw[:200])
            return None

    # Minimal shape validation — the route's Pydantic model does the rest.
    if not isinstance(data, dict) or "summary" not in data or "steps" not in data:
        logger.warning("assistant: model JSON missing required keys: %r", list(data)[:5] if isinstance(data, dict) else type(data))
        return None
    if not isinstance(data.get("steps"), list):
        data["steps"] = []
    return data


async def _call_openai(user_prompt: str) -> tuple[dict[str, Any] | None, str | None]:
    s = get_settings()
    if not s.OPENAI_API_KEY:
        logger.warning("assistant: ASSISTANT_PROVIDER=openai but OPENAI_API_KEY is empty")
        return None, None
    payload = {
        "model": s.ASSISTANT_MODEL,
        "messages": [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        "response_format": {"type": "json_object"},
        "max_tokens": _MAX_TOKENS,
        "temperature": 0.3,
    }
    async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
        resp = await client.post(
            "https://api.openai.com/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {s.OPENAI_API_KEY}",
                "Content-Type": "application/json",
            },
            json=payload,
        )
    if resp.status_code not in (200, 201):
        logger.error("assistant openai error (%s): %s", resp.status_code, resp.text[:300])
        return None, None
    body = resp.json()
    try:
        raw = body["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        logger.error("assistant openai: unexpected response shape: %r", str(body)[:300])
        return None, None
    return _parse_json_response(raw), s.ASSISTANT_MODEL


async def _call_anthropic(user_prompt: str) -> tuple[dict[str, Any] | None, str | None]:
    s = get_settings()
    if not getattr(s, "ANTHROPIC_API_KEY", ""):
        logger.warning("assistant: ASSISTANT_PROVIDER=anthropic but ANTHROPIC_API_KEY is empty")
        return None, None
    payload = {
        "model": s.ASSISTANT_MODEL,
        "max_tokens": _MAX_TOKENS,
        "system": _SYSTEM_PROMPT,
        "messages": [{"role": "user", "content": user_prompt}],
    }
    async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
        resp = await client.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": s.ANTHROPIC_API_KEY,
                "anthropic-version": "2023-06-01",
                "Content-Type": "application/json",
            },
            json=payload,
        )
    if resp.status_code not in (200, 201):
        logger.error("assistant anthropic error (%s): %s", resp.status_code, resp.text[:300])
        return None, None
    body = resp.json()
    try:
        raw = body["content"][0]["text"]
    except (KeyError, IndexError, TypeError):
        logger.error("assistant anthropic: unexpected response shape")
        return None, None
    return _parse_json_response(raw), s.ASSISTANT_MODEL


async def _call_ollama(user_prompt: str) -> tuple[dict[str, Any] | None, str | None]:
    s = get_settings()
    base = getattr(s, "OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
    payload = {
        "model": s.ASSISTANT_MODEL,
        "stream": False,
        "format": "json",
        "messages": [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
    }
    async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
        resp = await client.post(f"{base}/api/chat", json=payload)
    if resp.status_code != 200:
        logger.error("assistant ollama error (%s): %s", resp.status_code, resp.text[:300])
        return None, None
    body = resp.json()
    raw = body.get("message", {}).get("content", "")
    return _parse_json_response(raw), s.ASSISTANT_MODEL


async def suggest(context: dict) -> dict[str, Any] | None:
    """Return a parsed suggestion dict, or None. Never raises.

    The caller (suggest route) decides how to handle None: 503 for
    disabled/unconfigured, 502 for provider failure. This module only
    distinguishes by returning None — the route inspects settings if it
    needs to tell the two apart.
    """
    s = get_settings()
    provider = (s.ASSISTANT_PROVIDER or "disabled").strip().lower()
    if provider == "disabled":
        return None

    user_prompt = _build_user_prompt(context)
    try:
        if provider == "openai":
            parsed, model = await _call_openai(user_prompt)
        elif provider == "anthropic":
            parsed, model = await _call_anthropic(user_prompt)
        elif provider == "ollama":
            parsed, model = await _call_ollama(user_prompt)
        else:
            logger.warning("assistant: unknown ASSISTANT_PROVIDER '%s'", provider)
            return None
    except Exception:
        logger.exception("assistant: provider %s failed", provider)
        return None

    if parsed is None:
        return None

    return {
        "summary": str(parsed.get("summary", ""))[:1000],
        "likely_cause": (str(parsed["likely_cause"])[:1000] if parsed.get("likely_cause") else None),
        "steps": [str(x)[:500] for x in parsed.get("steps", [])][:20],
        "draft_reply": (str(parsed["draft_reply"])[:4000] if parsed.get("draft_reply") else None),
        "kb_articles": [
            {"article_id": k["article_id"], "title": k["title"]}
            for k in (context.get("kb_articles") or [])
        ],
        "similar_tickets": [
            {
                "ticket_id": s_["ticket_id"],
                "reference": str(s_["reference"]),
                "title": s_["title"],
                "resolution_summary": s_.get("resolution_summary"),
            }
            for s_ in (context.get("similar_tickets") or [])
        ],
        "provider": provider,
        "model": model,
    }