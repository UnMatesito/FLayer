# Design — reports

Date-ranged analytics over existing tables, plus a `/dashboard/reports` page.
**No schema changes.** No database column, table, migration, or persisted
derived value is added; every calculated field is computed at read time and
never stored. All aggregates are read-only and tenant-scoped by `user_id` (see
`docs/data_model.md`). `schemas/reports.py` refers to Pydantic API response
models, **not** database schema.

## Revision 2026-11-15 — Financial Progress (R17–R32)

Adds a `financial` object to the existing overview response. R1–R16 and the
export endpoint are unchanged. **No schema change:** no column, table,
migration, materialized view, cache, or persisted calculation is added. Every
financial value is computed at read time in `reports_service`.

## Tables touched (read-only — schemas in `docs/data_model.md`)

| Table | Reads | Purpose |
|---|---|---|
| `orders` | rows + aggregates, `order_category`, `status`, `delivery_precio_envio`, `delivery_embalaje` | KPI counts, series, breakdowns, top customers; financial cohort filter and delivery charges |
| `customers` | join via `orders.customer_id` | `name` (projected as response `customer_name`) / `id` in top customers |
| `budgets` | latest version per order; cost inputs | final value and canonical `total_before_margin` of print orders |
| `budget_parameters` | `(user_id, currency)` rows | electricity-price fallback when a budget snapshot is `NULL` |
| `order_status_history` | `printing` and `delivered` transitions | first-printing attribution, delivered count, and cycle time |
| `filaments` | join via `stock_movements.filament_id` | `filament_type` / `brand` grouping |
| `stock_movements` | `movement_type='consumption'` in range | grams consumed per filament group |
| `users` | current operator row | `range.currency` |

No new tables, columns, or migrations. `orders` intake fields and the budget
formula come from `docs/data_model.md`; this spec does not redefine them.

## Computed at read time — never stored

Every value below exists only in the service response; none is written to or
persisted in the database. The only schema-referenced fields are pre-existing
columns (verified against `docs/data_model.md`).

| Derived value | Derivation (read time) |
|---|---|
| `kpis.orders` / `cancelled_orders` | `COUNT` over `orders` in the UTC window, split by `status` |
| `kpis.revenue` | `SUM(final_value)` via SQL aggregate; `final_value = COALESCE(latest budget final_price, orders.total, 0)` |
| `kpis.average_ticket` | Python division `revenue / orders`, rounded 2 decimals |
| `kpis.cancellation_rate` | Python division of the two counts × 100, rounded 1 decimal |
| `series[]` buckets | SQL `date_trunc` aggregate + Python zero-fill of the bucket frame |
| `by_category[]` / `by_status[]` | SQL `GROUP BY order_category` / `GROUP BY status`, zero-filled present-only in Python |
| `production.delivered_orders` | `COUNT(DISTINCT order_id)` over `order_status_history.to_status='delivered'` in window |
| `production.average_cycle_days` | SQL `EXTRACT(EPOCH …)/86400` per order (earliest delivery − `orders.created_at`), averaged in Python |
| `top_customers[]` | SQL aggregate joined to `customers`, ranked/limited in SQL |
| `materials.by_filament[]` / `total_grams` | SQL aggregate over `stock_movements` joined to `filaments`, `ABS(SUM(quantity_grams))`; total summed in Python |
| `financial.*.cohort_orders` | SQL cohort: delivered, non-cancelled `print` orders with a budget whose `MIN(printing.created_at)` is in the window |
| `financial.*.revenue` | Sum over cohort rows of latest budget `final_price` + `COALESCE(delivery_precio_envio, 0)`; `Decimal` accumulator |
| `financial.*.cost` | canonical `calculate_breakdown(...).total_before_margin` per cohort budget (computed in Python from batch-loaded rows) + `COALESCE(delivery_embalaje, 0)` |
| `financial.*.gross_profit` / `margin_pct` | Python `revenue − cost` and `gross_profit / revenue × 100`, rounded |
| `financial.*.average_ticket` | Python `revenue / cohort_orders`, rounded; `0.0` when no cohort |
| `financial.*.delivered_orders` | SQL `COUNT(DISTINCT order_id)` over delivered transitions in window (reused by `production`) |
| `financial.*.unbudgeted_delivered` | cohort population (printing-dated) without a budget, counted in Python |
| `financial.growth.*` | Python `(current − previous) / previous × 100`; `null` when previous is `0` |
| `financial.previous_range` | Python date arithmetic helper (R23) |

No migration, column, table, materialized view, or cache table is part of this
feature.

## Canonical value rule (same as `dashboard`)

```
final_value = COALESCE(latest budget final_price, orders.total, 0)
```

