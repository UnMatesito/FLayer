"""Bounded, opt-in cleanup of expired order production inputs."""

import calendar
import json
import re
import subprocess
import sys
import secrets
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from time import monotonic
from uuid import UUID
from pathlib import Path

from sqlalchemy import delete, func, select, text, tuple_, update
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.order import Order, OrderNote
from backend.models.order_retention import OrderAttachmentDeletion, OrderRetentionBackfill
from backend.models.order_status_history import OrderStatusHistory


TERMINAL_STATUSES = frozenset({"closed", "cancelled"})
BACKEND_IDENTITY = "local-order-attachments-v1"
KEY_PATTERN = re.compile(r"[0-9a-f]{32}\.(stl|3mf|obj|jpg|jpeg|png|webp)\Z")
MAX_BACKFILL = 500
DEFAULT_ORDERS = 25
DEFAULT_KEYS = 100
HARD_ORDERS = 200
HARD_KEYS = 500
MAX_SECONDS = 900
OUTBOX_PAUSE = 5000


class OutboxCapacityReached(Exception):
    pass


@dataclass
class RetentionSummary:
    mode: str
    eligible: int = 0
    cleaned: int = 0
    skipped_history: int = 0
    skipped_metadata: int = 0
    examined: int = 0
    held_reference: int = 0
    retried: int = 0
    failed: int = 0
    queue_depth: int = 0
    oldest_pending_seconds: int | None = None
    duration_seconds: float = 0

    def public(self) -> dict[str, str | int | float | None]:
        return asdict(self)


def add_calendar_months(instant: datetime, months: int = 5) -> datetime:
    """Add calendar months in UTC, clamping dates at the target month's end."""
    utc = instant.replace(tzinfo=timezone.utc) if instant.tzinfo is None else instant.astimezone(timezone.utc)
    month_index = utc.year * 12 + (utc.month - 1) + months
    year, month_zero = divmod(month_index, 12)
    month = month_zero + 1
    day = min(utc.day, calendar.monthrange(year, month)[1])
    return utc.replace(year=year, month=month, day=day)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


async def _latest_history(db: AsyncSession, order_id: UUID) -> OrderStatusHistory | None:
    return (await db.execute(
        select(OrderStatusHistory).where(OrderStatusHistory.order_id == order_id)
        .order_by(OrderStatusHistory.created_at.desc(), OrderStatusHistory.id.desc()).limit(1)
    )).scalar_one_or_none()


async def _matches_terminal_history(db: AsyncSession, order: Order) -> bool:
    if order.status not in TERMINAL_STATUSES:
        return False
    history = await _latest_history(db, order.id)
    if history is None or history.to_status != order.status or history.created_at is None:
        return False
    return order.retention_due_at == add_calendar_months(history.created_at)


async def backfill_due_times(db: AsyncSession, *, limit: int = MAX_BACKFILL) -> RetentionSummary:
    """Durably scan a fixed pre-deployment high-water without purging inputs."""
    summary = RetentionSummary(mode="backfill")
    started = monotonic()
    limit = min(max(limit, 0), MAX_BACKFILL)
    state = (await db.execute(select(OrderRetentionBackfill).where(OrderRetentionBackfill.id == 1))).scalar_one_or_none()
    if state is None:
        high = (await db.execute(
            select(Order.created_at, Order.id).where(
                Order.status.in_(TERMINAL_STATUSES), Order.retention_due_at.is_(None),
                Order.production_inputs_removed_at.is_(None),
            )
            .order_by(Order.created_at.desc(), Order.id.desc()).limit(1)
        )).one_or_none()
        if high is None:
            summary.duration_seconds = monotonic() - started
            return summary
        state = OrderRetentionBackfill(
            id=1, high_water_created_at=high.created_at, high_water_id=high.id,
            completed=False,
        )
        db.add(state)
        await db.commit()
    if state.completed or limit == 0:
        summary.duration_seconds = monotonic() - started
        return summary
    while summary.examined < limit:
        query = select(Order).where(
            Order.status.in_(TERMINAL_STATUSES),
            Order.retention_due_at.is_(None),
            Order.production_inputs_removed_at.is_(None),
            tuple_(Order.created_at, Order.id) <=
            tuple_(state.high_water_created_at, state.high_water_id),
        )
        if state.cursor_created_at is not None and state.cursor_id is not None:
            query = query.where(
                tuple_(Order.created_at, Order.id) > tuple_(state.cursor_created_at, state.cursor_id)
            )
        page_limit = min(10, limit - summary.examined)
        rows = (await db.execute(
            query.order_by(Order.created_at, Order.id).limit(page_limit)
        )).scalars().all()
        if not rows:
            state.completed = True
            await db.commit()
            break
        for order in rows:
            history = await _latest_history(db, order.id)
            if history is None or history.to_status != order.status or history.created_at is None:
                summary.skipped_history += 1
            else:
                order.retention_due_at = add_calendar_months(history.created_at)
                summary.eligible += 1
            state.cursor_created_at = order.created_at
            state.cursor_id = order.id
            summary.examined += 1
        await db.commit()
        if len(rows) < page_limit:
            state.completed = True
            await db.commit()
            break
    summary.duration_seconds = monotonic() - started
    return summary


