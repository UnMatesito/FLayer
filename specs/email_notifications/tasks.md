# Tasks — email_notifications

- [ ] Backend notification renderer for order received, status change, budget notification (on quoting → printing), and shared template helpers (R1, R3, R5)
- [ ] **Email design system**: HTML template base with logo (absolute URL), brand color header/accent, brand inks (light/dark), monospace order IDs, footer with business contact (R1, R3, R5)
- [ ] Backend safe no-op for blank/missing recipients with log coverage (R6)
- [ ] Preserve manual-order skip behavior and add regression coverage (R2)
- [ ] Ensure invalid status transitions do not send emails and add regression coverage (R4)
- [ ] Wire budget notification email in `quoting` → `printing` transition after successful commit (R5)
- [ ] Ensure budget generation/revision does not send customer emails (R5a)
- [ ] Record status history row on every successful status change in `PATCH /api/orders/{order_id}/status` (R7)
- [ ] Add `GET /api/orders/{order_id}/history` endpoint returning chronological entries with operator names (R7)
- [ ] Add frontend API types/functions for order status history (R7)
- [ ] Add vertical timeline component to order detail page showing status, timestamp, operator (R7)
- [ ] Update `progress/impl_email_notifications.md` with verification results and R-to-test traceability during implementation (R1-R5a, R6-R7)