"Latest budget" = highest `version` per order (`uq_budget_order_version`).
This rule is used by `kpis.revenue`, `series[].revenue`, `by_category[].revenue`,
`by_status[].revenue`, and `top_customers[].revenue`.

The financial block deliberately does **not** use this rule: its cohort requires
a budget, so `financial.*.revenue` uses the latest budget `final_price` directly
and never falls back to `orders.total` (R20). `financial.current.revenue` is
therefore a different metric from `kpis.revenue` (different date basis, category
scope, delivery charges, and delivered filter) and the two are not expected to
match.

**Range semantics:** `date_from` and `date_to` are ISO dates interpreted as UTC
calendar days, inclusive. SQL window is
`created_at >= date_from 00:00:00Z` **and** `created_at < (date_to + 1 day) 00:00:00Z`.
Month buckets use `date_trunc('month', created_at)` in UTC; partial first/last
months still respect the original date window (R4).

## Endpoints

Both require `get_current_user` (verified operator session) and share the same
query validation.

| Method | Route | Auth | Usage |
|---|---|---|---|
| `GET` | `/api/reports/overview` | Required | Full report snapshot (R1–R8, R10) |
| `GET` | `/api/reports/export` | Required | CSV of the revenue series (R9, R10) |

### Query parameters (both endpoints)

| Param | Type | Required | Rules |
|---|---|---|---|
| `date_from` | `date` (`YYYY-MM-DD`) | yes | missing/malformed → 422 |
| `date_to` | `date` (`YYYY-MM-DD`) | yes | missing/malformed → 422; must be ≥ `date_from` → 422 |
| `granularity` | `Literal["day", "month"]` | no (default `day`) | any other value → 422 |

### `GET /api/reports/overview` — Response 200

```json
{
  "as_of": "2026-11-15T12:00:00Z",
  "range": {
    "date_from": "2026-10-01",
    "date_to": "2026-10-31",
    "granularity": "day",
    "currency": "ARS"
  },
  "kpis": {
    "orders": 12,
    "revenue": 123456.00,
    "average_ticket": 10288.00,
    "cancelled_orders": 2,
    "cancellation_rate": 14.3
  },
  "series": [
    { "date": "2026-10-01", "orders": 0, "revenue": 0.00 },
    { "date": "2026-10-02", "orders": 3, "revenue": 42000.00 }
  ],
  "by_category": [
    { "category": "print", "orders": 8, "revenue": 90000.00 },
    { "category": "product", "orders": 4, "revenue": 33456.00 }
  ],
  "by_status": [
    { "status": "new", "orders": 3, "revenue": 30000.00 },
    { "status": "quoting", "orders": 2, "revenue": 20000.00 },
    { "status": "delivered", "orders": 7, "revenue": 73456.00 }
  ],
  "production": { "delivered_orders": 7, "average_cycle_days": 6.2 },
  "financial": {
    "current": {
      "revenue": 150000.00,
      "cost": 90000.00,
      "gross_profit": 60000.00,
      "margin_pct": 40.0,
      "average_ticket": 10000.00,
      "cohort_orders": 15,
      "delivered_orders": 7,
      "unbudgeted_delivered": 2
    },
    "previous": {
      "revenue": 120000.00,
      "cost": 80000.00,
      "gross_profit": 40000.00,
      "margin_pct": 33.3,
      "average_ticket": 9230.77,
      "cohort_orders": 13,
      "delivered_orders": 5,
      "unbudgeted_delivered": 1
    },
    "growth": {
      "gross_profit_pct": 50.0,
      "average_ticket_pct": 8.3,
      "delivered_orders_pct": 40.0
    },
    "previous_range": {
      "date_from": "2026-09-01",
      "date_to": "2026-09-30"
    }
  },
  "top_customers": [
    { "customer_id": "uuid", "customer_name": "Ana Gómez", "orders": 3, "revenue": 40000.00 }
  ],
  "materials": {
    "total_grams": 1234.50,
    "by_filament": [
      { "filament_type": "PLA", "brand": "Grilon3", "grams": 800.00, "movements": 3 }
    ]
  }
}
```

### Field semantics (the test contract)

- `range.currency` — the operator's `users.currency` (`ARS` default).
- `kpis.orders` — count of `status != 'cancelled'` orders created in range.
- `kpis.revenue` — sum of `final_value` over those non-cancelled orders.
- `kpis.average_ticket` — `revenue / orders` rounded to 2 decimals; `0` when
  `orders == 0`.
- `kpis.cancelled_orders` — count of `status = 'cancelled'` orders created in
  range.
- `kpis.cancellation_rate` — `cancelled_orders / (orders + cancelled_orders) ×
  100` rounded to 1 decimal; `0` when the denominator is `0`.
- `series` — exactly one zero-filled entry per requested bucket, oldest first.
  `date` is `YYYY-MM-DD` for `day` and `YYYY-MM` for `month`.
  `orders`/`revenue` exclude `cancelled`.
