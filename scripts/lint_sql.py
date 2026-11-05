#!/usr/bin/env python3
"""Offline static linter for supabase/migrations + seed.sql (no database needed).

It builds an in-memory model of the schema by reading the SQL in order and reports the mistakes that
most often break a migration run:
  L1  foreign key references columns that have no PRIMARY KEY / UNIQUE constraint (or non-partial unique index)
  L2  object used before it is created (table in an FK / ALTER / trigger target; function in a trigger)
  L3  INSERT / UPDATE / CREATE INDEX / constraint column list names a column that does not exist
  L4  duplicate table / constraint / index / trigger / function-signature creation
  L5  unbalanced quotes / parentheses per file
It is a heuristic (regex, not a SQL parser): a clean run does NOT prove the SQL applies - only a real
PostgreSQL run does (scripts/verify_phase2.sh). Exit code 1 on any finding.
"""
import re
import sys
from pathlib import Path

import os
ROOT = Path(os.environ.get("LINT_ROOT") or Path(__file__).resolve().parents[1])
FILES = sorted((ROOT / "supabase" / "migrations").glob("*.sql")) + [ROOT / "supabase" / "seed.sql"]

tables: dict[str, dict] = {}      # name -> {cols:set, uniques:list[frozenset], created_in:str}
functions: set[str] = set()
constraints: set[tuple[str, str]] = set()
indexes: set[str] = set()
triggers: set[tuple[str, str]] = set()
findings: list[str] = []
EXTERNAL = {"auth.users", "auth.identities"}


def strip_comments(sql: str) -> str:
    sql = re.sub(r"--[^\n]*", "", sql)
    return re.sub(r"/\*.*?\*/", "", sql, flags=re.S)


def norm(t: str) -> str:
    return t.replace("public.", "").replace('"', "").strip().lower()


def cols_of(s: str) -> list[str]:
    return [c.strip().strip('"').lower() for c in s.split(",") if c.strip()]


def split_top(body: str) -> list[str]:
    out, depth, cur = [], 0, ""
    for ch in body:
        if ch == "(": depth += 1
        if ch == ")": depth -= 1
        if ch == "," and depth == 0:
            out.append(cur); cur = ""
        else:
            cur += ch
    return out + [cur] if cur.strip() else out


def add(tbl: str, f: str, msg: str):
    findings.append(f"{f}: {msg}")


def require_table(name: str, fname: str, what: str):
    n = norm(name)
    if "auth." in name or n.startswith("auth.") or name in EXTERNAL:
        return None
    if n not in tables:
        add(n, fname, f"L2 {what}: table '{n}' is used before it is created")
        return None
    return tables[n]


def check_cols(tbl: str, cols: list[str], fname: str, what: str):
    t = tables.get(tbl)
    if not t:
        return
    for c in cols:
        c = c.split()[0].lower()
        if c and c not in t["cols"]:
            add(tbl, fname, f"L3 {what}: column '{c}' does not exist on '{tbl}'")


def unique_covers(tbl: str, cols: list[str]) -> bool:
    t = tables.get(tbl)
    return bool(t) and any(u == frozenset(cols) for u in t["uniques"])


def parse_create_table(m, fname):
    name = norm(m.group(1))
    if name in tables:
        add(name, fname, f"L4 table '{name}' created twice")
    t = {"cols": set(), "uniques": [], "fks": []}
    tables[name] = t
    for part in split_top(m.group(2)):
        p = " ".join(part.split())
        low = p.lower()
        if re.match(r"(constraint \S+ )?primary key", low):
            t["uniques"].append(frozenset(cols_of(re.search(r"\((.*)\)", p).group(1))))
        elif re.match(r"(constraint \S+ )?unique", low):
            t["uniques"].append(frozenset(cols_of(re.search(r"\((.*?)\)", p).group(1))))
        elif re.match(r"(constraint \S+ )?foreign key", low):
            fm = re.search(r"foreign key \((.*?)\) references ([\w\.\"]+)\s*\((.*?)\)", p, re.I)
            t["fks"].append((cols_of(fm.group(1)), fm.group(2), cols_of(fm.group(3))))
        elif re.match(r"(constraint \S+ )?check", low):
            pass
        else:
            col = p.split()[0].strip('"').lower()
            t["cols"].add(col)
            if "primary key" in low or re.search(r"\bunique\b", low):
                t["uniques"].append(frozenset([col]))
            rm = re.search(r"references ([\w\.\"]+)\s*\((\w+)\)", p, re.I)
            if rm:
                t["fks"].append(([col], rm.group(1), [rm.group(2).lower()]))
    # forward references are checked after the whole create-table body is registered
    for child_cols, parent, parent_cols in t["fks"]:
        check_fk(name, child_cols, parent, parent_cols, fname)


