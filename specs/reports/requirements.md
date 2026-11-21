# Requirements — reports

Analytics/reporting feature for the printing workshop: a date-ranged snapshot of
revenue, production, customers, and material consumption, exposed through two
authenticated endpoints and a new `/dashboard/reports` page. Reads existing
tables only. **No persisted calculations:** this feature introduces no database
column, table, migration, or stored derived/aggregate value. Every metric below
(KPIs, series, breakdowns, production, top customers, materials) is computed at
request time in the service layer from existing rows; the database is read-only
for this feature. Range boundaries are UTC calendar days, inclusive of both
`date_from` and `date_to`.

## Revision 2026-11-15 — Financial Progress (R17–R32)

This revision adds a Financial Progress section to the existing reports contract.
R1–R16 remain in force **unchanged**. The revision is additive: the same single
`GET /api/reports/overview` response carries a new `financial` object; no second
request and no separate endpoint is introduced. It adds **no persisted
calculation and no database schema change** — no column, table, migration,
materialized view, cache, or stored derived value. Every financial value is
computed at request time in the service layer from existing rows.

## R1. Reports endpoints require authentication

GIVEN no valid operator session
WHEN a request is made to `GET /api/reports/overview` or `GET /api/reports/export`
THEN the response is HTTP 401 Unauthorized
AND no report query runs and no report body or CSV is returned

## R2. Report query parameters are validated

GIVEN a request to either reports endpoint with a missing or malformed
    `date_from`/`date_to`, an unsupported `granularity`, or `date_from` later
    than `date_to`
WHEN the request reaches the backend
THEN the response is HTTP 422 Unprocessable Entity
AND no aggregation runs and no report body or CSV is returned

## R3. Range KPIs are computed for the operator's own orders

GIVEN an authenticated operator whose tenant has orders created inside the
    inclusive UTC range, including some `cancelled` orders and some orders
    carrying a latest budget `final_price` or an `orders.total`
WHEN they request `GET /api/reports/overview` with that range
THEN `kpis.orders` counts only non-`cancelled` orders created in the range
AND `kpis.revenue` sums the final value of those non-`cancelled` orders
AND `kpis.average_ticket` equals `kpis.revenue / kpis.orders` rounded to 2
    decimals, or `0` when `kpis.orders` is `0`
AND `kpis.cancelled_orders` counts `cancelled` orders created in the range
AND `kpis.cancellation_rate` equals
    `cancelled_orders / (orders + cancelled_orders) × 100` rounded to 1 decimal,
    or `0` when that denominator is `0`
AND `range.currency` equals the operator's `users.currency`
AND orders created outside the range contribute to none of these values

## R4. Revenue time series is bucketed at the requested granularity and zero-filled

GIVEN an authenticated operator with non-`cancelled` orders on some days inside
    the inclusive UTC range and no orders on the remaining days
WHEN they request `GET /api/reports/overview` with `granularity=day`
THEN `series` has exactly one entry per UTC day from `date_from` through
    `date_to` inclusive, oldest first
AND each entry is `{ "date": "YYYY-MM-DD", "orders": <count>, "revenue": <sum> }`
AND each entry's `orders` and `revenue` cover only that UTC day
AND a day without orders reports `orders: 0` and `revenue: 0`
AND `cancelled` orders are excluded from both fields
AND WHEN the same request uses `granularity=month`
THEN `series` has exactly one entry per UTC month from the month of `date_from`
    through the month of `date_to` inclusive, oldest first
AND each entry is `{ "date": "YYYY-MM", "orders": <count>, "revenue": <sum> }`
AND only orders inside the original inclusive date range contribute to the
    first and last partial months

## R5. Category and status breakdowns cover only non-cancelled orders in range

GIVEN non-`cancelled` orders created in the inclusive UTC range spanning the
    `print` and `product` categories and several statuses
WHEN the operator requests `GET /api/reports/overview` with that range
THEN `by_category` contains exactly two entries, ordered `print` then
    `product`, each with `category`, `orders`, and `revenue`
