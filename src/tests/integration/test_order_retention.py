"""Retention invariants against the isolated PostgreSQL test database."""

import asyncio
import subprocess
import sys
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from argparse import Namespace
from uuid import uuid4

import pytest
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session

from backend.models.order import Order, OrderNote
from backend.models.budget import Budget
from backend.models.customer import Customer
from backend.models.stock_movement import StockMovement
from backend.models.user import User
from backend.cli.order_retention import _run
from backend.models.order_retention import OrderAttachmentDeletion
from backend.models.order_status_history import OrderStatusHistory
from backend.services.order_retention_service import (
    BACKEND_IDENTITY, add_calendar_months, assert_managed_keys_assignable,
    backfill_due_times, claim_deletions, process_claim, purge_due_orders,
    preview_retention,
)
from backend.services import order_retention_service
from backend.services.order_retention_unlink import MARKER, unlink_exact
from tests.factories.customer_factory import CustomerFactory
from tests.factories.user_factory import UserFactory
from tests.factories.budget_factory import BudgetFactory
from tests.factories.stock_factories import SupplyFactory, StockMovementFactory
from tests.factories.order_factory import OrderFactory


def _history(session, order, changed_at):
    entry = OrderStatusHistory(
        order_id=order.id, from_status="new", to_status=order.status,
        changed_by_user_id=order.user_id, created_at=changed_at,
    )
    session.add(entry)
    session.flush()


def _order(session, user, customer, **kwargs):
    return OrderFactory.create(session=session, user_id=user.id, customer_id=customer.id, **kwargs)


def test_month_end_utc_clamp():
    assert add_calendar_months(datetime(2026, 1, 31, 23, 30, tzinfo=timezone.utc)) == datetime(
        2026, 6, 30, 23, 30, tzinfo=timezone.utc
    )


def test_apply_is_disabled_by_default(monkeypatch):
    monkeypatch.delenv("ORDER_RETENTION_APPLY_ENABLED", raising=False)
    with pytest.raises(RuntimeError, match="apply_disabled"):
        asyncio.run(_run(Namespace(mode="apply", tenant_id=None, orders=1, keys=1,
                                   backfill_limit=1)))


def test_pilot_requires_allowlisted_tenant(monkeypatch):
    monkeypatch.setenv("ORDER_RETENTION_APPLY_ENABLED", "true")
    monkeypatch.setenv("ORDER_RETENTION_TENANT_ALLOWLIST", "")
    monkeypatch.setattr("backend.cli.order_retention._volume_config", lambda: (None, None, "x"))
    with pytest.raises(RuntimeError, match="tenant_not_allowlisted"):
        asyncio.run(_run(Namespace(mode="apply", tenant_id=uuid4(), orders=1, keys=1,
                                   backfill_limit=1)))


def test_purge_preserves_accounting_and_updated_at(db, db_session, test_user, customer):
    changed = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=190)
    key = "a" * 32 + ".stl"
    order = _order(db_session, test_user, customer, status="cancelled",
                   retention_due_at=add_calendar_months(changed),
                   files=[{"storage_key": key}, {"url": "https://example.invalid/file"}],
                   model_links=["https://example.invalid/model"], dimensions="20x20",
                   needed_by_date=date(2026, 1, 1), total=125,
                   referral_source="instagram", description="Keep this description",
                   line_items=[{"name": "retained item", "quantity": 2}],
                   paid_amount=Decimal("40.00"), payment_currency="ARS")
    note = OrderNote(order_id=order.id, content="private production note")
    db_session.add(note)
    _history(db_session, order, changed)
    budget = BudgetFactory.create(session=db_session, order_id=order.id, user_id=test_user.id)
    supply = SupplyFactory.create(session=db_session, user_id=test_user.id)
    movement = StockMovementFactory.create(
        session=db_session, user_id=test_user.id, created_by_user_id=test_user.id,
        filament_id=None, supply_id=supply.id, order_id=order.id, quantity=1, unit="units",
    )
    db_session.flush()
    old_updated = order.updated_at
    result = asyncio.run(purge_due_orders(db, limit=1))
    db_session.expire_all()
    persisted = db_session.get(Order, order.id)
    assert result.cleaned == 1
    assert persisted.files is None
    assert persisted.model_links == []
    assert persisted.dimensions is None and persisted.needed_by_date is None
    assert persisted.description == "Keep this description"
    assert persisted.total == 125 and persisted.referral_source == "instagram"
    assert persisted.customer_id == customer.id and persisted.user_id == test_user.id
    assert persisted.paid_amount == Decimal("40.00") and persisted.payment_currency == "ARS"
    assert persisted.line_items == [{"name": "retained item", "quantity": 2}]
    assert db_session.get(Budget, budget.id) is not None
    assert db_session.get(StockMovement, movement.id) is not None
    assert db_session.execute(select(OrderStatusHistory).where(
        OrderStatusHistory.order_id == order.id
    )).scalar_one().to_status == "cancelled"
    assert persisted.updated_at == old_updated
    assert persisted.production_inputs_removed_at is not None
    assert db_session.execute(select(OrderNote).where(OrderNote.order_id == order.id)).first() is None
    queue = db_session.execute(select(OrderAttachmentDeletion)).scalars().all()
    assert [(entry.backend_identity, entry.storage_key) for entry in queue] == [(BACKEND_IDENTITY, key)]


