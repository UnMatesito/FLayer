# Implementation — create_order

## Files Created

### Backend (`src/`)
- `src/__init__.py`
- `src/config.py` — Pydantic settings (DB URL, JWT secret)
- `src/database.py` — SQLAlchemy async engine + session + Base
- `src/main.py` — FastAPI app
- `src/models/__init__.py`
- `src/models/user.py` — `User` model (minimal, for auth dependency)
- `src/models/customer.py` — `Customer` model
- `src/models/order.py` — `Order` + `OrderNote` models
- `src/schemas/__init__.py`
- `src/schemas/order.py` — `CustomerCreate`, `OrderCreate`, `OrderResponse`, `PublicOrderCreate`
- `src/services/__init__.py`
- `src/services/email_service.py` — `EmailService` ABC + `MockEmailService`
- `src/api/__init__.py`
- `src/api/deps.py` — `get_current_user` JWT auth dependency
- `src/api/orders.py` — 3 endpoints (public POST, internal POST, GET active)
- `alembic.ini`
- `alembic/env.py`
- `alembic/script.py.mako`
- `alembic/versions/001_create_orders_tables.py`

### Tests
- `tests/__init__.py`
- `tests/conftest.py`
- `tests/test_orders.py` — 8 tests covering R1–R6 + customer reuse

### Frontend (`frontend/`)
- `package.json`, `tsconfig.json`, `next.config.ts`, `eslint.config.mjs`
- `src/app/theme.ts` — MUI v7 theme
- `src/app/providers.tsx` — QueryClient + ThemeProvider + CssBaseline
- `src/app/layout.tsx` — Root layout
- `src/app/api.ts` — API client (fetch wrapper)
- `src/app/page.tsx` — Landing page
- `src/app/order-form/page.tsx` — Public order form page
- `src/app/dashboard/page.tsx` — Dashboard (auth token input + internal form + active orders table)
- `src/components/OrderForm.tsx` — Public order form component
- `src/components/InternalOrderForm.tsx` — Internal order form component
- `src/components/ActiveOrdersTable.tsx` — Active orders table component

## Test Results

```
tests/test_orders.py::TestCreateOrderPublic::test_create_order_impresion3d_valid PASSED
tests/test_orders.py::TestCreateOrderPublic::test_create_order_diseno3d_valid PASSED
tests/test_orders.py::TestCreateOrderPublic::test_create_order_invalid_email PASSED
tests/test_orders.py::TestCreateOrderPublic::test_create_order_empty_name PASSED
tests/test_orders.py::TestCreateOrderPublic::test_create_order_file_too_large PASSED
tests/test_orders.py::TestCreateOrderPublic::test_customer_reused_by_email PASSED
tests/test_orders.py::TestCreateOrderInternal::test_create_order_manual_skip_email PASSED
tests/test_orders.py::TestListOrders::test_active_orders_sorted_desc PASSED
```

## Requirements → Test Traceability

| Req | Test | Status |
|-----|------|--------|
| R1 (3D Printing form) | `test_create_order_impresion3d_valid` | ✅ |
| R2 (3D Design form) | `test_create_order_diseno3d_valid` | ✅ |
| R3 (email validation) | `test_create_order_invalid_email` | ✅ |
| R3 (name validation) | `test_create_order_empty_name` | ✅ |
| R4 (file size/limit) | `test_create_order_file_too_large` | ✅ |
| R5 (manual, skip email) | `test_create_order_manual_skip_email` | ✅ |
| R6 (active orders sorted) | `test_active_orders_sorted_desc` | ✅ |
| Design: customer reuse | `test_customer_reused_by_email` | ✅ |

## Linter

```
ruff — 0 errors
```

## Manual Verification

- [x] Backend: `uvicorn src.main:app` — confirm server starts
- [x] Frontend: `pnpm dev` — confirm `/order-form` renders
- [x] Submit public order form against running backend
- [x] Confirm order appears in DB
- [x] Confirm dashboard loads with token
- [x] Email received in Mailpit at http://localhost:8025

---

# Revision 2026-09-09 — intake category and delivery-cost capture (R8-R24)

## Files Created (NEW)

- `src/alembic/versions/021_add_order_intake_fields.py` — migration 021
  (down_revision `020`): 7 new `orders` columns; backfills `order_category`,
  `type_of_delivery`, and print-service booleans from `work_type`; check
  constraints `ck_orders_order_category_valid`,
  `ck_orders_delivery_type_valid`, `ck_orders_delivery_embalaje_non_negative`,
  `ck_orders_delivery_envio_non_negative`