AND a category with no orders in range reports `orders: 0` and `revenue: 0`
AND `by_status` contains one entry per status that has at least one non-
    `cancelled` order created in range, ordered `new`, `quoting`, `printing`,
    `ready`, `delivered`
AND each `by_status` entry has `status`, `orders`, and `revenue`
AND statuses with no orders in range are absent from `by_status`
AND `cancelled` orders appear in neither breakdown

## R6. Production metrics derive from delivered status-history transitions

GIVEN `order_status_history` rows with `to_status = 'delivered'` dated inside the
    inclusive UTC range, including one transition for an order created before
    the range, and other orders with no delivered transition in range
WHEN the operator requests `GET /api/reports/overview` with that range
THEN `production.delivered_orders` counts the distinct orders with a delivered
    transition inside the range
AND `production.average_cycle_days` equals the average of
    `(earliest delivered transition timestamp − order.created_at)` in days over
    those orders, rounded to 1 decimal
AND an order created before the range is included when its delivered transition
    falls inside the range
AND `production.average_cycle_days` is `0.0` when no delivered transition falls
    inside the range
AND orders without a delivered transition inside the range contribute to
    neither value

## R7. Top customers are ranked by revenue inside the range

GIVEN non-`cancelled` orders created in the inclusive UTC range belonging to
    six different customers, including ties in revenue and one `cancelled`
    order from a seventh customer
WHEN the operator requests `GET /api/reports/overview` with that range
THEN `top_customers` returns at most 5 entries, ordered by `revenue` descending
    and then `customer_name` ascending
AND each entry has `customer_id`, `customer_name`, `orders`, and `revenue`
AND each customer's `orders` counts only that customer's non-`cancelled` orders
    in range
AND the customer with only a `cancelled` order does not appear
AND `top_customers` is an empty array when the range has no non-`cancelled`
    orders

## R8. Material consumption reports filament grams consumed in the range

GIVEN `stock_movements` rows inside the inclusive UTC range of type
    `consumption` linked to filaments with negative `quantity_grams`, plus
    `reversal` and `adjustment` movements and a consumption movement from
    another user
WHEN the operator requests `GET /api/reports/overview` with that range
THEN `materials.by_filament` groups only the operator's `consumption` movements
    with a non-null `filament_id` by `filament_type` and `brand`
AND each entry has `filament_type`, `brand`, `grams`, and `movements`
AND `grams` is the absolute sum of `quantity_grams` for that group rounded to 2
    decimals, and `movements` is the count of contributing movements
AND `materials.total_grams` equals the sum of every entry's `grams` rounded to
    2 decimals
AND `reversal`, `adjustment`, and other users' movements contribute nothing
AND `materials.by_filament` is an empty array and `materials.total_grams` is
    `0` when the range has no consumption movements

## R9. CSV export mirrors the overview revenue series

GIVEN an authenticated operator and a valid inclusive range with a supported
    `granularity`
WHEN they request `GET /api/reports/export` with the same `date_from`,
    `date_to`, and `granularity`
THEN the response is HTTP 200 with `Content-Type` `text/csv; charset=utf-8`
AND `Content-Disposition` contains
    `attachment; filename="reporte_<date_from>_<date_to>_<granularity>.csv"`
AND the body starts with a UTF-8 BOM followed by the header line
    `date,orders,revenue`
AND the body contains one CSV row per `GET /api/reports/overview` series entry,
    in the same order, with `revenue` formatted to 2 decimals and `.` as the
    decimal separator
AND every exported `date`, `orders`, and `revenue` value equals the
    corresponding overview series value

## R10. Reports are tenant-isolated

GIVEN a second user owns orders, budgets, customers, `order_status_history`
    rows, filaments, and `stock_movements` inside the same inclusive UTC range
WHEN the authenticated operator requests `GET /api/reports/overview` or
    `GET /api/reports/export` with that range
THEN `kpis`, `series`, `by_category`, `by_status`, `production`,
    `top_customers`, and `materials` reflect only the operator's own rows
AND no count, sum, customer, material group, or CSV row from the other tenant
    appears in the response