- `by_category` — always exactly `print` then `product`, zero-filled, excluding
  `cancelled`.
- `by_status` — only statuses with ≥1 non-cancelled order in range, canonical
  order `new`, `quoting`, `printing`, `ready`, `delivered`; `cancelled` absent.
- `production.delivered_orders` — distinct orders with an
  `order_status_history` row `to_status='delivered'` created in range.
- `production.average_cycle_days` — mean of `delivered_at − order.created_at`
  (days, using the earliest delivered transition per order), rounded to 1
  decimal; `0.0` when none.
- `top_customers` — at most 5, non-cancelled orders created in range, ordered by
  `revenue DESC, customer_name ASC`; includes `customer_id`, `customer_name`
  (projected from the existing `customers.name` column), `orders`, `revenue`.
- `materials.by_filament` — operator's `stock_movements` of type `consumption`
  with `filament_id NOT NULL`, `created_at` in range, grouped by
  `(filament_type, brand)`; `grams = ABS(SUM(quantity_grams))` rounded to 2
  decimals; `movements = COUNT(*)`. Ordered by `grams DESC`,
  `filament_type ASC`, `brand ASC`.
- `materials.total_grams` — sum of group grams rounded to 2 decimals.

### `financial` field semantics (R17–R29)

`financial.current` and `financial.previous` share the same shape:

| Field | Meaning |
|---|---|
| `revenue` | Σ latest budget `final_price` + `COALESCE(delivery_precio_envio, 0)` over the window's financial cohort; 2 decimals |
| `cost` | Σ canonical `total_before_margin` + `COALESCE(delivery_embalaje, 0)` over the cohort; 2 decimals |
| `gross_profit` | `revenue − cost`; 2 decimals; may be negative |
| `margin_pct` | `gross_profit / revenue × 100`; 1 decimal; `0.0` when `revenue == 0` |
| `average_ticket` | `revenue / cohort_orders`; 2 decimals; `0.0` when `cohort_orders == 0` |
| `cohort_orders` | Number of orders in the financial cohort; the ticket denominator |
| `delivered_orders` | Distinct orders with a `delivered` transition inside the window, any category; equal to `production.delivered_orders` for `current` |
| `unbudgeted_delivered` | Delivered, non-cancelled `print` orders whose earliest `printing` transition is in the window and that have no budget row |

`financial.growth`:

| Field | Meaning |
|---|---|
| `gross_profit_pct` | `(current.gross_profit − previous.gross_profit) / previous.gross_profit × 100`; 1 decimal; `null` when previous is `0` |
| `average_ticket_pct` | Same formula on `average_ticket`; 1 decimal; `null` when previous is `0` |
| `delivered_orders_pct` | Same formula on `delivered_orders`; 1 decimal; `null` when previous is `0` |

No other growth fields exist. When both current and previous are `0`, the growth
is `null` (the previous-zero branch wins). When previous is `> 0` and current is
`0`, the growth is `-100.0`. Growth is never `Infinity`, `-Infinity`, or `NaN`.

`financial.previous_range` contains the inclusive UTC `date_from` / `date_to` of
the previous window computed by R23.

## Financial Progress contract (R17–R32)

### Cohort and attribution

The **financial cohort** for a window is every order satisfying all of:

1. `orders.user_id = :uid`
2. `orders.order_category = 'print'`
3. `orders.status != 'cancelled'`
4. `EXISTS` an `order_status_history` row with `to_status = 'delivered'`
   (any date — "has reached delivered")
5. The earliest `order_status_history` row with `to_status = 'printing'` has
   `created_at` inside the window
6. `EXISTS` a `budgets` row for the order

Membership is decided by the order's **earliest** `printing` transition:
`MIN(order_status_history.created_at) WHERE to_status = 'printing'`. A later
`printing` row (re-print) never pulls an order into a window whose earliest
printing is outside it. `orders.created_at`, `orders.updated_at`,
`budgets.created_at`, and the delivery date are never used for attribution.

The delivered condition is "ever delivered as of read time", not "delivered
inside the window". Consequence: a report for a past printing window can gain
financial rows later when an order printed then is delivered afterwards; the
response is a snapshot at `as_of`. This is intentional ("only realized money"),
not a bug.

`unbudgeted_delivered` is the same printed-in-window, delivered, non-cancelled,
`print` population **without** condition 6. Therefore:

```
cohort_orders + unbudgeted_delivered
  = count of delivered, non-cancelled print orders whose earliest printing
    transition is inside the window
```

This count uses the printing date basis, not the delivery date. It is exposed
separately so the excluded population is visible (R22).

### Cost basis and delivery charges

