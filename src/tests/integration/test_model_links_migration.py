import importlib.util
from pathlib import Path
import uuid

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError


def test_migration_preserves_links_and_guards_lossless_downgrade(db_engine):
    migration_file = Path(__file__).parents[2] / "alembic/versions/029_multiple_model_links.py"
    spec = importlib.util.spec_from_file_location("migration_029", migration_file)
    assert spec is not None and spec.loader is not None
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)

    url = "https://example.com/legacy"
    schema = f"test_model_links_migration_{uuid.uuid4().hex}"
    with db_engine.connect() as connection:
        transaction = connection.begin()
        try:
            connection.execute(text(f"CREATE SCHEMA {schema}"))
            connection.execute(text(f"SET LOCAL search_path TO {schema}"))
            connection.execute(text("CREATE TABLE orders (id INTEGER PRIMARY KEY, model_link TEXT)"))
            connection.execute(
                text("INSERT INTO orders VALUES (1, :url), (2, NULL)"), {"url": url},
            )
            migration.op = Operations(MigrationContext.configure(connection))
            migration.upgrade()
            connection.execute(text("INSERT INTO orders (id) VALUES (3)"))
            assert connection.execute(text("SELECT model_links FROM orders ORDER BY id")).scalars().all() == [
                [url], [], [],
            ]
            connection.execute(text(
                "UPDATE orders SET model_links = ARRAY[:url, 'https://example.com/second'] WHERE id = 1",
            ), {"url": url})
            savepoint = connection.begin_nested()
            with pytest.raises(DBAPIError, match="Cannot downgrade orders with multiple model links"):
                migration.downgrade()
            savepoint.rollback()
            assert connection.execute(text("SELECT cardinality(model_links) FROM orders WHERE id = 1")).scalar() == 2

            connection.execute(text("UPDATE orders SET model_links = ARRAY[:url] WHERE id = 1"), {"url": url})
            migration.downgrade()
            assert connection.execute(text("SELECT model_link FROM orders ORDER BY id")).scalars().all() == [
                url, None, None,
            ]
        finally:
            transaction.rollback()
