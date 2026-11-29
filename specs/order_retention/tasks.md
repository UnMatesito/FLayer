# Order retention tasks

- [ ] Schema and selection (1–2h). Add the retention timestamp and
  persistent deletion-key table with a migration. Test closed and cancelled
  orders, unrelated statuses, cutoff boundaries, month-end, and missing or
  conflicting history (R1, R2, R6).
- [ ] Database cleanup (2–3h). Implement allowlisted updates and note deletion
  with order-row locking. Compare complete report overview and CSV output
  before and after cleanup for mixed print and product orders across tenants
  (R2, R3, R4, R6).
- [ ] Managed file cleanup (2–3h). Process queued keys using the private
  attachment service. Test storage failure and retry, already-missing files,
  duplicate runs, shared references, unsafe paths, and legacy URLs (R5, R6).
- [ ] Scheduling and operator logs (1–2h). Add the one-shot command and daily
  deployment schedule. Verify apply and read-only dry run against an
  isolated database and attachment volume (R1, R2, R7).
- [ ] Order detail UI (1–2h). Return the cleanup timestamp from the owned
  detail endpoint, display the notice, and verify that downloads of removed
  attachments return 404 and unowned orders remain private (R3, R8).
