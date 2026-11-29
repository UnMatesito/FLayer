# Order retention requirements

## R1. Five-month retention

GIVEN an order is currently `closed` (Cerrado) or `cancelled` (Cancelado) and
its latest status transition is into that status
WHEN the daily cleanup evaluates it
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
AND it records managed model and reference photo keys for physical removal.

## R4. Preserve reports and order records

GIVEN eligible orders contribute to existing reports and CSV exports
WHEN cleanup runs
THEN the same report filters produce the same statistics and CSV rows
AND the order, customer relationship, description, payments, budgets, product
line items, referral source, stock movements and status history remain available.

## R5. Remove only managed attachments

GIVEN a queued storage key belongs to an eligible order and is unreferenced
by any remaining order
WHEN cleanup processes the key
THEN it removes that managed file from the configured private attachment
directory
AND it leaves files with a remaining reference, assets outside that
directory, and files behind legacy external URLs intact.

## R6. Recover from interrupted cleanup

GIVEN cleanup is interrupted, a storage operation fails, or cleanup runs overlap
WHEN processing continues or the next daily run starts
THEN it retries unfinished work without losing the deletion keys or restoring
removed data
AND a managed file already absent on the configured volume counts as removed.

## R7. Scheduled run and preview

GIVEN the maintenance job is configured for a deployment
WHEN the daily schedule fires
THEN the job runs on the backend's persistent attachment volume and reports
eligible, cleaned, skipped, and failed counts
AND a dry run reports eligibility without writing to the database or the volume.

## R8. Order detail notice

GIVEN the owner opens an order whose old production inputs were removed from
the order record
WHEN the detail page loads
THEN it explains why those inputs are no longer available
AND the retained order details and accounting information remain accessible.
