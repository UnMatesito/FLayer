# Implementation — order_payments

Implemented R1–R30 and independently reviewed. The order detail records
the cumulative amount received, renders the calculated paid percentage, and
uses the exact balance to decide whether a delivered order can close.

## Files modified

- `src/alembic/versions/026_add_order_payments.py` adds the payment fields,
  constraints, and the status lookup entry. `docs/data_model.md` records the
  storage contract.
- `backend/services/order_payment_service.py` resolves the latest amount due
  and derives percentages and balances with decimal arithmetic.
- `backend/api/order_status.py`, `backend/api/orders.py`, the order/payment
  schemas and models, and `backend/services/email_service.py` handle payment
  saves, explicit closure, status history, and customer notifications.
- `backend/api/budget.py` and `backend/services/budget_service.py` serialize
  quote revisions with payment updates and preserve the recorded currency.
- The frontend API, order detail, budget form, order status helpers, and orders
  table wire the payment form, closure action, and closed status filter.
- Backend and frontend integration tests cover the approved requirements.
- `src/frontend/src/components/OrderPaymentForm.tsx` renders a shared circular
  meter for confirmed percentages in detail and the row dialog. The two
  affected frontend test files cover the meter and unavailable-total state.

## Traceability

Backend test names refer to `src/tests/integration/test_order_payments.py`
unless another file is specified. Order detail frontend tests refer to
`src/frontend/tests/app/dashboard/orders/[id]/page.test.tsx`.

| Requirement | Verified by |
|---|---|
| R1 | `test_default_payment_and_status_catalog` and the fresh and legacy migration checks |
| R2 | `test_payment_replaced_and_latest_budget_updates_summary` and `test_payment_upper_boundary_and_required_fields` |
| R3 | `test_payment_rejects_invalid_exact_amount` and `test_payment_upper_boundary_and_required_fields` |
| R4 | `test_payment_and_closure_authentication_and_ownership` |
| R5 | `test_new_order_payment_rejected_until_first_editable_status`, `test_closure_requires_delivery_and_exact_amount` and `test_close_preserves_delivery_stock_and_notifies_once` |
| R6 | `test_closure_requires_delivery_and_exact_amount`, `test_close_preserves_delivery_stock_and_notifies_once`, and both browser flows |
| R7 | `test_closure_requires_delivery_and_exact_amount` and `test_delivered_print_order_with_no_budget_cannot_close` |
| R8 | `test_close_preserves_delivery_stock_and_notifies_once` and `test_concurrent_correction_and_close_are_serialized` |
| R9 | `test_cannot_create_closed_order` |
| R10 | `test_concurrent_correction_and_close_are_serialized` exercises correction first, closure first, and duplicate closure with separate sessions |
| R11 | `test_close_preserves_delivery_stock_and_notifies_once` and `test_concurrent_correction_and_close_are_serialized` |
| R12 | Order detail tests for read-only new print and product orders, saving and closing delivered orders, and the test for a missing total |
| R13 | Order detail tests for invalid precision and preserving the draft after a stale-currency response |
| R14 | Order detail tests for saving and closing delivered print and product orders, and the test for a missing total |
| R15 | Order detail test for unavailable actions before delivery, both closure scenarios, and the orders filter test in `dashboard-enhancement.test.tsx` |
| R16 | Order detail tests for saving and closing delivered print and product orders, and both browser flows |
| R17 | Closed status tests in `dashboard-enhancement.test.tsx` and `reports/page.test.tsx` |
| R18 | `test_closure_preserves_report_delivery_and_financial_attribution` in `test_reports.py` |
| R19 | Order detail test for refreshing closure eligibility after a conflict |
| R20 | `test_product_payment_summary` and `test_payment_replaced_and_latest_budget_updates_summary` |
| R21 | `test_paid_currency_survives_profile_and_budget_changes` and the budget form test for currency and detail refresh |
| R22 | `test_paid_currency_survives_profile_and_budget_changes` and the order detail test requiring a new edit after a currency change |
| R23 | The pointer and keyboard selection tests for both surfaces in `dashboard-enhancement.test.tsx`, plus Firefox at 320px |
| R24 | Selected-only GET assertions on both surfaces and the loading, retry, read-only and warm reopen test in `dashboard-enhancement.test.tsx` |
| R25 | The selected-save tests for print and product on both surfaces assert saved percentages, dashboard feedback, the order detail cache, and absence of a closure action |
| R26 | The row editor test for preserving the draft after validation or a failed save, then refreshing a stale currency in `dashboard-enhancement.test.tsx` |
| R27 | The tests in `dashboard-enhancement.test.tsx` assert the action is absent for new print and product orders on both order lists and visible for a quoting order |
| R28 | `test_new_order_payment_rejected_until_first_editable_status` covers the same print and product orders before and after transition. The order detail test records an advance while quoting without a budget and shows that the final total is unavailable |
| R29 | Order detail meter cases at 0%, 37.25%, and 100%, plus saved-payment meter updates in detail and both row-list surfaces |
| R30 | Order detail and row dialog tests assert accessible unavailable-total text and no meter |