def check_fk(child: str, child_cols, parent: str, parent_cols, fname: str):
    check_cols(child, child_cols, fname, f"FK on {child}")
    pn = norm(parent)
    if pn in EXTERNAL or parent.startswith("auth."):
        return
    if pn not in tables:
        add(child, fname, f"L2 FK {child}->{pn}: parent table does not exist yet")
        return
    check_cols(pn, parent_cols, fname, f"FK target on {pn}")
    if not unique_covers(pn, parent_cols):
        add(child, fname, f"L1 FK {child}({','.join(child_cols)}) -> {pn}({','.join(parent_cols)}): no PRIMARY KEY/UNIQUE on the target columns")


deferred_bodies: list[tuple[str, str]] = []   # (file, body) of functions: checked against the FINAL schema


def lint_body(body: str, fname: str, *, immediate: bool):
    """INSERT/UPDATE column lists inside function / DO bodies."""
    for stmt in [x.strip() for x in body.split(";") if x.strip()]:
        s1 = " ".join(stmt.split())
        m = re.search(r"\binsert into ([\w\.\"]+)\s*\(([^)]*)\)", s1, re.I)
        if m:
            tbl = norm(m.group(1))
            if tbl.startswith("auth.") or tbl in ("", "function_stub"):
                continue
            if tbl in tables:
                check_cols(tbl, cols_of(m.group(2)), fname, "INSERT in body")
            elif immediate:
                add(tbl, fname, f"L2 INSERT in body: table '{tbl}' does not exist")
            continue
        m = re.search(r"\bupdate ([\w\.\"]+)\s+set\s+(.*?)(?:\s+where\s+.*)?$", s1, re.I)
        if m and "settings" not in m.group(2).split("=")[0]:
            tbl = norm(m.group(1))
            if tbl in tables and not tbl.startswith("auth."):
                check_cols(tbl, re.findall(r"(?:^|,\s*)(\w+)\s*=", m.group(2)), fname, "UPDATE in body")