Cost is the **full budget cost** from the canonical calculation in
`budget_service.calculate_breakdown` — the function `compute_budget_breakdown`
wraps. Per cohort budget:

```
filament_total          = manual_filament_cost if set else Σ filament_items.cost
time_hours              = hours + minutes / 60
subtotal                = filament_total + electricity_cost + amortization_cost
subtotal_with_error     = subtotal × (1 + error_margin_percent / 100)
post_processing_total   = assembly_cost + sanding_cost + painting_cost
total_before_margin     = subtotal_with_error + extra_costs + post_processing_total
```

Parameter resolution mirrors `compute_budget_breakdown` exactly:

- `electricity_price_kwh`: budget snapshot when non-`NULL`; otherwise the
  `budget_parameters` row for `(user_id, budget.currency)`; otherwise the
  currency default. The reports path **never writes** a missing
  `budget_parameters` row (`get_budget_parameters` seeds, so it is not used).
- Machine parameters: when `budget.power_watts` is non-`NULL`, use the budget
  snapshot `power_watts` / `lifespan_hours` / `spare_parts_cost`; otherwise use
  `resolve_machine_params(None, currency)` defaults.
- `error_margin_percent`, `margin_type`, `margin_multiplier`,
  `manual_filament_cost`, `hours`, `minutes`, `extra_costs`, and the three
  post-processing costs come from the budget row.

Revenue uses the latest budget `final_price` (which already honours
`manual_price`). Delivery charges are added per order:

```
revenue = Σ (latest_budget.final_price + COALESCE(orders.delivery_precio_envio, 0))
cost    = Σ (total_before_margin        + COALESCE(orders.delivery_embalaje, 0))
```

`NULL` delivery charges contribute `0`. Both sums are accumulated with
`Decimal` and rounded once to 2 decimals.

### Exclusions

- `order_category = 'product'` contributes to no financial value: it has a price
  but no budget cost basis.
- Delivered `print` orders without a budget contribute to no financial value and
  are counted in `unbudgeted_delivered`.
- `status = 'cancelled'` orders are excluded from the cohort and from
  `unbudgeted_delivered` even if their history contains a delivered transition.
- `kpis.revenue`, `series`, `by_category`, `by_status`, `top_customers`, and
  `production` keep their R1–R16 definitions. Financial values are a separate
  metric, not a replacement.

### Previous-window arithmetic (R23)

Let `span = (date_to − date_from).days` (an integer; for `2026-10-01` →
`2026-10-31`, `span = 30`).

1. **Calendar-month window.** If `date_from` is the first day of a calendar
   month and `date_to` is the last day of that same month, the previous window
   is the whole previous calendar month: first day through last day. Example:
   `2026-10-01..2026-10-31` → `2026-09-01..2026-09-30` (never
   `2026-08-31..2026-09-30`).
2. **Otherwise.** `previous.date_to = date_from − 1 day`;
   `previous.date_from = previous.date_to − span days`. The window ends
   immediately before the current one and has the same number of inclusive days.
   Example: `2026-11-01..2026-11-15` (`span = 14`) →
   `2026-10-17..2026-10-31` (15 days each);
   `2026-07-01..2026-09-28` (`span = 89`) → `2026-04-02..2026-06-30`
   (90 days each). The single-day case (`span = 0`) falls out as the day before.

The previous window depends only on `date_from` and `date_to`; `granularity`
never changes it. Both windows are inclusive UTC calendar days, using the same
`>= start 00:00:00Z` / `< end+1 00:00:00Z` convention as the current report.

### Service queries and complexity

`build_overview` calls a private `_financial_window(db, user_id, start, end)`
once for the current window and once for the previous window. Each call runs:

1. **Population query** (1): delivered, non-cancelled `print` orders whose
   earliest `printing` transition is in the window, `LEFT JOIN` the latest
   budget (`DISTINCT ON (order_id) ... ORDER BY order_id, version DESC`). Rows
   with a budget form the cohort; rows without a budget are counted as
   `unbudgeted_delivered`.
2. **Budget parameters** (1 per request, shared by both windows): all
   `budget_parameters` rows for `user_id`, keyed by currency. No per-budget
   query and no writes.
3. **Delivered count** (1 for the previous window): the current window reuses
   the R6 `production` result; the previous window runs the same
   `COUNT(DISTINCT order_id)` query.
4. **Canonical breakdown** (0 queries): `calculate_breakdown` is called in
   Python once per cohort budget using the batch-loaded parameters.

Cost: `O(P + B · F)` time where `P` is the printed-in-window population and `B`
the cohort size (≤ `P`), and `F` the filament items per budget; `O(B + currencies)`
memory for the batch. Additional fixed queries: 1 population per window (2) + 1
parameter batch + 1 previous delivered count ≈ 4. No N+1 and no per-row query.
`compute_budget_breakdown` is the reference implementation; a parity test asserts
the batched result equals it for sample budgets, but it is never called in the
request path because it queries and may seed parameters.

