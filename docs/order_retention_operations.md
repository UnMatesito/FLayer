# Order input retention operation

The migration only creates schema. It does not backfill or remove data. Run the
one-shot command from `src` on the backend host using the same database and
persistent private attachment directory as the API.

```sh
poetry run python -m backend.cli.order_retention preview
poetry run python -m backend.cli.order_retention backfill --backfill-limit 500
poetry run python -m backend.cli.order_retention apply --orders 25 --keys 100
```

Before enabling `apply`, audit both the current and legacy private attachment
roots, create each directory if it is verified empty, and place the same
deployment-specific token in `.order-attachments-volume-id` in **each** root.
Set `ORDER_RETENTION_PRIVATE_ROOT`, `ORDER_RETENTION_LEGACY_ROOT` and
`ORDER_RETENTION_VOLUME_MARKER`. The command rejects a missing or wrong marker
and checks both roots before confirming a missing file. For a pilot, set
`ORDER_RETENTION_APPLY_ENABLED=true` only in that invocation, provide
`--tenant-id <UUID>`, and put the UUID in
`ORDER_RETENTION_TENANT_ALLOWLIST`. Keep the persistent deployment flag false
until the pilot is reviewed.

Use a host scheduler, never one timer per API worker. After rollout, schedule
one invocation every four hours with randomized jitter (for example, a
systemd timer with `OnCalendar=*-*-* 00/4:00:00` and
`RandomizedDelaySec=30m`). The PostgreSQL session advisory lock prevents
overlap. Each run is capped at 25 orders and 100 keys by default, with hard
caps of 200, 500 and 15 minutes. Failures exit nonzero and retain outbox rows
for retry. Alert on repeated failures, leases older than five minutes, queue
depth over 5,000, or oldest pending item older than seven days. Metrics contain
only counts, age and fixed error codes; they omit attachment keys and customer
data.

Keep `apply` disabled during initial deployment. Backfill is a separate,
explicit step; rerun until no legacy rows remain. Invalid history or managed
metadata clears the due time without removing inputs. After repair, reset the
singleton backfill cursor through a reviewed operator procedure before rescan.
Do not clear outbox rows for recovery.
