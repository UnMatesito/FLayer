# Tasks — order_payments

- [x] **1–2 h** Add the paid amount and denomination columns, amount range
  and currency constraints, and `closed` catalog row. Map them on `Order`. Verify
  fresh and upgraded databases, non-null zero defaults for legacy and new
  orders, preserved status and history, and `GET /api/order-statuses` (R1).
- [x] **2–3 h** Implement the shared summary and order detail response. Verify
  the latest print budget version, product totals with and without a budget,
  exclusion of separate product delivery fees, missing and zero totals,
  overpayment, and rounding with `9999.99 / 10000.00` (R1, R20).
- [x] **2–3 h** Add the authenticated payment endpoint and frontend API helper.
  Verify pre-budget saves, downward corrections, amount boundaries and
  fractional values, rejection of malformed input including the raw JSON
  amount `99.999999999999999999`, stale currency and terminal-state conflicts,
  tenant scoping, and unchanged order status and history (R2–R5, R22).
- [x] **2–3 h** Snapshot the denomination, protect it in budget creation and
  revision, and refresh order detail after a budget write. Verify the budget
  and profile currency resolution rules, new and revised same-currency totals,
  a different currency rejected while a positive amount exists, clearing the
  snapshot at zero, and budget default seeding under the order lock (R20–R22).
- [x] **2–3 h** Extend status transition validation and history persistence.
  Lock the order in status and payment writes and reject `closed` at internal
  order creation. Verify exact-total, zero-total, and overpaid closure,
  including denomination after closure, and rejection before delivery, for
  missing totals, and one cent short where the raw percentage would round to
  100%. Verify terminal behavior, missing and foreign order rejection,
  preserved stock, and concurrent correction and duplicate closure with
  separate transactions (R4, R6–R10, R20).
- [x] **1 h** Add localized closure copy and verify that a successful transition
  produces one branded email after the status and history commit. Verify safe
  handling of a missing recipient and no notification for rejected closure
  or saving the full amount (R2, R7, R8, R11).
- [x] **2–3 h** Build and test `Importe pagado`, the derived percent, and
  `Guardar pago` in the existing detail layout. Cover persisted amount and
  currency on reopen, editable and read-only states, decimal input, missing
  total, overpayment, excess fractional digits, failed saves, and refresh
  for both order categories. Verify the operator must edit the preserved
  draft under the new currency after a stale currency conflict (R12, R13,
  R20, R22).
- [x] **2–3 h** Gate `Cerrar pedido` in the order detail actions footer, connect
  it to the existing status mutation, and refresh status consumers on success.
  Test missing final total, a balance, an unsaved amount, a pending save,
  exact and excess payment, action absence before delivery or after closure,
  timeline refresh, and eligibility refresh on a stale close conflict
  (R14–R16, R19).
- [x] **2–3 h** Use the shared `Cerrado` label in the orders table, dashboard,
  and report chart. Verify closed filtering, the detail-only closure action,
  status breakdown, and preserved delivery and financial metrics across a
  reporting boundary (R15, R17, R18).
- [x] **1–2 h** Run targeted backend and frontend suites, then the repository
  verification checks. Exercise partial payment → delivery → saving the full
  amount → closure for print and product orders in the browser. Record R1–R22 test
  traceability and verification results in `progress/impl_order_payments.md`.

## Revision — Payment entry from order lists

- [x] **2–3 h** Reuse the payment editor and connect it to selected-order
  detail and payment writes. Test loading and retry, editable and terminal
  states, save feedback and shared detail cache, amount validation, failed
  saves, and stale currency handling without losing the draft (R24–R26).
- [x] **2–3 h** Add the row control to the full Pedidos table and dashboard's
  En el taller list. Test print and product selection and save on both routes,
  keyboard activation, row navigation outside the control, selected-only
  detail requests, narrow layouts, and absence of a closure control in the
  editor. Record R23–R26 test traceability in `progress/impl_order_payments.md`
  (R23–R26).
- [x] **1 h** Hide the payment control for `new` rows in both lists. Verify
  it is absent beside `Nuevo` and remains available for other statuses under
  the existing editing and read-only rules. Record R27 test traceability (R27).

## Revision — Payment entry starts at quoting

- [x] **1–2 h** Apply the payment status gate to the detail editor and PATCH
  endpoint. Verify `Nuevo` shows the saved amount as text and a direct write
  returns `409` without changing the stored payment. Verify a print advance
  saves after entering `quoting` before the first budget, and a product order
  can record payment from `ready`. Verify the existing read-only states and
  record test traceability (R2, R5, R12, R28).

## Revision — Circular payment indicator (2026-11-23)

- [x] **1–2 h** Add the ring and accessible value in `OrderPaymentForm`.
  Verify zero, fractional and full percentages, the update after saving a
  payment, and the accessible unavailable-total message in order detail and
  the row payment dialog. Check narrow layout and record the frontend test
  traceability in `progress/impl_order_payments.md` (R29, R30).
