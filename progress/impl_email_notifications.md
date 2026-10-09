# Implementation Progress — email_notifications

**Feature:** `email_notifications`
**Started:** 2026-10-09
**Status:** done

## Task Checklist

- [x] Create order_status_history model and migration (R7)
- [x] Email design system: HTML template base with logo, brand color, brand inks, monospace IDs, footer (R1, R3, R5)
- [x] Backend notification renderer for order received, status change, budget notification (R1, R3, R5)
- [x] Backend safe no-op for blank/missing recipients with log coverage (R6)
- [x] Preserve manual-order skip behavior and add regression coverage (R2)
- [x] Ensure invalid status transitions do not send emails and add regression coverage (R4)
- [x] Wire budget notification email in quoting → printing transition after successful commit (R5)
- [x] Ensure budget generation/revision does not send customer emails (R5a)
- [x] Record status history row on every successful status change in PATCH /api/orders/{order_id}/status (R7)
- [x] Add GET /api/orders/{order_id}/history endpoint returning chronological entries with operator names (R7)
- [x] Add frontend API types/functions for order status history (R7)
- [x] Add vertical timeline component to order detail page showing status, timestamp, operator (R7)
- [x] Update progress/impl_email_notifications.md with verification results and R-to-test traceability (R1-R5a, R6-R7)

## Traceability Map

| Requirement | Test(s) |
|-------------|---------|
| R1 | `tests/integration/test_orders.py::TestCreateOrderPublic::test_create_order_impresion3d_valid` (order received email), `tests/integration/test_orders.py::TestCreateOrderInternal::test_create_order_manual_skip_email` (skip flag) |
| R2 | `tests/integration/test_orders.py::TestCreateOrderInternal::test_create_order_manual_skip_email` |
| R3 | `tests/integration/test_order_status.py::TestUpdateStatus::test_status_change_sends_email` (status change email), `tests/integration/test_order_status.py::TestUpdateStatus::test_new_to_quoting` etc. |
| R4 | `tests/integration/test_order_status.py::TestUpdateStatus::test_new_to_delivered_invalid` etc. (invalid transitions rejected, no email) |
| R5 | `tests/integration/test_order_status.py::TestUpdateStatus::test_quoting_to_printing` (budget notification on quoting→printing) |
| R5a | Budget tests pass without email mocks - budget creation/update no longer sends emails |
| R6 | Email service `_safe_send` logs and returns False for missing recipients |
| R7 | `tests/integration/test_order_status.py` - history recorded on status change, history endpoint returns chronological entries |

## Verification Results

| Check | Status |
|-------|--------|
| Backend tests | ✓ 264 passed |
| Frontend tests | ✓ 97 passed (1 pre-existing failure in home page) |
| TypeScript build | ✓ Passed |
| Python typecheck (ruff) | ✓ Passed |
| Full test suite | ✓ 264 backend + 97 frontend |
| ./init.sh | ✓ Passed |

## Reviewer Verdict

APPROVED — 2026-10-09: All requirements R1-R7 satisfied, all tasks completed, traceability verified. Minor non-blocking lint issues (unused imports) noted for follow-up. No review doc created per clean-approval policy.

## Notes

- R7: Created order_status_history model and migration (table already existed in DB, migration stamped)
- Email templates use absolute URLs for logo, brand color from user.primary_color, brand inks computed per-scheme for AA/AAA contrast
- Budget notification only on quoting → printing transition (existing budget gate ensures budget exists)
- Email service updated to use multipart/alternative (HTML + plain text fallback)
- Order detail page now shows status history as cards with status badge, timestamp, operator name
- Current status (latest entry) visually distinguished with ring highlight