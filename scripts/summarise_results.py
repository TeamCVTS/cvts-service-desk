#!/usr/bin/env python3
"""Build docs/VERIFICATION_RESULTS.md from MACHINE output only (junit XML, psql log, migration log).
Nothing in the generated report is typed by hand. Usage: python scripts/summarise_results.py <results_dir>"""
import json
import re
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path


def junit(path: Path):
    if not path.exists():
        return None
    root = ET.parse(path).getroot()
    suites = [root] if root.tag == "testsuite" else list(root)
    tot = dict(tests=0, failures=0, errors=0, skipped=0)
    cases = []
    for s in suites:
        for k in tot:
            tot[k] += int(s.get(k, 0))
        for c in s.iter("testcase"):
            st = "passed"
            for tag in ("failure", "error", "skipped"):
                if c.find(tag) is not None:
                    st = {"failure": "FAILED", "error": "ERROR", "skipped": "skipped"}[tag]
            cases.append((c.get("classname", ""), c.get("name", ""), st))
    return tot, cases


def main(d: Path):
    out = [f"# Verification results\n\nGenerated {datetime.now(timezone.utc):%Y-%m-%d %H:%M UTC} from `{d}` by scripts/summarise_results.py. "
           "Every number below is parsed from tool output in that directory.\n"]
    meta = d / "environment.txt"
    if meta.exists():
        out.append("## Environment\n\n```\n" + meta.read_text().strip() + "\n```\n")

    out.append("## 1. Migrations and seed\n")
    for name, label in (("migrations.log", "`supabase db reset` (all migrations in order + seed.sql)"),):
        f = d / name
        if f.exists():
            txt = f.read_text(errors="replace")
            applied = re.findall(r"Applying migration (\S+)", txt)
            bad = re.findall(r"(?im)^.*\b(error|failed)\b.*$", txt)
            out.append(f"{label}: **{len(applied)} migrations applied** -> {', '.join(applied) or 'none reported'}\n")
            out.append("Errors in log: **none**\n" if not bad else "Errors in log:\n```\n" + "\n".join(bad[:15]) + "\n```\n")
        else:
            out.append(f"{label}: **not run** (no {name})\n")

    out.append("## 2. SQL structural verification (supabase/tests/verify_phase2.sql)\n")
    f = d / "verify_phase2.log"
    if f.exists():
        txt = f.read_text(errors="replace")
        rows = re.findall(r"(PASS|FAIL|SKIP|WARN)\|(V\d+)\|([^\n]*)", txt)
        out.append("| Check | Result | Detail |\n|---|---|---|\n" + "\n".join(f"| {i} | {r} | {t.strip()} |" for r, i, t in rows) + "\n")
    else:
        out.append("**not run**\n")

    for fname, title in (("unit_smoke.xml", "3. Unit + smoke tests (pytest)"), ("integration.xml", "4. Database-backed integration tests (pytest -m integration)")):
        out.append(f"## {title}\n")
        r = junit(d / fname)
        if r is None:
            out.append("**not run**\n")
            continue
        tot, cases = r
        passed = tot["tests"] - tot["failures"] - tot["errors"] - tot["skipped"]
        out.append(f"**{tot['tests']} collected: {passed} passed, {tot['failures']} failed, {tot['errors']} errors, {tot['skipped']} skipped**\n")
        bad = [c for c in cases if c[2] not in ("passed",)]
        if bad:
            out.append("| Test | Status |\n|---|---|\n" + "\n".join(f"| `{c[0]}::{c[1]}` | {c[2]} |" for c in bad) + "\n")
        out.append("<details><summary>all test results</summary>\n\n| Test | Status |\n|---|---|\n" +
                   "\n".join(f"| `{c[0]}::{c[1]}` | {c[2]} |" for c in cases) + "\n\n</details>\n")

    out.append("## 5. Direct Supabase REST bypass checks\n")
    f = d / "rest_bypass.json"
    if f.exists():
        j = json.loads(f.read_text())
        out.append(f"**{j['passed']} passed, {j['failed']} failed**\n" + ("\n".join(f"- {x}" for x in j["failures"]) + "\n" if j["failures"] else ""))
    else:
        out.append("**not run**\n")
    Path("docs/VERIFICATION_RESULTS.md").write_text("\n".join(out))
    print("wrote docs/VERIFICATION_RESULTS.md")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
