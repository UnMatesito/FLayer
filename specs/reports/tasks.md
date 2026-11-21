# Tasks — reports

## Backend — response models & service

All values are computed on read in `reports_service`; this feature has no DB
schema, column, or migration task.

- [x] `schemas/reports.py`: Pydantic response models only (no DB
      schema/migration) — `ReportRange`, `ReportKpis`,
      `ReportSeriesPoint`, `CategoryBreakdown`, `StatusBreakdown`,
      `ProductionReport`, `TopCustomer`, `FilamentConsumption`,
      `MaterialsReport`, `ReportsOverviewResponse` (R3–R9)
- [x] `services/reporting.py`: shared `latest_budget_subquery(user_id)` +
      `final_value(...)`; refactor `dashboard_service` to import them with no
      behavior change; existing dashboard tests stay green (R3, R4, R7, R10)
- [x] `services/reports_service.py`: `build_overview(db, user_id, date_from,
      date_to, granularity)` — computes KPIs on read over the inclusive UTC
      window, non-cancelled only (no persistence) (R3)
- [x] `services/reports_service.py`: revenue series with `date_trunc`, Python
      zero-fill for `day` and `month`, cancelled excluded (R4)
- [x] `services/reports_service.py`: `by_category` (always `print`, `product`)
      and `by_status` (canonical order, present-only) aggregates (R5)
- [x] `services/reports_service.py`: delivered transitions from
      `order_status_history` in range, earliest per order, cycle days and
      delivered count (R6)
- [x] `services/reports_service.py`: top customers (revenue desc, name asc,
      limit 5) joining `customers` (R7)
- [x] `services/reports_service.py`: consumption movements joined to
      `filaments`, grouped by `(filament_type, brand)`, absolute grams + total
      (R8)

## Backend — endpoints

- [x] `api/reports.py`: `GET /api/reports/overview` with `get_current_user`,
      injected service, `ReportsOverviewResponse` (R1, R3–R8, R10)
- [x] `api/reports.py`: query validation — required `date_from`/`date_to`,
      `granularity: Literal["day","month"] = "day"`, `date_from <= date_to`
      else 422 (R2)
- [x] `api/reports.py`: `GET /api/reports/export` — same validation + series,
      CSV via `csv` module, UTF-8 BOM, `date,orders,revenue`,
      `Content-Disposition` filename, 2-decimal revenue (R1, R2, R9)
- [x] `main.py`: register the reports router (R1–R10)
- [x] `api/reports.py` error details are stable strings so frontend/error
      normalizer can surface them (R2, R12)

## Backend — tests (`src/tests/integration/test_reports.py`)

- [x] `tests/factories/history_factory.py`: `OrderStatusHistoryFactory`
      (order_id, from_status, to_status, changed_by_user_id, created_at) (R6, R10)
- [x] `tests/factories/stock_factories.py`: add a consumption-movement helper
      (filament_id, quantity_grams negative, order_id, created_at) (R8, R10)
- [x] `test_reports_requires_auth` — parametrized over overview + export, no
      session → 401 (R1)
- [x] `test_reports_validation` — parametrized: missing date, malformed date,
      `date_from > date_to`, `granularity=week` → 422 on both endpoints (R2)
- [x] `test_overview_kpis` — mixed statuses, budget vs total vs neither,
      cancelled excluded, average ticket, cancellation rate, currency (R3)
- [x] `test_overview_series_day_and_month_zero_filled` — sparse orders,
      parametrized `day`/`month`, zero-filled frame, cancelled excluded,
      partial month bounds (R4)
- [x] `test_overview_breakdowns` — both categories always present, zero-filled
      empty category, present-only statuses in canonical order, cancelled absent
      (R5)
- [x] `test_overview_production_cycle_time` — delivered transitions inside
      range, one pre-range order, no-transition order ignored, avg 1 decimal,
      empty range → 0.0 (R6)
- [x] `test_overview_top_customers` — 6 customers, tie-break by name, limit 5,
      cancelled-only customer absent, empty range → `[]` (R7)
- [x] `test_overview_materials_consumption_only` — consumption grouped by
      type/brand, reversal/adjustment/other-user ignored, total grams, empty
      range → `[]` + 0 (R8)
- [x] `test_export_csv_contract` — status, content type, filename header, BOM +
      header line, one row per overview bucket, values equal (R9)
- [x] `test_reports_tenant_isolation` — second tenant with full data set;
      overview and export contain none of it (R10)

## Frontend — data & chart

- [x] `src/app/api.ts`: `ReportsGranularity`, `ReportsRangeParams`,
      `ReportsOverview` (and nested types), `fetchReportsOverview(params)`,
      `downloadReportsCsv(params)` returning `{ blob, filename }` parsed from
      `Content-Disposition` (R11, R16)
