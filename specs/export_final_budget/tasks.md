# Tasks — export_final_budget

## Backend

- [x] Add nullable `orders.quote_notes` via an Alembic migration, expose it in order details, and add tenant-scoped `PATCH /api/orders/{order_id}/quote-notes` with trim, clear, and length validation (R16, R17)
- [x] Add nullable `orders.payment_agreement` via migration, expose it in order details, and add tenant-scoped `PATCH /api/orders/{order_id}/payment-agreement`; trim surrounding whitespace, preserve interior line breaks, clear blank/null, and reject over 1,000 characters (R20)
- [x] Add `reportlab` runtime dependency and `pypdf` dev dependency; Poetry dependency resolution and installation succeeded (R1)
- [x] Define reportlab styles using only the built-in `Helvetica` / `Helvetica-Bold` fonts (R13)
- [x] Create the tenant-scoped export view-model with category/status gates, latest budget selection, item validation, stored order/customer/business data, and shared payment summary (R1, R3, R4, R5, R12, R13, R14, R15, R18, R19)
- [x] Add `resolve_accent(primary_color: str | None) -> str` with the `#E66B2E` fallback and pass the resolved accent to the renderer (R14)
- [x] Implement the Platypus PDF layout, logo, client block, category-aware product table/print receipt, totals, notes, and payment agreement; omit tax, validity, and signature (R1, R13, R14, R15, R18, R19)
- [x] Render `customers.phone` only when present; omit blank phone and `None`/`null` output (R12)
- [x] Implement product line items and fixed-product fallback, product-empty rejection, and per-line/grand totals (R13, R15)
- [x] Implement print service/delivery receipt blocks without quantity multiplication and latest-budget final total (R4, R13, R15)
- [x] Exclude budget cost components from product PDFs, exclude the multiplier/manual price from print PDFs, and omit the budget number for product orders without a budget (R13, R22–R24)
- [x] Implement the currency formatter, using latest-budget currency for print and payment-summary currency for product (R1, R13, R14)
- [x] Add the R11 filename slug and filename builder, including budgetless product `v1` (R11)
- [x] Add the authenticated PDF export route, PDF response headers, and `format=pdf` validation (R1, R2, R6, R11)
- [x] Implement tenant-scoped 404, category/status 409, print missing-budget 404, and read-only export behavior (R3, R4, R5, R10, R15)

## Backend tests (`src/tests/integration/test_budget.py` or `test_budget_export.py`)

- [x] `test_quote_notes_saved_trimmed_and_cleared`: save multiline notes, assert the round-trip, and clear with blank or null (R16)
- [x] Quote-notes invalid length and foreign-order behavior return 422/404 (R17)
- [x] Existing export notes follow the total, preserve line breaks, and omit internal notes; print-only restriction is tracked in the revision tasks below (R18)
- [x] Existing export tests covered agreement and payment scenarios before the 2026-12-07 removal of payment progress from PDFs (R19)
- [x] Payment-agreement trim/clear, newline preservation, and overlength validation (R20)
- [x] `test_export_product_requires_items`: empty product order rejects; line items and fixed product export (R13)
- [x] Saved product payment currency is used even when profile currency differs (R13)
- [x] Latest print budget exports as PDF with the exact header and latest ARS/USD totals (`test_export_print_latest_budget_and_filename`, `test_export_latest_print_budget_formats_usd`) (R1)
- [x] `test_export_filename_contract`: accented names, punctuation, blank fallbacks, exact header (R11)
- [x] Customer name/email and optional `customers.phone` render; blank phone omits the line and `None`/`null` (R12)
- [x] PDF sections, business identity, budget number/date, client, item row, total, and omitted internal labels are asserted (R13)
- [x] Product table headings, both line totals, and grand total are asserted with two line items (R13, R15)
- [x] `test_export_product_fixed_product_fallback`: product order with `fixed_product_id`, no line items, and stored total exports without a budget (R13, R15)
- [x] Budgetless product exports as `v1` and omits the budget number (R4, R11, R13)
- [x] Existing print service/delivery, final price, and absence of quantity multiplication are asserted; receipt layout is tracked below (R13, R15)
- [x] Mismatched `work_type` and category/status matrix assert the category selects the variant (R15)
- [x] `test_resolve_accent`: valid colors are normalized and invalid/null values use the default (R14)
- [x] Custom accent, white band text, and stable dark table-header color are asserted in the decompressed PDF content stream; accent fallback is covered by `test_resolve_accent` (R14)
- [x] `test_export_final_budget_unauthenticated`: no credentials → 401 (R2)
- [x] `test_export_final_budget_foreign_tenant_404`: other tenant's order → 404 (R3)
- [x] Print without a budget returns the pinned 404 while budgetless product exports; category/status matrix covers allowed and rejected states (R4, R5)
- [x] `test_export_final_budget_invalid_format_422`: `?format=csv` → 422, no PDF (R6)
- [x] Snapshot order status, budget price/update timestamp, and budget count before/after export (R10)

## Frontend

- [x] Add multiline `Notas para el cliente` editor with save, clear, error feedback, and detail cache update (R16, R17)
- [x] Add multiline `Condiciones de pago` editor with save, clear, error feedback, and order-specific loading (R20)
- [x] Add `downloadBudgetPdf(orderId)` with credentials, response errors, and header filename fallback (R8)
- [x] Gate export controls on `order.order_category` and the category-specific status/budget requirement (R7, R15)
- [x] Download the returned blob using the response filename and revoke the object URL (R8)
- [x] Show an MUI error alert and avoid download on export failure (R9)

