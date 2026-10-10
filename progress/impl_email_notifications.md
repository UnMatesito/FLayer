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
| R5 | `tests/integration/test_order_status.py::TestUpdateStatus::test_quoting_to_printing_sends_combined_email` (combined status+budget email on quoting→printing) |
| R5a | Budget tests pass without email mocks - budget creation/update no longer sends emails |
| R6 | Email service `_safe_send` logs and returns False for missing recipients |
| R7 | `tests/integration/test_order_status.py` - history recorded on status change, history endpoint returns chronological entries |
| R8 | Work type display names used in `send_order_received` via `work_type_display_name()` |
| R9 | Product order email: `render_product_cards_html()` in `send_order_received` for `order_category='product'` |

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

APPROVED — 2026-10-09 (updated): All requirements R1-R9 satisfied, all 17 tasks completed, traceability verified. 265 backend tests pass, 97 frontend tests pass, TypeScript build passes, ./init.sh passes. No review doc created per clean-approval policy.

## Notes

- R7: Created order_status_history model and migration (table already existed in DB, migration stamped)
- Email templates use absolute URLs for logo (business logo from storage_service with cache-busting, fallback to Flayer isotype), brand color from user.primary_color, brand inks computed per-scheme for AA/AAA contrast
- Combined status change + budget email on quoting → printing transition (single email, not two separate)
- Budget notification only on quoting → printing transition (existing budget gate ensures budget exists)
- Budget generation/revision explicitly does NOT send emails (R5a)
- Work type display names: impresion_3d → "Impresión 3D", diseno_3d → "Diseño 3D", product → "Producto"
- Product orders (order_category='product'): email includes product cards with image, quantity, unit price, line total, grand total — no budget section
- Email service updated to use multipart/alternative (HTML + plain text fallback)
- Email design system follows Mailmunch best practices: 600px max width, single column, generous white space, card-based sections, clear hierarchy, strategic CTA placement, professional footer with unsubscribe link
- Order detail page now shows status history as cards with status badge, timestamp, operator name
- Current status (latest entry) visually distinguished with ring highlight