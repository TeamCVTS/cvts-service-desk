"""Integration tests need a real PostgreSQL: see _harness.py. Without TEST_DATABASE_URL
the whole directory is skipped, so `pytest` still runs the unit tests anywhere."""
import os

if not os.environ.get("TEST_DATABASE_URL"):
    collect_ignore_glob = ["test_*.py"]
else:
    from tests.integration._harness import client, conn, db_ready, w  # noqa: F401
