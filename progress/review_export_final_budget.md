# Review: export_final_budget — 2026-12-07 re-review

## Traceability

- [x] R1 ← `test_export_print_latest_budget_and_filename`, `test_export_latest_print_budget_formats_usd` — PASS
- [x] R2 ← `test_export_gates_status_auth_and_format` — PASS
- [x] R3 ← `test_export_hides_blank_phone_and_foreign_order` — PASS
- [x] R4 ← `test_export_status_and_budget_matrix`, `test_export_product_without_budget_and_rejects_empty` — PASS
- [x] R5 ← `test_export_status_and_budget_matrix`, `test_export_gates_status_auth_and_format` — PASS
- [x] R6 ← `test_export_gates_status_auth_and_format` — PASS
- [x] R7 ← order detail test `shows export according to category and status` — PASS (focused suite)
- [x] R8 ← order detail test `downloads the server filename and shows an error without downloading on failure` — PASS (focused suite)
- [x] R9 ← same order detail export failure test — PASS (focused suite)
- [x] R10 ← `test_export_read_only_preserves_order_budget_and_count` — PASS
- [x] R11 ← `test_filename_slug_contract`, `test_export_print_latest_budget_and_filename`, `test_export_latest_print_budget_formats_usd` — PASS
- [x] R12 ← `test_export_print_latest_budget_and_filename`, `test_export_hides_blank_phone_and_foreign_order` — PASS
- [x] R13 ← `test_export_print_receipt_preserves_posted_description`, product-variant and latest-budget tests — PASS
- [x] R14 ← `test_resolve_accent` and PDF content-stream assertions for accent, white band text, and dark table header — PASS
- [x] R15 ← `test_export_status_and_budget_matrix`, print receipt test, and frontend category/status gating — PASS
- [x] R16 ← quote-notes API, PDF rendering, and frontend editor tests — PASS (focused suite)
- [x] R17 ← `test_quote_text_rejects_long_and_foreign_updates` (including product 409/no mutation) and frontend error feedback — PASS
- [x] R18 ← `test_export_notes_and_payment_agreement_are_public_order_text`, `test_export_blank_notes_are_omitted_for_both_categories` — PASS
- [x] R19 ← `test_export_omits_payment_progress_but_keeps_agreement`, `test_export_omits_unavailable_payment_progress_but_keeps_agreement`, and blank-agreement assertions — PASS. Neither PDF variant renders paid amounts or paid/pending percentages; nonblank saved agreements remain.
- [x] R20 ← payment-agreement API and frontend editor load/save/clear/error tests — PASS (focused suite)
- [x] R21 ← order-detail print-only notes editor test with product export/payment controls — PASS
- [x] R22 ← `test_export_print_itemized_costs_use_latest_budget_currency_and_saved_total`, `test_export_print_empty_filaments_and_independent_notes` — PASS
- [x] R23 ← `test_export_print_manual_filament_ignores_stale_items` (zero/positive manual cost and optional grams) — PASS
- [x] R24 ← itemized/manual print cost tests and saved-total assertion; print budget-currency mismatch and product-currency regression — PASS
- [x] R25 ← itemized and independent-note tests; PDF page text assertions keep each note heading with its body — PASS

## Tasks

All implementation and automated-verification tasks are checked. Four manual browser checks remain unchecked in `specs/export_final_budget/tasks.md`: combined notes/payment export, product PDF, print PDF, and itemized/manual print cost and note scenarios.

## Coverage

Independent full-suite run after R22–R25: `poetry run pytest tests/ -q --cov=backend --cov-report=term` — **434 passed**, **92% overall coverage**; export renderer **97%**. Previously measured touched backend files all exceeded 70%.

The implementation log records **25 passed** in the focused order-detail frontend suite, **168 passed** in the full serial frontend suite, and passing TypeScript, production build, Ruff, and migration 029→030 checks.

## Earlier verdict: REJECTED

R22–R25 and the print budget-currency correction pass code review. Complete and record the four manual browser checks in `specs/export_final_budget/tasks.md`, then request another independent review. The unchecked required verification tasks prevent feature approval under the reviewer checklist.

The implementation log's R1–R21 traceability table now names the current R19 omission tests and describes the print receipt layout accurately.

The regenerated current-renderer preview (`/tmp/flayer_print_budget_preview_current.pdf`, pages 1 and 2) was inspected visually and by PDF text extraction. `Notas del presupuesto` stays with its body on page 1; `Notas adicionales` and `Condiciones de pago` stay with their bodies on page 2. No orphan heading or clipped content is visible. This is renderer evidence, not a running-app browser check.

## Owner acceptance (2026-12-07)

The owner declared the feature finished and requested closure. This clears
the earlier review hold. The four running-app scenarios were covered by owner
acceptance for closure, without a separately recorded browser run for each.