def test_invalid_history_is_skipped(db, db_session, test_user, customer):
    order = _order(db_session, test_user, customer, status="cancelled",
                   retention_due_at=datetime.now(timezone.utc) - timedelta(days=1),
                   files=[{"storage_key": "a" * 32 + ".stl"}])
    result = asyncio.run(purge_due_orders(db, limit=1))
    db_session.refresh(order)
    assert result.skipped_history == 1
    assert order.files is not None
    assert order.retention_due_at is None


def test_bad_managed_metadata_is_isolated_and_budgeted(db, db_session, test_user, customer):
    changed = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=190)
    bad = _order(db_session, test_user, customer, status="cancelled",
                 retention_due_at=add_calendar_months(changed),
                 files=[{"storage_key": "../wrong.stl"}])
    good = _order(db_session, test_user, customer, status="cancelled",
                  retention_due_at=add_calendar_months(changed),
                  files=[{"url": "https://example.invalid/model"}])
    _history(db_session, bad, changed)
    _history(db_session, good, changed)
    result = asyncio.run(purge_due_orders(db, limit=2))
    db_session.expire_all()
    assert result.examined == 2 and result.failed == 1 and result.cleaned == 1
    assert result.skipped_metadata == 1
    assert db_session.get(Order, bad.id).files is not None
    assert db_session.get(Order, bad.id).retention_due_at is None
    assert db_session.get(Order, good.id).files is None


def test_malformed_rows_do_not_starve_later_due_orders(db, db_session, test_user, customer):
    changed = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=190)
    bad = _order(db_session, test_user, customer, status="cancelled",
                 retention_due_at=add_calendar_months(changed - timedelta(days=2)),
                 files=[{"storage_key": "wrong"}])
    good = _order(db_session, test_user, customer, status="cancelled",
                  retention_due_at=add_calendar_months(changed), files=None)
    _history(db_session, bad, changed - timedelta(days=2))
    _history(db_session, good, changed)
    first = asyncio.run(purge_due_orders(db, limit=1))
    second = asyncio.run(purge_due_orders(db, limit=1))
    db_session.expire_all()
    assert first.examined == 1 and first.skipped_metadata == 1
    assert second.examined == 1 and second.cleaned == 1
    assert db_session.get(Order, bad.id).files is not None
    assert db_session.get(Order, good.id).production_inputs_removed_at is not None


def test_legacy_shared_key_detaches_both_orders_once(db, db_session, test_user, customer):
    changed = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=190)
    key = "7" * 32 + ".stl"
    orders = [
        _order(db_session, test_user, customer, status="cancelled",
               retention_due_at=add_calendar_months(changed), files=[{"storage_key": key}])
        for _ in range(2)
    ]
    for order in orders:
        _history(db_session, order, changed)
    result = asyncio.run(purge_due_orders(db, limit=2))
    db_session.expire_all()
    assert result.cleaned == 2
    assert all(db_session.get(Order, order.id).files is None for order in orders)
    assert len(db_session.execute(select(OrderAttachmentDeletion)).scalars().all()) == 1