### Invariants

- `financial.current.delivered_orders == production.delivered_orders`.
- `financial.current.cohort_orders + financial.current.unbudgeted_delivered`
  equals the number of delivered, non-cancelled print orders first printed in the
  current window.
- Every `financial.growth.*` value is `null` iff its previous value is `0`.
- R1–R16 fields keep their documented shapes and values; `financial` is
  additive (R17).
- No row is written by the financial computation.

### Known limitations (documented, not fixed here)

- **Retrospective cohort.** Because the delivered filter is "ever delivered",
  past-window financials change when orders are delivered later; `as_of` is the
  snapshot boundary.
- **Nominal mixed currencies.** Budgets in different `budgets.currency` are
  summed nominally; no FX exists in the product. This matches R3/R29.
- **Budgeted cost, not actual cost.** Cost is the canonical budget estimate
  (`total_before_margin`), not measured material/labour consumption.
- **Current delivery charges.** `delivery_precio_envio` / `delivery_embalaje`
  are read from the order's current values; editing them changes past reports.
- **Snapshot parameter fallback.** Budgets with `electricity_price_kwh = NULL`
  use the current `budget_parameters` / currency default, exactly like
  `compute_budget_breakdown`.
- **Legacy delivered transitions.** Orders delivered before
  `order_status_history` existed have no delivered row and are excluded from the
  financial cohort, inheriting the R6 limitation; no backfill is planned.

### `GET /api/reports/export` — Response 200

Computed from the exact same series as the overview endpoint. The financial
block is not exported; R9's CSV contract is unchanged (R17).

```
Content-Type: text/csv; charset=utf-8
Content-Disposition: attachment; filename="reporte_<date_from>_<date_to>_<granularity>.csv"
```

Body (UTF-8 BOM + header + one row per series bucket, same order):

```csv
﻿date,orders,revenue
2026-10-01,0,0.00
2026-10-02,3,42000.00
```

Revenue uses `.` as decimal separator and 2 decimals in every row. The BOM is
included so Excel opens the file with the correct encoding.

## Backend flow

```
GET /api/reports/overview
        │
        ▼
[1] auth (get_current_user) ──fail──> 401
        │
        ▼
[2] validate date range + granularity ──fail──> 422
        │
        ▼
[3] reports_service.build_overview(db, user_id, from, to, granularity)
        │   ├─ latest-budget subquery (DISTINCT ON order_id, version DESC)
        │   ├─ KPI aggregate over orders in window
        │   ├─ series aggregate GROUP BY date_trunc(granularity)
        │   ├─ category + status aggregates
        │   ├─ delivered transitions + cycle-time aggregate
        │   ├─ top-customers aggregate (join customers)
        │   ├─ consumption aggregate (join filaments)
        │   ├─ previous_window(date_from, date_to)            [R23]
        │   ├─ batch budget_parameters (user, all currencies) [R20]
        │   ├─ _financial_window(current)                     [R18–R22, R27]
        │   │    ├─ population query (first printing + delivered + latest budget)
        │   │    ├─ reuse current delivered count from production
        │   │    └─ canonical breakdown for cohort budgets (in Python)
        │   ├─ _financial_window(previous)                    [R24, R27]
        │   │    └─ same population + previous delivered count
        │   └─ growth(current, previous) with null-on-zero    [R25]
        ▼
[4] Python zero-fill series bucket frame
        │
        ▼
[5] map to ReportsOverviewResponse → 200 JSON (including `financial`)
```

`GET /api/reports/export` runs the same steps 1–4 and writes step 4's series to
CSV instead of JSON.

## Query plan (batched, no N+1)

One service call runs a fixed set of queries, all `user_id = :uid` scoped:

1. **Latest budget per order** —
   `SELECT DISTINCT ON (order_id) order_id, final_price FROM budgets WHERE user_id = :uid ORDER BY order_id, version DESC`.
2. **KPIs** — one aggregate over `orders` in the window,
   `LEFT JOIN (1)`, producing non-cancelled count, revenue, and cancelled count.
3. **Series** — one aggregate over `orders` in the window,
   `GROUP BY date_trunc(:granularity, created_at)`, `LEFT JOIN (1)`.
4. **Breakdowns** — two aggregates: `GROUP BY order_category` and
   `GROUP BY status`, both non-cancelled, windowed.
5. **Production** — one query: `order_status_history` joined to `orders`,
   `to_status='delivered'`, history `created_at` in window; per-order earliest
   transition; cycle time computed in SQL (`EXTRACT(EPOCH …)/86400`) and averaged.
6. **Top customers** — one aggregate joining `customers`, non-cancelled,
   windowed, ordered and limited to 5.