- [x] `src/components/LayerBarChart.tsx`: add optional `metric?: 'orders' |
      'revenue'` (default `orders`) and currency-aware value labels; dashboard
      usage unchanged (R11)

## Frontend — page

- [x] `src/app/dashboard/layout.tsx`: `Reportes` nav item under `General` with
      `QueryStatsIcon` (R11)
- [x] `src/app/dashboard/reports/page.tsx`: `ProtectedRoute` shell, range state
      (default `Últimos 30 días`, `day`), one `useQuery` keyed by
      `['reports-overview', date_from, date_to, granularity]` (R11, R14)
- [x] Range controls: four preset buttons, two inclusive date inputs, `Día/Mes`
      toggle; presets recompute both dates locally (R14)
- [x] KPI row: Ingresos, Pedidos, Ticket promedio, Cancelados — money via
      `range.currency` + `es-AR` (R11)
- [x] Revenue chart using `LayerBarChart` with `metric="revenue"`; category and
      status breakdown panels (`statusLabel`/`statusColor` from
      `utils/order.ts`) (R11)
- [x] Production panel (`Entregados`, `Ciclo promedio`) and top-customers list
      (R11)
- [x] Materials table (`Tipo`, `Marca`, `Gramos`, `Movimientos`) with total
      grams (R11)
- [x] Loading skeleton; error panel with `Reintentar` → `refetch()` (R12)
- [x] Empty state `Sin datos en este rango` when `kpis.orders === 0` and
      `materials.total_grams === 0` (R13)
- [x] Inline `date_from > date_to` message; skip query and export while invalid
      (R15)
- [x] Export button: call `downloadReportsCsv`, create object URL, trigger
      download with server filename, revoke URL, show error on failure (R16)
- [x] Responsive layout from mobile to desktop on the existing theme tokens;
      charts respect reduced motion (R11)

## Frontend — tests (`src/frontend/tests/app/dashboard/reports/page.test.tsx`)

- [x] Happy path: nav item present; one overview call; KPI cells, chart,
      breakdowns, production, top customers, materials table rendered (R11)
- [x] Error path: mocked rejection → error panel; click `Reintentar` → second
      call (R12)
- [x] Empty path: zero KPIs + empty materials → `Sin datos en este rango`, no
      error (R13)
- [x] Preset/custom/granularity changes issue a new request with the expected
      `date_from`/`date_to`/`granularity` and re-render new values (R14)
- [x] Inverted custom range shows inline error and issues no request (R15)
- [x] Export click calls `downloadReportsCsv` with the current range and triggers
      a download; failure shows an error message (R16)

## Verification

- [x] Backend: `pytest tests/ -q` green; reports modules > 70% coverage
      (R1–R10)
- [x] Frontend: `npm test`, `npx tsc --noEmit`, `npm run build` green
      (R11–R16)
- [x] Manual (record in `progress/impl_reports.md`): login → `Reportes`; every
      preset updates KPIs/chart/breakdowns; custom range works; inverted range
      blocks requests; export downloads a CSV with correct filename; mobile
      viewport stacks cleanly; reduced motion renders a static chart
      (R11–R16)

## Revision 2026-11-15 — Financial Progress (R17–R32)

Financial values are computed on read in `reports_service`; this revision has
**no DB schema, column, or migration task**. R1–R16 tasks above remain
unchanged. Each task below is sized at 1–3 hours.

### Backend — models & service

- [x] `schemas/reports.py`: add `FinancialWindow`, `FinancialGrowth`,
      `FinancialReport`, `FinancialPreviousRange`; add `financial` to
      `ReportsOverviewResponse` (Pydantic API models only, no DB schema) (R17,
      R30) — ~1h
- [x] `services/reports_service.py`: `previous_window(date_from, date_to)` —
      calendar-month branch, exact-inclusive-day-count branch (single-day falls
      out); return `previous_range`; pure and granularity-independent (R23) — ~1h
- [x] `services/reports_service.py`: population query — `MIN(printing.created_at)`
      per order, delivered `EXISTS`, non-cancelled `print`, `LEFT JOIN` latest
      budget; returns cohort rows plus budgetless rows (R18, R19, R22) — ~2h
- [x] `services/reports_service.py`: batch-load `budget_parameters` for the user
      (all currencies); resolve electricity/machine parameters exactly like
      `compute_budget_breakdown`; fall back to `CURRENCY_DEFAULTS` without
      writing (R20) — ~1h
- [x] `services/reports_service.py`: call `calculate_breakdown(...)` per cohort
      budget in memory to get `total_before_margin`; no per-row query and no
      `compute_budget_breakdown` call in the request path (R20) — ~2h
- [x] `services/reports_service.py`: revenue/cost assembly with `Decimal`,
      delivery charges `COALESCE(..., 0)`, rounded to 2 decimals; profit and
      margin with 1 decimal and the zero-revenue guard (R20, R21) — ~1h
