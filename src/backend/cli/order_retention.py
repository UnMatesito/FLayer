"""One-shot, disabled-by-default order-input retention command."""

import argparse
import asyncio
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from time import monotonic
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database import get_engine
from backend.services.order_retention_service import (
    BACKEND_IDENTITY, DEFAULT_KEYS, DEFAULT_ORDERS, HARD_KEYS, HARD_ORDERS,
    MAX_SECONDS, RetentionSummary, backfill_due_times, claim_deletions,
    preview_retention, process_claim, purge_due_orders, queue_depth,
)
from backend.services.order_retention_unlink import verify_root

RUN_LOCK = 2143307651


def _arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("preview", "backfill", "apply"))
    parser.add_argument("--tenant-id", type=UUID)
    parser.add_argument("--orders", type=int, default=DEFAULT_ORDERS)
    parser.add_argument("--keys", type=int, default=DEFAULT_KEYS)
    parser.add_argument("--backfill-limit", type=int, default=500)
    return parser.parse_args()


def _volume_config() -> tuple[Path, Path, str]:
    marker = os.getenv("ORDER_RETENTION_VOLUME_MARKER", "")
    root = Path(os.getenv("ORDER_RETENTION_PRIVATE_ROOT", "uploads/order_attachments"))
    legacy = Path(os.getenv("ORDER_RETENTION_LEGACY_ROOT", "private_uploads/order_attachments"))
    verify_root(root, marker, writable=True)
    verify_root(legacy, marker, writable=True)
    return root, legacy, marker


async def _run(args: argparse.Namespace) -> RetentionSummary:
    if args.mode == "apply":
        if os.getenv("ORDER_RETENTION_APPLY_ENABLED") != "true":
            raise RuntimeError("apply_disabled")
        if os.getenv("ORDER_RETENTION_BACKEND", BACKEND_IDENTITY) != BACKEND_IDENTITY:
            raise RuntimeError("unsupported_backend")
        if not 0 <= args.orders <= HARD_ORDERS or not 0 <= args.keys <= HARD_KEYS:
            raise RuntimeError("invalid_budget")
        allowlist = {value.strip() for value in os.getenv("ORDER_RETENTION_TENANT_ALLOWLIST", "").split(",") if value.strip()}
        if args.tenant_id is not None and str(args.tenant_id) not in allowlist:
            raise RuntimeError("tenant_not_allowlisted")
        root, legacy, marker = _volume_config()
    if args.mode == "backfill" and not 0 <= args.backfill_limit <= 500:
        raise RuntimeError("invalid_budget")
    engine = get_engine()
    # This connection holds a deployment-wide session lock across worker transactions.
    async with engine.connect() as lock_connection:
        if args.mode != "preview":
            acquired = (await lock_connection.execute(
                text("SELECT pg_try_advisory_lock(:key)"), {"key": RUN_LOCK}
            )).scalar_one()
            if not acquired:
                raise RuntimeError("already_running")
            await lock_connection.commit()
        try:
            async with engine.connect() as work_connection:
                await work_connection.execute(text("SET statement_timeout = '5s'"))
                await work_connection.commit()
                async with AsyncSession(bind=work_connection, expire_on_commit=False) as db:
                    if args.mode == "preview":
                        return await preview_retention(db, tenant_id=args.tenant_id)
                    if args.mode == "backfill":
                        return await backfill_due_times(db, limit=args.backfill_limit)
                    started = monotonic()
                    summary = await purge_due_orders(db, limit=args.orders, tenant_id=args.tenant_id)
                    count = 0
                    while count < args.keys and monotonic() - started < MAX_SECONDS:
                        ids = await claim_deletions(db, limit=min(25, args.keys - count), tenant_id=args.tenant_id)
                        if not ids:
                            break
                        for deletion_id in ids:
                            if monotonic() - started >= MAX_SECONDS:
                                break
                            result = await process_claim(db, deletion_id, root=root, legacy_root=legacy, marker=marker)
                            summary.held_reference += result == "held_reference"
                            summary.retried += result == "failed"
                            summary.failed += result == "failed"
                            count += 1
                    summary.queue_depth, summary.oldest_pending_seconds = await queue_depth(db)
                    summary.duration_seconds = monotonic() - started
                    return summary
        finally:
            if args.mode != "preview":
                await lock_connection.execute(text("SELECT pg_advisory_unlock(:key)"), {"key": RUN_LOCK})


def main() -> int:
    started = datetime.now(timezone.utc)
    try:
        summary = asyncio.run(_run(_arguments()))
        exit_status = 1 if summary.failed else 0
        payload = summary.public()
    except Exception as exc:
        # Only fixed error codes are emitted. Never log keys or customer data.
        code = str(exc) if str(exc) in {
            "apply_disabled", "unsupported_backend", "invalid_budget", "tenant_not_allowlisted",
            "invalid_volume", "volume_not_writable", "already_running",
        } else "job_failed"
        payload = RetentionSummary(mode="error", failed=1).public()
        payload["error_code"] = code
        exit_status = 1
    payload.update(started_at=started.isoformat(), ended_at=datetime.now(timezone.utc).isoformat(), exit_status=exit_status)
    print(json.dumps(payload, sort_keys=True))
    return exit_status


if __name__ == "__main__":
    sys.exit(main())