7. **Materials** — one aggregate joining `filaments`, `movement_type='consumption'`,
   `filament_id IS NOT NULL`, windowed, grouped by type/brand.

Financial additions (R17–R32), per overview request:

8. **Current population** — delivered, non-cancelled `print` orders whose
   `MIN(printing.created_at)` is in the current window, `LEFT JOIN` a
   latest-budget subquery that projects the cost inputs (`final_price`,
   `currency`, `filament_items`, `manual_filament_cost`, `hours`, `minutes`,
   `extra_costs`, `assembly_cost`, `sanding_cost`, `painting_cost`,
   `margin_type`, `margin_multiplier`, `error_margin_percent`,
   `electricity_price_kwh`, `power_watts`, `lifespan_hours`,
   `spare_parts_cost`). The rows with a budget are the cohort; the rows without
   a budget are counted as `unbudgeted_delivered`. The current delivered count
   is reused from query 5.
9. **Previous population** — the same query for the previous window.
10. **Previous delivered count** — the same `delivered` aggregate as query 5 for
    the previous window.
11. **Budget parameters** — one `SELECT` of the operator's `budget_parameters`
    rows, all currencies, shared by both windows.

`calculate_breakdown` then runs in Python for each cohort budget (0 queries).
≈ 12 queries per overview request; CSV reuses the series result (≈ 7) and is
unchanged. No per-row queries.

## Technical decisions (with discarded alternatives)

**Chosen: one `reports_service` that returns the full snapshot, plus a thin
router.** Discarded: adding filters to `dashboard_service` (the dashboard
contract is fixed and has different semantics — 14-day window, no range).
Discarded: frontend fan-out to orders/budgets/stock endpoints (N+1, no single
consistent snapshot, impossible to test as one contract).

**Chosen: extract the revenue rule into `services/reporting.py`
(`latest_budget_subquery`, `final_value`) and reuse it from
`dashboard_service`.** Discarded: duplicating the `DISTINCT ON` + COALESCE rule
in `reports_service` — two copies of the canonical revenue definition drift.
The refactor is behavior-preserving and guarded by the existing dashboard tests.

**Chosen: server-side `date_trunc` + Python zero-fill.** Discarded: returning
sparse rows and letting the frontend fill gaps (chart breaks and the contract
becomes UI-dependent); discarding SQL `generate_series` (works, but the bucket
frame is easier to test deterministically in Python against a fixed key list).

**Chosen: `canceled` orders are excluded from revenue and series but counted
separately.** Discarded: including cancelled volume in revenue (inflates the
report); discarding the cancelled count entirely (cancellation rate is a
first-class production signal). `orders` KPI therefore means "live orders".

**Chosen: production metrics from `order_status_history`, not
`orders.status`/`updated_at`.** The history table is the only reliable source
for *when* an order was delivered (R6). Discarded: `orders.updated_at` when
`status='delivered'` (unrelated edits mutate it) and counting `orders.status =
'delivered'` rows (loses the in-range delivery date and the cycle time).
Known limitation: deliveries recorded before `order_status_history` existed
cannot be reconstructed and are not counted; documented, not backfilled.

**Chosen: material consumption in grams, no cost.** `stock_movements` has no
price snapshot, so historical cost would be fictional. Discarded: current
`filaments.price_per_kg` × grams (wrong for past prices after a price edit);
using budget `filament_items` cost (different granularity, misses non-order
consumption). Grams per type/brand is the honest, testable metric.

**Chosen: nominal monetary totals in `users.currency`, no FX conversion.**
Discarded: converting every `budgets.currency` to one currency (no exchange
rates exist in the product); per-currency buckets (larger contract, not needed
for the single-user MVP). This matches the `dashboard` precedent. If a tenant
books budgets in mixed currencies, totals are nominal — a known limitation
recorded here rather than silently normalized.

**Chosen: CSV export of the revenue series only.** Discarded: a multi-section
workbook/zip (scope creep; `export_final_budget` already owns budget export);
client-side CSV generation (duplicated formatting, no server contract to test).
Export reuses the exact overview series so the file and the screen cannot
disagree.

**Chosen: `day`/`month` granularity as an explicit validated parameter.**
Discarded: auto-selecting granularity from range length (implicit and hard to
test); always daily (a 90-day report becomes 90 bars).

### Financial Progress decisions (R17–R32)

**Chosen: extend the existing `GET /api/reports/overview` response with a
`financial` object.** Discarded: a second `/api/reports/financial` endpoint or a
second frontend request (two snapshots can disagree, doubles the round trips,
and breaks the "one range, one snapshot" contract); computing the block in the
frontend from orders/budgets endpoints (N+1, no single consistent snapshot, no
server contract to test).

