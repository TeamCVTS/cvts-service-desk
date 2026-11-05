# Full Phase-2 verification against a REAL local Supabase/PostgreSQL stack (Windows PowerShell 5.1+/7).
# Needs: Docker Desktop, Node (npx supabase), psql on PATH, Python 3.11+.
#   powershell -ExecutionPolicy Bypass -File scripts\verify_phase2.ps1
# Writes verification\run-<timestamp>\ and builds docs\VERIFICATION_RESULTS.md from it.
$ErrorActionPreference = "Continue"
Set-Location (Join-Path $PSScriptRoot "..")
$run = "verification\run-" + (Get-Date).ToUniversalTime().ToString("yyyyMMddTHHmmssZ")
New-Item -ItemType Directory -Force $run | Out-Null
$fail = 0
function Step($t) { Write-Host "`n=== $t" }
function Check($code) { if ($code -ne 0) { $script:fail = 1 } }

"date: $(Get-Date -Format u)`n$(python --version 2>&1)`n$(psql --version 2>&1)`n$(docker --version 2>&1)`n$(npx supabase --version 2>&1)" | Out-File "$run\environment.txt"

Step "1/7 start Supabase (idempotent)"
npx supabase start *> "$run\supabase_start.log"; Check $LASTEXITCODE

Step "2/7 clean reset: apply ALL migrations in order, then seed.sql"
npx supabase db reset 2>&1 | Tee-Object "$run\migrations.log"; Check $LASTEXITCODE

$envs = @{}
npx supabase status -o env 2>$null | ForEach-Object { if ($_ -match '^([A-Z_]+)="?(.*?)"?$') { $envs[$Matches[1]] = $Matches[2] } }
$db = if ($envs["DB_URL"]) { $envs["DB_URL"] } else { "postgresql://postgres:postgres@127.0.0.1:54322/postgres" }

Step "3/7 SQL structural verification"
psql $db -v ON_ERROR_STOP=1 -f supabase/tests/verify_phase2.sql 1> "$run\verify_phase2.out" 2> "$run\verify_phase2.log"
$rc = $LASTEXITCODE; Get-Content "$run\verify_phase2.log"; Check $rc

Step "4/7 Python environment"
Set-Location apps\api
if (-not (Test-Path .venv)) { python -m venv .venv }
& .\.venv\Scripts\python.exe -m pip install -q -e ".[dev]"

Step "5/7 unit + smoke tests (no database)"
Remove-Item Env:TEST_DATABASE_URL -ErrorAction SilentlyContinue
& .\.venv\Scripts\python.exe -m pytest -q --junitxml="..\..\$run\unit_smoke.xml" 2>&1 | Tee-Object "..\..\$run\unit_smoke.log"; Check $LASTEXITCODE

Step "6/7 integration tests on a throwaway database (cvts_test is DROPPED and recreated)"
psql $db -v ON_ERROR_STOP=1 -c "drop database if exists cvts_test with (force)" -c "create database cvts_test" | Out-Null; Check $LASTEXITCODE
$env:TEST_DATABASE_URL = ($db -replace '/[^/]+$', '/cvts_test')
& .\.venv\Scripts\python.exe -m pytest tests/integration -m integration -v --junitxml="..\..\$run\integration.xml" 2>&1 | Tee-Object "..\..\$run\integration.log"; Check $LASTEXITCODE
Remove-Item Env:TEST_DATABASE_URL
Set-Location ..\..

Step "7/7 direct Supabase REST bypass checks"
$api = if ($envs["API_URL"]) { $envs["API_URL"] } else { "http://127.0.0.1:54321" }
python scripts\verify_rest_bypass.py --url $api --anon-key $envs["ANON_KEY"] 2>&1 | Tee-Object "$run\rest_bypass.log"; Check $LASTEXITCODE
if (Test-Path verification_rest_bypass.json) { Move-Item verification_rest_bypass.json "$run\rest_bypass.json" -Force }

python scripts\summarise_results.py $run
if ($fail -eq 0) { Write-Host "`nALL VERIFICATION STEPS PASSED ($run)" } else { Write-Host "`nFAILURES PRESENT - see docs\VERIFICATION_RESULTS.md and $run" }
exit $fail