def test_outbox_capacity_preserves_unprocessed_order(db, db_session, test_user, customer, monkeypatch):
    monkeypatch.setattr(order_retention_service, "OUTBOX_PAUSE", 1)
    changed = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=190)
    orders = []
    for digit in ("1", "2"):
        order = _order(db_session, test_user, customer, status="cancelled",
                       retention_due_at=add_calendar_months(changed),
                       files=[{"storage_key": digit * 32 + ".stl"}])
        _history(db_session, order, changed)
        orders.append(order)
    result = asyncio.run(purge_due_orders(db, limit=2))
    db_session.expire_all()
    assert result.cleaned == 1
    assert len(db_session.execute(select(OrderAttachmentDeletion)).scalars().all()) == 1
    assert sum(db_session.get(Order, order.id).files is not None for order in orders) == 1


def test_backfill_cursor_with_one_row_limit(db, db_session, test_user, customer):
    changed = datetime(2026, 1, 31, 12, 0)
    first = _order(db_session, test_user, customer, status="cancelled",
                   created_at=datetime(2026, 2, 1))
    second = _order(db_session, test_user, customer, status="cancelled",
                    created_at=datetime(2026, 2, 2))
    _history(db_session, first, changed)
    _history(db_session, second, changed)
    one = asyncio.run(backfill_due_times(db, limit=1))
    two = asyncio.run(backfill_due_times(db, limit=1))
    db_session.expire_all()
    assert one.examined == two.examined == 1
    assert db_session.get(Order, first.id).retention_due_at == add_calendar_months(changed)
    assert db_session.get(Order, second.id).retention_due_at == add_calendar_months(changed)


def test_backfill_fixed_highwater_and_500_cap(db, db_session, test_user, customer):
    changed = datetime(2026, 1, 15, 12, 0)
    orders = [
        OrderFactory.build(user_id=test_user.id, customer_id=customer.id,
                           status="cancelled", created_at=datetime(2026, 2, 1) + timedelta(seconds=i))
        for i in range(501)
    ]
    db_session.add_all(orders)
    db_session.flush()
    for order in orders:
        _history(db_session, order, changed)
    first = asyncio.run(backfill_due_times(db, limit=999))
    assert first.examined == 500
    late = _order(db_session, test_user, customer, status="cancelled",
                  created_at=datetime(2026, 2, 3))
    _history(db_session, late, changed)
    resumed = asyncio.run(backfill_due_times(db, limit=999))
    db_session.expire_all()
    assert resumed.examined == 1
    assert db_session.get(Order, orders[-1].id).retention_due_at == add_calendar_months(changed)
    assert db_session.get(Order, late.id).retention_due_at is None


def test_tombstone_rejects_reassignment(db, db_session, test_user, customer):
    key = "b" * 32 + ".obj"
    order = _order(db_session, test_user, customer)
    db_session.add(OrderAttachmentDeletion(origin_order_id=order.id, user_id=test_user.id,
                   backend_identity=BACKEND_IDENTITY, storage_key=key, state="pending", attempts=0))
    db_session.flush()
    with pytest.raises(ValueError, match="pending deletion"):
        asyncio.run(assert_managed_keys_assignable(db, uuid4(), [{"storage_key": key}]))


def test_existing_order_reference_rejects_duplicate_key(db, db_session, test_user, customer):
    key = "8" * 32 + ".stl"
    _order(db_session, test_user, customer, files=[{"storage_key": key}])
    with pytest.raises(ValueError, match="already assigned"):
        asyncio.run(assert_managed_keys_assignable(db, uuid4(), [{"storage_key": key}]))