## R11. UI — `/dashboard/reports` renders the full report from one overview request

GIVEN an authenticated operator
WHEN they open `/dashboard/reports`
THEN the dashboard navigation shows a `Reportes` item linking to
    `/dashboard/reports`
AND the page issues one `GET /api/reports/overview` request for the selected
    range and granularity
AND the page renders the range controls, four KPI cells labelled `Ingresos`,
    `Pedidos`, `Ticket promedio`, and `Cancelados`, a revenue time-series chart,
    a category breakdown, a status breakdown, a production panel showing
    `Entregados` and `Ciclo promedio`, a top-customers list, and a
    material-consumption table with total grams
AND monetary values use the `range.currency` symbol and `es-AR` formatting
AND the page uses the existing theme tokens and is usable from mobile to desktop

## R12. UI — a failed overview request shows a retry action

GIVEN the `GET /api/reports/overview` request fails
WHEN `/dashboard/reports` renders
THEN an error state with a `Reintentar` action is shown
AND activating `Reintentar` issues a new overview request for the same range and
    granularity

## R13. UI — an empty range shows an explicit empty state

GIVEN the selected range has no orders and no consumption movements
WHEN `/dashboard/reports` renders a successful response
THEN a `Sin datos en este rango` message is shown
AND the KPI cells render `0`, the lists render no rows, and the materials total
    renders `0`
AND the error state is not shown

## R14. UI — range controls drive the overview request

GIVEN the reports page is open
WHEN the operator selects one of the presets `Este mes`, `Mes pasado`,
    `Últimos 30 días`, or `Últimos 90 días`, edits the custom `date_from` /
    `date_to` inputs, or switches the granularity between `Día` and `Mes`
THEN the next overview request uses the resulting inclusive range and the
    selected granularity (`day` or `month`)
AND the displayed KPIs, series, breakdowns, production, customers, and materials
    are replaced with the new response

## R15. UI — an inverted custom range is rejected before requesting

GIVEN the reports page shows custom `date_from` and `date_to` inputs
WHEN the operator sets `date_from` later than `date_to`
THEN an inline validation message is shown
AND no overview or export request is issued for that invalid range

## R16. UI — the export action downloads the CSV

GIVEN the reports page shows a valid range and granularity
WHEN the operator activates the export action
THEN the page requests `GET /api/reports/export` with that range and granularity
AND it downloads the response body as a file using the server-provided filename
AND when the export request fails, an error message is shown instead of a
    download

## Financial Progress (R17–R32, revision 2026-11-15)

R17. GIVEN an authenticated operator and a valid date range
     WHEN `GET /api/reports/overview` is requested
     THEN the response keeps `as_of`, `range`, `kpis`, `series`, `by_category`,
         `by_status`, `production`, `top_customers`, and `materials` with the
         shapes and values defined by R1–R16
     AND the response additionally contains a `financial` object
     AND no existing field is removed, renamed, or recomputed differently
     AND `GET /api/reports/export` keeps its R9 behavior and output

R18. GIVEN orders of category `print` and `product`, some with a `delivered`
         history row and some without, some with budgets and some without, and
         some `cancelled`
     WHEN the operator requests `GET /api/reports/overview` for a current window
     THEN `financial.current.cohort_orders` counts exactly the orders that have
         `order_category = 'print'`, `status != 'cancelled'`, at least one budget
         row, at least one `to_status = 'delivered'` history row, and an earliest
         `to_status = 'printing'` history row whose `created_at` is inside the
         inclusive current window
     AND `product` orders, cancelled orders, never-delivered orders, orders whose
         earliest `printing` transition is outside the window, and orders without
         a budget are excluded
     AND the count is `0` when no order satisfies all conditions

R19. GIVEN three delivered, non-cancelled `print` orders with budgets: one with
         an early `printing` row inside the window and a later `printing` row
         outside it, one with a single `printing` row inside the window, and one
         with an early `printing` row outside the window and a later `printing`
         row inside it
     WHEN the operator requests `GET /api/reports/overview` for that window
     THEN each included order is attributed to the period of its earliest
         `printing` transition
     AND the first two orders are included and counted once each
     AND the third order is excluded because its earliest `printing` transition
         is outside the window
     AND attribution never uses `orders.created_at`, `orders.updated_at`,
         `budgets.created_at`, or the delivery date

