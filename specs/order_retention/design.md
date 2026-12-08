# Order retention design

## Storage and deployment facts

`OrderAttachmentService.store` writes random `32-hex + extension` keys to
`src/uploads/order_attachments`. Downloads can also read files from legacy
`private_uploads/order_attachments` in place. Order downloads use
`orders.files[*].storage_key`. That JSON also holds legacy external URLs.
Logos, product images and favicons live in other `uploads` paths. Compose runs
SeaweedFS, but no order-attachment bucket adapter exists. The backend runs
from the host; Compose mounts no private attachment volume into a backend
service. The job must use the same persistent private directory as the API.

Enable only `local-order-attachments-v1`, pinned in each deletion record. Do
not delete via `safe_path`, unrestricted `storage_service.delete_file`, bucket
LIST, or URLs. A future bucket backend needs its own managed write/read and
exact-key delete adapter plus an explicit backend identity migration.

## Schema and indexes

Reference: [data model](../../docs/data_model.md). Add nullable
`orders.retention_due_at` and `orders.production_inputs_removed_at`. The
terminal status transition writes due time from the persisted history event
plus five calendar months UTC, clamping month ends. A future return to active
status clears it. Add a partial B-tree index `(retention_due_at,id)` for
terminal, due, not-yet-removed orders. Add latest-history index
`(order_id,created_at DESC,id DESC)`.

Add durable `order_attachment_deletions`: `id`, `origin_order_id`, `user_id`,
`backend_identity`, `storage_key`, `state` (`pending`, `claimed`, `retry`,
`held_reference`, `done`), `attempts`, `next_attempt_at`, `lease_until`,
`last_error_code`, timestamps. Unique `(backend_identity,storage_key)` is a
permanent tombstone against key reuse. Index `(state,next_attempt_at,id)`.
Add singleton `order_retention_backfill` with fixed deployment high-water
`(created_at,id)` and durable cursor. Migration creates schema/indexes only.

`orders.files` is JSON. Add a GIN expression index on `(files::jsonb)` with
`jsonb_path_ops` for exact `storage_key` containment checks across all orders.
Candidate selection uses the due index, never this reference index. Verify
index syntax on shipped PostgreSQL before implementation.

## Eligibility and bounded backfill

Capture one UTC `now` per run. Fetch at most 10 due candidates ordered by
`(retention_due_at,id)` with a stable keyset cursor and `FOR UPDATE SKIP LOCKED`.
Under the row lock, recheck current terminal status, latest history ordered by
`created_at DESC,id DESC`, due time and removal marker. Missing/conflicting
history is counted and skipped. Reset the keyset cursor each run so rows
skipped by `SKIP LOCKED` can be revisited. Preserve original `orders.updated_at`.

Backfill is separate and opt-in. Scan at most 500 legacy terminal orders per
run in `(created_at,id)` order up to a fixed high-water captured at first run,
committing the durable cursor per batch. Fill due time only when latest
history matches current terminal status. Count and skip bad history, advancing
the cursor so one row cannot stall the backlog. An explicit reset after repair
can revisit skipped rows. Backfill never clears inputs. New terminal
transitions populate due time immediately during backfill.

## Bounded purge and durable outbox

Default apply budgets are 25 orders, 100 keys, with 10-order and 25-key batches.
Configurable hard caps are 200 orders, 500 keys, and 15 minutes. Do not start
new work after the deadline; bound each DB statement to 5 seconds and each
filesystem operation to 10 seconds, then leave unfinished work queued. At
5,000 pending/retry/held keys, pause new
order purges and drain the outbox first. Scheduled runs catch up over repeated
invocations without unbounded memory or transactions.

For each eligible batch, lock/recheck rows, validate each managed key's strict
basename grammar and origin, take per-backend/key transaction advisory locks
in sorted key order, insert/upsert outbox tombstones, clear only
`orders.files`, `model_links`, `dimensions`, `needed_by_date` and linked
`order_notes`, and set `production_inputs_removed_at` in one short DB
transaction. Legacy URL entries are cleared from metadata but never queued.
Preserve order, customer, description, payments, budgets, line items, referral,
stock, history, report and CSV inputs. Commit before touching storage. Rollback
leaves both metadata and outbox unchanged.