**Chosen: financial cohort = delivered, non-cancelled `print` orders with a
budget, attributed by the earliest `printing` transition.** Discarded:
`orders.created_at` (an order created in October may be printed in November and
would be misattributed); `orders.updated_at` when `status='printing'` (unrelated
edits mutate it); the delivery date (decision B assigns the money to the
realization/printing period, and the delivered date is already the operational
count); the latest budget `created_at` (the budget is a quote event, not a
production event). `order_status_history` is the only event source for *when*
printing happened — same reasoning as R6 for delivered.

**Chosen: delivered filter = "ever reached delivered as of read time".**
Discarded: requiring the delivered transition inside the same window (would
drop orders printed late in the window but delivered after it, losing realized
money from the period it was earned). The trade-off is retrospective figures;
`as_of` documents the snapshot.

**Chosen: cost = canonical `total_before_margin` from
`calculate_breakdown`, batched.** Discarded: deriving cost from
`final_price / margin_multiplier` (ignores `manual_price`, rounding, and the
pre-margin composition); current `filaments.price_per_kg` × grams (wrong after a
price edit; the budget snapshot is the historical truth); `orders.total` as
revenue for budgetless orders (no cost basis, fictional margin); adding
`orders.financial_cost` / `budgets.total_cost` columns (schema change, snapshot
drift, already derivable).

**Chosen: batch-load latest budgets and `budget_parameters`, then call the pure
`calculate_breakdown` per budget.** Discarded: calling `compute_budget_breakdown`
per row (N+1 queries and `get_budget_parameters` can insert a seed row, which
would violate the read-only/no-persistence constraint). A parity test keeps the
batched path equal to the reference implementation.

**Chosen: delivery charges added to revenue/cost.** Discarded: treating delivery
as neutral (understates both revenue and cost); adding only the shipping price
without packaging cost (inflates margin); adding new delivery snapshot columns
(no schema change allowed).

**Chosen: exclude product orders and budgetless delivered print orders, and
expose `unbudgeted_delivered`.** Discarded: including products with
`orders.total` as revenue and zero cost (inflates margin; no cost basis);
including budgetless orders with zero cost (fictional 100% margin); silently
dropping budgetless orders (hides a data gap). The count is printing-dated so it
quantifies the exact cohort gap.

**Chosen: previous window by calendar-month equivalence for whole-month windows,
exact-inclusive-day-count shift otherwise.** Discarded: exact inclusive day count
for every range (for `Oct 1–31` that yields `Aug 31–Sep 30`, which the approved
decision explicitly rejects); shifting both endpoints back one month for every
range (a 90-day window would overlap the current one); making the comparison
depend on `granularity` (the period totals are granularity-independent).

**Chosen: growth with `null` when previous is `0`.** Discarded: `Infinity`
(JSON cannot represent it portably; UI would show junk); `0` when previous is
`0` (lies: no comparable baseline); exposing growth for every metric (decision I
requires exactly three). Both current and previous zero fall into the
`previous == 0` branch and return `null`.

**Chosen: nominal `users.currency`, no FX.** Discarded: converting
`budgets.currency` (no exchange rates in the product); per-currency buckets
(larger contract, not needed for the single-user MVP). Same precedent as the
existing reports and dashboard.

**Chosen: no goal/target and no new persistence.** Discarded: a monthly goal
field, progress-to-target rings, or a materialized financial snapshot (decision
F; scope creep, schema changes, and stale aggregates).

## Frontend design

### Route & navigation

- New `src/app/dashboard/reports/page.tsx` under `ProtectedRoute`.
- `src/app/dashboard/layout.tsx`: add `Reportes` → `/dashboard/reports` in the
  `General` section with a `QueryStatsIcon` (existing nav pattern).

### Data layer (`src/app/api.ts`)

```ts
export type ReportsGranularity = 'day' | 'month';

export interface ReportsRangeParams {
  date_from: string; // YYYY-MM-DD
  date_to: string;   // YYYY-MM-DD
  granularity: ReportsGranularity;
}

export interface FinancialWindow {
  revenue: number;
  cost: number;
  gross_profit: number;
  margin_pct: number;
  average_ticket: number;
  cohort_orders: number;
  delivered_orders: number;
  unbudgeted_delivered: number;
}

export interface FinancialGrowth {
  gross_profit_pct: number | null;
  average_ticket_pct: number | null;
  delivered_orders_pct: number | null;
}

export interface FinancialReport {
  current: FinancialWindow;
  previous: FinancialWindow;
  growth: FinancialGrowth;
  previous_range: { date_from: string; date_to: string };
}

// ReportsOverview gains `financial: FinancialReport` (additive)

fetchReportsOverview(params): Promise<ReportsOverview>       // GET /api/reports/overview
downloadReportsCsv(params): Promise<{ blob: Blob; filename: string }> // GET /api/reports/export
```