def test_concurrent_assignment_waits_for_tombstone_then_rejects(db_engine):
    key = "6" * 32 + ".stl"
    with Session(db_engine) as seed:
        user = UserFactory.create(session=seed)
        customer = CustomerFactory.create(session=seed, user_id=user.id)
        owner = OrderFactory.create(session=seed, user_id=user.id, customer_id=customer.id,
                                    files=[{"storage_key": key}])
        target = OrderFactory.create(session=seed, user_id=user.id, customer_id=customer.id)
        ids = user.id, customer.id, owner.id, target.id
        seed.commit()

    async def interleave():
        engine = create_async_engine(db_engine.url.set(drivername="postgresql+asyncpg"))
        sessions = async_sessionmaker(engine, expire_on_commit=False)
        try:
            async with sessions() as purge_db:
                locked = (await purge_db.execute(select(Order).where(
                    Order.id == ids[2]
                ).with_for_update())).scalar_one()
                await order_retention_service._insert_tombstones(purge_db, locked, available=1)
                await purge_db.flush()

                async def assign():
                    async with sessions() as write_db:
                        assigned = (await write_db.execute(select(Order).where(
                            Order.id == ids[3]
                        ).with_for_update())).scalar_one()
                        assigned.files = [{"storage_key": key}]
                        await write_db.flush()
                        await assert_managed_keys_assignable(write_db, assigned.id, assigned.files)
                        await write_db.commit()

                waiting = asyncio.create_task(assign())
                await asyncio.sleep(0.1)
                assert not waiting.done(), "assignment must wait for the key lock"
                await purge_db.commit()
                with pytest.raises(ValueError, match="pending deletion"):
                    await asyncio.wait_for(waiting, timeout=5)
        finally:
            await engine.dispose()

    try:
        asyncio.run(interleave())
        with Session(db_engine) as check:
            assert check.get(Order, ids[3]).files is None
            assert check.execute(select(OrderAttachmentDeletion).where(
                OrderAttachmentDeletion.storage_key == key
            )).scalar_one().origin_order_id == ids[2]
    finally:
        with Session(db_engine) as cleanup:
            cleanup.execute(delete(OrderAttachmentDeletion).where(
                OrderAttachmentDeletion.origin_order_id == ids[2]
            ))
            cleanup.execute(delete(Order).where(Order.id.in_(ids[2:])))
            cleanup.execute(delete(Customer).where(Customer.id == ids[1]))
            cleanup.execute(delete(User).where(User.id == ids[0]))
            cleanup.commit()


def test_preview_does_not_write(db, db_session, test_user, customer):
    changed = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=190)
    order = _order(db_session, test_user, customer, status="cancelled",
                   retention_due_at=add_calendar_months(changed),
                   files=[{"url": "https://example.invalid/a"}])
    _history(db_session, order, changed)
    invalid = _order(db_session, test_user, customer, status="cancelled",
                     retention_due_at=add_calendar_months(changed),
                     files=[{"url": "https://example.invalid/b"}])
    before = (order.files, order.retention_due_at, order.production_inputs_removed_at)
    summary = asyncio.run(preview_retention(db, tenant_id=test_user.id))
    db_session.refresh(order)
    assert summary.eligible == 1
    assert (order.files, order.retention_due_at, order.production_inputs_removed_at) == before
    assert invalid.files is not None
    assert db_session.execute(select(OrderAttachmentDeletion)).first() is None


def test_exact_unlink_checks_volume_and_symlink(tmp_path):
    root = tmp_path / "private"
    root.mkdir()
    (root / MARKER).write_text("deployment-1")
    key = "c" * 32 + ".png"
    (root / key).write_bytes(b"file")
    assert unlink_exact(root, key, "deployment-1") is True
    assert unlink_exact(root, key, "deployment-1") is False
    outside = tmp_path / "outside"
    outside.write_bytes(b"keep")
    (root / key).symlink_to(outside)
    with pytest.raises(RuntimeError, match="unsafe_entry"):
        unlink_exact(root, key, "deployment-1")
    assert outside.read_bytes() == b"keep"
    with pytest.raises(RuntimeError, match="invalid_volume"):
        unlink_exact(root, key, "wrong")


def test_claim_and_process_reference_hold(db, db_session, test_user, customer, tmp_path):
    key = "d" * 32 + ".stl"
    owner = _order(db_session, test_user, customer,
                   production_inputs_removed_at=datetime.now(timezone.utc))
    _order(db_session, test_user, customer, files=[{"storage_key": key}])
    row = OrderAttachmentDeletion(origin_order_id=owner.id, user_id=test_user.id,
                                  backend_identity=BACKEND_IDENTITY, storage_key=key,
                                  state="pending", attempts=0)
    db_session.add(row)
    db_session.flush()
    ids = asyncio.run(claim_deletions(db))
    outcome = asyncio.run(process_claim(db, ids[0], root=tmp_path, legacy_root=tmp_path, marker="x"))
    db_session.refresh(row)
    assert outcome == "held_reference" and row.state == "held_reference"
    assert row.next_attempt_at is not None