R20. GIVEN the financial cohort, including orders whose latest budget is not
         version 1, orders with `NULL` delivery charges, and an order with a
         non-`NULL` `delivery_precio_envio` and `delivery_embalaje`
     WHEN the operator requests `GET /api/reports/overview`
     THEN `financial.current.revenue` equals the sum over the cohort of
         `(latest budget final_price + COALESCE(orders.delivery_precio_envio, 0))`
     AND `financial.current.cost` equals the sum over the cohort of
         `(latest budget total_before_margin + COALESCE(orders.delivery_embalaje, 0))`
     AND "latest budget" is the row with the highest `version` for that order
     AND `total_before_margin` is the canonical budget breakdown value: the sum
         of filament or manual filament cost, electricity, and amortization,
         multiplied by `(1 + error_margin_percent / 100)`, plus `extra_costs`,
         plus assembly, sanding, and painting
     AND `NULL` delivery charges contribute `0`
     AND both values are rounded to 2 decimals
     AND no `orders.total` fallback is used, because every cohort order has a
         budget

R21. GIVEN `financial.current.revenue` and `financial.current.cost`
     WHEN the overview is built
     THEN `financial.current.gross_profit` equals `revenue − cost` rounded to 2
         decimals
     AND `financial.current.margin_pct` equals
         `gross_profit / revenue × 100` rounded to 1 decimal
     AND `margin_pct` is `0.0` when `revenue` is `0`
     AND a negative `gross_profit` is returned as a negative number and is never
         clamped to `0`

R22. GIVEN delivered print orders whose earliest `printing` transition is inside
         the current window, some with a budget and some without, plus delivered
         product orders and orders whose earliest `printing` transition is
         outside the window
     WHEN the operator requests `GET /api/reports/overview`
     THEN `financial.current.unbudgeted_delivered` counts the distinct orders
         that have `order_category = 'print'`, `status != 'cancelled'`, at least
         one `to_status = 'delivered'` history row, no budget row, and an
         earliest `to_status = 'printing'` history row inside the window
     AND budgeted orders, product orders, cancelled orders, and orders whose
         earliest `printing` transition is outside the window are not counted
     AND these orders contribute `0` to `revenue`, `cost`, `gross_profit`,
         `margin_pct`, `average_ticket`, and `cohort_orders`
     AND `cohort_orders + unbudgeted_delivered` equals the number of delivered,
         non-cancelled print orders whose earliest `printing` transition is
         inside the window
     AND the value is `0` when none

R23. GIVEN a current inclusive UTC window with `date_from` and `date_to`
     WHEN the previous window is computed
     THEN when `date_from` is the first day of a calendar month and `date_to` is
         the last day of that same month, `financial.previous_range` is the whole
         previous calendar month: the first day of that previous month through
         its last day
     AND otherwise `financial.previous_range.date_to` is `date_from − 1 day` and
         `financial.previous_range.date_from` is
         `previous_range.date_to − (date_to − date_from)` days, so the previous
         window has the same number of inclusive days as the current window
     AND when `date_from == date_to`, the previous range is the single day
         immediately before `date_from`
     AND for `date_from = 2026-10-01` and `date_to = 2026-10-31` the result is
         `2026-09-01..2026-09-30` and never `2026-08-31..2026-09-30`
     AND the previous range is independent of `granularity`

R24. GIVEN a previous window computed by R23
     WHEN the operator requests `GET /api/reports/overview`
     THEN `financial.previous.revenue`, `cost`, `gross_profit`, `margin_pct`,
         `average_ticket`, `cohort_orders`, `delivered_orders`, and
         `unbudgeted_delivered` are computed with the same rules as
         `financial.current` (R18–R22, R26) using only transitions and delivery
         charges inside the previous window
     AND an empty previous window returns `0` for every monetary value, every
         count, and `average_ticket`, and `0.0` for `margin_pct`
     AND previous values are computed from previous-window rows and are never
         derived by scaling or subtracting current values