Query key: `['reports-overview', date_from, date_to, granularity]`. Normal
reports do not auto-refresh (`refetchInterval` omitted); a range change is the
refresh. The financial section has **no separate query key, fetch, or
endpoint**: it reads `overview.financial` from the same cached response (R30).

### Page composition

| Section | Source field | Rendering |
|---|---|---|
| Range controls | local state | preset buttons (`Este mes`, `Mes pasado`, `Últimos 30 días`, `Últimos 90 días`), two date inputs, `Día/Mes` toggle |
| KPI row | `kpis` | four cells: Ingresos, Pedidos, Ticket promedio, Cancelados (mono numerals, theme tokens) |
| Revenue chart | `series` | reuse `LayerBarChart` extended with `metric?: 'orders' | 'revenue'` (default `orders` keeps the dashboard unchanged); `revenue` labels currency-formatted |
| Categories | `by_category` | compact two-row bar/list (`print`, `product`) |
| Statuses | `by_status` | compact rows with `statusLabel`/`statusColor` from `utils/order.ts` |
| Production | `production` | `Entregados` + `Ciclo promedio` (days, 1 decimal) |
| Financial progress | `financial` | `Progreso financiero` section: `Ingresos`, `Costos`, `Ganancia bruta`, `Margen %`, `Ticket promedio`, `Pedidos entregados`, `Sin presupuesto`; growth badges only on `Ganancia bruta`, `Ticket promedio`, `Pedidos entregados` |
| Top customers | `top_customers` | ranked list, empty copy when none |
| Top products | `top_products` | podium for ranks 1–3, compact list for ranks 4–5 |
| Filaments | `materials` | treemap of top 10 by grams + table `Tipo · Marca · Gramos · Movimientos` + total grams |
| Export | `downloadReportsCsv` | button disabled on invalid range/loading |

States: skeleton while `isLoading`; error panel with `Reintentar` on `isError`;
`Sin datos en este rango` when `kpis.orders === 0 && materials.total_grams === 0`.
The error normalizer (`src/app/error-normalizer.ts`) supplies the message for
failed requests.

Financial section states (same request, no separate loading/error):

- Success: `Progreso financiero` renders from `financial.current`.
- Growth badge: `+X.X%` / `-X.X%` for a non-null value; `—` for `null`
  (previous value `0`), never `∞`, `NaN`, `null`, or empty text.
- Empty financial window (`current.cohort_orders === 0 &&
  current.delivered_orders === 0 && current.unbudgeted_delivered === 0`): the
  section stays visible, shows `Sin movimientos financieros en este rango`,
  absolute zeros, `Margen %` as `0.0%`, and each badge `—` unless its previous
  value is `> 0` (then `-100.0%`). The page-level `Sin datos en este rango` may
  also appear.
- Money uses `range.currency` and `es-AR`, consistent with the rest of the page.
- `Sin presupuesto` shows `current.unbudgeted_delivered` (delivered print
  orders first printed in the range that have no budget row), with helper copy
  making its printing-date basis explicit; it has no growth badge.

Range defaults: `Últimos 30 días` from today (UTC date), granularity `day`. The
custom inputs are inclusive. `date_from > date_to` renders an inline error and
the query/export are not issued (R15). Presets compute both dates locally.

Money formatting reuses the existing currency-symbol helper and `es-AR` locale,
using `range.currency` from the response (not the profile, so a mixed-currency
data set is still labelled consistently).

### Frontend flow

```
operator opens /dashboard/reports
        │
        ▼
[1] range state (default Últimos 30 días, day)
        │
        ▼
[2] valid range? ──no──> inline error, no request
        │yes
        ▼
[3] useQuery(['reports-overview', from, to, gran])
        │
        ├─ loading → skeleton
        ├─ error → Reintentar (refetch)
        └─ success → zero-data? empty state : full report
        │
        ▼
[4] render `Progreso financiero` from overview.financial
        ├─ absolute values + Sin presupuesto
        ├─ growth badges only on Ganancia bruta, Ticket promedio, Pedidos entregados
        ├─ null growth → —
        └─ empty financial window → `Sin movimientos financieros en este rango`
        │
        ▼
[5] export button → GET /api/reports/export → blob download
```

## Out of scope

- FX normalization or per-currency multi-currency totals.
- Material cost estimation.
- Scheduled/emailed reports.
- Backfilling historical delivered transitions.
- Financial goals/targets, forecasting, or progress-to-goal rings (decision F).
- Actual (measured) cost reconciliation vs the budgeted `total_before_margin`.
- Historical delivery-charge snapshots; current order values are used.
- Any schema change — no new column, table, or migration, and no persisted
  derived/aggregate value. The financial block is computed at read time only.
