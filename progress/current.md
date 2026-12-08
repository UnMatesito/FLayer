# Current

**Feature:** `order_retention` — implemented and independently approved.

All 466 backend and 169 frontend tests passed. The migration passed on an
isolated database. Preview, bounded cleanup, and retries are implemented.
Apply and scheduling stay disabled pending the rollout checks in
`docs/order_retention_operations.md`. See `progress/impl_order_retention.md`.

The owner accepted the completed PDF export on 2026-12-07. Print quotes use
a serrated receipt with cost totals, delivery charges, and budget notes.
See `progress/impl_export_final_budget.md` and
`progress/review_export_final_budget.md` for verification and acceptance.

Each public form link expires two hours after issuance, including links
already shared. Public intake rejects expired links and the dashboard issues
a fresh link when no valid link is available. The human confirmed the live
browser check. See `progress/impl_create_order.md`.

The public form warns customers when a link is invalid and asks them to
request a new one. All 21 order form tests and TypeScript passed.

Order attachments now write to `src/uploads/order_attachments`. The static
`/uploads` mount blocks that subdirectory, and downloads remain authenticated.
Legacy files move into the new folder when accessed. Five existing local
attachments were moved. The 59 order integration tests passed.

Both order forms page the shared product cards in up to four columns and two
rows, based on available width. Arrow navigation preserves selected items.
All 22 focused picker and form tests and TypeScript passed.

The upload correction aligns the Next.js rewrite limit with the order API's
200 MiB file limit and preserves files across successive picker selections.
The live rewrite test forwarded a multipart request above 10 MiB in full.
Public and operator print order forms accept multiple model links. Order
details show each URL, and migration 029 preserves existing single-link
orders. Independent tests passed 400 backend and 38 focused frontend
checks. Live browser verification remains open.

Order details now show responsive model and reference photo grids under
`Archivos`. The detail tests and TypeScript passed. The development database
was verified at Alembic revision 029 with `orders.model_links` as `text[]`.

Token writes now run one at a time per operator. PostgreSQL regressions verify
that both concurrent creations remain usable and overlapping rotations revoke
earlier links. The independent re-review passed 385 backend tests and all six
StoreLink tests. Live browser verification remains open. See
`progress/impl_create_order.md`.

The requested public order form changes are specified in
`specs/create_order/{requirements,design,tasks}.md`: optional print model link,
model files and reference images; `Lo paso a buscar`; optional needed-by date;
and a referral question with tenant-scoped statistics in Reportes. Existing R1
and R16 were reconciled with the revision. The human approved implementation;
the independent re-review approved it after upload validation fixes. Backend:
374 tests passed, 91% coverage. Frontend: 146 tests passed with the previously
documented homepage hero assertion failure; build and TypeScript passed.
Live fresh migration and browser/Mailpit checks remain unverified as recorded in
`progress/impl_create_order.md`. That prior revision was completed; the new
R42–R50 revision moves `feature_list.json` to `in_progress`.
The prior `order_payments` R29–R30
revision was committed as `1442dde`.

Circular payment indicator revision (2026-11-23, approved) →
`specs/order_payments/{requirements,design,tasks}.md`. The shared payment
summary shows the confirmed percentage in a circle in order detail and the
row payment dialog. When no final total is available, it shows the existing
text. The revision passed 30 affected frontend tests and 33 payment backend tests;
the independent reviewer approved it. The prior implementation was independently reviewed and approved on
2026-11-23 after human approval of the original spec on 2026-11-22.

Payment and closure spec (2026-11-22) → `specs/order_payments/{requirements,design,tasks}.md`.
The operator records the cumulative amount received in order details. The
percentage is derived from that amount and the latest budget final price for
print orders or the order total for product orders. Closing is an explicit
transition from `delivered` once the recorded amount covers the known total.
The existing status history records the closure.

Implementation and verification → `progress/impl_order_payments.md`.
All 354 backend tests passed. Fresh and upgrade migrations passed on isolated
databases, and both order flows passed in Firefox. The production frontend
build passed. The frontend suite had 125 passes and the existing homepage
hero assertion failure.

Printing status fix: filament deduction now accepts the saved decimal weight.
The regression verifies the transition, remaining stock, and consumption
movement for both saved and submitted weights. All 107 related backend tests
passed.