R25. GIVEN current and previous values for gross profit, average ticket, and
         delivered orders
     WHEN the overview response is built
     THEN `financial.growth.gross_profit_pct`,
         `financial.growth.average_ticket_pct`, and
         `financial.growth.delivered_orders_pct` equal
         `(current − previous) / previous × 100` rounded to 1 decimal
     AND when a previous value is `0`, its growth value is `null`, including when
         the current value is also `0`
     AND when a previous value is greater than `0` and the current value is `0`,
         the growth value is `-100.0`
     AND no growth value is `Infinity`, `-Infinity`, or `NaN`
     AND `financial.growth` contains no field for revenue, cost, `margin_pct`,
         `cohort_orders`, or `unbudgeted_delivered`

R26. GIVEN `financial.current.revenue` and `financial.current.cohort_orders`
     WHEN the overview is built
     THEN `financial.current.average_ticket` equals
         `revenue / cohort_orders` rounded to 2 decimals
     AND `average_ticket` is `0.0` when `cohort_orders` is `0`
     AND `financial.current.cohort_orders` is present and equals the number of
         orders in the financial cohort
     AND `average_ticket` uses `cohort_orders` and never `kpis.orders` or
         `financial.current.delivered_orders`
     AND `financial.previous.average_ticket` uses the previous revenue divided
         by the previous cohort count with the same rule

R27. GIVEN orders with `printing` and `delivered` transitions in different
         windows and of different categories
     WHEN the operator requests `GET /api/reports/overview`
     THEN `financial.current.delivered_orders` counts the distinct orders with at
         least one `to_status = 'delivered'` history row whose `created_at` is
         inside the current window
     AND the count includes `print` and `product` orders, ignores budget presence
         and first-printing date, and excludes orders whose delivered transition
         is outside the window
     AND `financial.current.delivered_orders` equals
         `production.delivered_orders` for the same window
     AND an order whose earliest `printing` transition is inside the window but
         whose delivered transition is outside it is counted in `cohort_orders`
         but not in `delivered_orders` when it has since reached delivered
     AND an order delivered inside the window whose earliest `printing`
         transition is outside it is counted in `delivered_orders` but not in
         `cohort_orders`

R28. GIVEN a second user owns orders, budgets, `order_status_history` rows, and
         delivery charges inside both the current and previous windows
     WHEN the authenticated operator requests `GET /api/reports/overview`
     THEN every field under `financial` reflects only the operator's rows
     AND the second user's rows affect no financial value, count, previous value,
         or growth value
     AND no identifier or amount from the second user appears in `financial`

R29. GIVEN an operator with `users.currency = 'ARS'` and cohort budgets stored in
         more than one `budgets.currency`
     WHEN the operator requests `GET /api/reports/overview`
     THEN every monetary value under `financial` is a nominal sum in the
         operator's `users.currency`
     AND `range.currency` still equals the operator's `users.currency`
     AND no FX conversion or per-currency split is applied

R30. GIVEN an authenticated operator and a successful `GET /api/reports/overview`
         response
     WHEN `/dashboard/reports` renders
     THEN the page shows a `Progreso financiero` section rendered from that same
         single overview response, with no additional request or endpoint
     AND the section shows absolute values labelled `Ingresos`, `Costos`,
         `Ganancia bruta`, `Margen %`, `Ticket promedio`, `Pedidos entregados`,
         and `Sin presupuesto`
     AND `Ingresos`, `Costos`, and `Ganancia bruta` use the `range.currency`
         symbol and `es-AR` formatting
     AND `Margen %` shows 1 decimal followed by `%`
     AND `Ticket promedio` uses `financial.current.average_ticket` and
         `Pedidos entregados` uses `financial.current.delivered_orders`
     AND `Sin presupuesto` shows `financial.current.unbudgeted_delivered`
     AND changing the range or granularity updates the section from the next
         overview response without issuing an extra request

