# Order retention requirements

## R1. Five-month retention

GIVEN an order is currently `closed` (Cerrado) or `cancelled` (Cancelado) and
its latest status transition is into that status
WHEN scheduled cleanup evaluates it
THEN it is eligible from the instant of that transition plus five calendar
months in UTC, inclusive, with end-of-month dates clamped to the last valid
day of the target month.

## R2. Skip orders outside retention

GIVEN an order is in another status, has yet to reach the retention deadline,
or has no reliable matching terminal transition
WHEN cleanup evaluates it
THEN its files and data remain intact
AND the run summary counts terminal orders skipped for missing or inconsistent history.

## R3. Remove old production inputs

GIVEN an eligible order
WHEN the cleanup database transaction commits
THEN it removes the attachment metadata, model URLs, dimensions and
requested-by date from the order, and deletes its internal order notes
AND in the same short transaction it records each managed model/reference
photo key with the owning order, backend identity and retry state for physical
removal; a rollback leaves both metadata and files unchanged.

## R4. Preserve reports and order records

GIVEN eligible orders contribute to existing reports and CSV exports
WHEN cleanup runs
THEN the same report filters produce the same statistics and CSV rows
AND the order, customer relationship, description, payments, budgets, product
line items, referral source, stock movements and status history remain available.

## R5. Remove only managed attachments

GIVEN a queued local attachment key belongs to an eligible order and is
unreferenced by any remaining order
WHEN cleanup processes the key
THEN it removes exactly that key from the configured private attachment
directory after the database transaction commits
AND it leaves files with a remaining reference, assets outside that directory,
symlinks, and files behind legacy external URLs intact
AND an unsupported storage backend is not processed as a local path
AND a key absent in the current private directory is not confirmed removed
until the applicable legacy private directory is verified and checked too.

## R6. Recover from interrupted cleanup

GIVEN cleanup is interrupted, a storage operation fails, or cleanup runs overlap
WHEN processing continues or the next scheduled run starts
THEN a durable outbox retains unfinished keys, expired claims can be reclaimed,
and failures retry after bounded exponential backoff without restoring removed
data
AND a managed file already absent on the verified configured volume counts
as removed.

## R7. Scheduled run and preview

GIVEN the maintenance job is enabled for a deployment
WHEN the four-hour schedule with jitter fires
THEN one bounded worker runs on the backend's persistent attachment volume
and reports eligible, cleaned, skipped, retried, failed, queue depth and age
AND a dry run reports eligibility without writing to the database or volume.

## R8. Order detail notice

GIVEN the owner opens an order whose old production inputs were removed from
the order record
WHEN the detail page loads
THEN it explains why those inputs are no longer available
AND the retained order details and accounting information remain accessible
AND saved additional notes and payment conditions are read-only in the
dashboard and their write endpoints reject changes.

## R9. Indexed bounded backlog

GIVEN any number of historical orders, including a catch-up spike
WHEN an apply run selects work
THEN default work budgets are at most 25 orders and 100 attachment keys per
run, using batches of at most 10 orders or 25 keys; configurable hard caps are
200 orders, 500 keys and 15 minutes, using a stable keyset cursor on indexed
due time and order ID
AND remaining work is left durable for later runs without full-table candidate
scans or unbounded memory growth
AND an overlapping apply cannot exceed the single deployment-wide work budget.

## R10. Safe backfill and ownership

GIVEN existing terminal orders from before due-time tracking is deployed
WHEN backfill runs
THEN it examines at most 500 orders per run with a durable keyset cursor,
derives the latest matching terminal status-history event, and records the
clamped five-calendar-month due time without clearing files
AND orders with missing or conflicting history are counted and skipped
AND migration alone performs no backfill or deletion.

## R11. Queue backpressure and key references

GIVEN the pending deletion outbox reaches 5,000 keys, or a queued key remains
referenced in any order
WHEN apply processes more work
THEN new order purges pause at the queue limit while queued deletions continue
AND a referenced key is held without unlinking and is retried after recheck
AND managed-key write paths serialize with tombstone creation for the same
backend/key and reject assignment of a key queued for deletion.

## R12. Controlled rollout and observability

GIVEN cleanup is disabled by default in a deployment
WHEN an operator runs preview, a pilot apply scoped to an allowlisted tenant,
or enables the scheduled job
THEN preview causes no writes, pilot affects only that tenant, and full apply
requires an explicit enable flag
AND each run records structured aggregate counters, duration, queue depth,
oldest pending age, retry count and failures without customer data or keys
AND a failed run exits nonzero so the host scheduler surfaces the failure.
