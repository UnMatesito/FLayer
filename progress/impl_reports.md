# Implementation Report — reports

**Feature:** `reports` (including Financial Progress R17–R32, Nivo Charts & Top Products R33–R38, Filament Treemap & Podium R39–R40)
**Status:** Implemented and verified; pending review/approval.

## Files Modified / Created

### Backend (NEW)
- `src/backend/schemas/reports.py` (Pydantic models for range, KPIs, series, breakdowns, production, top customers, materials, top products, and financial block)
- `src/backend/services/reporting.py` (Shared `latest_budget_subquery` and `final_value`)
- `src/backend/services/reports_service.py` (`build_overview`, `_financial_window`, `previous_window`, `growth_pct`, top products aggregation)
- `src/backend/api/reports.py` (`GET /api/reports/overview`, `GET /api/reports/export`)
- `src/tests/integration/test_reports.py` (Comprehensive integration test suite covering R1–R37)

### Backend (CHANGED)
- `src/backend/main.py` (Registered reports router)
- `src/backend/services/dashboard_service.py` (Refactored to import shared reporting primitives)
- `src/tests/factories/stock_factories.py` (Consumption movement helper)

### Frontend (NEW)
- `src/frontend/src/app/dashboard/reports/page.tsx` (Full reports analytics dashboard with range presets, date inputs, granularity toggle, KPI row, revenue chart with metric/type/cumulative/compare controls, category/status breakdowns, production panel, top customers, Filaments treemap with detail table, Top Products podium, and Financial Progress section)
- `src/frontend/src/components/reports/FilamentsTreemap.tsx` (Nivo ResponsiveTreeMap visualization for top 10 filaments by grams with responsive height, theme-aware palette, and grams/movements tooltip)
- `src/frontend/src/components/reports/TopProductsPodium.tsx` (Podium visualization for ranks 1–3 with revenue-scaled step heights, rank badge, currency formatting, units, compact list for ranks 4–5, and centered single-product display without ghost slots)
- `src/frontend/src/components/reports/RevenueChart.tsx` (Nivo responsive line/bar revenue chart with metric, series type, cumulative running totals, and previous-period comparison)
- `src/frontend/src/components/reports/StatusDonut.tsx` (Nivo responsive donut chart for order statuses)
- `src/frontend/src/components/reports/chartColors.ts` (Color interpolation and readable contrast utilities)
- `src/frontend/src/components/reports/nivoTheme.ts` (Theme token bridge for Nivo charts)
- `src/frontend/tests/app/dashboard/reports/page.test.tsx` (Component test suite covering R11–R16, R30–R33, R39–R40)

### Frontend (CHANGED)
- `src/frontend/src/app/api.ts` (Added report types, `ReportsTopProduct`, `fetchReportsOverview`, and `downloadReportsCsv`)
- `src/frontend/src/app/dashboard/layout.tsx` (Added `Reportes` nav item with `QueryStatsIcon`)
- `src/frontend/src/components/LayerBarChart.tsx` (Added optional `metric` prop for orders vs revenue)

---

## Traceability (R1–R40)

| Requirement | Test Name / Verification |
|---|---|
| R1 | `test_reports_requires_auth` |
| R2 | `test_reports_validation`, inline inverted-range validation in frontend test |
| R3 | `test_overview_kpis` |
| R4 | `test_overview_series_day_and_month_zero_filled` |
| R5 | `test_overview_breakdowns` |
| R6 | `test_overview_production_cycle_time` |
| R7 | `test_overview_top_customers`, refactored dashboard service |
| R8 | `test_overview_materials_consumption_only` |
| R9 | `test_export_csv_contract` |
| R10 | `test_reports_tenant_isolation` |
| R11 | Frontend happy path test (`R11 renders the nav item...`) |
| R12 | Frontend error path test (`R12 shows an error state...`) |
| R13 | Frontend empty path test (`R13 renders an explicit empty state...`) |
| R14 | Frontend preset/custom/granularity change test (`R14 drives a new request...`) |
| R15 | Frontend inverted range validation test (`R15 rejects an inverted range...`) |
| R16 | Frontend CSV export download test (`R16 downloads the CSV...`) |
| R17 | `test_financial_response_is_additive` |
| R18 | `test_financial_cohort_membership` |
| R19 | `test_financial_earliest_printing_attribution` |
| R20 | `test_financial_revenue_cost_canonical_breakdown`, `test_financial_cost_parity_with_compute_budget_breakdown`, `test_financial_no_parameter_writes` |
| R21 | `test_financial_gross_profit_and_margin` |
| R22 | `test_financial_unbudgeted_delivered` |
| R23 | `test_financial_previous_window_arithmetic` |
| R24 | `test_financial_previous_values_same_rules` |
| R25 | `test_financial_growth_rule` |
| R26 | `test_financial_average_ticket_denominator` |
| R27 | `test_financial_delivered_vs_cohort_date_bases` |
| R28 | `test_financial_tenant_isolation` |
| R29 | `test_financial_currency_nominal` |
| R30 | Frontend financial section happy path & range update tests (`R30/R31`, `R30/R32`) |
| R31 | Frontend growth badge tests (`R31 renders financial values and growth badges`, `null` → `—`, no NaN/Infinity) |
| R32 | Frontend empty financial window tests |
| R33 | Frontend revenue controls test (`R33 toggles revenue controls and loads the previous period on demand`) |
| R34 | Frontend status donut integration in overview |
| R35 | Frontend materials consumption visualization |
| R36 | Backend `test_overview_top_products`, schema `TopProduct` |
| R37 | Backend `test_top_products_cancelled_orders_excluded`, tenant isolation |
| R38 | Dom fallback tables/lists preserved across charts |
| R39 | Frontend treemap test (`R39 renders the filament treemap and top-products podium`) |
| R40 | Frontend podium test (`R40 renders a single product podium centered without empty podium slots`) |

---

## Verification Results

- **Backend:** `poetry run pytest tests/ -q` → **319 tests passed** in 9.11s. Reports service/api coverage > 70%.
- **Frontend:** `npm test -- reports` → **14 tests passed**. `npx tsc --noEmit` clean. `npm run build` compiled successfully.
  *Note:* One pre-existing unrelated failure in `src/frontend/src/app/page.test.tsx` (`R20 hero`) remains and is untouched.
- **Database Schema:** Zero schema changes (no new columns, tables, migrations, or persisted aggregates). All financial and analytical computations are computed at read time in `reports_service`.

## Deviations & Limitations
- Nominal mixed currency aggregation (`users.currency` label, no FX conversion) as per design specification.
- Retrospective financial cohorts (delivered orders filter uses "ever delivered as of read time").

## Reviewer verdict
APPROVED — (re-reviewed with R33–R40 revisions completed and verified).
