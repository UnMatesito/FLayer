# Design — order_payments

## Data

| Table | Change |
|---|---|
| `orders` | Add `paid_amount NUMERIC(12,2) NOT NULL DEFAULT 0` and nullable `payment_currency VARCHAR(3)`. Check the supported nonnegative amount range and require a currency for a positive amount or a closed order. |
| `budgets` | Read the highest saved version by `version DESC`. Use its monetary total for print orders and its currency when resolving the order's denomination. |
| `order_statuses` | Insert `closed` by name in the migration so it is available on upgraded and fresh databases and in `GET /api/order-statuses`. |
| `order_status_history` | Store one transition using the existing record shape. See [data model](../../docs/data_model.md). |

The default applies to both existing rows and future inserts. The migration
preserves existing statuses and delivery history. Document both columns in the
data model during implementation. Keep `paid_amount` as an exact decimal in
storage and domain checks. Validate before persistence so an out-of-precision
input such as `99.999` is rejected before the database can round it. JSON
responses use numbers for compatibility with other order fields.

Store the cumulative amount and the denomination used to record it. Derive
the percentage at read time so a price revision can change the paid proportion
while preserving the amount received. A ledger would add transaction-level
receipt and adjustment rules beyond the cumulative amount. The export feature
consumes the same totals and derived summary as the order detail. Its design
owns customer-facing wording and any separate payment terms.

## Payment summary

| Order | Final total | Currency |
|---|---|---|
| Print | Tenant-owned latest saved budget's `final_price`. No budget yields an unavailable total. A saved version in `quoting` can be revised. | `payment_currency` if set, otherwise latest budget's `currency`, otherwise the owner's `users.currency`. |
| Product | `orders.total`, the amount from the stored product lines or existing fixed-product pricing. | `payment_currency` if set, otherwise the latest budget's `currency` if present, otherwise the owner's `users.currency`. |

This follows the grand totals in [`export_final_budget` R13 and R15](../export_final_budget/requirements.md).
Product packaging and shipping are stored separately from `orders.total` and
stay outside the denominator. For print, read the final price directly and
avoid adding fees on top of it. Use this summary from order detail, payment
writes, and export. Report calculations continue to use their existing amounts.

| Total | `total_amount` | `payment_percentage` | `outstanding_amount` | `overpaid_amount` | `is_paid_in_full` |
|---|---|---|---|---|---|
| Missing or negative | `null` | `null` | `null` | `null` | `false` |
| Zero | `0` | `100` | `0` | `paid_amount` | `true` |
| Positive | Stored total | `min(100, paid_amount × 100 / total)` rounded half-up to two decimals, capped at `99.99` while the amount is below the total | `max(total - paid_amount, 0)` | `max(paid_amount - total, 0)` | `paid_amount >= total` |

An overpayment stays in `paid_amount`, shows a separate positive balance, and
satisfies the closure condition. The rounded percentage is display-only. For
example, an amount of `9999.99` against `10000.00` displays `99.99%` and the
order remains unpaid. When the percentage is available, consumers can derive
the displayed outstanding percentage as `100 - payment_percentage`.

The first positive payment snapshots the current currency. A correction to
zero clears the snapshot while the order is editable. Closure stores the
resolved currency even for a zero-total order. Use a currency from the
existing supported set. The budget write paths reject an attempt to establish
or change a budget to a different currency while a positive payment is recorded.
A budget create request with currency omitted uses the snapshot when set,
otherwise the owner's currency. A revision with currency omitted retains the
budget's currency. Same-currency budget revisions update the denominator for
print on the next read. A profile currency change leaves recorded and closed
amounts in their saved currency.

## API and lifecycle

| Method and route | Contract |
|---|---|
| `GET /api/orders/{order_id}` | Extend `OrderDetailResponse` with the payment summary as top-level fields. |
| `PATCH /api/orders/{order_id}/payment` | Body `{"paid_amount": 40.25, "currency": "ARS"}`. Replace the saved amount and return `200` with the order `id` and the payment summary. |
| `PATCH /api/orders/{order_id}/status` | Existing request and response types. `{"status":"closed"}` succeeds from `delivered` when the saved amount covers the known total and returns `{"id":"<order_id>","status":"closed"}`. |
| `GET /api/orders/{order_id}/history` | Existing response shape. Includes the committed `delivered` → `closed` entry. |
| `POST /api/orders` | Reject initial `status: "closed"` before finding or creating a customer. Keep existing accepted initial statuses. Public intake continues to force `new`. |
| `POST` and `PUT /api/orders/{order_id}/budget` | Preserve the existing `quoting` gate. Reject a currency that conflicts with a positive recorded amount. Budget preview remains an estimate and leaves payment data untouched. |