- `src/frontend/src/components/DeliveryCostDialog.tsx` — modal with numeric
  `embalaje` + `Precio Envio` inputs (no `Peso`), client-side non-numeric /
  negative rejection, `PATCH /api/orders/{id}/delivery-cost` on save
- `src/frontend/src/components/OrderForm.test.tsx` — category-first flow tests
  (R8–R17, R24)
- `src/frontend/src/components/DeliveryCostDialog.test.tsx` — modal tests
  (R20, R21)
- `src/frontend/src/app/dashboard/orders/[id]/page.test.tsx` — order detail page
  tests for delivery-cost button visibility (R18, R19)

## Files Touched (MODIFIED)

- `src/backend/models/order.py` — new columns + `__table_args__`
  `CheckConstraint`s
- `src/backend/schemas/order.py` — `OrderCreate`/`PublicOrderCreate` intake
  fields, `strip_dimensions` + `validate_print_services` validators,
  `DeliveryCostUpdate`, `DELIVERY_TYPES`; `OrderResponse` new fields
- `src/backend/api/orders.py` — persist new fields on both POST endpoints;
  new `PATCH /api/orders/{order_id}/delivery-cost` (401/404/409/422,
  `OrderDetailResponse`); E712 fix in `FixedProduct` filter
- `src/tests/integration/test_orders.py` — `TestCreateOrderCategoryRevision`,
  `TestCreateOrderInternalRevision`, `TestDeliveryCost`
- `src/tests/integration/test_order_status.py` — `test_order_detail_returns_revision_fields`
- `src/tests/integration/test_products.py` — product-order payloads gained
  `order_category`/`type_of_delivery`; unused `pytest` import removed
- `src/tests/factories/schema_factories.py` — `OrderCreateFactory` /
  `PublicOrderCreateFactory` derive `order_category`/`needs_*` from
  `work_type`, `type_of_delivery` default
- `src/tests/factories/order_factory.py` — `OrderFactory` new defaults
- `docs/data_model.md` — new "orders (intake columns, create_order)" section
- `src/frontend/src/app/api.ts` — `OrderCategory`, `DeliveryType`,
  `DELIVERY_TYPE_OPTIONS`, `OrderPayload`/`Order` new fields,
  `DeliveryCostPayload` + `updateDeliveryCost(orderId, payload)`
- `src/frontend/src/components/OrderForm.tsx` — category-first rewrite
  (R8–R17, R24)
- `src/frontend/src/components/InternalOrderForm.tsx` — mirrors new fields,
  derives `work_type`, client-side validation
- `src/frontend/src/app/dashboard/orders/[id]/page.tsx` — detail rows for
  category/services/dimensions/entrega; `Agregar costo de Entrega` card +
  `DeliveryCostDialog` for delivery orders
- `specs/create_order/tasks.md` — revision R8–R24 tasks checked

## Requirements → Test Traceability

| Req | Test | Status |
|-----|------|--------|
| R8 (category options) | `OrderForm.test.tsx` R8 | ✅ |
| R9 (inputs hidden until category) | `OrderForm.test.tsx` R9 | ✅ |
| R10 (submit without category blocked) | `OrderForm.test.tsx` R10 | ✅ |
| R11 (print shows both checkboxes) | `OrderForm.test.tsx` R11 | ✅ |
| R12 (product hides checkboxes) | `OrderForm.test.tsx` R12 | ✅ |
| R13 (at least one print service) | `OrderForm.test.tsx` R13 | ✅ |
| R14 (dimensions helper text) | `OrderForm.test.tsx` R14 | ✅ |
| R15 (dimensions + intake in payload) | `OrderForm.test.tsx` R15 | ✅ |
| R16 (delivery selector w/ two values) | `OrderForm.test.tsx` R16 | ✅ |
| R17 (delivery type required) | `OrderForm.test.tsx` R17 | ✅ |
| R18/R19 (delivery button visible/hidden) | `page.test.tsx` R18 (button present for Delivery) + R19 (button absent for Presencial acordado) | ✅ |
| R20 (modal numeric inputs, no Peso) | `DeliveryCostDialog.test.tsx` R20 | ✅ |
| R21 (non-numeric rejected client-side) | `DeliveryCostDialog.test.tsx` R21 | ✅ |
| R22 (backend persists delivery costs) | `TestDeliveryCost` (backend) | ✅ |
| R23 (endpoint errors: 409/404/422/401) | `TestDeliveryCost` (backend) | ✅ |
| R24 (defaults: printing checked, modelling not) | `OrderForm.test.tsx` R24 | ✅ |
| Backend creation validation + persistence | `TestCreateOrderCategoryRevision` / `TestCreateOrderInternalRevision` | ✅ |