## Frontend tests (`src/frontend/tests/app/dashboard/orders/[id]/page.test.tsx`)

- [x] Notes editor loads, saves, clears, and reports save errors; distinct values load on successive order-detail renders (R16, R17)
- [x] Agreement editor loads order-specific values, saves, clears, and reports save errors (R20)
- [x] `test_export_button_visibility`: tests product and print cases with category differing from work type (R7, R15)
- [x] `test_export_button_downloads_pdf`: verifies blob flow and returned filename is used by anchor (R8, R11)
- [x] `test_export_button_shows_error_on_failure`: verifies the error renders without anchor download (R9)

## Verification

- [x] On one print (`quoting`) order, save additional notes and a distinct payment agreement, enter a partial amount paid, and export the PDF. Confirm total, notes, and agreement, with no paid amount or `Pagado`/`Pendiente` percentages. On one product (`new`) order, confirm the notes editor/block is absent while the agreement and export work. Repeat with blank notes/agreement and zero/fully paid values; neither PDF shows payment progress (R16–R21) **Closed by owner acceptance on 2026-12-07.**
- [x] Run and pass the full backend and frontend suites (R1–R20); focused tests, Ruff, TypeScript, and production build are recorded in the implementation log
- [x] Manual `product`: open a `product` order, click `Exportar PDF` (with and without a budget), open the file, and confirm the `Descripción | Cantidad | Precio unitario | Total` table, per-line `quantity × unit_price`, and grand total = `orders.total`; confirm no multiplication in the `print` variant (R1, R7, R8, R13, R15) **Closed by owner acceptance on 2026-12-07.**
- [x] Manual `print`: open a `print` order in `quoting` with itemized filament and a newer budget version, save multiline additional notes and a payment agreement, click `Exportar PDF`, and confirm the `PRESUPUESTO` band, business/client identity, latest version/date, full posted description, stacked service/delivery details, each filament cost, operating and postproduction groups, separate budget/additional notes, agreement, and total equals the latest budget price plus any displayed delivery charge. Confirm no four-column print grid, no `Pagado`/`Pendiente`, and profile brand color (R1, R8, R12–R25) **Closed by owner acceptance on 2026-12-07.**
- [x] Record the R→test traceability map and manual verification status in `progress/impl_export_final_budget.md` (R1–R20)

## Print receipt and notes revision (requested 2026-12-07)

- [x] Replace the print PDF item grid with order details and a serrated `Presupuesto del pedido` receipt, preserving the full multiline posted `orders.description`, service and delivery labels, aggregated costs, and the latest budget price plus delivery when recorded; preserve the product table (R13, R15)
- [x] Gate `PATCH /api/orders/{order_id}/quote-notes` to print orders; return 409 without mutation for an owned product order while preserving 404/422 behavior (R16, R17)
- [x] Restrict the `Notas adicionales` PDF block to print orders, preserve multiline literal text, and omit legacy product notes plus internal notes (R18)
- [x] Show the multiline `Notas adicionales` editor on print details only; keep save, clear, and error feedback and leave product export/payment controls available (R21)
- [x] Add focused backend PDF extraction and content-stream tests for the print receipt, full multiline posted description, visible extra costs counted once, absence of grid/private calculations, and unchanged product table (R13–R15)
- [x] Add backend validation tests for product-notes 409 with unchanged storage, and print PDF notes present/blank versus product legacy notes omitted (R16–R18)
- [x] Add frontend order-detail tests for print-only notes editor and unchanged product export/payment controls (R21)
- [x] Remove paid amount and `Pagado`/`Pendiente` percentage rendering from both PDF variants while retaining nonblank saved payment agreements (R19)
- [x] Add PDF text extraction tests for both variants proving zero/partial/full/unavailable payment progress never appears, and agreement presence/absence follows saved text (R19)
- [x] Re-run affected backend/frontend suites, TypeScript and build; update `progress/impl_export_final_budget.md` with R13–R21 traceability and verification evidence (R13–R21)

## Print cost breakdown and budget notes revision (requested 2026-12-07)

- [x] Extend the print export view-model from the latest budget with saved filament items/manual mode, `budget.notes`, and canonical `compute_budget_breakdown` results; keep product behavior unchanged (R22–R25)
- [x] Render itemized filament costs and total, or one manual filament row and total; handle empty lists, zero manual cost, optional grams, and stale rows (R22, R23)
- [x] Render operating and postproduction totals without individual components, and include recorded delivery in `TOTAL` (R24)
- [x] Render latest budget notes and order additional notes as separate multiline print-only blocks, omitting each blank block independently (R25)
- [x] Add backend PDF extraction tests for itemized/manual/zero filament, latest-version selection, operating and postproduction sums, formatting, no double-counted Insumos, manual price/margin final total, budget notes, and unchanged product export (R22–R25)
- [x] Add a currency-mismatch regression: saved payment currency differs from latest print budget currency; all print costs and `TOTAL` show budget currency, while product export retains payment-summary precedence (R13, R24)
- [x] Verify print PDFs manually in the running app for itemized and manual filament budgets and both note types (R22–R25) **Closed by owner acceptance on 2026-12-07.**
- [x] Run affected backend/frontend tests and record R22–R25 traceability in `progress/impl_export_final_budget.md` (R22–R25)