Order-list payment entry revision (R23–R26): `Pedidos` and the dashboard's
`En el taller` list now open the shared payment form from the selected row.
All 40 affected frontend tests, TypeScript, and the production build passed.
Firefox verified both lists at 320px with fixture API responses because
Docker Desktop returned HTTP 500 during this revision.

R27 hides the payment icon for `Nuevo` orders in both lists. All 42 affected
frontend tests and TypeScript passed.

R28 makes `Nuevo` payments read-only. Print orders can record advances in
`Presupuestando` before a budget is saved, and product orders can record
payments in `Listo`. All 88 related backend tests and 24 frontend tests passed.

Order detail layout (2026-11-23): order information, payment, delivery, and
history are grouped on the left, with the print budget on the right on wide
screens. The layout stacks below 1280 px and uses one column for products.
All 21 affected frontend tests and the production build passed. Firefox
checked seven widths plus the mobile breakpoint boundary with fixture data.

Earlier export spec checkpoint: `export_final_budget` was `spec_ready`; its `order_payments` dependency is complete.
The PDF decisions are captured in the spec, including per-order free-text
payment agreements, category-specific export statuses, and visible extra
costs. See `specs/export_final_budget/{requirements,design,tasks}.md`.

SDD status check (2026-11-22): Only `order_payments` is in progress. The export spec
covers R1–R19, including separate product and print PDFs. Current R11 specifies
`Presupuesto_{business}_{client}_v{version}.pdf`. The revision notes below and
the design's open-questions section still contain earlier proposals. Review the
spec for approval or changes. `multi_language` remains pending.

## Active

- `export_final_budget` (2026-11-21): SDD spec prepared (R1–R10) →
  `specs/export_final_budget/{requirements,design,tasks}.md`. Scope: server-rendered
  PDF export of the latest/final budget via
  `GET /api/orders/{order_id}/budget/export?format=pdf` + UI `Exportar PDF` button.
  No schema changes; CSV out of scope. `feature_list.json` moved `pending` → `spec_ready`.
  Human revision (2026-11-21): added R11 — exported filename contract
  `presupuesto_<NombreyApellido>_v<version>.pdf` (customer `customers.name`
  slugged: accents folded, unsafe chars → `_`, fallback `Cliente`; same name in
  `Content-Disposition` and browser-saved file). Still `spec_ready`.
  Human revision (2026-11-21): added R12 (client name/email/phone in PDF; phone
  line omitted when blank) and R13 (required PDF sections + client-facing item
  lines from `orders.line_items`, internal cost/margin excluded, currency
  formatting). Design captures the supplied reportlab template (A4, built-in
  `Helvetica`/`Helvetica-Bold` — no vendored font files, `PRESUPUESTO` band,
  logo, info/client blocks, items table, totals); logo only when
  `users.logo_path` is PNG/JPEG. Human revision (2026-11-21): added R14 — PDF
  accent uses the tenant's `users.primary_color` (band fill, info labels, final
  total) instead of fixed RED; falls back to Flayer orange `#E66B2E` when
  null/invalid (same default as the email service); band text stays white,
  DARK/zebra/grid/muted unchanged. Still `spec_ready`. Open
  questions pending human answers (totals/footer, filename discrepancy, null
  phone, extra_costs lines). Paused for human approval before implementation.

- Performance seed (2026-11-17): `src/backend/scripts/seed_performance.py`
  creates a large realistic workshop for `test@flayer.com` (defaults: 3,000
  orders/365 days, 500 customers, 48 products, 24 filaments, 8 printers) with
  budgets, status history, stock movements, queue history, notes, maintenance,
  and a store token. `make seed-performance` runs it. Verified against the
  test Postgres DB: migrations applied, small seed, reset/idempotency run, and
  full default seed (3,000 orders) completed in ~3.6s. Reports overview query
  against the seeded data also succeeded.
- `reports` revision R33–R38 (2026-11-17): Nivo charts on `/dashboard/reports`
  (revenue metric/line-bar/cumulative/compare-previous controls, status donut,
  materials bar), new `top_products` aggregation + chart/list. Verification:
  319 backend tests, 111 frontend tests, `tsc`, `next build`, ruff all green
  (1 pre-existing frontend hero test failure, unrelated).