The payment summary includes JSON numbers for `paid_amount` and any available
`total_amount`, `payment_percentage`, `outstanding_amount`, and `overpaid_amount`,
with `currency` as a currency code and `is_paid_in_full` as a boolean.

Use the existing authenticated order route conventions. Scope reads and writes
by order ID and current user ID. The payment endpoint accepts a finite JSON
number in `[0, 9999999999.99]` representable to two decimal places. Reject
strings, booleans, null and missing amounts, and missing or unsupported
currency codes with `422`. Decode raw JSON numbers as exact decimals before
applying range and precision checks. Keep exact decoding local to this
endpoint. Reject `99.999999999999999999`, which can round to 100 in binary
floating point, and accept trailing zeroes such as `40.250`. For a valid body,
return `404` for a missing or foreign order and `409` for an order in `new`,
`closed`, or `cancelled`, or for a currency mismatch. Accept payment writes
in `quoting`, `printing`, `ready`, and `delivered`. A print order in `quoting`
can receive an advance before its first budget. A product order can record a
payment from `ready` when its status flow goes directly from `new` to `ready`.
Requiring the currency catches a stale form after the effective currency
changed. A payment save updates the amount, its currency snapshot and the
standard order timestamp when changed.

In `models/order_status.py` add `CLOSED`. In `schemas/order_status.py` extend
the transition graph with `delivered → closed` and make `closed` terminal.
Use the existing transition validation in `api/order_status.py` for source
status and return `409` with a payment-specific message when an eligible source
has an unknown total or outstanding balance. A save leaves the status in place.
An explicit status request records the operator's closure as a history event.

Read and lock the same owned `orders` row with `FOR UPDATE` in the payment and
status handlers before resolving the total or testing eligibility. Lock the
order before status and currency checks in the budget create and update paths
as well. Use the same transaction through commit. `get_budget_parameters`
currently commits when it seeds defaults on first access. For locked budget
writes, seeding must participate in the caller's transaction so it keeps the
order lock until the budget write commits. Those write paths already require
`quoting`, so a delivered or closed print order keeps its final budget and a
late budget write observes the updated status. Product totals are set at
creation. Keep those protections so a closed order's total stays fixed.
Store the closure, currency snapshot, and history entry in one transaction.
If a correction commits first, the close reads the lower amount and fails.
If a close commits first, the correction reads `closed` and fails. A second
close observes the terminal status.

Keep the existing status email path after commit. Add `Cerrado` and
`Tu pedido fue entregado y el pago está completo.` to the status email copy.
Reuse safe recipient handling. The manual creation flag continues to govern
the initial order-received notification. Existing stock and printer queue rules
apply. A delivered order has already left the queue, so closure adds no queue
item and makes no stock deductions or reversals.

```mermaid
flowchart TD
    A[Operator opens Pedido] --> B[Read saved amount, final total, and status]
    B --> C[Enter and save amount paid]
    C --> D[Persist amount and derive payment summary]
    D --> E{Delivered and saved amount covers known total?}
    E -->|Yes| F[Enable Cerrar pedido]
    F --> G[Operator submits existing status action]
    G --> H{Locked order still delivered and paid?}
    H -->|Yes| I[Commit closed status and history entry]
    I --> J[Refresh detail and history and send status email]
    H -->|No| K[Return conflict and refresh detail]
    E -->|No| L[Keep closure unavailable]
```

## Dashboard integration

- Add `Importe pagado` in `/dashboard/orders/[id]` under `Pedido` for both
  categories. Use a labelled decimal text input with the currency code, the
  dashboard's field error treatment, and `Guardar pago`. Accept either comma
  or point as the decimal separator. Normalize and validate the original text
  for range and precision before converting it to a JSON number for the API.
  Show the derived `Porcentaje pagado`, or `Total final no disponible` while
  there is no total. Show `Saldo a favor` with its currency when the summary
  reports an overpayment. Show the saved amount as text in `new`, `closed`,
  and `cancelled`. Show the input and save button once the current status
  permits payment writes, including after an order enters `quoting`.
