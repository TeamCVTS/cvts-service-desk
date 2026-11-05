#!/usr/bin/env python3
"""Verification item 7: can direct Supabase REST (PostgREST) requests bypass application permissions?

Requires a running local Supabase stack with migrations + seed applied (`supabase db reset`).
Uses only the standard library. Usage:

    python scripts/verify_rest_bypass.py --url http://127.0.0.1:54321 --anon-key <ANON_KEY>

(`supabase status -o env` prints API_URL and ANON_KEY.)  Exit code 0 only if every check passes.
For each table exposed by PostgREST it tries, as (a) the anon key alone and (b) a logged-in requester:
SELECT / INSERT / PATCH / DELETE, plus every function via /rpc. Allowed outcomes: HTTP 401/403/404, or
HTTP 200 with an EMPTY result. The only readable data is the caller's own app_user / tenant_membership row.
"""
import argparse
import json
import sys
import urllib.error
import urllib.request

DEMO_PASSWORD = "DevPassw0rd!"
OWN_ROW_TABLES = {"app_user", "tenant_membership"}


def call(method, url, key, token=None, body=None):
    headers = {"apikey": key, "Authorization": f"Bearer {token or key}", "Content-Type": "application/json", "Prefer": "return=representation"}
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            raw = r.read().decode() or "null"
            return r.status, json.loads(raw) if raw[:1] in "[{n" else raw
    except urllib.error.HTTPError as e:
        raw = e.read().decode()
        try:
            return e.code, json.loads(raw)
        except ValueError:
            return e.code, raw


def login(base, key, email):
    s, b = call("POST", f"{base}/auth/v1/token?grant_type=password", key, body={"email": email, "password": DEMO_PASSWORD})
    if s != 200:
        raise SystemExit(f"cannot log in as {email} (status {s}): is the seed applied? {b}")
    return b["access_token"], b["user"]["id"]


def blocked(status, body):
    return status in (401, 403, 404) or (status == 200 and body == [])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:54321")
    ap.add_argument("--anon-key", required=True)
    a = ap.parse_args()
    base, key = a.url.rstrip("/"), a.anon_key
    results = []

    def check(cid, ok, detail):
        results.append((cid, ok, detail))
        print(("PASS" if ok else "FAIL"), cid, "-", detail)

    spec_status, spec = call("GET", f"{base}/rest/v1/", key)
    if spec_status != 200 or not isinstance(spec, dict):
        raise SystemExit(f"cannot read the PostgREST schema (status {spec_status}); is the stack running?")
    tables = sorted(p.strip("/") for p in spec.get("paths", {}) if p.count("/") == 1 and not p.startswith("/rpc"))
    rpcs = sorted(p.split("/rpc/")[1] for p in spec.get("paths", {}) if p.startswith("/rpc/"))
    print(f"exposed tables: {len(tables)}   exposed functions: {len(rpcs)}")

    actors, ids = {"anon": None}, {}
    for who, email in (("requester", "requester@cvts.test"), ("customer_manager", "manager@cvts.test"), ("agent", "agent@cvts.test")):
        actors[who], ids[who] = login(base, key, email)
    req_token = actors["requester"]

    for who, tok in actors.items():
        for t in tables:
            s, b = call("GET", f"{base}/rest/v1/{t}?limit=5", key, tok)
            if t in OWN_ROW_TABLES and who != "anon":
                # the only readable data: the caller's OWN identity rows
                ok = s == 200 and isinstance(b, list) and all(str(r.get("user_id")) == ids[who] for r in b)
                check(f"R1 {who} SELECT {t}", ok, f"status {s}, rows {len(b) if isinstance(b, list) else '-'}; own rows only")
            else:
                check(f"R1 {who} SELECT {t}", blocked(s, b), f"status {s}")
            for method, body in (("POST", {}), ("PATCH", {}), ("DELETE", None)):
                url = f"{base}/rest/v1/{t}" + ("?tenant_id=not.is.null" if method != "POST" else "")
                s, b = call(method, url, key, tok, body)
                check(f"R2 {who} {method} {t}", not (200 <= s < 300) or b == [], f"status {s}")
        for fn in rpcs:
            s, b = call("POST", f"{base}/rest/v1/rpc/{fn}", key, tok, {})
            check(f"R3 {who} RPC {fn}", s in (401, 403, 404), f"status {s}")

    # the specific leaks the old policies allowed
    for t, q in (("ticket", ""), ("ticket_activity", "?kind=eq.internal"), ("attachment", ""), ("customer_organisation", ""),
                 ("audit_event", ""), ("tenant", ""), ("break_glass_session", ""), ("sla_policy", "")):
        s, b = call("GET", f"{base}/rest/v1/{t}{q}", key, req_token)
        check(f"R4 requester cannot read {t}{q}", blocked(s, b), f"status {s}")

    failed = [r for r in results if not r[1]]
    print(f"\n{len(results) - len(failed)} passed, {len(failed)} failed")
    json.dump({"passed": len(results) - len(failed), "failed": len(failed), "failures": [f"{c}: {d}" for c, _, d in failed]},
              open("verification_rest_bypass.json", "w"), indent=2)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