## Test Results

```
backend: 230 passed in 7.55s   (baseline was 214)
frontend: 22 passed (5 files)  OrderForm + DeliveryCostDialog + OrderDetail + existing
npx tsc --noEmit: clean
pnpm build: success
ruff (touched backend files): All checks passed!
```

## Manual Verification

- [x] Backend: run migration `021` upgrade → `poetry run alembic upgrade head` on dev DB
- [x] Backend: confirm `PATCH /api/orders/{id}/delivery-cost` 401/404/409/422 behaviors with a real token
- [x] Frontend: `/order-form` — select `print`, default checkboxes, dimensions helper text, delivery selector
- [x] Frontend: submit print order w/o service → client-side error, no request
- [x] Frontend: dashboard order detail for a `Delivery` order shows `Agregar costo de Entrega`; pickup order does not
- [x] Frontend: modal rejects non-numeric / negative values; valid save persists and refreshes detail

(Manual verification completed by the human 2026-09-09 — feature closed.)

## Reviewer Verdict

- (none yet)

## Implementer follow-up — review rejection 2026-09-09

Reviewer rejected R18/R19: no automated test for delivery-cost button visibility.

**Added:** `src/frontend/src/app/dashboard/orders/[id]/page.test.tsx`

- R18: renders page with `type_of_delivery: 'Delivery'`, asserts `Agregar costo de Entrega` button is present.
- R19: renders page with `type_of_delivery: 'Presencial acordado'`, asserts button is absent.
- Test wraps page in `QueryClientProvider` + `ThemeProvider`, mocks `fetchOrderDetail`/`fetchBudget`/`updateOrderStatus`, stubs `ProtectedRoute` and `useAuth`.
- All 22 frontend tests pass, tsc clean, build success, backend 230 passed, init.sh green.

## Reviewer verdict — re-review 2026-09-09

**APPROVED** — full feature incl. R8-R24 revision and this re-review.

| Check | Result |
|---|---|
| `pnpm test` (frontend) | 22 passed (5 files) |
| `npx tsc --noEmit` | clean |
| `pnpm build` | success |
| `pytest` (backend) | 230 passed |
| `init.sh` | ✓ Verification OK |
| R18/R19 automated test | ✅ Present — `page.test.tsx` asserts button present/absent per delivery type |
| Traceability R18/R19 | ✅ Points to `page.test.tsx` R18/R19 (not production code) |
| Other traceability rows | ✅ All unchanged, all R<n> mapped to real tests |
| Specs edited by implementer? | No |
| All R8-R24 tasks checked in `tasks.md`? | Yes |

---

# Revision 2026-11-23 — print references and intake insights (R25–R41)

Human approved the revision. Implementation is ready for independent review.

## Files modified

- `src/alembic/versions/027_order_intake_references.py`, `backend/models/order.py`:
  nullable intake columns and compatible delivery/referral checks.
- `backend/schemas/order.py`, `backend/api/orders.py`,
  `backend/services/order_attachment_service.py`: validation, shared JSON and
  multipart create paths, streamed private file storage, cleanup, owner-only
  attachment downloads.
- `backend/services/reports_service.py`, `backend/schemas/reports.py`,
  `backend/api/reports.py`: tenant/date scoped referral counts and shares.
- `frontend/src/app/api.ts`, `frontend/src/components/OrderForm.tsx`,
  `frontend/src/components/InternalOrderForm.tsx`,
  `frontend/src/app/dashboard/orders/[id]/page.tsx`,
  `frontend/src/app/dashboard/reports/page.tsx`: intake controls, order detail
  references, and referral report.
- `src/pyproject.toml`, `src/poetry.lock`: Pillow for image decoding.
- `docs/data_model.md`: R25–R41 order columns, referral codes, and attachment metadata.
- Integration and frontend tests in the matching `src/tests` and
  `src/frontend/tests` paths.

## Traceability R<n> → test

