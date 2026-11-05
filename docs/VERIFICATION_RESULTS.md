# Verification results

**No database-backed verification has been executed yet.** This file is overwritten by
`scripts/summarise_results.py` at the end of `scripts/verify_phase2.sh` / `.ps1` and contains only values parsed from
that run's tool output (migration log, `verify_phase2.sql` notices, pytest junit XML, REST-bypass JSON).

Until that run happens, treat every database-backed claim in the repository as **unverified**. What has been
executed (in the authoring sandbox, without a database) is listed in `PHASE2_REPORT.md` §4.
