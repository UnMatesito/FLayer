# Implementation — export_final_budget

**Status:** Implementation and reviewer-requested automated assertions are
complete. Independent review is pending. Manual browser verification is blocked
by the lack of browser-control tools in this session.

## Implemented

- Added nullable `quote_notes` and `payment_agreement` order fields in migration
  030, detail responses, and tenant-scoped update endpoints with trimming,
  clearing, and length validation.
- Added authenticated PDF export with tenant/category/status/budget gates,
  product and print variants, R11 filename sanitization, shared payment
  summary, business accent color handling, logo rendering, and customer-facing
  notes/payment conditions.
- Added product export without a budget, fixed-product fallback, and rejection
  when no products are present.
- Added order-detail editors and category/status-gated Exportar PDF controls,
  filename-preserving blob download, and error feedback.
- The R18 regression exposed whitespace-only stored text rendering a heading;
  the export view-model now treats whitespace-only notes/agreements as absent.

## Files modified

- `src/alembic/versions/030_order_export_text.py`
- `src/backend/api/budget.py`
- `src/backend/api/order_status.py`
- `src/backend/models/order.py`
- `src/backend/schemas/order.py`
- `src/backend/services/budget_export_service.py`
- `src/pyproject.toml`, `src/poetry.lock`
- `src/tests/integration/test_budget_export.py`
- `src/frontend/src/app/api.ts`
- `src/frontend/src/app/dashboard/orders/[id]/page.tsx`
- `src/frontend/tests/app/dashboard/orders/[id]/page.test.tsx`
- `src/frontend/tests/app/dashboard/dashboard-enhancement.test.tsx`
- `specs/export_final_budget/tasks.md`

## R1–R25 traceability

| Requirement | Tests |
|---|---|
| R1 | `test_export_print_latest_budget_and_filename`; `test_export_latest_print_budget_formats_usd` |
| R2 | `test_export_gates_status_auth_and_format` |
| R3 | `test_export_hides_blank_phone_and_foreign_order` |
| R4 | `test_export_status_and_budget_matrix`; `test_export_product_without_budget_and_rejects_empty` |
| R5 | `test_export_status_and_budget_matrix`; `test_export_gates_status_auth_and_format` |
| R6 | `test_export_gates_status_auth_and_format` |
| R7 | Frontend `shows export according to category and status` |
| R8 | Frontend `downloads the server filename and shows an error without downloading on failure` |
| R9 | Frontend `downloads the server filename and shows an error without downloading on failure` |
| R10 | `test_export_read_only_preserves_order_budget_and_count` |
| R11 | `test_filename_slug_contract`; `test_export_print_latest_budget_and_filename`; `test_export_latest_print_budget_formats_usd` |
| R12 | `test_export_print_latest_budget_and_filename`; `test_export_hides_blank_phone_and_foreign_order` |
| R13 | `test_export_print_receipt_preserves_posted_description`; `test_export_print_latest_budget_and_filename`; `test_export_latest_print_budget_formats_usd`; `test_export_product_without_budget_and_rejects_empty`; `test_export_product_fixed_product_fallback`; `test_export_status_and_budget_matrix` |
| R14 | `test_export_print_latest_budget_and_filename` asserts accent and white band-text operators in the decompressed PDF stream; `test_resolve_accent` checks normalization/fallback |
| R15 | `test_export_status_and_budget_matrix` asserts product table versus print receipt with intentionally mismatched `work_type`; `test_export_print_receipt_preserves_posted_description` checks the receipt body |
| R16 | `test_quote_notes_saved_trimmed_and_cleared`; `test_export_notes_and_payment_agreement_are_public_order_text`; frontend editor test below |
| R17 | `test_quote_text_rejects_long_and_foreign_updates`; frontend editor error test below |
| R18 | `test_export_notes_and_payment_agreement_are_public_order_text`; `test_export_blank_notes_are_omitted_for_both_categories` |
| R19 | `test_export_omits_payment_progress_but_keeps_agreement` covers zero, partial, and full payments for both variants; `test_export_omits_unavailable_payment_progress_but_keeps_agreement` covers unavailable progress; `test_export_blank_notes_are_omitted_for_both_categories` covers blank agreements |
| R20 | `test_payment_agreement_saved_trimmed_and_cleared`; `test_quote_text_rejects_long_and_foreign_updates`; frontend editor test below |
| R21 | Frontend `shows additional notes only for print orders while product payment and export remain available` |
| R22 | `test_export_print_itemized_costs_use_latest_budget_currency_and_saved_total`; `test_export_print_empty_filaments_and_independent_notes` |
| R23 | `test_export_print_manual_filament_ignores_stale_items` (zero and positive manual amounts, optional grams, stale rows suppressed) |
| R24 | `test_export_print_itemized_costs_use_latest_budget_currency_and_saved_total` (canonical operating components, sums, postproduction, currency mismatch, saved final total); `test_export_notes_and_payment_agreement_are_public_order_text` (product cost-group omission) |
| R25 | `test_export_print_itemized_costs_use_latest_budget_currency_and_saved_total` (latest notes and note/body page placement); `test_export_print_empty_filaments_and_independent_notes` (independent blank blocks); `test_export_notes_and_payment_agreement_are_public_order_text` (product omission) |