- Keep the saved value separate from the draft. Use the payment response to
  update the `['order', id]` cache and refresh detail. Disable duplicate saves
  during the request. A failed save keeps the draft and displays the error.
  Place `Cerrar pedido` in the existing sticky actions footer when delivered.
  Use `is_paid_in_full` from the confirmed summary and require a clean draft to
  enable closure. Explain a missing total, outstanding balance, or unsaved
  changes near the action. Disable payment saving while a close is pending.
  Refresh detail after a budget save so a revised print total updates the
  displayed payment summary. On `409` from either payment or closure, refresh
  detail to display the latest server state and retain the attempted action's
  error. Keep a dirty draft associated with the currency it was entered in.
  If the currency changes on refresh, disable resubmission until the operator
  edits or re-enters the draft with the new currency displayed.
- Extend `src/frontend/src/utils/order.ts` with `closed` and `Cerrado`. Reuse
  status labels and chip treatment in detail, the history timeline, the orders
  table and its filter, dashboard recent orders, and the report `StatusDonut`.
  Add closure to the detail action map for both order flows, with the payment
  condition enforced by the detail page. The list's inline transition menu
  continues to offer only existing transitions. The list does not need the
  payment field to render or filter `Cerrado`.
- Refresh order detail, list, and history after closure. Also invalidate the
  dashboard summary and report overview query keys so views reflect the new
  status. Preserve the existing printer queue invalidations on status changes.

### Payment entry from order lists

- Add a compact `Pago` column to `OrdersTable.tsx` and a payment control in
  the `En el taller` rows in `/dashboard`. In both lists, omit the control for
  `new` (`Nuevo`) orders. Order detail uses the payment eligibility in R2 and
  R5. Use an accessible button named
  `Registrar pago` or `Ver pago` for the given order. Keep the controls usable
  with the existing table's horizontal scrolling and the dashboard's narrow
  layout. Open a responsive popover or dialog from the control and restore
  focus to the control when it closes. Keep trigger and editor events from
  bubbling to the row's detail navigation.
- Reuse the detail page's payment form and summary behavior. Use the selected
  order ID and `['order', id]` query with `fetchOrderDetail` when the editor
  opens. Enable editing once detail has loaded, show a loading state, and
  provide a retry on load failure. Closed and cancelled orders show the
  read-only summary. A selection change keeps the new order isolated from
  the prior order's draft, error, and mutation result.
- Save with `updateOrderPayment`, using the same decimal validation, currency
  conflict handling, and pending state as order detail. Update the selected
  order's detail cache from the response, revalidate it, and display save
  feedback in the existing dashboard pattern. The editor contains payment
  controls only. Order lists keep their existing payloads and fetch detail
  only for the selected row, reusing the existing payment backend.

### Circular payment indicator (2026-11-23)

Render the circle in the `Porcentaje pagado` section of the shared
`OrderPaymentForm` so order detail and the row payment dialog use the same
display. Fill it clockwise based on the confirmed `payment_percentage` from
the summary, including zero, partial and full values. Place the localized
percentage with the ring so its meaning is clear independently of color. Give
the non-interactive indicator an accessible meter name, minimum `0`, maximum
`100` and the numeric value. Keep decorative artwork out of the accessibility
tree. Size it to fit the payment summary at narrow widths.

Use the latest server-confirmed summary when a save or refresh changes the
value. When the percentage is `null`, render `Total final no disponible` as
text in the same location. Amount, currency, balances, and edit permissions
continue to come from the shared summary.

## Reporting

`reports_service.py` groups current statuses using the status enum, so `closed`
will become a separate bucket in `by_status`. Keep closed orders in existing
non-cancelled totals, using their existing order totals or budgets. Delivery
volume and cycle time use the original `delivered` history entry when present.
Closure leaves legacy orders without delivery history on the same reporting
path. Realized financial metrics retain their existing delivery-history
eligibility and first `printing` date attribution. Revenue and financial
reports continue to use the order's amount and existing attribution dates.