async def queue_depth(db: AsyncSession) -> tuple[int, int | None]:
    now = utc_now()
    depth, oldest = (await db.execute(
        select(func.count(OrderAttachmentDeletion.id), func.min(OrderAttachmentDeletion.created_at))
        .where(OrderAttachmentDeletion.state != "done")
    )).one()
    age = int((now - oldest).total_seconds()) if oldest else None
    return depth, age


async def preview_retention(db: AsyncSession, *, tenant_id: UUID | None = None) -> RetentionSummary:
    """Read-only count of due candidates with matching latest terminal history."""
    started = monotonic()
    now = utc_now()
    tenant_filter = "AND o.user_id = :tenant_id" if tenant_id is not None else ""
    eligible = (await db.execute(text(
        "SELECT count(*) FROM orders o JOIN LATERAL ("
        "SELECT h.to_status, h.created_at FROM order_status_history h "
        "WHERE h.order_id = o.id ORDER BY h.created_at DESC, h.id DESC LIMIT 1"
        ") latest ON true WHERE o.status IN ('closed','cancelled') "
        "AND o.retention_due_at <= :now AND o.production_inputs_removed_at IS NULL "
        "AND latest.to_status = o.status "
        "AND o.retention_due_at = ((latest.created_at + INTERVAL '5 months') AT TIME ZONE 'UTC') "
        + tenant_filter
    ), {"now": now, "tenant_id": tenant_id})).scalar_one()
    summary = RetentionSummary(mode="preview", eligible=eligible)
    summary.queue_depth, summary.oldest_pending_seconds = await queue_depth(db)
    summary.duration_seconds = monotonic() - started
    return summary


async def _lock_keys(db: AsyncSession, keys: list[str]) -> None:
    for key in sorted(set(keys)):
        await db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:value, 0))"),
                         {"value": BACKEND_IDENTITY + ":" + key})


async def assert_managed_keys_assignable(
    db: AsyncSession, order_id: UUID, entries: list[dict] | None
) -> None:
    """Serialize managed-key writes with durable tombstone creation."""
    keys = _managed_keys(entries)
    if len(keys) != len(set(keys)):
        raise ValueError("Duplicate managed attachment key")
    if not keys:
        return
    await _lock_keys(db, keys)
    for key in keys:
        tombstone = (await db.execute(
            select(OrderAttachmentDeletion.id).where(
                OrderAttachmentDeletion.backend_identity == BACKEND_IDENTITY,
                OrderAttachmentDeletion.storage_key == key,
            )
        )).scalar_one_or_none()
        if tombstone is not None:
            raise ValueError("Managed attachment key is pending deletion")
        reference = (await db.execute(text(
            "SELECT id FROM orders WHERE id <> :order_id "
            "AND files::jsonb @> CAST(:pattern AS jsonb) LIMIT 1"
        ), {"order_id": order_id, "pattern": json.dumps([{"storage_key": key}])})).first()
        if reference is not None:
            raise ValueError("Managed attachment key is already assigned")


