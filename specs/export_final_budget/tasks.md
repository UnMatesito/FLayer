# Tasks — export_final_budget

## Backend

- [ ] Add nullable `orders.quote_notes` via an Alembic migration, expose it in order details, and add tenant-scoped `PATCH /api/orders/{order_id}/quote-notes` with trim, clear, and length validation (R16, R17)
- [ ] Add `reportlab` runtime dependency (`poetry add reportlab`) and `pypdf` dev dependency (`poetry add --group dev pypdf`); confirm `poetry install` succeeds (R1)
- [ ] Define reportlab styles using only the built-in `Helvetica` / `Helvetica-Bold` fonts (no font files, no registration, no license assets): `Helvetica` for body/labels, `Helvetica-Bold` for headings, emphasis, and totals (R13)
- [ ] Create `src/backend/services/budget_export_service.py` with `build_budget_export_data(db, order_id, user_id)` that loads the tenant-scoped order, applies the category status gate (`product`: `quoting`/`printing`/`ready`/`delivered`/`closed`; `print`: `printing`/`ready`/`delivered`/`closed`), loads the latest budget (required for `print`, optional for `product`), and builds the view-model from stored inputs and the shared payment summary, including `user.business_name or user.name`, `user.email`, `user.logo_path`, `user.primary_color`, `user.currency`, `customer.name`, `customer.email`, `customer.phone` (the client's contact phone from `customers.phone`), `order.order_category`, `order.line_items`, `order.fixed_product_id`, `order.total`, `order.description`, `order.created_at`, `order.quote_notes`, the derived payment percentage and currency, and the optional budget fields (R1, R3, R4, R5, R12, R13, R14, R15, R18, R19)
- [ ] Add `resolve_accent(primary_color: str | None) -> str`: return `primary_color.upper()` when it matches `^#[0-9A-Fa-f]{6}$`, else the Flayer brand orange `#E66B2E` (matching the email service default); resolve it once from the authenticated owner's `users.primary_color` and pass it to the renderer (R14)
- [ ] Implement `render_budget_pdf(data) -> bytes` with reportlab Platypus: A4/18 mm margins, neutral palette constants (DARK `#1F1F1F`, zebra `#F5F5F5`, grid `#D9D9D9`, muted `#555555`), `accent` `PRESUPUESTO` band with white band text, accent info-block labels, logo top-left when `logo_path` is an existing PNG/JPEG, two-column info block, client block, variant-aware items table and totals, followed by the customer notes and payment terms (R1, R13, R14, R15, R18, R19)
- [ ] Implement the client block: `Cliente:` label, customer name prominent, customer email, and the **client contact phone (`customers.phone`)** rendered as `Teléfono: <phone>` only when non-null/non-blank; omit the phone line (never print `None`/`null`) otherwise; never use the authenticated user/business phone (R12)
- [ ] Implement the `product` variant item rows from `orders.line_items` (`name`, `quantity`, `unit_price`, line total = `quantity × unit_price`), with the single `fixed_product_id` fallback (`line_items = None`: one row, quantity `1`, unit price = `orders.total`); grand total = `Σ line totals` = `orders.total`; columns `Descripción | Cantidad | Precio unitario | Total` (R13, R15)
- [ ] Implement the `print` variant item rows from `orders.description` with columns `Descripción | Precio` and **no** per-line multiplication; grand total = latest `budgets.final_price`; a missing budget is a `404` (R4, R13, R15)
- [ ] Exclude all internal cost/margin components in both variants and omit `Presupuesto N°` for a product order with no budget, using `order.created_at` for the date (R13)
- [ ] Implement the currency formatter: ARS → `"$ " + f"{amount:,.0f}".replace(",", ".")`, other currencies → `f"{currency} {amount:,.2f}"`; render the final total in `accent` bold and use the shared payment summary currency (R1, R13, R14)
- [ ] Add filename slug helper implementing R11 and apply it to both the business and customer names (`Flayer` and `Cliente` fallbacks), plus a `budget_pdf_filename(business_name, customer_name, version)` builder returning `Presupuesto_{slug(B)}_{slug(N)}_v{version}.pdf`; use `version = 1` for a product order with no budget (R11)
- [ ] Add `GET /api/orders/{order_id}/budget/export` in `src/backend/api/budget.py` with `get_current_user`, `format: Literal["pdf"] = Query("pdf", alias="format")`, and `Response(media_type="application/pdf")` + `Content-Disposition: attachment; filename="{budget_pdf_filename(business_name, customer.name, version)}"` where `version = budget.version` if a budget exists else `1` (R1, R2, R6, R11)
- [ ] Wire the 404 order / category-specific 409 branches, plus 404 no-budget **only for `print`**, with the pinned detail strings; ensure no commit or mutation (R3, R4, R5, R10, R15)

## Backend tests (`src/tests/integration/test_budget.py` or `test_budget_export.py`)

- [ ] `test_quote_notes_saved_trimmed_and_cleared`: save multiline notes, assert the round-trip, and clear with blank or null (R16)
- [ ] `test_quote_notes_write_rejects_invalid_length_and_foreign_order`: assert 422 for long text on an owned order and 404 for a foreign order, with neither attempt changing notes (R17)
- [ ] `test_export_customer_notes`: assert public notes follow the total in both variants, special characters and newlines survive, blank notes omit the block, and internal notes are absent (R18)
- [ ] `test_export_payment_terms`: assert the payment terms follow the total and any notes for both variants with zero paid, partial payment, and closed 100%. Cover a revised print total with the same paid amount and the unavailable product percentage fallback (R19)
- [ ] `test_export_product_currency_after_profile_change`: export a budgetless product order with a saved payment currency after the owner changes their profile currency. Assert that the product amounts use the saved currency (R13)
- [ ] `test_export_final_budget_pdf`: two budget versions, order `printing`; assert 200, `application/pdf`, exact `Content-Disposition`, `%PDF-` magic, and pypdf text contains customer, business name, `v2`, and `$ 21.855` for ARS; repeat for USD (`USD 21,855.00`) (R1)
- [ ] `test_export_filename_contract`: parametrize business and customer names and versions with R11 examples, covering accented names, punctuation, and blank fallbacks; assert the exact `Content-Disposition` header (R11)
- [ ] `test_export_final_budget_client_contact`: pypdf text contains customer name, email, and the client contact phone (`customers.phone`) when set (asserting the value comes from the order's customer, not the authenticated user); parametrize phone `None`/blank and assert no phone line and no literal `None`/`null` (R12)
- [ ] `test_export_final_budget_required_sections`: pypdf text contains `PRESUPUESTO`, business name + email, budget number + date, `Cliente:` + customer name, at least one item row, and the final total; assert internal cost/margin labels are absent (R13)
- [ ] `test_export_product_variant_totals`: `order_category = 'product'` with two `line_items`; assert columns `Descripción | Cantidad | Precio unitario | Total`, each line `quantity × unit_price`, and grand total = `Σ` = `orders.total` (R13, R15)
- [ ] `test_export_product_fixed_product_fallback`: product order with `fixed_product_id`, `line_items = None`, `total = 5000`; assert a single row with quantity `1` and price/total `5000`, no budget required (R13, R15)
- [ ] `test_export_product_no_budget`: product order with `line_items`, no budget → 200; filename uses `v1`; no `Presupuesto N°` rendered (R4, R11, R13)
- [ ] `test_export_print_variant_no_subtotal`: `order_category = 'print'` with a budget; assert columns `Descripción | Precio` (no `Cantidad`/no multiplication), the service line from `orders.description`, and the total = `budgets.final_price` (R13, R15)
- [ ] `test_export_variant_selected_by_order_category`: identical data, one `product` and one `print` order; assert distinct columns/totals and that no query parameter selects the variant (R15)
- [ ] `test_resolve_accent`: parametrize `#e4572e` → `#E4572E`, `#7C3AED` → `#7C3AED`, `None`/blank/`red`/`#12345`/`#GGGGGG` → `#E66B2E` (R14)
- [ ] `test_export_final_budget_custom_accent`: owner with `primary_color = #7C3AED`; assert the PDF content stream contains the resolved accent `rg`/`RG` fill operator (`0.486 0.227 0.929`), band text is white, and the table header stays DARK `#1F1F1F`; parametrize null/invalid → `0.902 0.420 0.180` (`#E66B2E`) (R14)
- [ ] `test_export_final_budget_unauthenticated`: no cookie → 401, empty body (R2)
- [ ] `test_export_final_budget_foreign_tenant_404`: other user's order → 404, body has no order/customer/budget data (R3)
- [ ] `test_export_final_budget_no_budget_404`: `print` order in an exportable status without a budget → 404 `No budget found for this order`; a product order with no budget still returns 200 (R4)
- [ ] `test_export_final_budget_non_final_status_409`: `print` in `quoting`/`new`/`cancelled` and `product` in `new`/`cancelled` → 409, no PDF; `product` in `quoting` → 200 (R5)
- [ ] `test_export_final_budget_invalid_format_422`: `?format=csv` → 422, no PDF (R6)
- [ ] `test_export_final_budget_is_read_only`: snapshot `orders.status`, `budgets.final_price`, `budgets.updated_at`, and budget count; export; assert unchanged (R10)

## Frontend

- [ ] Add multiline `Notas para el cliente` editor to the authenticated order details with save, clear, and error feedback, backed by the quote-notes endpoint and detail cache (R16, R17)
- [ ] Add `downloadBudgetPdf(orderId)` to `src/frontend/src/app/api.ts` (credentials, `errorFromResponse`, `Content-Disposition` filename with fallback) (R8)
- [ ] In `src/frontend/src/app/dashboard/orders/[id]/page.tsx`, gate on `order.order_category` (not `work_type`): `print` → button in the `Presupuesto` header when a budget exists and status ∈ `{printing, ready, delivered, closed}`; `product` → button in the `Pedido` header when status ∈ `{quoting, printing, ready, delivered, closed}` (budget optional) (R7, R15)
- [ ] Implement the click handler: fetch blob, `URL.createObjectURL`, anchor download with returned filename, `URL.revokeObjectURL` (R8)
- [ ] Add local export-error state and render an MUI `Alert severity="error"` on failure without triggering a download (R9)

## Frontend tests (`src/frontend/tests/app/dashboard/orders/[id]/page.test.tsx`)

- [ ] `test_quote_notes_load_save_and_clear`: check saved notes populate the input, saving persists edits, clear sends an empty value, and a failure shows feedback (R16, R17)
- [ ] `test_export_button_visibility`: `print` → visible only with a budget and status ∈ `{printing, ready, delivered, closed}`, absent in `quoting`/`new`/`cancelled` and with no budget; `product` → visible in `{quoting, printing, ready, delivered, closed}` even without a budget, absent in `new`/`cancelled`; assert gating uses `order_category`, not `work_type` (R7, R15)
- [ ] `test_export_button_downloads_pdf`: mock the export request returning `Content-Disposition: attachment; filename="Presupuesto_MateDesigns_Juan_Perez_v2.pdf"`, click the button, assert the URL/fetch call and that the anchor download uses exactly `Presupuesto_MateDesigns_Juan_Perez_v2.pdf` (R8, R11)
- [ ] `test_export_button_shows_error_on_failure`: mock a failed request, click, assert the error message renders and no anchor download occurs (R9)

## Verification

- [ ] On one product and one print order, save customer notes, enter a partial amount paid, and export the PDF. Confirm the total, notes, and paid/pending percentages appear in that order below the items. Repeat with blank notes and a closed order at 100% (R16, R18, R19)
- [ ] Run `poetry run pytest tests/ -v` and `pnpm test` (or `npm test`) in `src/frontend`; confirm all new tests pass and ruff is clean (R1–R19)
- [ ] Manual `product`: open a `product` order, click `Exportar PDF` (with and without a budget), open the file, and confirm the `Descripción | Cantidad | Precio unitario | Total` table, per-line `quantity × unit_price`, and grand total = `orders.total`; confirm no multiplication in the `print` variant (R1, R7, R8, R13, R15)
- [ ] Manual `print`: open a `print` order with a budget, click `Exportar PDF`, and confirm the `PRESUPUESTO` band, business name/email, budget number/date, client name/email/optional client contact phone (`customers.phone`), `Descripción | Precio` service line, and total = `budgets.final_price`; confirm the band/labels/total use the profile's brand color and fall back to the Flayer orange `#E66B2E` when unset (R1, R8, R12, R13, R14, R15)
- [ ] Record the R→test traceability map and manual verification in `progress/impl_export_final_budget.md` (R1–R19)