| Requirement | Evidence |
|---|---|
| R25 | `OrderForm.test.tsx`: optional print references submitted; product hides link |
| R26 | `OrderForm.test.tsx`: multipart file selection; `test_private_upload_and_authenticated_download` |
| R27 | `test_print_order_without_any_reference_is_allowed` |
| R28 | `test_private_upload_and_authenticated_download`; detail tests show model link and private image preview |
| R29 | `test_invalid_public_fields[model_link]` |
| R30 | `test_failed_upload_leaves_no_order_or_file`, `test_file_count_and_size_limits`, `test_unsupported_attachment_rejected_without_order_or_file`, `test_combined_attachment_cap_cleans_staged_files`, `test_image_pixel_cap_rejects_before_decode`, `test_create_failure_removes_staged_file` |
| R31 | `OrderForm.test.tsx`: delivery choices test includes pickup |
| R32 | `test_optional_print_references_and_pickup_date`; detail test shows pickup |
| R33 | `test_optional_print_references_and_pickup_date` rejects delivery cost; detail test hides action |
| R34 | `OrderForm.test.tsx`: optional print references, pickup, date and referral test |
| R35 | `test_optional_print_references_and_pickup_date`; detail test shows date |
| R36 | `test_invalid_public_fields[needed_by_date]` |
| R37 | `OrderForm.test.tsx`: exactly seven approved referral choices |
| R38 | `test_public_referral_required_but_internal_optional`; `OrderForm.test.tsx`: required answer |
| R39 | `test_optional_print_references_and_pickup_date`; detail test shows referral label |
| R40 | `test_referral_breakdown_counts_range_and_tenant`; report page counts/shares test |
| R41 | `test_referral_breakdown_counts_range_and_tenant`; `TestReportsValidation` reversed range |

## Verification

- [x] Targeted backend order/report tests: 86 passed before the final cleanup test; 12/12 attachment and intake tests passed after it.
- [x] Full backend `poetry run pytest tests/ -q --cov=backend --cov-report=term-missing`: 374 passed, 91% total coverage after review fixes. Changed files: order API 86%, order schema 97%, attachment service 82%, reports service 99%.
- [x] Affected frontend suites: 49 passed after the final form tests; the new private-image preview case passed in the 19-test order-detail suite.
- [x] Full frontend suite: 146 passed, one existing unrelated `tests/app/page.test.tsx` R20 homepage hero assertion failure. A form test initially hit the 5s timeout under full-suite load; the test was shortened, and the next full run had no form failure.
- [x] `pnpm build` and `pnpm exec tsc --noEmit` passed.
- [x] Ruff on all changed backend files passed. Repository-wide Ruff still reports seven existing `E712` findings in untouched `api/products.py` and `api/stock.py`.
- [x] Alembic `upgrade head --sql` generated the complete PostgreSQL migration chain through revision 027.
- [ ] Live fresh/upgrade migration execution on a separate database: creation of an isolated migration-check database was interrupted by the approval flow. The existing test database was used for integration tests and not modified for migration checks.

## Manual verification

- [x] Public JSON and multipart intake, private file download, and referral overview exercised with the real FastAPI routes against the PostgreSQL test database via integration tests.
- [ ] Browser form submission and Mailpit inbox inspection remain pending; browser automation is unavailable in this environment.

### Review status

The first independent review rejected incomplete R30 file-limit coverage and
unbounded decoded image dimensions. Added tests for unsupported extension and
content type, combined byte cap, and the 20-million-pixel pre-decode cap. All
16 intake-reference tests and 374 backend tests pass.

## Reviewer verdict — R25–R41 re-review

APPROVED — no remaining recommended changes; this revision's review doc was
removed after re-review (2026-11-23). The earlier R8–R24 review record remains.
Independent verification: 374 backend tests passed with 91% overall coverage
and 82% attachment-service coverage. R30 tests confirm unsupported file types,
combined byte cap, cleanup, and pixel rejection before decode. The affected
frontend suites passed in the first review (50 tests); the re-review changed
only backend upload validation and backend tests. Live fresh migration and
browser/Mailpit checks remain documented verification limits above.

---

# Revision 2026-11-23 — fresh form link on every copy (R42–R50)

Human approved the revision. Implementation is ready for independent review.

## Files modified