- [x] `services/reports_service.py`: reuse the R6 delivered count for
      `financial.current.delivered_orders`; query the previous window's delivered
      count; assert equality with `production.delivered_orders` for current
      (R27) — ~1h
- [x] `services/reports_service.py`: `unbudgeted_delivered` from population rows
      without a budget; verify the cohort + unbudgeted invariant (R22) — ~1h
- [x] `services/reports_service.py`: `average_ticket` from `revenue /
      cohort_orders`, expose `cohort_orders`; `0.0` when empty (R26) — ~1h
- [x] `services/reports_service.py`: compute `financial.previous` with the same
      routines; compute growth for only the three metrics with `null` when
      previous is `0` (R24, R25) — ~2h
- [x] `services/reports_service.py`: scope every new query by `orders.user_id`
      and `budgets.user_id`; no other tenant's history, budget, or delivery row
      contributes (R28) — ~1h

### Backend — endpoint

- [x] `api/reports.py`: `GET /api/reports/overview` includes `financial` from the
      service; export endpoint untouched (R17, R30) — ~1h
- [x] `api/reports.py`: keep existing auth/validation; confirm no second
      endpoint and no new query parameters (R17, R23) — ~1h

### Backend — tests (`src/tests/integration/test_reports.py`)

- [x] `tests/factories/history_factory.py`: `OrderStatusHistoryFactory` with
      explicit `created_at` and `to_status` (needed for multiple `printing`
      rows) (R18, R19, R22, R27) — ~1h
- [x] `test_financial_response_is_additive` — R1–R16 fields unchanged,
      `financial` present, export unchanged (R17) — ~1h
- [x] `test_financial_cohort_membership` — delivered print + budget + printing
      in window included; product, cancelled, never-delivered, no-printing, and
      no-budget orders excluded; empty → 0 (R18) — ~1h
- [x] `test_financial_earliest_printing_attribution` — multiple printing rows;
      earliest inside included; earliest outside + later inside excluded;
      `created_at`/`updated_at`/delivery date do not affect attribution (R19) —
      ~1h
- [x] `test_financial_revenue_cost_canonical_breakdown` — multiple budget
      versions, manual filament, error margin, extra costs, post-processing,
      non-null and null delivery charges; 2 decimals; no `orders.total` fallback
      (R20) — ~2h
- [x] `test_financial_cost_parity_with_compute_budget_breakdown` — batched cost
      equals `compute_budget_breakdown(...).total_before_margin` for sample
      budgets (R20) — ~1h
- [x] `test_financial_no_parameter_writes` — a missing `budget_parameters` row
      falls back to currency defaults and no row is inserted; no writes at all
      (R20) — ~1h
- [x] `test_financial_gross_profit_and_margin` — negative profit preserved;
      margin 1 decimal; revenue 0 → margin `0.0` (R21) — ~1h
- [x] `test_financial_unbudgeted_delivered` — cohort minus budget; product and
      out-of-window excluded; `cohort_orders + unbudgeted_delivered` invariant;
      empty → 0 (R22) — ~1h
- [x] `test_financial_previous_window_arithmetic` — parametrized: Oct1–31 →
      Sep1–30 (never Aug31), Sep1–30 → Aug1–31, Nov1–15 → Oct17–31,
      Jul1–Sep28 → Apr2–Jun30, single day, leap February; `day`/`month` produce
      the same previous range (R23) — ~2h
- [x] `test_financial_previous_values_same_rules` — previous cohort/cost/
      delivered/unbudgeted from previous-window rows; empty previous → zeros and
      `0.0` margin; nothing scaled from current (R24) — ~1h
- [x] `test_financial_growth_rule` — positive/negative/zero; previous 0 →
      `null`; both 0 → `null`; current 0 / previous > 0 → `-100.0`; 1 decimal;
      exact key set; no infinity/NaN (R25) — ~1h
- [x] `test_financial_average_ticket_denominator` — revenue / cohort count;
      differs from `kpis.orders` and `delivered_orders`; empty → `0.0`; exposed
      `cohort_orders` (R26) — ~1h
- [x] `test_financial_delivered_vs_cohort_date_bases` — printed current /
      delivered later counts in cohort not delivered; printed earlier / delivered
      current counts in delivered not cohort; current delivered equals
      `production.delivered_orders` (R27) — ~1h
- [x] `test_financial_tenant_isolation` — second tenant with full data in both
      windows; every financial field reflects only the operator; no leakage
      (R28) — ~1h
- [x] `test_financial_currency_nominal` — mixed `budgets.currency` summed
      nominally; `range.currency` unchanged; no FX (R29) — ~1h

### Frontend — data & page

