# Tasks — create_order

- [x] Migration: `customers` table (R1, R2, R5)
- [x] Migration: `orders` table (columns up to `status`) (R1, R2, R5, R6)
- [x] Migration: `order_notes` table (empty for now, structure only) (R6)
- [x] Pydantic model `CustomerCreate`, `OrderCreate` with validations (R3, R4)
- [x] `POST /api/public/orders` — reuse/create customer logic (R1, R2)
- [x] `POST /api/public/orders` — file validation (size, type) (R4)
- [x] `POST /api/orders` (internal, with auth) + "already notified" checkbox (R5)
- [x] `EmailService` mock/interface + call to `send_order_received` (R1, R2)
- [x] `GET /api/orders?status=active` with descending date sort (R6)
- [x] Tests:
  - [x] `test_create_order_impresion3d_valid` (R1)
  - [x] `test_create_order_diseno3d_valid` (R2)
  - [x] `test_create_order_invalid_email` (R3)
  - [x] `test_create_order_empty_name` (R3)
  - [x] `test_create_order_file_too_large` (R4)
  - [x] `test_create_order_manual_skip_email` (R5)
  - [x] `test_active_orders_sorted_desc` (R6)
  - [x] `test_customer_reused_by_email` (design decision, no direct R — document anyway)

Estimated total: ~8h

## Revision 2026-08-12 — store-token hardening (R7)

- [x] `api/public_store.py`: `resolve_user_id_from_token` — token `None` → 404
      "Invalid store token" (identical to unknown token); remove
      `ANONYMOUS_USER_ID` (R7)
- [x] `api/orders.py`: `create_public_order` — remove the anonymous-user
      fabrication branch; missing user → 404, never fabricate (R7)
- [x] Tests: `StoreTokenFactory` + fixture; update the four 201 tests
      (`impresion3d`, `diseno3d`, `reused_by_email` ×2) to attach a valid
      token; new missing-token / unknown-token → 404 tests for
      `/api/public/orders` and `/api/public/products` (R7)
- [x] Verify: backend `pytest` passes — updated + new tests (R7)

## Revision 2026-09-09 — intake category and delivery-cost capture (R8-R24)

- [x] Migration (1-2h): extend `orders` with order category, print-service booleans,
      dimensions, delivery type, and delivery-cost fields; backfill existing
      rows (R8, R11, R12, R15, R16, R22)
- [x] Backend schemas (1-2h): validate `order_category`, print-service checkbox rules,
      `dimensions`, and `type_of_delivery` for public and internal order
      creation (R8, R10, R13, R14, R16, R17)
- [x] Backend order creation (1-2h): persist category, print-service booleans,
      dimensions, and delivery type; force product orders to store print
      services as false (R11, R12, R15, R16)
- [x] Backend order details (1-2h): return the new order fields and expose delivery
      action state from `GET /api/orders/{id}` (R18, R19)
- [x] Backend delivery-cost endpoint (2-3h): implement authenticated
      `PATCH /api/orders/{id}/delivery-cost` with numeric validation and
      delivery-only enforcement (R21, R22, R23)
- [x] Frontend order form category step (1-2h): add first-step `print` / `product` selection and hide
      category-specific inputs until selection (R8, R9, R10)
- [x] Frontend order form print services (1-2h): show `3d printing` and `3d modelling` checkboxes for
      `print`, default `3d printing` selected and `3d modelling` unselected,
      hide them for `product`, and enforce at least one print service
      (R11, R12, R13, R24)
- [x] Frontend order form dimensions (1h): add `Dimensions` free-text input with exact reference
      text and include it in submit payloads (R14, R15)
- [x] Frontend order form delivery type (1h): add required `Type of Delivery` selector with the two
      allowed values and include it in submit payloads (R16, R17)
- [x] Frontend order details delivery action (1-2h): show `Agregar costo de Entrega` only for delivery
      orders and open the delivery-cost modal from that button (R18, R19, R20)
- [x] Frontend delivery-cost modal (1-2h): render numeric `embalaje` and
      `Precio Envio` inputs; reject non-numeric submit client-side (R20, R21)
- [x] Backend tests for order creation (2-3h): validation and persistence coverage for
      category, print services, dimensions, and delivery type (R8, R10-R17)
- [x] Backend tests for delivery costs (2-3h): endpoint coverage for valid delivery orders,
      invalid numeric values, and pickup-order rejection (R21, R22, R23)
- [x] Frontend tests for order form (2-3h): category-first flow, conditional print service
      controls, default print-service selection, dimensions helper text, and
      delivery type validation (R8-R17, R24)
- [x] Frontend tests for order details (1-2h): delivery-cost button visibility and modal
      field rendering (R18, R19, R20)

## Revision 2026-11-23 — print references and intake insights (R25-R41)

- [x] Migration and ORM (1-2h): add nullable `model_link`, `needed_by_date`,
      `referral_source`, referral check, and third delivery check value; retain
      existing rows and legacy `files` JSON (R28, R31, R32, R35, R39)