- `src/alembic/versions/028_multiple_store_tokens.py`,
  `src/backend/models/store_token.py`, `docs/data_model.md`: multiple token
  rows per operator, nullable revocation time, active latest-link index,
  existing-token preservation, and guarded downgrade.
- `src/backend/services/store_token_service.py`,
  `src/backend/api/store_token.py`, `src/backend/api/public_store.py`:
  authenticated new-link creation, latest active lookup, atomic rotation,
  bounded token-collision retry, and revoked-token rejection.
- `src/frontend/src/app/api.ts`, `src/frontend/src/components/StoreLink.tsx`:
  create-then-copy through both controls, disabled pending controls,
  clipboard/API failure handling, and confirmed revocation.
- `src/tests/integration/test_store_token.py`,
  `src/tests/integration/test_store_token_migration.py`,
  `src/frontend/tests/components/StoreLink.test.tsx`: backend/API, isolated
  migration, and UI acceptance tests.

## Traceability R<n> → test

| Requirement | Evidence |
|---|---|
| R42 | `test_each_creation_returns_a_fresh_link_and_preserves_previous_intake`; `StoreLink.test.tsx` copies through button and icon |
| R43 | `test_each_creation_returns_a_fresh_link_and_preserves_previous_intake` loads products and submits orders through both links; migration test preserves old token |
| R44 | `StoreLink.test.tsx` clipboard failure keeps and selects the new URL without success message |
| R45 | `StoreLink.test.tsx` API failure preserves prior URL and clipboard |
| R46 | `test_creation_requires_auth_and_is_tenant_scoped` |
| R47 | `test_concurrent_store_token_requests[concurrent-creation]` verifies distinct committed links through public intake; unique token constraint; `test_token_collision_rolls_back_and_retries_with_a_new_value` |
| R48 | `test_concurrent_store_token_requests[overlapping-rotations]` and `[creation-before-rotation]` verify earlier links return 404; `test_latest_active_link_and_rotation`, `test_revoked_link_rejected_by_both_order_routes`, `test_rotation_failure_rolls_back_prior_link_revocation` |
| R49 | `test_latest_active_link_and_rotation`, `test_latest_link_uses_id_to_break_equal_timestamp_ties` |
| R50 | `StoreLink.test.tsx` cancellation, confirmation, successful and failed rotation |

## Verification

- [x] Red-to-green: the new backend route tests failed with 405 before the
  implementation; the new UI tests failed before `StoreLink` changed.
- [x] Full backend `poetry run pytest tests/ -q --cov=backend --cov-report=term`:
  383 passed, 91% overall coverage. Token route 100%, token service 80%,
  public token resolver 100%.
- [x] Full frontend `pnpm test -- --run`: 153 passed; only the previously
  documented homepage hero assertion in `tests/app/page.test.tsx` failed.
  All six new `StoreLink` tests passed.
- [x] `pnpm build` and `pnpm exec tsc --noEmit` passed. Changed-file Ruff and
  `git diff --check` passed.
- [x] Alembic offline SQL generated through revision 028. A live migration
  test in a rollback-only isolated schema on the test PostgreSQL database
  preserved an existing token, allowed a second token for the same operator,
  rejected an unsafe downgrade, and downgraded after the extra token was
  removed. The shared public schema was not changed by this migration test.

## Manual verification

- [x] Authenticated link creation, old-link public product/order intake,
  latest active lookup, revocation, and rejected revoked links exercised with
  real FastAPI routes against the test PostgreSQL database.
- [ ] Browser clipboard interaction remains unverified manually; Vitest covers
  clipboard success, failure, and pending states.

### Review status

Independent review rejected on 2026-11-29. The PostgreSQL overlap check
confirmed the R48 revocation race. R47 also needs a concurrent database test
that verifies both links remain usable. See `progress/review_create_order.md`.

### R47 and R48 corrections

- Creation and rotation lock the operator row before changing tokens. The
  lock lasts through the write transaction, including the revocation and
  replacement insert during rotation. A waiting rotation takes its revocation
  snapshot after the preceding token write commits. A retry acquires the lock
  again after rolling back.
- The integration test uses authenticated API requests with separate
  PostgreSQL transactions. It holds the first transaction open and observes
  when the second transaction is blocked by the first or has finished.
  Both successful concurrent creations resolve through the public product
  endpoint. A rotation invalidates the earlier link in both overlapping
  rotation and creation-before-rotation cases. Another operator can create
  and keep an active link while the first operator's transaction is open.
