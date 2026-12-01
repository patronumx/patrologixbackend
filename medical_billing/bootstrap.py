"""One-time database setup for platforms without a release step (Vercel).

On a cold start this applies pending migrations and seeds the default accounts
(see create_users.py). A PostgreSQL advisory lock makes concurrent cold starts
wait for each other instead of migrating twice. When nothing is pending this is a
few quick queries.
"""
import logging
import runpy
from pathlib import Path

from django.core.management import call_command
from django.db import connection

logger = logging.getLogger(__name__)
LOCK_ID = 7_412_031  # arbitrary, unique to this app


def run():
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_lock(%s)", [LOCK_ID])
    try:
        call_command("migrate", interactive=False, verbosity=1)
        runpy.run_path(str(Path(__file__).resolve().parent.parent / "create_users.py"))
    finally:
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_unlock(%s)", [LOCK_ID])
