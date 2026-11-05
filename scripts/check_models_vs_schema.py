#!/usr/bin/env python3
"""Static cross-check: every column mapped by the SQLAlchemy models exists in the schema built by the
migrations (as modelled by scripts/lint_sql.py). Needs no database and no SQLAlchemy install.
Catches ORM/migration drift (typos, columns never migrated) that would otherwise fail at runtime."""
import ast
import contextlib
import io
import runpy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    try:
        ns = runpy.run_path(str(ROOT / "scripts" / "lint_sql.py"), run_name="lint")
    except SystemExit:
        ns = None
if ns is None:  # lint_sql exits via sys.exit at the end; re-run capturing the namespace
    import importlib.util
    spec = importlib.util.spec_from_file_location("lint", ROOT / "scripts" / "lint_sql.py")
    mod = importlib.util.module_from_spec(spec)
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            spec.loader.exec_module(mod)
    except SystemExit:
        pass
    tables = mod.tables
else:
    tables = ns["tables"]

MIXIN_COLS = {"TimestampMixin": {"created_at", "updated_at"}}
problems, checked = [], 0
for path in sorted((ROOT / "apps" / "api" / "app" / "models").glob("*.py")):
    tree = ast.parse(path.read_text())
    for cls in [n for n in tree.body if isinstance(n, ast.ClassDef)]:
        tname = None
        cols = set()
        for b in cls.bases:
            cols |= MIXIN_COLS.get(getattr(b, "id", ""), set())
        for node in cls.body:
            if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "__tablename__" for t in node.targets):
                tname = node.value.value
            if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.target.id != "__tablename__":
                # honour an explicit column name: mapped_column("name", ...)
                call = node.value
                explicit = call.args[0].value if isinstance(call, ast.Call) and call.args and isinstance(call.args[0], ast.Constant) and isinstance(call.args[0].value, str) else None
                cols.add(explicit or node.target.id)
        if tname is None:
            continue
        if tname not in tables:
            problems.append(f"{path.name}: model {cls.name} maps table '{tname}' which no migration creates")
            continue
        for c in sorted(cols):
            checked += 1
            if c not in tables[tname]["cols"]:
                problems.append(f"{path.name}: {cls.name}.{c} -> column '{tname}.{c}' does not exist in the migrations")

print(f"checked {checked} mapped columns across the models")
for p in problems:
    print("PROBLEM", p)
print("RESULT:", "CLEAN" if not problems else f"{len(problems)} problem(s)")
sys.exit(1 if problems else 0)