Frontend editor evidence is in `loads each order text value and reports save
errors for both editors` and `saves and clears order-specific notes and payment
agreement` in `src/frontend/tests/app/dashboard/orders/[id]/page.test.tsx`.

## Verification

- Full backend suite: **431 passed**, 91% overall coverage (before the last
  expansion of the existing R18 test to exercise both variants). The final
  focused export suite after that expansion passed **25/25**; changed-file
  Ruff passed.
- Focused order-detail frontend suite: **24/24 passed**.
- Full frontend suite: **163 passed, 4 failed**. Failures:
  - `HomePage > R20 shows the nozzle and the extruded line from the shared
    print mark`: the selector at `tests/app/page.test.tsx:31` returned `null`.
  - `OrderForm > warns if the link expires during a JSON order`: 5-second test
    timeout.
  - `OrderForm > warns if the link expires during a multipart order`:
    5-second test timeout.
  - `OrderForm > uses multipart only for selected uploads and keeps fields
    after an error`: expected the `Nombre` textbox but the invalid-link warning
    rendered instead.
  A filtered rerun of those three OrderForm tests passed; the homepage selector
  assertion failed again.
- Re-ran the entire frontend suite serially with `--maxWorkers=1`: **166
  passed, 1 failed**. The sole failure was the same pre-existing homepage
  selector assertion. The OrderForm timeout/error failures disappear when
  tests are not run concurrently. A focused rerun of those three OrderForm
  tests passed **3/3**.
- Established the homepage failure on the committed baseline: archived `HEAD`
  (`3c3fda6`, `feat: complete create_order flow`) under `/tmp` and ran its
  unchanged `tests/app/page.test.tsx`; result was **1 passed, 1 failed**, with
  the same `R20 shows the nozzle and the extruded line from the shared print
  mark` assertion at line 31. `git diff HEAD` is empty for the homepage and
  OrderForm source/tests, confirming the export feature did not change them.
- `pnpm exec tsc --noEmit`: passed.
- `pnpm build`: passed.
- Migration check: `alembic current` reported `029`; `alembic upgrade head`
  applied `029 -> 030` successfully against the running development database.
- `git diff --check`: passed.
- ReportLab Platypus documentation was fetched via Context7.

## Manual browser verification pending

There is a Firefox binary (`/usr/bin/firefox`, 160.0.1), but no installed
Playwright/Puppeteer package or WebDriver (`geckodriver`/`chromedriver`) is
available in the frontend workspace. No browser-control tool is exposed in
this session. The local app is not running at `127.0.0.1:3000` or
`127.0.0.1:8000`, and the running Docker Compose services do not include a
frontend container. Without a controllable browser and running app, I could
not perform the requested live product or print PDF checks. Automated PDF
extraction and frontend tests cover those paths; manual criteria remain
unchecked.

- [ ] Product order in `new`, with and without a budget.
- [ ] Print order in `quoting`, including branding, customer phone, extra
  costs, notes, agreement, and totals.
- [x] Migration 030 applied to the development database.

## Print receipt and additional notes revision (2026-12-07)

The print PDF now uses a `Detalle del pedido` receipt section with separate
description, service, and delivery blocks. The description uses the full
customer-posted `orders.description`, with escaped markup and preserved line
breaks. The latest-budget total remains visible without recomputing it.
Product PDFs retain their
quantity/unit-price table. The `Notas adicionales` field and PDF block are now
print-only; a product notes update returns 409 without changing stored notes,
and legacy product notes are omitted from product PDFs. Payment agreements
remain available for both categories. The PDFs do not show payment progress
or the paid amount, regardless of the recorded payment state.

### Files modified for this revision

- `src/backend/services/budget_export_service.py`: print receipt rendering and
  print-only notes selection.
- `src/backend/api/order_status.py`: product-order quote-notes write gate.
- `src/frontend/src/app/dashboard/orders/[id]/page.tsx`: print-only multiline
  notes editor and label.
- `src/tests/integration/test_budget_export.py`: receipt, multiline posted
  description, PDF drawing stream, unchanged product table, and notes access
  assertions.
- `src/frontend/tests/app/dashboard/orders/[id]/page.test.tsx`: print-only
  editor plus product agreement/export availability.
- `src/frontend/tests/app/page.test.tsx`: corrected a pre-existing homepage
  print-mark selector to match the current direct `section > div[aria-hidden]`
  bar and its Tailwind color class. No homepage component changed.

### Revision traceability

- R13/R15 ← `test_export_print_receipt_preserves_posted_description`,
  `test_export_print_latest_budget_and_filename`,
  `test_export_product_without_budget_and_rejects_empty`, and
  `test_export_status_and_budget_matrix`.
- R16/R17 ← `test_quote_notes_saved_trimmed_and_cleared` and
  `test_quote_text_rejects_long_and_foreign_updates` (product 409/no mutation).
- R18 ← `test_export_notes_and_payment_agreement_are_public_order_text` and
  `test_export_blank_notes_are_omitted_for_both_categories`.