## Verification

- [x] Fresh migration through `026` and upgrade from `025` on isolated
  PostgreSQL databases. Existing orders kept their status and history and
  started with a zero amount.
- [x] Headless Firefox at 390px against the live Next.js and FastAPI apps and
  PostgreSQL. For both print and product orders, saved `40,25`, confirmed the
  paid percentage, marked delivered, verified the closure lock, saved the full
  amount, closed the order, and confirmed the delivery and closure timeline.
- [x] Full backend run with coverage: 354 tests passed. Backend coverage was 91%.
  The payment service and schema were 100%, budget API 95%, budget service 93%,
  email service 92%, and order status API 87%. The final targeted backend rerun
  passed all 125 tests.
- [x] Frontend suite with two workers: 125 passed and one existing homepage
  hero assertion failed (`tests/app/page.test.tsx`, R20). All affected suites
  passed. The unrelated OrderForm timeout from the first parallel run passed
  on rerun.
- [x] Production build, build-time TypeScript, and Ruff on changed Python files
  passed.
- [x] SDD harness passed.

### Payment entry from order lists

- [x] All 42 affected frontend tests passed across dashboard, order detail,
  reports, and budget form. TypeScript and the production build passed.
- [x] Firefox at 320px verified the dashboard's En el taller list and the full
  Pedidos route with print and product fixtures. Both routes opened and saved
  the selected order with pointer or keyboard, kept the existing route, and
  restored focus after Escape. The new button and dialog fit the viewport.
- The additional Firefox run used fixture API responses because Docker Desktop
  returned HTTP 500 and the local PostgreSQL connection did not establish.
  The original implementation's live backend and Firefox checks are recorded
  above. This revision uses the same payment API and storage as that flow.

### Payment entry starts at quoting

- [x] 88 PostgreSQL integration tests passed across payments, order status
  and stock. The new regression verified rejection in `Nuevo` and a successful
  save after moving the same order to `quoting` for print or `ready` for product.
- [x] 24 affected frontend tests, TypeScript and Ruff passed.

### Circular payment indicator

- [x] Test RED: the two affected frontend suites failed on eight assertions
  requiring the accessible meter before the component change.
- [x] Test GREEN: 30 tests passed across the order detail and dashboard suites.
- [x] Production frontend build and TypeScript passed.
- [x] Narrow layout checked in the shared form: the 64px ring fits the
  wrapping payment summary, and the row dialog uses the same component.
- [ ] Live browser viewport check was unavailable in this environment.

## Prior reviewer verdict (R1–R28)

APPROVED — R1–R28 have test traceability, all task items are complete, the
backend suite passed (357 tests; 91% total coverage), and the payment related
frontend suites passed. The full frontend run had 136 passes and one unrelated
existing homepage hero assertion failure (`tests/app/page.test.tsx`, R20). No
recommended changes (2026-11-23).

## Reviewer verdict (R29–R30)

APPROVED — no recommended changes, no review doc created (2026-11-23).
Independent verification: 33 payment backend tests passed with 100% coverage
of `order_payment_service.py`; both affected frontend suites passed (30 tests).
The broader frontend run passed 140 tests and retained the documented unrelated
homepage hero assertion failure.

## Reviewer verdict (payment flex layout)

APPROVED — no recommended changes, no review doc created (2026-11-23).
The shared payment form keeps the input or read-only amount on the left and
the percentage summary on the right, with wrapping for narrow widths. Both
affected frontend suites passed independently (30 tests). The broader suite
retained the documented unrelated homepage hero assertion failure.