Claim up to 25 due outbox rows using `FOR UPDATE SKIP LOCKED`, set a short
lease and commit. One worker deletes files serially outside order-row locks.
Before each delete, check outbox owner/backend, originating order cleanup and
references in **all** `orders.files`. Every managed-key assignment locks its
order row, takes the same per-backend/key transaction advisory lock (sorted
when several keys), checks the durable tombstone, then writes the reference
in that transaction. Tombstone creation follows the same order: order rows,
then sorted key locks. This serializes a concurrent assignment and tombstone
insert; after commit, the tombstone rejects later assignments. No DB
transaction or row/key lock is held during filesystem deletion. Current public
uploads generate new random keys; internal order creation
accepts URL-only `FileInfo`. Guard the shared managed-key write boundary for
future paths.

Open the configured private root via an OS directory handle, verify a
deployment-specific volume marker, reject symlink roots and entries, validate
the key basename, and unlink exactly that entry relative to the handle. Never
call the legacy migration resolver. If the key is absent in the primary root,
check a separately configured and marker-verified legacy private root with
the same exact-key rules. If the legacy root is not verified or a file may
still exist there, hold/retry the key; an absent file is success only when
both applicable roots are verified and checked (or an operator records a
verified-empty legacy-root mode after audit). Confirm `done` in a new short DB
transaction; retry after a crash between unlink and confirmation is
idempotent. Execute each unlink in an isolated local helper process with a
10-second deadline; kill a stalled helper and leave its key for idempotent
retry. Storage errors set `retry` with backoff `min(24h, 5min * 2^attempts)`
plus bounded jitter; expired leases are reclaimed. Referenced keys enter
`held_reference` and retry daily. Unsupported backend identity never deletes.

```text
terminal transition -> indexed due time
legacy backfill -> indexed due time (bounded, no purge)
opt-in apply -> lock/recheck <=10 orders -> commit clear + outbox
             -> claim <=25 keys -> commit -> serial exact-key unlink
                   -> confirm done / retry / held
```

## Rollout, metrics and UI

Provide one-shot `preview`, `backfill`, `apply` modes. Preview does no DB or
volume writes. Apply is disabled by default and requires explicit deployment
flag; pilot also requires an allowlisted tenant ID and touches only its orders
and outbox. Take one nonblocking deployment-wide PostgreSQL session advisory
run lock before any mode that writes; exit as already-running if unavailable.
The lock holds no transaction and releases on crash. A host scheduler may
invoke apply every four hours with jitter
after enablement; no timer
in each API worker. Verify DB, backend identity, private-root marker and
writable volume before apply. Migration/deploy activates no live cleanup.

Emit one structured summary: mode, start/end, duration, eligible, cleaned,
skipped-history, held-reference, retried, failed, queue depth, oldest pending
age and exit status. Log error codes, not keys, URLs, customers or contents.
Exit nonzero on failed job; alert on repeated failures, stale leases, queue
over 5,000, or oldest item over seven days. Recovery is rerun after fixing
storage/DB configuration; no manual outbox deletion is needed.

`GET /api/orders/{order_id}` returns nullable
`production_inputs_removed_at`. Detail UI shows a compact notice when set,
including while physical deletion retries. Removed attachment downloads keep
existing 404 behavior. No user-facing retention write API.

## Rejected alternatives

- Full-table daily history scans or unbounded delete loops: unpredictable load.
- Unlink before commit or inside an order-row transaction: dangling metadata
  or long-held locks through storage calls.
- Direct deletion by URL, legacy resolver, or bucket LIST: wrong namespace or
  side effects; exact managed keys and pinned backend are required.
- A timer per API worker: duplicate runs and lifecycle coupling.