R31. GIVEN the `Progreso financiero` section rendered
     WHEN it displays growth values from `financial.growth`
     THEN growth badges are rendered only next to `Ganancia bruta`,
         `Ticket promedio`, and `Pedidos entregados`
     AND a positive non-null growth renders `+<value>%` and a negative non-null
         growth renders `-<value>%`, both with 1 decimal
     AND a `null` growth renders `—`
     AND `Ingresos`, `Costos`, `Margen %`, `Sin presupuesto`, and every other
         financial value render no growth badge
     AND no badge renders `Infinity`, `-Infinity`, `NaN`, `null`, or an empty
         string

R32. GIVEN a successful overview response where
         `financial.current.cohort_orders == 0`,
         `financial.current.delivered_orders == 0`, and
         `financial.current.unbudgeted_delivered == 0`
     WHEN the `Progreso financiero` section renders
     THEN the section shows `Sin movimientos financieros en este rango`
     AND `Ingresos`, `Costos`, `Ganancia bruta`, `Ticket promedio`, and
         `Sin presupuesto` render `0` with the range currency where applicable
     AND `Margen %` renders `0.0%`
     AND each growth badge renders `—` when its previous value is `0`, and
         `-100.0%` when its previous value is greater than `0`
     AND the section remains visible and the report error state is not shown

## Revision 2026-11-17 — Nivo charts & product ranking (R33–R38)

R33. GIVEN an authenticated operator views `Evolución de ingresos`
     WHEN the chart renders
     THEN it offers a metric toggle (`Ingresos`, `Pedidos`, `Ambos`), a manual
         `Línea`/`Barras` toggle, a `Acumulado` switch, and a
         `Comparar período anterior` switch
     AND ranges with more than 31 buckets default to a line chart while the
         manual toggle can still select bars
     AND `Acumulado` renders running totals computed client-side from the same
         overview response
     AND enabling `Comparar período anterior` issues exactly one additional
         overview request for `financial.previous_range`; with the switch off
         only the original overview request is made

R34. GIVEN `by_status` has rows
     WHEN the `Estados` card renders
     THEN it shows a donut chart of order counts plus a textual list with the
         status label, order count, and revenue
     AND an empty `by_status` renders `Sin pedidos en este rango.`

R35. GIVEN `materials.by_filament` has rows
     WHEN the `Materiales` card renders
     THEN it shows a horizontal bar chart of the first 10 materials by grams
         before the existing detail table
     AND an empty list renders `Sin consumo en este rango.`

R36. GIVEN an authenticated operator requests `GET /api/reports/overview`
     THEN the response includes `top_products`, ranked by revenue and limited to
         5 entries, with `product_id` (nullable), `name`, `quantity`, and
         `revenue`
     AND line-item products aggregate by `product_id`, and fixed-product orders
         contribute their product name and price

R37. GIVEN top products are aggregated
     THEN only non-cancelled orders created inside the requested range for the
         operator's own tenant contribute
     AND an empty range returns `top_products: []`

R38. GIVEN the reports UI renders any chart
     THEN the existing textual tables/lists remain in the DOM so the report is
         readable without SVG rendering (and under jsdom)

## Revision 2026-11-17 — Filament treemap & product podium (R39–R40)

R39. GIVEN `materials.by_filament` has rows
     WHEN the `Filamentos` card renders
     THEN it shows a treemap of up to 30 filaments by grams colored using each
         filament's registered color (falling back to a distinct categorical
         palette if unassigned), with each tile labeled by material/brand/color
         and a tooltip with grams and movement count
     AND the card title is `Filamentos` (not `Materiales`) and the existing
         detail table and total grams remain
     AND an empty list renders `Sin consumo en este rango.`

R40. GIVEN `top_products` has rows
     WHEN the top-products card renders
     THEN the first three products render as a podium, with first place centered
         and tallest, second place left, and third place right
     AND each podium step shows rank, revenue, name, and units
     AND products ranked 4–5 render as a compact list below the podium
     AND a single product renders centered without empty podium slots
