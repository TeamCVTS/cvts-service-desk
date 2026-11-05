#!/usr/bin/env bash
# Full Phase-2 verification against a REAL local Supabase/PostgreSQL stack.
# Needs: Docker, Node (npx supabase), psql, Python 3.11+.   Run from anywhere:  bash scripts/verify_phase2.sh
# Writes everything to verification/run-<timestamp>/ and builds docs/VERIFICATION_RESULTS.md from it.
set -uo pipefail
cd "$(dirname "$0")/.."
RUN="verification/run-$(date -u +%Y%m%dT%H%M%SZ)"; mkdir -p "$RUN"; FAIL=0
step() { printf '\n=== %s\n' "$*"; }
{ echo "date: $(date -u)"; uname -a; python3 --version; psql --version; docker --version; npx --no-install supabase --version 2>/dev/null || npx supabase --version; } > "$RUN/environment.txt" 2>&1

step "1/7 start Supabase (idempotent)"
npx supabase start > "$RUN/supabase_start.log" 2>&1 || { echo "supabase start failed - see $RUN/supabase_start.log"; FAIL=1; }

step "2/7 clean reset: apply ALL migrations in order, then seed.sql"
npx supabase db reset 2>&1 | tee "$RUN/migrations.log"; [ "${PIPESTATUS[0]}" -eq 0 ] || FAIL=1

eval "$(npx supabase status -o env 2>/dev/null | sed 's/^/export /')"
DB_URL="${DB_URL:-postgresql://postgres:postgres@127.0.0.1:54322/postgres}"
echo "$DB_URL" | sed -E 's#://[^@]*@#://***@#' > "$RUN/db_url_redacted.txt"

step "3/7 SQL structural verification (isolation, RLS, privileges, trigger safety, seed)"
psql "$DB_URL" -v ON_ERROR_STOP=1 -f supabase/tests/verify_phase2.sql > "$RUN/verify_phase2.out" 2> "$RUN/verify_phase2.log"; RC=$?
cat "$RUN/verify_phase2.log"; [ $RC -eq 0 ] || FAIL=1

step "4/7 Python environment"
cd apps/api
[ -d .venv ] || python3 -m venv .venv
# shellcheck disable=SC1091
source .venv/bin/activate && pip install -q -e ".[dev]" 2>&1 | tail -3

step "5/7 unit + smoke tests (no database)"
env -u TEST_DATABASE_URL pytest -q --junitxml="../../$RUN/unit_smoke.xml" 2>&1 | tee "../../$RUN/unit_smoke.log"; [ "${PIPESTATUS[0]}" -eq 0 ] || FAIL=1

step "6/7 integration tests on a throwaway database (cvts_test is DROPPED and recreated)"
psql "$DB_URL" -v ON_ERROR_STOP=1 -c "drop database if exists cvts_test with (force)" -c "create database cvts_test" >/dev/null || FAIL=1
export TEST_DATABASE_URL="${DB_URL%/*}/cvts_test"
pytest tests/integration -m integration -v --junitxml="../../$RUN/integration.xml" 2>&1 | tee "../../$RUN/integration.log"; [ "${PIPESTATUS[0]}" -eq 0 ] || FAIL=1
unset TEST_DATABASE_URL; deactivate; cd ../..

step "7/7 direct Supabase REST bypass checks"
python3 scripts/verify_rest_bypass.py --url "${API_URL:-http://127.0.0.1:54321}" --anon-key "$ANON_KEY" | tee "$RUN/rest_bypass.log"; [ "${PIPESTATUS[0]}" -eq 0 ] || FAIL=1
mv verification_rest_bypass.json "$RUN/rest_bypass.json" 2>/dev/null

python3 scripts/summarise_results.py "$RUN"
echo; [ $FAIL -eq 0 ] && echo "ALL VERIFICATION STEPS PASSED  ($RUN)" || echo "FAILURES PRESENT - see docs/VERIFICATION_RESULTS.md and $RUN"
exit $FAIL