## Done this session

- `reports`: SDD spec prepared (R1-R16, 16 requirements) → `specs/reports/{requirements,design,tasks}.md`; backend `GET /api/reports/overview` + `GET /api/reports/export`, frontend `/dashboard/reports`. `feature_list.json` moved to `spec_ready`. Paused for human approval before implementation.
- `reports`: human feedback — no DB columns/tables for report calculations. Spec revised: explicit "no persisted calculations, compute on read in `reports_service`" constraint in requirements/design/tasks, "Computed at read time — never stored" table in design, clarified `schemas/reports.py` = Pydantic API models only, fixed `customers.name` reference. Zero schema changes; still `spec_ready`.
- `docs/future_improvements.md`: new post-MVP backlog doc (idea only, not in `feature_list.json`). Consolidated the non-MVP items scattered across `docs/architecture_full.md` and every `specs/*` "Out of scope"/"Future" section: spreadsheet export, FX/multi-currency, material cost reconciliation, scheduled reports, client portal, invoicing/AFIP, multi-tenant SaaS, multi-filament orders, barcode/QR, auto purchase orders, printer maintenance/remote monitoring, resin printing, printer integration/slicer, dark mode, real-time updates, SMS/TOTP, email template CMS, and more. Promotion rule documented (create feature + SDD flow when it becomes real work).
- `reports`: human-requested "Financial Progress" added as R17–R32 (revision 2026-11-15). Realized = delivered print orders with a budget, attributed to first `printing` transition; cost = canonical budget `total_before_margin`; delivery charges included; product/unbudgeted excluded from margin but `unbudgeted_delivered` counted; `delivered_orders` operational count by delivery date; previous equivalent window + growth (null when previous=0) for Ganancia bruta, Ticket promedio, Pedidos entregados; new `financial` object in the existing overview response, section inside `/dashboard/reports`. Zero schema changes; still `spec_ready`.

**Post-done fixes (no feature):** three human-reported fixes on `stock_management`
/ `dash_enhancement`, specs updated inline, no SDD cycle opened.
1) Filament uniqueness is now `user_id + color_name + brand + filament_type`
   (migration 024; create *and* patch reject 409, same name+brand allowed with a
   different material). 2) Add-Filament price default is currency-aware
   (`FILAMENT_DEFAULT_PRICE_PER_KG`, 19000 ARS / 25 USD) instead of the old
   19000-on-open / 25-after-save flip-flop. 3) Favicon persistence: favicon-only
   validation now accepts SVG/ICO/GIF/AVIF, `get_file_url` returns null for
   missing files (stale DB path no longer 500s `/api/auth/me`), `/uploads` is
   served with nosniff + sandbox CSP + same-origin CORP, and the tab icon
   survives Next.js metadata re-injection (`applyFavicon` collapses duplicate
   icon links + head `MutationObserver` in `AuthProvider`).
4) OTP email beautification: replaced plain-text-only verification email with a
   Hallmark-compliant responsive HTML + text multipart email (`render_otp_email_template`
   in `email_templates/__init__.py`) matching `email_notifications` aesthetics (Flayer logo,
   brand accent line, centered 36px tabular monospace code card with 10-minute expiry
   notice, security callout, and safe recipient handling). Verification: 322 backend tests,
   115 frontend tests, ruff clean.
5) Filament treemap legibility: replaced single-line centered label with custom
   top-aligned node hierarchy (`TreemapNode` in `FilamentsTreemap.tsx`) displaying
   Material (bold 11-12px top line), Brand (medium 10px second line), and Color
   (regular 9.5px third line) plus optional monospace grams, with per-tile luminance
   contrast detection, subtle text shadow, soft rounded corners, and adaptive truncation.
   Replaced circle color indicator with `FilamentIcon` SVG spool in the breakdown table
   and treemap tooltip. Verification: 115 frontend tests, tsc, next build all pass.
