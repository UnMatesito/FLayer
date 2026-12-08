"""Check the shipped migration on an isolated temporary PostgreSQL database."""

import os
import subprocess
from uuid import uuid4

import psycopg2
from psycopg2 import sql

from tests.conftest import test_engine


def test_retention_migration_from_empty_database():
    url = test_engine.url
    name = "flayer_retention_check_" + uuid4().hex[:10]
    connection = psycopg2.connect(
        host=url.host, port=url.port, user=url.username, password=url.password,
        dbname=url.database,
    )
    connection.autocommit = True
    try:
        with connection.cursor() as cursor:
            cursor.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
        env = dict(os.environ)
        env["DATABASE_URL"] = url.set(
            drivername="postgresql+asyncpg", database=name
        ).render_as_string(hide_password=False)
        env["APP_ENV"] = "test"
        result = subprocess.run(
            ["poetry", "run", "alembic", "upgrade", "head"],
            env=env, capture_output=True, text=True, timeout=120, check=False,
        )
        assert result.returncode == 0, result.stderr[-2000:]
        with psycopg2.connect(
            host=url.host, port=url.port, user=url.username,
            password=url.password, dbname=name,
        ) as migrated:
            with migrated.cursor() as cursor:
                cursor.execute("SELECT version_num FROM alembic_version")
                assert cursor.fetchone() == ("031",)
                cursor.execute(
                    "SELECT indexname FROM pg_indexes WHERE tablename = 'orders'"
                )
                indexes = {row[0] for row in cursor.fetchall()}
                assert {"ix_orders_retention_due", "ix_orders_retention_backfill",
                        "ix_orders_files_storage_keys"} <= indexes
    finally:
        with connection.cursor() as cursor:
            cursor.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(name)))
        connection.close()