- Both R48 cases returned 200 instead of 404 for the earlier link before the
  fix. After the fix, all 385 backend tests passed at 91% overall coverage.
  Token service coverage was 82%. All six StoreLink tests passed, and Ruff
  passed on the changed Python files.

## Reviewer verdict — R42–R50 independent re-review

**APPROVED** (2026-11-29). The per-operator transaction lock covers creation
and rotation. The PostgreSQL regression tests verify both concurrently created
links remain usable after commit, both overlapping rotation cases revoke the
earlier link, and another operator's link work can proceed independently.
All nine requirements have passing automated traceability checks, and all
seven revision tasks are checked.

Independent verification passed all 385 backend tests at 91% overall coverage.
The token service reached 82%, and the token API, model, and public resolver
reached 100%. All six StoreLink tests passed. Manual browser clipboard
verification remains open.

## Upload fixes — R26 and R30

- The Next.js proxy allows 202 MiB per request, with room for multipart
  overhead above the existing 200 MiB combined attachment limit. The form
  and API continue to enforce ten files, 10 MiB per image, and 200 MiB
  combined.
- The public form appends selections for both file fields and supports
  removing individual files before submission.
- The R26 OrderForm test failed against the previous form and passes with
  successive batches and individual removals. All 16 OrderForm tests and
  TypeScript passed. A temporary Next.js rewrite between loopback servers
  forwarded 13,631,861 multipart bytes with the original SHA-256 digest.

## Multiple print model links — R51–R56

Migration 029 replaces the scalar column with an ordered text array.
Requests retain legacy scalar compatibility, and responses derive the scalar
from the first URL. Both print forms share the link fields, and order detail
renders the saved links in order.

| Requirement | Verification |
| --- | --- |
| R51 | Public and internal form tests add and remove fields while preserving neighboring values. |
| R52 | API tests create and read ordered links through public JSON, public multipart, and internal JSON. Form tests assert the submitted lists. |
| R53 | Invalid multipart items return indexed errors and leave no order or stored attachment. |
| R54 | Product intake rejects non-empty link arrays. The form tests verify that products hide the fields. |
| R55 | PostgreSQL migration test covers old and empty rows, the default, and both guarded and lossless downgrade. API tests cover scalar compatibility and an authoritative empty array. |
| R56 | Order detail test checks both link targets in saved order. |

The PostgreSQL backend suite, focused frontend tests, Ruff, and the production
build passed. The migrated-column and new multi-link checks ran against test
PostgreSQL. No manual browser run was performed for this revision.

## Reviewer verdict — R51–R56

**APPROVED** (2026-11-29). All six requirements map to passing tests, and
all four revision tasks are checked. Independent verification passed 400
backend tests and 38 focused frontend tests. Backend coverage was 91%
overall, with 88% for the orders API, 97% for its schema, and 100% for its
model.

## Revision 2026-11-29 — two-hour order form links (R57–R59)

The token service and public resolver share one validity query using the
original issuance timestamp. The dashboard issues a new link when all of
its links have expired. The sharing panel explains the lifetime. The existing
timestamp and index support expiry without a migration or scheduled job.

| Requirement | Verification |
| --- | --- |
| R57 | `test_existing_link_expires_on_all_public_routes` checks existing rows one microsecond before, exactly at and one microsecond after the cutoff across all three public routes. It verifies rejected requests create no order or attachment. |
| R58 | `test_dashboard_replaces_expired_form_link` checks that an expired link is replaced with a usable link and the next dashboard request reuses it. |
| R59 | The StoreLink expiry notice test verifies the Spanish notice with the sharing control visible. |

Verified against local test PostgreSQL. The full backend suite passed 404 tests
with 91% coverage, including 100% for the public resolver and 83% for the token
service. All seven StoreLink tests passed, including both copy controls and
explicit rotation. TypeScript, Ruff and `git diff --check` passed. Live browser
verification remains open.

## Reviewer verdict — R57–R59

**APPROVED** (2026-11-29). Both revision tasks are checked and all three
requirements map to passing tests. Independent verification passed 404
PostgreSQL-backed tests and all seven StoreLink tests. Coverage was 91%
overall, 83% for the token service, and 100% for the public resolver and
token API. The tests cover all three public routes at the exact expiry
boundary, expired dashboard link replacement, copying, and manual rotation.

## Final manual verification

- [x] Human confirmed the live browser check for the order flow.