6) Order detail UX polish (2026-11-21): removed Filamento row from the Pedido tab
   (filament is managed in the Presupuesto tab, not the order info panel); replaced the
   vertical card-stack "Historial de Estados" with a horizontal scrollable timeline — a
   connecting line through dots with status chips and date/operator labels below; renamed
   section to "Historial de Pedidos"; moved Acciones to a sticky translucent footer bar
   at the bottom of the viewport for quick access. No backend changes. Verification:
   115 frontend tests pass, tsc clean (1 pre-existing R20 hero failure unrelated).

**email_notifications:** DONE — branded customer emails (order received, status change, budget notification on quoting→printing) using dashboard design system (logo, brand color, brand inks, monospace IDs, HTML+text multipart), safe no-op for missing emails, skip flag preserved, order status history recorded and displayed as card timeline in order detail. Implementation per `specs/email_notifications/tasks.md`. Verification: 264 backend tests, 97 frontend tests, tsc, build, ./init.sh pass. Marked `done` in `feature_list.json`.

**registration:** DONE — public signup implemented and reviewer APPROVED
2026-09-28 with inline verdict in `progress/impl_registration.md`. Feature
supports `/register`, normalized unique emails, currency persistence, OTP email
send/resend/verify, dashboard redirect after successful verification, and a
frontend-only language selector placeholder. Post-approval access fixes added
`/` → `/register` and `/login` → `/register` links; a later fix restored the
missing profile color field in `/register`; another fix restored business name
capture in registration. Reviewer re-approved R12/R13, the profile color fix,
the business-name fix, and the duplicate-email copy change. Marked `done` in
`feature_list.json`.

**printer_queue:** DONE — R1-R14 + R7a, reviewer APPROVED 2026-09-25 after 5
mutation-testing rounds, marked `done` in `feature_list.json`. Human confirmed
the implementation. One real implementation gap was found and fixed during
review (R12 removal/exit animation). `progress/review_printer_queue.md`.

**create_order:** DONE — R8-R24 revision implemented, reviewer APPROVED (re-review
2026-09-09), manual Layer-3 verification completed by the human; marked `done`
in `feature_list.json`.

**generate_budget:** DONE — R12-R15 revision reviewer APPROVED 2026-09-09
(1 rejection for missing R11 traceability + untested R13-R15 frontend clauses →
fixed with R11 entries + Vitest/Testing Library frontend tests → re-review
APPROVED). Marked `done` in `feature_list.json`.

## Done this session

- `email_notifications`: SDD initialized 2026-10-09. Created `requirements.md`, `design.md`, and `tasks.md`; moved feature to `spec_ready`; paused for human approval before implementation.
- `email_notifications`: human approved spec 2026-10-09; moved to `in_progress` and launched implementer.
- `email_notifications`: implementer completed backend/frontend work:
  - Created `order_status_history` model and migration (table already existed in DB, migration stamped)
  - Email design system with HTML templates using logo, brand color, brand inks (AA/AAA contrast), monospace order IDs
  - Three notification events: order_received, order_status_change, budget_notification (quoting→printing only)
  - Safe no-op for missing recipients with logging (R6)
  - Preserved manual-order skip flag behavior (R2)
  - Invalid transitions reject without sending emails (R4)
  - Budget generation/revision does not send emails (R5a)
  - Status history recorded on every status change (R7)
  - GET /api/orders/{order_id}/history endpoint with operator names (R7)
  - Frontend: order status history timeline cards in order detail page
  - Updated test mocks for new email service signatures
- Verification: 264 backend tests, 97 frontend tests, tsc, build, ./init.sh pass. Marked `done` in `feature_list.json`.