- [x] `src/app/api.ts`: add `FinancialWindow`, `FinancialGrowth`,
      `FinancialReport` and `financial` on `ReportsOverview`; no new fetch
      function and no new query key (R17, R30) — ~1h
- [x] `src/app/dashboard/reports/page.tsx`: add the `Progreso financiero`
      section with `Ingresos`, `Costos`, `Ganancia bruta`, `Margen %`,
      `Ticket promedio`, `Pedidos entregados`, and `Sin presupuesto` from
      `financial.current`; money via `range.currency` + `es-AR` (R30) — ~2h
- [x] Growth badge helper/component: render only on `Ganancia bruta`,
      `Ticket promedio`, and `Pedidos entregados`; `+X.X%` / `-X.X%`; `null` →
      `—`; never render infinity/NaN/null (R31) — ~1h
- [x] Empty financial window (cohort/delivered/unbudgeted all 0):
      `Sin movimientos financieros en este rango`, absolute zeros, `Margen %`
      `0.0%`, badges `—` or `-100.0%` per previous value; the section stays
      visible (R32) — ~1h
- [x] Responsive layout on existing theme tokens; the section stacks from mobile
      to desktop without changing the single-request flow (R30) — ~1h

### Frontend — tests (`src/frontend/tests/app/dashboard/reports/page.test.tsx`)

- [x] Happy path: one overview call renders `Progreso financiero` with every
      absolute value and `Sin presupuesto`; no extra fetch (R30) — ~1h
- [x] Growth badges: exactly the three metrics; positive/negative formatting;
      `null` → `—`; no badge on Ingresos/Costos/Margen/Sin presupuesto; no
      infinity/NaN (R31) — ~1h
- [x] Empty financial window: message, zeros, `0.0%`, `—`; previous > 0 →
      `-100.0%`; section visible and no error state (R32) — ~1h
- [x] Range/granularity change updates the financial section from the next
      response and still issues one overview request per valid range (R30, R14) —
      ~1h

### Verification — Financial Progress revision

- [x] Backend: `pytest tests/ -q` green; reports modules > 70% coverage
      (R17–R29) — ~1h
- [x] Frontend: `npm test`, `npx tsc --noEmit`, `npm run build` green
      (R30–R32) — ~1h
- [x] Manual (record in `progress/impl_reports.md`): open `Reportes`; check the
      financial section, each growth badge, `—` for a zero-previous window, the
      empty financial message, and that changing the range issues no extra
      request (R30–R32) — ~1h
- [x] Confirm `git status` shows no new migration/column/table and no writes in
      the financial path (R17–R32) — ~1h

## Revision 2026-11-17 — Nivo charts & product ranking (R33–R38)

### Backend

- [x] `schemas/reports.py`: add `TopProduct` and `top_products` (R36)
- [x] `services/reports_service.py`: aggregate line items and fixed products by
      revenue, exclude cancelled/out-of-range/other tenants, limit 5 (R36, R37)
- [x] `api/reports.py`: map `top_products` into the response (R36)
- [x] `tests/integration/test_reports.py`: aggregation, ordering, cancellation,
      out-of-range, and tenant coverage (R36, R37)

### Frontend

- [x] `app/api.ts`: add `ReportsTopProduct` and `top_products` (R36)
- [x] `components/reports/RevenueChart.tsx`: metric/type/cumulative/compare
      controls, Nivo line/bar, >31-bucket line default, previous-period query
      only when enabled (R33)
- [x] `components/reports/StatusDonut.tsx`: donut + textual status list (R34)
- [x] `components/reports/MaterialsBar.tsx`: top-10 horizontal grams chart (R35)
- [x] `components/reports/TopProductsBar.tsx`: horizontal revenue chart (R36)
- [x] `app/dashboard/reports/page.tsx`: wire charts, keep tables/lists and the
      single-request default flow (R33–R38)
- [x] `tests/app/dashboard/reports/page.test.tsx`: mock `top_products`; existing
      report assertions stay green (R11, R13, R38)

## Revision 2026-11-17 — Filament treemap & product podium (R39–R40)

### Frontend

- [x] Add `@nivo/treemap` and `components/reports/FilamentsTreemap.tsx`; top-10
      grams treemap, theme-aware tile colors, tooltip with movements (R39)
- [x] Replace `MaterialsBar` with the treemap; rename the card to `Filamentos`
      while keeping total grams and the detail table (R39)
- [x] Add `components/reports/TopProductsPodium.tsx`; ranks 1–3 podium with
      revenue-height steps, ranks 4–5 compact list, single-item centering (R40)
- [x] Wire the podium into `app/dashboard/reports/page.tsx` (R40)
- [x] `page.test.tsx`: assert treemap + podium, rank placement, remaining list,
      and the `Filamentos` heading (R39–R40)