- R19 ← `test_export_omits_payment_progress_but_keeps_agreement` (zero,
  partial, and fully paid product/print orders),
  `test_export_print_latest_budget_and_filename` (zero paid),
  `test_export_omits_unavailable_payment_progress_but_keeps_agreement`, and
  `test_export_blank_notes_are_omitted_for_both_categories` (blank agreement).
- R21 ← order detail test `shows additional notes only for print orders while
  product payment and export remain available`, plus the editor save/clear and
  error-feedback tests.

### Revision verification

- Focused backend export integration: **24 passed**. Full backend suite:
  **430 passed**, 91% overall coverage; export renderer 96% coverage.
- Focused order-detail frontend suite: **25 passed**. Homepage selector test:
  **2 passed** after correcting the stale assertion. Full serial frontend
  suite: **168 passed**.
- `pnpm exec tsc --noEmit`, `pnpm build`, changed-file Ruff, and
  `git diff --check`: passed.
- Direct ReportLab/PDF text extraction produced a one-page print receipt with
  both customer description lines, service, delivery, extra cost, final total,
  additional notes, and payment terms in order. Context7 ReportLab and MUI
  documentation was consulted before the edits.
- Live browser checks from the earlier verification section remain pending.

### Payment-agreement PDF correction

The revised R19 keeps nonblank `payment_agreement` text and omits the whole
`Condiciones de pago` block when the agreement is blank. Both product and
print PDFs omit paid amounts and `Pagado`/`Pendiente` percentages for zero,
partial, and full payment; the unavailable-summary product case is covered
too. Removed the unused `payment_percentage` PDF view-model field and its
rendering branch. The payment summary remains in use to resolve product currency.

`test_export_omits_payment_progress_but_keeps_agreement`,
`test_export_omits_unavailable_payment_progress_but_keeps_agreement`, and the
blank-agreement assertions in
`test_export_blank_notes_are_omitted_for_both_categories` cover this correction.
The focused export suite passed **24/24**; the full backend suite passed
**430/430** with **91%** coverage. Changed-file Ruff and `git diff --check`
passed. The earlier full frontend result of **168/168** remains valid because
this correction changed only the backend renderer and backend tests.

## Print cost breakdown and budget notes revision (2026-12-07)

The print export now uses the latest saved budget snapshot. Itemized mode
shows every saved filament name, grams, and cost in order; manual mode shows
one manual cost row and optional grams while suppressing stale item rows.
`Total filamentos`, electricity, amortization, and monetary error margin come
from `compute_budget_breakdown`. `Insumos` uses saved `extra_costs` once in
the operating group. The postproduction group shows saved assembly, sanding,
and painting costs. Group totals are displayed separately from the prominent
saved `final_price`.

Every print amount uses the latest budget currency, including when the saved
payment currency differs. Product exports still use payment-summary currency
precedence and retain their item table and `Costos extra` behavior. Latest
budget notes and order additional notes render in separate print-only blocks;
each blank block is omitted independently. Note headings are kept with their
body text across page breaks using ReportLab `KeepTogether`.

### R22–R25 verification

- `test_export_print_itemized_costs_use_latest_budget_currency_and_saved_total`
  verifies latest-version selection, three saved item rows and name fallbacks,
  grams and costs, canonical filament/operating/postproduction totals, `Insumos`
  once, USD budget currency despite ARS saved payment currency, and unchanged
  saved final price under manual price.
- `test_export_print_manual_filament_ignores_stale_items` covers zero and
  positive manual cost, optional grams, stale rows omitted, and zero component
  rows. `test_export_print_empty_filaments_and_independent_notes` covers empty
  itemized mode and independent budget/order note omission.
- Product budget-cost omission and product payment-currency precedence are
  checked in `test_export_notes_and_payment_agreement_are_public_order_text`
  and `test_export_uses_saved_product_payment_currency`.
- Focused export suite: **28 passed**. Full backend suite: **434 passed**,
  **92%** overall coverage; export renderer **97%**. Focused order-detail
  frontend suite: **25 passed**. Changed-file Ruff and `git diff --check`
  passed. The earlier full frontend suite (168 passed), TypeScript, and
  production build remain valid because this revision changed no frontend code.
- A current sample PDF was regenerated at **2026-12-07 15:37:41 UTC** as
  `/tmp/flayer_print_budget_preview_current.pdf`; both pages were rendered to
  `/tmp/flayer_print_budget_preview_current_p{1,2}.png` and inspected. Page 1
  shows the receipt groups, final total, and budget note. Page 2 begins with
  the additional-note heading and its text together, then the payment terms;
  the heading is no longer orphaned. Automated PDF page extraction also checks
  note heading/body placement. A live browser check in the running app for
  itemized and manual budgets remains pending.

## Owner acceptance (2026-12-07)

The owner declared the feature finished and requested closure. This clears
the earlier review hold. The four running-app scenarios were covered by owner
acceptance for closure, without a separately recorded browser run for each.

The final layout and shipping calculation passed all 28 export integration
tests at closure.