- `registration`: spec prepared 2026-09-28 for public signup. Scope: change `POST /api/auth/register` to create a user with required currency, enforce normalized unique emails, send an email OTP, set an OTP-pending auth cookie, add `/register` UI with currency options/default plus a frontend-only language selector placeholder, reuse `/verify-otp`, and redirect to `/dashboard` after correct OTP verification. Marked `spec_ready`; pending human approval before implementation.
- `registration`: human approved the public signup spec; moved to `in_progress` and launched implementer.
- `registration`: implementer completed backend/frontend work and reviewer APPROVED with no recommendations. Verification: 264 backend tests, 73 frontend tests, `tsc`, build, and `./init.sh` pass; frontend lint tooling is currently unavailable because `next lint` is unsupported by the current Next CLI and `npx eslint .` is missing `@eslint/eslintrc`. Marked `done`.
- `registration`: post-approval access fixes implemented after human feedback: public landing page now links to `/register`, and `/login` shows `No tienes cuenta? Crear una` linking to `/register`. Added R12/R13 specs, tests, traceability, and reviewer re-approval.
- `registration`: post-approval profile color gap fixed after human feedback: `/register` now includes `Color del perfil` and sends selected `primary_color`; focused register test passes and reviewer re-approved R1/R3.
- `registration`: post-approval business-name gap fixed after human feedback: `/register` now includes `Nombre del Negocio`, sends trimmed `business_name`, and backend persists/returns it; targeted backend/frontend tests pass and reviewer re-approved R1/R2/R3/R6.
- `registration`: post-approval duplicate-email copy improved after human feedback: `POST /api/auth/register` now returns `Este email ya está siendo usado.` and the register form surfaces it. R4 now pins the message, backend + frontend tests assert it, and stale `Nombre del taller` test queries were realigned to the shipped `Nombre del Negocio` label. Reviewer re-approved.
- `registration`: register UI reworked after human feedback — shared tonal `BrandColorPicker` (with `react-color-palette`) adopted by `/register`, `/dashboard/profile` and the filament drawer, and the page now runs a color-driven animated aurora. R14/R15 added, reviewer re-approved, 85 frontend tests.
- `registration`: register view is now full width with no horizontal scrolling (R16): responsive padding replaces the `max-w-6xl` cap, the root uses `overflow-x-clip` instead of `overflow-hidden`, grid tracks are `minmax(0, …)` so nothing can push the page wider than the screen, and the picker preview row wraps.
- `registration`: dark-mode contrast and brand-ink color fixed after human feedback (R19). Public pages never set `data-mui-color-scheme`, so the dark overrides in `globals.css` never fired and a white 92% aurora wash sat under light-gray text (~2:1 on `Elegís el acento…`); dark values now also apply from `prefers-color-scheme`. `ColorService.toHsv` was being called with a hex string instead of an `IColor` and returned junk, which had been derailing the aurora hue. Brand-colored type now derives from the live pick via per-scheme inks computed to 5.5:1. Measured in Firefox: 7 text elements × 2 schemes pass AA, 4 picks × 2 schemes pass for the brand ink. 96 frontend tests.
- `registration`: register form split into two cards — identity (nombre, negocio, email, contraseña) and preferences (color, moneda, idioma) — with `Crear cuenta` and the sign-in link in one action row spanning both, vertically centered in the right column (R17). Restored `card-lift` on the top card. Verification: 88 frontend tests, `tsc`, build, `./init.sh` pass.
- `registration`: the animated brand hairline (`.card-accent-edge` and `.flow-rule`) was rejected by the human as ugly and removed from the page and from `globals.css`; a test now guards against it creeping back. The register layout was also beautified onto the token system: a `bg-canvas/70` tray grouping both cards plus the action row, the two cards side by side above `md` and stacked below, `html/body { overflow-x: clip }`, `autoComplete` attributes, a password helper, and a 3-item promise list balancing the narrative column (R18).
- `printer_queue`: spec prepared 2026-09-25 for per-printer universal queues: linked `printing` orders, manual non-order items, drag-grabber reorder, move between printers, complete/cancel, and automatic queue cleanup when linked orders leave `printing`; later approved for implementation.
- `printer_queue`: spec revised 2026-09-25 to remove backend `position` and reorder endpoint. Backend/default order is `created_at ASC`; drag order is frontend-local memory per printer.
- `printer_queue`: UI spec revised 2026-09-25 so the drawer `Cola` route opens a selected-printer queue, defaults to an active registered printer, and uses animated long queue cards with a custom 2x3-dot drag grabber.
- `printer_queue`: implementation started 2026-09-25 after human approval.
- `printer_queue`: backend/frontend implemented; targeted backend tests, full backend suite, frontend tests, and frontend build pass. Manual UI verification remains pending.
- `printer_queue`: redesign requested 2026-09-25: completing a linked queue item must move the order to `ready`, and starting `printing` from order detail must ask for a printer in a modal and create the queue item there rather than from the queue page.
- `printer_queue`: redesign implemented; targeted backend tests, full backend suite, affected frontend tests, and frontend build pass. Manual browser verification remains pending.
- `printer_queue`: pagination added to selected-printer queue; default 10 visible items after local drag order is applied. Affected frontend tests and build pass.
- `printer_queue`: human confirmed implementation completed; ready for review/approval step.
- `printer_queue`: reviewer APPROVED 2026-09-25 after 5 rounds. Rounds 1-4 rejected for coverage gaps (R8 `delivered`, R9 inactive-printer/no-mutation, R6/R7 memory pruning, R14 saved-order-before-pagination + next page, R10 read isolation, R5 `created_at` fallback, R12 refetch, R11 grabber/summary/layout/source chip, R12 no-backend-reorder). Round 4 found a real gap — the R12 removal/exit animation did not exist; implemented `animateOutThenRefresh` with `exitingIds` + `REMOVAL_ANIMATION_MS` and deferred invalidation. Final: 260 backend tests, 65 frontend tests, build + tsc + ruff clean, 89% coverage. 7 non-blocking recommendations recorded in `progress/review_printer_queue.md`. Marked `done`.
- `brand_identity`: DONE → hero restructured (full-width bg-plate, nozzle SVG with evenodd cutout, rounded bar, responsive sm/lg), logo cache-bust fix (storage_service.py `?v={mtime}`), manual updated (removed "Panel del taller", added "Pedidos" + "Productos"). Build clean, committed.
- `create_order`: DONE → R7 store-token hardening implemented: `public_store.py` token=None → 404 (removed ANONYMOUS_USER_ID), `orders.py` removed anonymous user fabrication (user not found → 404), `StoreTokenFactory` created, 4 new 404 tests (missing/unknown token for orders + products), existing tests updated with valid tokens. 207/207 tests pass.
- `create_order`: spec revision prepared 2026-09-09 (R8-R24) for order category selection, print service checkboxes, dimensions, delivery type, and operator delivery-cost capture after posting; amended before approval so delivery-cost capture uses only `embalaje` + `Precio Envio` and `3d printing` defaults selected for `print` orders. Status remains `spec_ready`; pending human approval before implementation.
- `generate_budget` / `region_parameters`: spec revision implemented 2026-09-09 for per-budget earnings margin presets/custom value, post-processing costs, ML price removal, and removing regional margin multipliers. `generate_budget` is `in_progress` pending review; `region_parameters` contract changes are implemented and remain `done`.