def _managed_keys(entries: list[dict] | None) -> list[str]:
    keys: list[str] = []
    for entry in entries or []:
        if not isinstance(entry, dict):
            raise ValueError("Invalid attachment metadata")
        key = entry.get("storage_key")
        if key is None:
            continue
        if entry.get("backend_identity", BACKEND_IDENTITY) != BACKEND_IDENTITY:
            raise ValueError("Unsupported managed attachment backend")
        if not isinstance(key, str) or not KEY_PATTERN.fullmatch(key):
            raise ValueError("Invalid managed attachment key")
        keys.append(key)
    return sorted(keys)


async def _insert_tombstones(db: AsyncSession, order: Order, *, available: int) -> int:
    keys = _managed_keys(order.files)
    if len(keys) != len(set(keys)):
        raise ValueError("Duplicate managed attachment key")
    await _lock_keys(db, keys)
    new_keys: list[str] = []
    for key in keys:
        existing = (await db.execute(select(OrderAttachmentDeletion).where(
            OrderAttachmentDeletion.backend_identity == BACKEND_IDENTITY,
            OrderAttachmentDeletion.storage_key == key,
        ))).scalar_one_or_none()
        if existing is None:
            new_keys.append(key)
    if len(new_keys) > available:
        raise OutboxCapacityReached
    for key in new_keys:
        db.add(OrderAttachmentDeletion(
            origin_order_id=order.id, user_id=order.user_id,
            backend_identity=BACKEND_IDENTITY, storage_key=key,
            state="pending", attempts=0,
        ))
    return len(new_keys)


async def purge_due_orders(
    db: AsyncSession, *, now: datetime | None = None, limit: int = DEFAULT_ORDERS,
    tenant_id: UUID | None = None,
) -> RetentionSummary:
    """Clear only allowlisted production inputs and enqueue exact managed keys."""
    started = monotonic()
    now = now or utc_now()
    limit = min(max(limit, 0), HARD_ORDERS)
    summary = RetentionSummary(mode="apply")
    cursor: tuple[datetime, UUID] | None = None
    while summary.examined < limit and monotonic() - started < MAX_SECONDS:
        depth, _ = await queue_depth(db)
        if depth >= OUTBOX_PAUSE:
            break
        query = select(Order).where(
            Order.status.in_(TERMINAL_STATUSES), Order.retention_due_at <= now,
            Order.production_inputs_removed_at.is_(None),
        )
        if tenant_id is not None:
            query = query.where(Order.user_id == tenant_id)
        if cursor is not None:
            query = query.where(tuple_(Order.retention_due_at, Order.id) > tuple_(*cursor))
        rows = (await db.execute(
            query.order_by(Order.retention_due_at, Order.id)
            .limit(min(10, limit - summary.examined))
            .with_for_update(skip_locked=True)
        )).scalars().all()
        if not rows:
            break
        capacity_reached = False
        for order in rows:
            cursor = (order.retention_due_at, order.id)
            summary.examined += 1
            if not await _matches_terminal_history(db, order):
                await db.execute(update(Order).where(Order.id == order.id).values(
                    retention_due_at=None, updated_at=Order.updated_at,
                ).execution_options(synchronize_session=False))
                summary.skipped_history += 1
                continue
            try:
                depth += await _insert_tombstones(db, order, available=OUTBOX_PAUSE - depth)
            except OutboxCapacityReached:
                capacity_reached = True
                break
            except ValueError:
                await db.execute(update(Order).where(Order.id == order.id).values(
                    retention_due_at=None, updated_at=Order.updated_at,
                ).execution_options(synchronize_session=False))
                summary.skipped_metadata += 1
                summary.failed += 1
                continue
            await db.execute(update(Order).where(Order.id == order.id).values(
                files=None, model_links=[], dimensions=None, needed_by_date=None,
                production_inputs_removed_at=now, updated_at=Order.updated_at,
            ).execution_options(synchronize_session=False))
            await db.execute(delete(OrderNote).where(OrderNote.order_id == order.id))
            summary.cleaned += 1
        await db.commit()
        if capacity_reached:
            break
    summary.queue_depth, summary.oldest_pending_seconds = await queue_depth(db)
    summary.duration_seconds = monotonic() - started
    return summary


