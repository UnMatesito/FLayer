# Order retention design

## Eligibility and data

Use the current order status and latest `order_status_history` event, ordered
by `created_at` then `id` for determinism. The latest event must end in the
current terminal status. Compare its UTC timestamp plus five calendar months
with a single UTC reference time captured at the start of the run. A
transition on January 31 at 12:00 becomes eligible on June 30 at 12:00 UTC.
Orders with absent or inconsistent status history are counted and skipped.
Creation time and last-edit time cannot establish the terminal retention period.

See [data model](../../docs/data_model.md) for the existing tables. Use a
nullable `orders.production_inputs_removed_at` timestamp and a pending
attachment-deletion table keyed by order and validated storage key. The
owner is derived from the order. The migration creates the schema without
performing cleanup.

| Remove | Retain |
|---|---|
| Managed model and photo files and their order metadata in `orders.files`. Legacy external file URLs are cleared from the order record only. | Order ID, owner and customer relationship, all statuses and timestamps, category, work type, services and delivery method. |
| Model links, dimensions and requested-by date. | Product IDs and line items, payment amount and currency, order totals and delivery costs, budgets and costs, referrals, stock movements and status history. |
| Internal `order_notes` rows linked to the eligible order. | Order description, which the planned budget PDF uses as its print service line, and all other fields and records outside the purge list. |

Reports read order rows and related records, including status history, budget
versions, customer data, line items and stock movements. Keeping the existing
order identity and report inputs avoids a parallel archive query path.
Preserve the original `updated_at` as well as `created_at` when writing the
retention change.

## Processing and retries

Process bounded batches on the existing database. For each batch, lock
candidate order rows, skip rows held by another transaction, and recheck
current eligibility under the lock. In one transaction, persist the validated
managed keys for retry, clear only the specified fields and notes, and set
`production_inputs_removed_at`. Only after that commit can any file be
unlinked. Log malformed keys as skipped without resolving them to paths.

Consume queued keys in short transactions. Claim entries under row locks,
verify the owning order is still terminal and no order references the key,
then use the existing private attachment storage path validation to unlink
the file. Reject symbolic links so the worker only removes the object named
by the validated key. Confirm the configured persistent volume is present
before treating a missing file as success. Remove completed queue entries
after unlinking.
Retain failed keys for retry and log aggregate results without filenames,
URLs, customer data or file contents. A key still referenced stays queued and
can be removed only after all references are cleared. Unlinking is idempotent
when the file is already absent, which covers a crash between removal and
confirmation. The current terminal statuses cannot transition back to active
states. Any future reopening flow must account for already-cleaned orders.

Use a durable deletion queue so the database never loses the only copy of a
key before the file can be deleted. Unlinking before the database transaction
would leave the order pointing at missing files if that transaction rolled
back.

```text
Daily job → evaluate terminal history → lock eligible orders
          → commit allowed field removals + pending keys
          → delete managed files → confirm or leave key for retry
```

## Scheduling and UI

Provide a one-shot backend maintenance command with a dry-run mode and an
explicit apply mode. Ship a daily host scheduler configuration and setup
instructions that run apply once per deployment, use the same database and
persistent private attachment volume as the backend, and surface failures in
job logs. The repository currently runs its backend from the host. A single
host-managed job continues independently of API traffic and avoids creating
a timer in every web worker. Test scheduling wiring without activating
cleanup against live order data.

Extend the existing authenticated `GET /api/orders/{order_id}` response with
nullable `production_inputs_removed_at`. The dashboard detail shows a compact
notice when set, including when physical deletion is retrying. Authenticated
downloads of removed metadata use the existing 404 behavior. The maintenance
command has no user-facing write endpoint. Tenant access uses the existing
order ownership restriction.
