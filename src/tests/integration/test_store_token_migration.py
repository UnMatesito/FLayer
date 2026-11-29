"""Migration 028 preserves old links while allowing new ones."""

import importlib.util
from pathlib import Path
import uuid

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError


def test_migration_preserves_existing_token_in_isolated_schema(db_engine):
    migration_file = Path(__file__).parents[2] / "alembic/versions/028_multiple_store_tokens.py"
    spec = importlib.util.spec_from_file_location("migration_028", migration_file)
    assert spec is not None and spec.loader is not None
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)

    schema = f"test_token_migration_{uuid.uuid4().hex}"
    user_id = uuid.uuid4()
    old_id = uuid.uuid4()
    with db_engine.connect() as connection:
        transaction = connection.begin()
        try:
            connection.execute(text(f"CREATE SCHEMA {schema}"))
            connection.execute(text(f"SET LOCAL search_path TO {schema}"))
            connection.execute(text("""
                CREATE TABLE store_tokens (
                    id UUID PRIMARY KEY,
                    user_id UUID NOT NULL CONSTRAINT store_tokens_user_id_key UNIQUE,
                    token VARCHAR(64) NOT NULL CONSTRAINT store_tokens_token_key UNIQUE,
                    created_at TIMESTAMPTZ DEFAULT now(),
                    updated_at TIMESTAMPTZ DEFAULT now()
                )
            """))
            connection.execute(
                text("INSERT INTO store_tokens (id, user_id, token) VALUES (:id, :user_id, 'existing')"),
                {"id": old_id, "user_id": user_id},
            )
            migration.op = Operations(MigrationContext.configure(connection))
            migration.upgrade()
            connection.execute(
                text("INSERT INTO store_tokens (id, user_id, token) VALUES (:id, :user_id, 'new')"),
                {"id": uuid.uuid4(), "user_id": user_id},
            )
            rows = connection.execute(
                text("SELECT token, revoked_at FROM store_tokens ORDER BY token")
            ).all()
            assert rows == [("existing", None), ("new", None)]
            savepoint = connection.begin_nested()
            with pytest.raises(DBAPIError, match="Cannot downgrade"):
                migration.downgrade()
            savepoint.rollback()

            connection.execute(text("DELETE FROM store_tokens WHERE token = 'new'"))
            migration.downgrade()
            assert connection.execute(text("SELECT token FROM store_tokens")).scalar_one() == "existing"
        finally:
            transaction.rollback()