- [x] Shared order schemas and creation (1-3h): validate URL/date/referral and
      print-only references; persist and return new fields for public and
      internal paths (R27-R29, R32, R35, R36, R38, R39)
- [x] Private upload storage (2-3h): streaming limits, allowlists and content
      checks, random names, staging, cleanup and failure handling (R26, R28, R30)
- [x] Multipart public endpoint (2-3h): token gate, `order` JSON and repeated
      file parts, shared transaction, 201/413/422 responses (R27-R30, R38)
- [x] Authenticated attachment download (1-2h): tenant check, safe path lookup,
      download headers, and legacy URL exclusion (R28)
- [x] Public form (2-3h): optional print model link and multi-file controls,
      client validation, JSON/multipart submit and retry state (R25-R30)
- [x] Public/internal form shared fields (1-2h): add pickup choice, optional date,
      final required referral question on public form and optional internal
      referral control using exactly the seven R37 choices (R31, R34, R37, R38)
- [x] Operator order detail (1-2h): display model link, private attachments,
      needed-by date, referral label and pickup behavior (R28, R32, R33, R35, R39)
- [x] Referral report backend (1-2h): date-filtered, tenant-scoped counts and
      percentages for all choices plus `Sin dato` (R40, R41)
- [x] Referral report UI (1-2h): render count/share section under existing
      `Reportes` date filters (R40)
- [x] Backend tests (2-3h): missing/invalid/valid references, file limits and
      cleanup, public vs internal referral rules, date parsing, pickup cost
      rejection, and tenant-isolated downloads (R27-R30, R32, R33, R35, R36,
      R38, R39)
- [x] Report tests (1-2h): selected date range, tenant isolation, zero-count
      choices, historical nulls, denominator, reversed range (R40, R41)
- [x] Frontend tests (2-3h): print-only controls, optional submissions, file
      errors, pickup, date, final referral validation, order detail and report
      display (R25-R27, R30-R35, R37, R38, R40)

## Revision 2026-11-23 — fresh form link on every copy (R42–R50)

- [x] Migration and model (1-2h): allow multiple `store_tokens` per user, add
      `revoked_at`, preserve existing tokens, add latest-link index, and update
      `docs/data_model.md` (R42, R43, R48, R49).
- [x] Token service and routes (2-3h): implement authenticated `POST
      /api/store-token` insertion, deterministic latest-active GET, and atomic
      explicit rotation with collision handling (R42, R46-R49).
- [x] Public resolver (1h): reject revoked tokens with the existing 404 across
      product lookup and JSON/multipart order creation (R43, R48).
- [x] Operator UI (2-3h): make both copy controls create and copy a fresh URL,
      handle pending and API/clipboard failures, and confirm explicit rotation
      with clear labels (R42, R44, R45, R50).
- [x] Backend integration tests (2-3h): successive and concurrent creation,
      old-link intake, missing auth, tenant isolation, latest GET, revocation,
      and rollback on rotation failure (R42, R43, R46-R49).
- [x] Frontend tests (1-2h): both copy controls, displayed URL and clipboard
      success, API/clipboard errors, pending state, and rotation confirmation
      (R42, R44, R45, R50).
- [x] Verification (1-2h): exercise migration upgrade with existing tokens,
      affected backend/frontend suites, TypeScript, build, and document
      requirement-to-test traceability in `progress/impl_create_order.md`
      (R42-R50).

## Revision 2026-11-29 — multiple print model links (R51–R56)

- [x] Migration and model (1–2h): replace the scalar column with an ordered
      array, backfill existing rows, test upgrade and lossless downgrade, and
      update `docs/data_model.md` (R52, R55).
- [x] API contracts and tests (2–3h): normalize and validate the array across
      all creation paths, preserve scalar request and response compatibility,
      and verify ordering, invalid item handling, attachment rollback, and
      product rejection (R52–R55).
- [x] Forms and order details (2–3h): add and remove URL fields on both print
      creation forms, send the list in JSON and multipart, and render all
      saved links with coverage for interaction and order details (R51, R52,
      R54, R56).
- [x] Verification and traceability (1–2h): run affected backend and
      frontend tests, verify a migrated order and a new order with multiple
      references, and map each requirement to the evidence in
      `progress/impl_create_order.md` (R51–R56).

## Revision 2026-11-29 — two-hour order form links (R57–R59)

- [x] Backend (1–2h): share the expiry predicate across public resolution
      and authenticated lookup. Verify before, exactly at, and after the
      deadline on all public routes, and verify the dashboard lookup uses
      an unexpired link or issues a fresh one (R43, R49, R57, R58).
- [x] Frontend and verification (1–2h): show and test the two-hour expiry
      notice in `Formulario de pedidos`. Verify both copy controls and
      explicit rotation, update `docs/data_model.md`, and record tests
      and traceability in `progress/impl_create_order.md` (R42, R48, R50,
      R57–R59).
