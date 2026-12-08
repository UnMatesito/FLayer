# Order retention implementation

Status: implementation complete; awaiting independent review. No live cleanup,
deployment enablement, or commit was performed.

## Changes

- `src/alembic/versions/031_order_retention.py`, `src/backend/models/{order,order_retention}.py`:
  nullable due/removal times, permanent managed-key tombstones, durable backfill
  cursor, and partial candidate/queue/history/reference indexes. Migration has
  no data cleanup.
- `src/backend/api/order_status.py`, `src/backend/services/order_retention_service.py`:
  UTC five-calendar-month due tracking, fixed-high-water backfill, bounded
  locked candidate batches, history recheck, allowlisted production-input
  cleanup, durable outbox, key ownership checks, lease/retry/reference logic,
  and aggregate preview/metrics. Invalid history or managed metadata clears
  only due time so it cannot starve later candidates; repair requires an
  explicit backfill cursor reset.
- `src/backend/services/order_retention_unlink.py`,
  `src/backend/services/order_attachment_service.py`: same-dirfd marker
  verification and exact-key unlink in an isolated timed helper; legacy
  download reads without relocating the file.
- `src/backend/cli/order_retention.py`, `src/.env.example`,
  `docs/order_retention_operations.md`: opt-in one-shot preview/backfill/apply,
  deployment-wide advisory run lock, pilot allowlist, volume preflight,
  aggregate exit codes, and four-hour host scheduling instructions.
- `src/backend/api/orders.py`, `src/backend/schemas/order.py`,
  `src/frontend/src/app/api.ts`,
  `src/frontend/src/app/dashboard/orders/[id]/page.tsx`: serialized managed
  key assignment, removal timestamp in order responses, and an owner-only
  order detail notice.
- `src/tests/integration/test_order_retention*.py`,
  `src/tests/integration/{test_orders,test_order_status}.py`,
  `src/frontend/tests/app/dashboard/orders/[id]/page.test.tsx`: regression
  coverage below.

## Traceability

| Requirement | Evidence |
|---|---|
| R1–R2 | `test_month_end_utc_clamp`, `test_new_to_cancelled`, `test_invalid_history_is_skipped`, `test_preview_does_not_write` |
| R3 | `test_purge_preserves_accounting_and_updated_at`, `test_bad_managed_metadata_is_isolated_and_budgeted` |
| R4 | `test_purge_preserves_accounting_and_updated_at` preserves customer, payment, budget, line items, stock movement, status history, and `updated_at`; `test_report_outputs_are_stable_after_purge` compares owner overview/CSV with mixed print/product and foreign-tenant records |
| R5 | `test_exact_unlink_checks_volume_and_symlink`, `test_process_unlinks_only_queued_key_in_both_roots`, `test_missing_primary_legacy_file_and_missing_marker`, `test_legacy_shared_key_detaches_both_orders_once` |
| R6 | `test_timeout_retries_and_expired_claim_reclaims`, `test_stale_claim_cannot_confirm_after_lease_changes`, `test_missing_primary_legacy_file_and_missing_marker` |
| R7 | `test_preview_does_not_write`, `test_preview_is_read_only_and_does_not_take_run_lock`, `test_backfill_takes_and_releases_global_lock`, `test_cli_emits_only_aggregate_summary_and_failure_code` |
| R8 | order detail `page.test.tsx` removal-notice case; `test_removed_attachment_download_is_404_and_detail_retained`; existing tenant-owned detail/download routes remain in `test_orders.py` |
| R9 | `test_outbox_capacity_preserves_unprocessed_order`, `test_malformed_rows_do_not_starve_later_due_orders`, `test_budget_hard_caps_reject_before_database`, `test_overlapping_backfill_is_rejected` |
| R10 | `test_backfill_cursor_with_one_row_limit`, `test_backfill_fixed_highwater_and_500_cap`, `test_retention_migration_from_empty_database` |
| R11 | `test_tombstone_rejects_reassignment`, `test_existing_order_reference_rejects_duplicate_key`, `test_concurrent_assignment_waits_for_tombstone_then_rejects` (separate PostgreSQL transactions and advisory-lock interleaving), `test_claim_and_process_reference_hold`, `test_legacy_shared_key_detaches_both_orders_once` |
| R12 | `test_apply_is_disabled_by_default`, `test_pilot_requires_allowlisted_tenant`, `test_apply_is_bounded_and_scoped_to_pilot`, `test_cli_emits_only_aggregate_summary_and_failure_code` |

## Verification

- Isolated PostgreSQL migration through revision `031`: passed, including
  candidate/backfill/reference indexes. Temporary test database dropped.
- Final independent full backend suite with coverage: 466 passed, 91% overall;
  CLI 82%, exact-key helper 84%, retention service 90%, and retention model
  100%. Every touched backend file exceeds the 70% reviewer gate.
- Independent focused retention/operator/migration suites: 32 passed.
- Full frontend suite with two workers: 169 passed; Next build and TypeScript
  passed. Default parallel Vitest run had three unrelated OrderForm timeouts;
  isolated OrderForm (21 tests) and bounded full suite passed.
- `git diff --check` and Ruff: passed.

## Manual verification

- [x] No migration, command or UI action was run against live order data.
- [x] No cleanup or schedule is enabled by deployment defaults.
- [ ] Browser check of the order detail notice in a running app; automated
  component and API checks pass.
- [ ] Host operator audit of both private volumes and deployment-specific
  marker before enabling apply, as required by the rollout procedure.

## Reviewer verdict

APPROVED — no recommended code changes, no review doc created (2026-12-07).
R1–R12 have passing traceability evidence; the final independent backend suite
passed 466 tests with 91% overall coverage and every touched backend file above
70%. The browser notice check and host-volume audit are recorded as rollout
checks. Cleanup and scheduling remain disabled.

## Owner acceptance

The owner approved the feature after the local tenant pilot reported one
order cleaned and no failures. A follow-up made additional notes and payment
conditions read-only after retention. The follow-up passed 29 focused backend
tests and 26 order detail tests. Automatic scheduling remains opt-in.