async def claim_deletions(
    db: AsyncSession, *, limit: int = 25, tenant_id: UUID | None = None,
    now: datetime | None = None,
) -> list[UUID]:
    now = now or utc_now()
    query = select(OrderAttachmentDeletion).where(
        ((OrderAttachmentDeletion.state.in_(("pending", "retry", "held_reference"))) &
         (func.coalesce(OrderAttachmentDeletion.next_attempt_at, now) <= now)) |
        ((OrderAttachmentDeletion.state == "claimed") & (OrderAttachmentDeletion.lease_until <= now))
    )
    if tenant_id is not None:
        query = query.where(OrderAttachmentDeletion.user_id == tenant_id)
    rows = (await db.execute(query.order_by(
        OrderAttachmentDeletion.next_attempt_at, OrderAttachmentDeletion.id
    ).limit(min(max(limit, 0), 25)).with_for_update(skip_locked=True))).scalars().all()
    for row in rows:
        row.state = "claimed"
        row.lease_until = now + timedelta(minutes=5)
    await db.commit()
    return [row.id for row in rows]


def _retry_delay(attempts: int) -> timedelta:
    return timedelta(seconds=min(86400, 300 * (2 ** min(attempts, 9))) + secrets.randbelow(60))


async def process_claim(
    db: AsyncSession, deletion_id: UUID, *, root: Path, legacy_root: Path,
    marker: str, now: datetime | None = None,
) -> str:
    """Verify ownership and references, then unlink outside any DB transaction."""
    now = now or utc_now()
    row = (await db.execute(select(OrderAttachmentDeletion).where(
        OrderAttachmentDeletion.id == deletion_id
    ))).scalar_one_or_none()
    if row is None or row.state != "claimed":
        return "not_claimed"
    claimed_lease_until = row.lease_until
    origin = (await db.execute(select(
        Order.production_inputs_removed_at, Order.user_id, Order.status
    ).where(
        Order.id == row.origin_order_id
    ))).one_or_none()
    referenced = (await db.execute(text(
        "SELECT id FROM orders WHERE files::jsonb @> CAST(:pattern AS jsonb) LIMIT 1"
    ), {"pattern": json.dumps([{"storage_key": row.storage_key}])})).first() is not None
    if referenced:
        row.state = "held_reference"
        row.lease_until = None
        row.next_attempt_at = now + timedelta(days=1)
        row.last_error_code = "still_referenced"
        await db.commit()
        return "held_reference"
    if (origin is None or origin.production_inputs_removed_at is None or
            origin.user_id != row.user_id or origin.status not in TERMINAL_STATUSES or
            row.backend_identity != BACKEND_IDENTITY or not KEY_PATTERN.fullmatch(row.storage_key)):
        row.state = "retry"
        row.attempts += 1
        row.lease_until = None
        row.next_attempt_at = now + _retry_delay(row.attempts)
        row.last_error_code = "invalid_owner_or_backend"
        await db.commit()
        return "failed"
    # End the SELECT transaction before a potentially slow local subprocess.
    await db.commit()
    try:
        result = subprocess.run(
            [sys.executable, "-m", "backend.services.order_retention_unlink",
             str(root), row.storage_key, marker, str(legacy_root)],
            capture_output=True, text=True, timeout=10, check=False,
        )
        error_code = "filesystem_error" if result.returncode else None
        if result.returncode and result.stderr.strip() in {
            "invalid_volume", "volume_not_writable", "unsafe_entry", "invalid_key"
        }:
            error_code = result.stderr.strip()
    except subprocess.TimeoutExpired:
        error_code = "helper_timeout"
    # The lease prevents a second worker from confirming this attempt.
    row = (await db.execute(select(OrderAttachmentDeletion).where(
        OrderAttachmentDeletion.id == deletion_id
    ).with_for_update())).scalar_one()
    if row.state != "claimed" or row.lease_until != claimed_lease_until:
        await db.rollback()
        return "lease_lost"
    row.lease_until = None
    if error_code is None:
        row.state = "done"
        row.next_attempt_at = None
        row.last_error_code = None
        outcome = "done"
    else:
        row.state = "retry"
        row.attempts += 1
        row.next_attempt_at = now + _retry_delay(row.attempts)
        row.last_error_code = error_code
        outcome = "failed"
    await db.commit()
    return outcome