def test_process_unlinks_only_queued_key_in_both_roots(db, db_session, test_user, customer, tmp_path):
    key = "e" * 32 + ".obj"
    root = tmp_path / "current"
    legacy = tmp_path / "legacy"
    for directory in (root, legacy):
        directory.mkdir()
        (directory / MARKER).write_text("deployment-1")
        (directory / key).write_bytes(b"model")
    untouched = root / ("f" * 32 + ".obj")
    untouched.write_bytes(b"keep")
    owner = _order(db_session, test_user, customer, status="cancelled",
                   production_inputs_removed_at=datetime.now(timezone.utc))
    row = OrderAttachmentDeletion(origin_order_id=owner.id, user_id=test_user.id,
                                  backend_identity=BACKEND_IDENTITY, storage_key=key,
                                  state="pending", attempts=0)
    db_session.add(row)
    db_session.flush()
    ids = asyncio.run(claim_deletions(db))
    assert asyncio.run(process_claim(db, ids[0], root=root, legacy_root=legacy,
                                     marker="deployment-1")) == "done"
    db_session.refresh(row)
    assert row.state == "done"
    assert not (root / key).exists() and not (legacy / key).exists()
    assert untouched.read_bytes() == b"keep"


def test_missing_primary_legacy_file_and_missing_marker(db, db_session, test_user, customer, tmp_path):
    key = "9" * 32 + ".stl"
    root = tmp_path / "current"
    legacy = tmp_path / "legacy"
    root.mkdir()
    legacy.mkdir()
    (root / MARKER).write_text("deployment-1")
    (legacy / MARKER).write_text("deployment-1")
    (legacy / key).write_bytes(b"legacy")
    owner = _order(db_session, test_user, customer, status="cancelled",
                   production_inputs_removed_at=datetime.now(timezone.utc))
    row = OrderAttachmentDeletion(origin_order_id=owner.id, user_id=test_user.id,
                                  backend_identity=BACKEND_IDENTITY, storage_key=key,
                                  state="pending", attempts=0)
    db_session.add(row)
    db_session.flush()
    ids = asyncio.run(claim_deletions(db))
    assert asyncio.run(process_claim(db, ids[0], root=root, legacy_root=legacy,
                                     marker="deployment-1")) == "done"
    assert not (legacy / key).exists()
    # The exact helper remains idempotent with both roots verified and absent.
    completed = subprocess.run(
        [sys.executable, "-m", "backend.services.order_retention_unlink",
         str(root), key, "deployment-1", str(legacy)], capture_output=True, text=True,
    )
    assert completed.returncode == 0 and completed.stdout.strip() == "absent"
    (legacy / MARKER).unlink()
    rejected = subprocess.run(
        [sys.executable, "-m", "backend.services.order_retention_unlink",
         str(root), key, "deployment-1", str(legacy)], capture_output=True, text=True,
    )
    assert rejected.returncode != 0


def test_timeout_retries_and_expired_claim_reclaims(
    db, db_session, test_user, customer, tmp_path, monkeypatch,
):
    key = "a" * 32 + ".obj"
    owner = _order(db_session, test_user, customer, status="cancelled",
                   production_inputs_removed_at=datetime.now(timezone.utc))
    row = OrderAttachmentDeletion(origin_order_id=owner.id, user_id=test_user.id,
                                  backend_identity=BACKEND_IDENTITY, storage_key=key,
                                  state="pending", attempts=0)
    db_session.add(row)
    db_session.flush()
    ids = asyncio.run(claim_deletions(db))
    def time_out(*_args, **_kwargs):
        raise subprocess.TimeoutExpired(cmd="helper", timeout=10)
    monkeypatch.setattr(order_retention_service.subprocess, "run", time_out)
    assert asyncio.run(process_claim(db, ids[0], root=tmp_path, legacy_root=tmp_path,
                                     marker="x")) == "failed"
    db_session.refresh(row)
    assert row.state == "retry" and row.attempts == 1 and row.last_error_code == "helper_timeout"
    # Move a claimed lease into the past to mimic an interrupted worker.
    row.state = "claimed"
    row.lease_until = datetime.now(timezone.utc) - timedelta(minutes=1)
    db_session.flush()
    assert asyncio.run(claim_deletions(db)) == [row.id]
    db_session.refresh(row)
    assert row.lease_until > datetime.now(timezone.utc)