## Context (prior sessions, all committed)

- `region_parameters`: DONE → `progress/impl_region_parameters.md` (R1–R17, 203 tests, coverage api/budget.py 96% / budget_service.py 93% / api/auth.py 97%, tsc + build clean, reviewer APPROVED 2026-08-12). Marked `done` in `feature_list.json`.
- `dashboard`: DONE → `progress/impl_dashboard.md` (R1–R23, 181 tests, build clean, coverage 98%, reviewer APPROVED). Manual UI/branding pass completed by human; marked `done` in `feature_list.json`.

## Prior context

- `printer_profiles`: done; 2026-08-04 review hardening done (non-finite nozzles → 422, brand/model ≤100 chars → 422)
- `generate_budget` R11: done (printer select); 1 rejection → fixed
- 203/203 baseline tests + implementation; build clean
- Rule in effect: review docs only when they contain recommended changes (verdicts inline in impl files)
- Note: `arquiminis` cancelled by human decision (2026-07-31) — feature no longer needed.

## Pending features

- `email_notifications` (depends on `order_status`)
- `reports` (depends on `dashboard`) — dep done, unblocked
- `dash_enhancement` (done — reviewer APPROVED 2026-09-10; custom favicon, global feedback popups, closeable low-stock popup notifications plus persistent product/filament/Insumo low-stock visibility, table-card filters, unified Historial movement filtering, error pages/error normalization, responsive CRUD drawers, creative detail cards, full responsive pass, and Hallmark audit; 5 browser-viewport verification tasks open for manual human pass)
- `multi_language` (pending — added to feature_list 2026-09-09; language selection in user settings; depends on `authentication`, `dashboard`)