def lint_file(path: Path):
    raw = path.read_text()
    sql = strip_comments(raw)
    fname = path.name
    if sql.count("(") != sql.count(")"):
        add("", fname, "L5 unbalanced parentheses")
    if sql.replace("$$", "").count("$f$") % 2 or sql.count("$$") % 2:
        add("", fname, "L5 unbalanced dollar-quotes")
    # blank out function bodies so their text is not parsed as DDL, but remember definitions
    def fn(m):
        functions.add(norm(m.group(1)))
        deferred_bodies.append((fname, m.group(3)))
        return "create function_stub;"
    sql = re.sub(r"create (?:or replace )?function\s+([\w\.\"]+)\s*\(.*?\)\s*returns.*?(\$\w*\$)(.*?)\2[^;]*;", fn, sql, flags=re.S | re.I)

    def do_block(m):
        lint_body(m.group(2), fname, immediate=True)   # DO blocks run NOW: tables must already exist
        return ""
    sql = re.sub(r"do\s+(\$\w*\$)(.*?)\1\s*;", do_block, sql, flags=re.S | re.I)

    for stmt in [s.strip() for s in sql.split(";") if s.strip()]:
        s1 = " ".join(stmt.split())
        m = re.match(r"create table (?:if not exists )?([\w\.\"]+)\s*\((.*)\)\s*$", s1, re.I)
        if m:
            parse_create_table(re.match(r"create table (?:if not exists )?([\w\.\"]+)\s*\((.*)\)\s*$", " ".join(stmt.split()), re.I) and type("M", (), {"group": lambda self, i, mm=re.match(r"create table (?:if not exists )?([\w\.\"]+)\s*\((.*)\)\s*$", stmt, re.I | re.S): mm.group(i)})(), fname)
            continue
        m = re.match(r"alter table (?:only )?([\w\.\"]+)\s+(.*)$", s1, re.I)
        if m:
            tbl, rest = norm(m.group(1)), m.group(2)
            if tbl.startswith("auth."):
                continue
            if require_table(tbl, fname, "ALTER") is None:
                continue
            for part in split_top(rest):
                p = " ".join(part.split())
                am = re.match(r"add column (?:if not exists )?(\w+)", p, re.I)
                if am:
                    tables[tbl]["cols"].add(am.group(1).lower())
                    if re.search(r"\bunique\b", p, re.I):
                        tables[tbl]["uniques"].append(frozenset([am.group(1).lower()]))
                    rm = re.search(r"references ([\w\.\"]+)\s*\((\w+)\)", p, re.I)
                    if rm:
                        check_fk(tbl, [am.group(1).lower()], rm.group(1), [rm.group(2).lower()], fname)
                    continue
                cm = re.match(r"add constraint (\w+) (.*)", p, re.I)
                if cm:
                    cname, body = cm.group(1).lower(), cm.group(2)
                    if (tbl, cname) in constraints:
                        add(tbl, fname, f"L4 constraint '{cname}' on '{tbl}' added twice")
                    constraints.add((tbl, cname))
                    um = re.match(r"(?:unique|primary key) \((.*?)\)", body, re.I)
                    if um:
                        tables[tbl]["uniques"].append(frozenset(cols_of(um.group(1))))
                        check_cols(tbl, cols_of(um.group(1)), fname, f"constraint {cname}")
                    fm = re.match(r"foreign key \((.*?)\) references ([\w\.\"]+)\s*\((.*?)\)", body, re.I)
                    if fm:
                        check_fk(tbl, cols_of(fm.group(1)), fm.group(2), cols_of(fm.group(3)), fname)
                    continue
                dm = re.match(r"drop constraint (?:if exists )?(\w+)", p, re.I)
                if dm:
                    constraints.discard((tbl, dm.group(1).lower()))
                    continue
                dc = re.match(r"drop column (?:if exists )?(\w+)", p, re.I)
                if dc:
                    tables[tbl]["cols"].discard(dc.group(1).lower())
            continue
        m = re.match(r"create (unique )?index (?:if not exists )?(\w+) on ([\w\.\"]+)\s*(?:using \w+)?\s*\((.*?)\)(\s+where .*)?$", s1, re.I)
        if m:
            uniq, iname, tbl, cols, where = m.groups()
            tbl = norm(tbl)
            if iname.lower() in indexes:
                add(tbl, fname, f"L4 index '{iname}' created twice")
            indexes.add(iname.lower())
            if require_table(tbl, fname, "CREATE INDEX") is None:
                continue
            plain = [c for c in cols_of(cols) if re.fullmatch(r"\w+", c.split()[0])]
            check_cols(tbl, [c.split()[0] for c in plain], fname, f"index {iname}")
            if uniq and not where and all(re.fullmatch(r"\w+(\s+(asc|desc))?", c, re.I) for c in cols_of(cols)):
                tables[tbl]["uniques"].append(frozenset(c.split()[0] for c in cols_of(cols)))
            continue
        m = re.match(r"create trigger (\w+)\s+(?:before|after)\s+(.*?)\s+on ([\w\.\"]+)\s+for each (?:row|statement)\s+execute function ([\w\.\"]+)\(\)", s1, re.I)
        if m:
            trg, ev, tbl, f = m.group(1).lower(), m.group(2), norm(m.group(3)), norm(m.group(4))
            if (trg, tbl) in triggers:
                add(tbl, fname, f"L4 trigger '{trg}' on '{tbl}' created twice")
            triggers.add((trg, tbl))
            if not tbl.startswith("auth."):
                require_table(tbl, fname, "CREATE TRIGGER")
                om = re.search(r"update of ([\w, ]+)", ev, re.I)
                if om:
                    check_cols(tbl, cols_of(om.group(1)), fname, f"trigger {trg}")
            if f not in functions and f.split(".")[-1] not in {x.split(".")[-1] for x in functions}:
                add(tbl, fname, f"L2 trigger {trg}: function {f}() is not defined before use")
            continue
        m = re.match(r"insert into ([\w\.\"]+)\s*\(([^)]*)\)", s1, re.I)
        if m:
            tbl = norm(m.group(1))
            if not tbl.startswith("auth.") and require_table(tbl, fname, "INSERT"):
                check_cols(tbl, cols_of(m.group(2)), fname, "INSERT")
            continue
        m = re.match(r"update ([\w\.\"]+)\s+set\s+(.*?)(?:\s+where\s+.*)?$", s1, re.I)
        if m and not s1.lower().startswith("update public.tenant set settings"):
            tbl = norm(m.group(1))
            if not tbl.startswith("auth.") and tbl in tables:
                assigns = re.findall(r"(?:^|,\s*)(\w+)\s*=", m.group(2))
                check_cols(tbl, assigns, fname, "UPDATE SET")
            continue
        m = re.match(r"drop policy if exists (\w+) on ([\w\.\"]+)", s1, re.I)
        if m:
            require_table(m.group(2), fname, "DROP POLICY")


for f in FILES:
    lint_file(f)
for fname, body in deferred_bodies:
    lint_body(body, fname, immediate=False)

print(f"linted {len(FILES)} files: {len(tables)} tables, {len(functions)} functions, {len(constraints)} named constraints, {len(indexes)} indexes, {len(triggers)} triggers")
for line in findings:
    print("FINDING", line)
print("RESULT:", "CLEAN (heuristic - not proof)" if not findings else f"{len(findings)} finding(s)")
sys.exit(1 if findings else 0)