def test_stale_claim_cannot_confirm_after_lease_changes(
    db, db_session, test_user, customer, tmp_path, monkeypatch,
):
    key = "b" * 32 + ".obj"
    owner = _order(db_session, test_user, customer, status="cancelled",
                   production_inputs_removed_at=datetime.now(timezone.utc))
    row = OrderAttachmentDeletion(origin_order_id=owner.id, user_id=test_user.id,
                                  backend_identity=BACKEND_IDENTITY, storage_key=key,
                                  state="pending", attempts=0)
    db_session.add(row)
    db_session.flush()
    ids = asyncio.run(claim_deletions(db))
    def reclaim(*_args, **_kwargs):
        row.lease_until = row.lease_until + timedelta(minutes=5)
        db_session.flush()
        return subprocess.CompletedProcess([], 0, "absent", "")
    monkeypatch.setattr(order_retention_service.subprocess, "run", reclaim)
    assert asyncio.run(process_claim(db, ids[0], root=tmp_path, legacy_root=tmp_path,
                                     marker="x")) == "lease_lost"


def test_report_outputs_are_stable_after_purge(
    client, db, db_session, auth_headers, test_user, customer, other_user,
):
    changed = datetime(2026, 1, 31, 12, 0)
    order = _order(db_session, test_user, customer, status="cancelled",
                   created_at=datetime(2026, 1, 31, 12, 0),
                   retention_due_at=add_calendar_months(changed),
                   files=[{"url": "https://example.invalid/model"}],
                   total=250, referral_source="instagram")
    _history(db_session, order, changed)
    product = _order(db_session, test_user, customer, status="cancelled",
                     order_category="product", created_at=datetime(2026, 1, 30),
                     retention_due_at=add_calendar_months(changed), total=90)
    _history(db_session, product, changed)
    other_customer = CustomerFactory.create(session=db_session, user_id=other_user.id)
    foreign = _order(db_session, other_user, other_customer, status="cancelled",
                     created_at=datetime(2026, 1, 29),
                     retention_due_at=add_calendar_months(changed), total=999)
    _history(db_session, foreign, changed)
    db_session.flush()
    params = {"date_from": "2026-01-01", "date_to": "2026-01-31"}
    before_overview = client.get("/api/reports/overview", params=params, headers=auth_headers)
    before_csv = client.get("/api/reports/export", params=params, headers=auth_headers)
    assert before_overview.status_code == before_csv.status_code == 200
    result = asyncio.run(purge_due_orders(db, now=datetime(2026, 12, 1, tzinfo=timezone.utc),
                                          limit=2, tenant_id=test_user.id))
    assert result.cleaned == 2
    db_session.refresh(foreign)
    assert foreign.production_inputs_removed_at is None
    after_overview = client.get("/api/reports/overview", params=params, headers=auth_headers)
    after_csv = client.get("/api/reports/export", params=params, headers=auth_headers)
    before = before_overview.json()
    after = after_overview.json()
    before.pop("as_of")
    after.pop("as_of")
    assert before == after
    assert before_csv.content == after_csv.content


def test_removed_attachment_download_is_404_and_detail_retained(
    client, db, db_session, auth_headers, test_user, customer,
):
    changed = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=190)
    order = _order(db_session, test_user, customer, status="cancelled",
                   retention_due_at=add_calendar_months(changed),
                   files=[{"storage_key": "c" * 32 + ".obj", "filename": "model.obj"}],
                   description="Retained brief", order_category="print",
                   quote_notes="Saved notes", payment_agreement="Saved terms")
    _history(db_session, order, changed)
    assert asyncio.run(purge_due_orders(db, limit=1)).cleaned == 1
    download = client.get(f"/api/orders/{order.id}/attachments/0", headers=auth_headers)
    detail = client.get(f"/api/orders/{order.id}", headers=auth_headers)
    assert download.status_code == 404
    assert detail.status_code == 200
    assert detail.json()["production_inputs_removed_at"] is not None
    assert detail.json()["description"] == "Retained brief"
    for endpoint, field, saved in (
        ("quote-notes", "quote_notes", "Saved notes"),
        ("payment-agreement", "payment_agreement", "Saved terms"),
    ):
        update = client.patch(
            f"/api/orders/{order.id}/{endpoint}", json={field: None}, headers=auth_headers,
        )
        assert update.status_code == 409
        assert detail.json()[field] == saved
        db_session.refresh(order)
        assert getattr(order, field) == saved
