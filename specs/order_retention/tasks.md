# Order retention tasks

- [x] Schema (1–3h): add due/removal timestamps, durable deletion outbox,
  backfill cursor, and candidate/history/reference/claim indexes; migration
  performs no cleanup (R1, R6, R9–R11).
- [x] Terminal due tracking (1–2h): write/clear `retention_due_at` with status
  history; test month-end, UTC instant, and current-status mismatch (R1, R2).
- [x] Bounded backfill (2–3h): fixed high-water, durable `(created_at,id)`
  cursor, 500-row cap, invalid-history skip, crash restart; no purge (R2, R10).
- [x] Bounded candidate purge (2–3h): indexed keyset selection, row lock and
  history recheck, 10-order default batches, allowlisted field/note cleanup,
  unchanged `updated_at`, outbox insert in one short transaction (R1–R4, R9).
- [x] Report regression (1–2h): compare overview and CSV before/after for
  mixed tenants and print/product orders (R4).
- [x] Managed-key ownership (2–3h): backend identity, strict basename,
  transaction advisory serialization and permanent tombstone check on all
  managed-key assignments, exact-reference query and unsupported-backend
  rejection; test duplicate/shared key and concurrent assignment/deletion
  (R5, R11).
- [x] Local exact-key deletion (2–3h): private-root volume marker, symlink
  rejection, directory-relative unlink in a timed helper, verified legacy
  root check, no `safe_path`/URL/bucket LIST; test missing primary/legacy file,
  missing volume, legacy URL, stalled helper and other assets (R5, R6).
- [x] Durable outbox worker (2–3h): 25-key claim batches, serial filesystem
  work outside DB locks, leases, retry/backoff, held references, crash recovery
  and idempotent confirmation (R5, R6, R9, R11).
- [x] Limits and backpressure (1–2h): default 25 orders/100 keys, hard caps,
  15-minute deadline, bounded DB/filesystem calls, global run lock,
  5,000-key pause; test overlapping jobs and catch-up durability (R9, R11).
- [x] Operator command (1–2h): read-only preview, opt-in bounded backfill,
  disabled-by-default apply, tenant pilot, config/volume preflight and
  nonzero failure exit; test isolated DB/volume (R7, R10, R12).
- [x] Schedule and metrics (1–2h): document host scheduler every four hours
  with jitter and single-worker operation; emit aggregate counters, queue
  depth/age, retry and failure codes without sensitive values; test wiring
  without activating live deletion (R7, R12).
- [x] Order UI (1–2h): expose removal timestamp on owned detail and show
  notice while retaining reports/accounting; test 404 on removed downloads
  and tenant privacy (R3, R4, R8).
