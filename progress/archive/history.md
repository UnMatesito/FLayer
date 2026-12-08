# Project History — Archived

Append-only logbook. Accessed only when explicitly needed.

---

## Session 1 — [date]

**Feature:** `create_order`
**Transition:** `pending` → `spec_ready`

`spec_author` wrote:
- `specs/create_order/requirements.md` (R1-R6)
- `specs/create_order/design.md`
- `specs/create_order/tasks.md` (6 tasks, ~8h estimated)

Output: waiting for approval from Dev.

## Session 2 — 2026-07-13

**Feature:** `create_order`
**Transition:** `in_progress` → `done`

`implementer` wrote:
- Backend: models, schemas, API endpoints, email service (SMTP via Mailpit), Alembic migration
- Frontend: public order form, internal order form, active orders table, dashboard
- Tests: 8 integration tests, traceability R1-R6

`reviewer` (human):
- Manual verification: form submit ✅, DB row ✅, dashboard ✅, email via Mailpit ✅

Output: marked `done` in `feature_list.json`.

## Session 3 — 2026-07-15

**Feature:** `authentication`
**Transition:** `pending` → `done`

`implementer` wrote:
- Backend: OtpCode model, auth schemas, auth endpoints (login, OTP send/verify, me, register, logout), cookie-based JWT, deps update
- Frontend: AuthProvider + useAuth hook, login/verify-otp pages, ProtectedRoute, dashboard updated to use auth context
- Tests: 12 integration tests covering R1–R14

`reviewer` (human):
- Manual verification: login flow ✅, OTP via Mailpit ✅, logout ✅, protected routes ✅

Output: marked `done` in `feature_list.json`.

## Session 4 — 2026-07-16

**Feature:** `order_status`
**Transition:** `pending` → `done`

`implementer` wrote:
- Backend: OrderStatus model, status schemas + VALID_TRANSITIONS map, 3 endpoints (order detail, status update, list statuses), 2 Alembic migrations
- Frontend: order detail page at `/dashboard/orders/[id]`, inline status change in OrdersTable component
- Tests: 10 integration tests covering valid/invalid transitions, email notification, seeded statuses

`reviewer` (human):
- Manual verification: status transitions ✅, invalid transitions blocked ✅, email on change ✅

Output: marked `done` in `feature_list.json`.

## Session 5 — 2026-07-17

**Feature:** `create_order`
**Transition:** `code_ready` → `done`

Human confirmed finished. Project moved to idle. Next: `generate_budget`.

## Session 6 — 2026-07-17

**Feature:** `stock_management`
**Transition:** `spec_ready` → `done`

`implementer` wrote:
- Backend: Filament model with brand + settings (JSONB), Pydantic schemas, CRUD endpoints, stock movement/tracking, consumption/reversal logic
- Frontend: filament list with create dialog (brand + all print settings), filament detail page with settings editor, order detail page with filament selector for ready marking, archived filaments toggle view
- DB: 3 Alembic migrations (stock tables, brand/settings columns, unique constraint on user_id+color_name+brand)
- Tests: 31 stock tests (creation, duplicate detection with brand+name, weight adjust, stock movements, low stock, oversell, reversal)
- Skills: MUI v7 patterns, filament icon component, color picker input type
- Verification: backend — 62 total tests pass (1.17s), frontend — `next build` compiles 10 routes

`reviewer` (human):
- Manual verification: CRUD filaments ✅, stock adjustments ✅, movement history ✅, settings save/display ✅, archived view toggle ✅

Output: marked `done` in `feature_list.json`.

## Session 7 — 2026-07-18

**Feature:** `generate_budget`
**Transition:** `spec_ready` → `done`

`spec_author` wrote:
- Spec redesign: merged `region_parameters` into `generate_budget`
- Removed `budget_parameters` table, added `filament_items` JSONB, `manual_filament_cost`
- Multi-filament selection from product catalog with price snapshots
- Hardcoded defaults in service (ARS/USD), intermediates computed on read
- Currency selector (ARS/USD) in form

`implementer` wrote:
- Backend: Budget model, Pydantic schemas, BudgetCalculator service, 5 endpoints (POST/GET/PUT/PATCH/preview), status transitions (draft→sent→approved|rejected), Alembic migration
- Frontend: budget types + 5 API functions in api.ts, BudgetForm dialog (currency selector, multi-filament rows, manual cost toggle, live preview), BudgetBreakdown display, order detail page budget section, OrdersTable budget column with Presupuestar action
- Tests: 19 budget integration tests covering all R1–R10
- Coverage: 90%

`reviewer`:
- Full traceability check R1–R10 ✅
- All 38 tasks complete ✅
- pytest 81 passed, coverage 90% ✅
- Verdict: APPROVED

## Session 8 — 2026-07-29

**Feature:** `product_management`
**Transition:** `pending` → `done`

`implementer` wrote:
- Backend: FixedProduct model, schemas, CRUD endpoints, image upload via storage service, `fixed_product_id` + `total` on orders, Alembic migration
- Frontend: products list page, product detail page with stock adjust dialog and image upload, product card grid in order forms
- Tests: 16 integration tests covering R1–R10
- Commit: `ef4fb2c` wip: product management feature

`reviewer` (human):
- Manual verification: CRUD products ✅, image upload ✅, stock adjust ✅, order with fixed product ✅

Output: marked `done` in `feature_list.json`.

## Session 9 — 2026-07-31

**Feature:** public store link (unplanned, part of product_management leftovers)
**Transition:** uncommitted → committed

Uncommitted work from previous sessions committed in one go:
- Backend: StoreToken model, store-token API (get/regenerate), `resolve_user_id_from_token` for public products/orders, FRONTEND_URL setting, allow `new` → `ready` transition for product orders
- Frontend: StoreLink dashboard component (copy/regenerate link), order-form Suspense fix, product stock adjust fixes (error display, missing commit)
- Commit: `92d122c` feat: public store link

## Session 10 — 2026-07-31

**Feature:** orders refactor (maintenance)
**Transition:** uncommitted → committed

- Fixed critical React hooks violation ("Rendered fewer hooks than expected") in `InternalOrderForm` — `useMemo` was called after an early return; also fixed conditional `useQuery` in `BudgetCell`
- Extracted shared order utilities (`src/frontend/src/utils/order.ts`), shared `ProductSelector` component, backend order creation helpers, `has_budget` flag on order list (eliminates N+1 budget queries)
- 94 backend tests pass, frontend `tsc --noEmit` clean
- Commit: `e7b2e5d` refactor: orders

Output: `arquiminis` cancelled by human (feature no longer needed); `printer_profiles` spec written → `spec_ready`.

## Session 11 — 2026-07-31

**Feature:** `printer_profiles` (spec) + agent behavior (docs)
**Transition:** `spec_ready` → committed; rules updated

- `spec_author` wrote `specs/printer_profiles/{requirements,design,tasks}.md` (R1–R14, 29 tasks)
- `feature_list.json`: `arquiminis` → `cancelled`, `printer_profiles` → `spec_ready`; `progress/current.md` updated
- Agent behavior: added "Commit rule" to `AGENTS.md` and `.agents/agents/leader.md` — archive `progress/archive/history.md` BEFORE every commit
- This entry was archived before the commits were made, per the new rule

Output: waiting for human approval of `printer_profiles` spec.

## Session 12 — 2026-08-04

**Feature:** `printer_profiles` (impl + review) and `generate_budget` R11 (printer select)
**Transition:** `in_progress` → `done`

- `implementer` implemented `printer_profiles` full-stack: backend (8 tenant-scoped endpoints, `Printer`/`PrinterMaintenance` models, schemas with nozzle/machine-param/image validation, printer catalog constant), 2 Alembic migrations (`012`, `013` — chained on true head `46ac01109cd2`), 41 new tests, frontend (card grid, create/edit dialog with freeSolo brand/model + nozzle presets + image preview, detail page with maintenance table, "Impresoras" nav)
- `implementer` implemented `generate_budget` R11: printer select in budget form, params/defaults snapshot on create, per-field fallback, foreign/nonexistent printer → 404, PUT re-snapshot path, stale `final_price` fix via `CALC_AFFECTING_FIELDS` gate + regression tests
- `reviewer` APPROVED both: `progress/review_printer_profiles.md`, `progress/review_budget_r11.md` (R11 had 1 rejection → fixed: missing PUT tests + stale `final_price` bug, re-reviewed APPROVED). Non-blocking notes: nozzle "NaN"/"Infinity" → 500/accepts-invalid; brand/model >100 chars → DB 500 instead of clean 422 (left for future hardening)
- 147/147 tests pass, `pnpm build` clean, coverage > 70% on touched files; all tasks `[x]` in both task lists
- Commit subject: `feat: printer_profiles + generate_budget R11 (printer select)` — entered before commit per archive-first rule

Output: `printer_profiles` marked `done` in `feature_list.json`.

## Session 13 — 2026-08-04

**Feature:** `printer_profiles` review hardening + process rule (review docs)
**Transition:** follow-up work → committed; review markdowns eliminated

- Implemented both recommended changes from the printer review: non-finite nozzle sizes (`NaN`/`Infinity`/`-Infinity`) → 422 via `value.is_finite()` (`printer_service.py`); `brand`/`model` >100 chars → 422 in `PrinterCreate`/`PrinterUpdate` (`schemas/printer.py`). 4 new tests → **151/151 pass**, `printer_service.py` 95%, `schemas/printer.py` 93%
- New rule (docs): `progress/review_<feature>.md` is created only when the review produced recommended changes; clean approvals are recorded as an inline `## Reviewer verdict` in the impl file. Updated `reviewer.md`, `leader.md`, `CHECKPOINTS.md`, `docs/specs.md`
- Eliminated all `progress/review_*.md` (`printer_profiles`, `budget_r11`, `product_management`); verdicts migrated inline into the three impl files
- Fixed `init.sh` harness: `cancelled` features no longer require spec files
- Commits: printer hardening fix, review-doc rule + cleanup, init.sh fix

Output: repo clean of review markdowns; new rule in effect from this session.

## Session 14 — 2026-08-08

**Feature:** `dashboard` (impl, committed now) + landing redesign + `app_entry` spec
**Transition:** dashboard impl → committed (awaiting review + manual pass); `app_entry` → `spec_ready`

- Committed the `dashboard` implementation (was uncommitted in the working tree): backend overview API (`dashboard_service`, low-stock counts), tenant branding (`logo_url` + storage), supply movements (migration `015`, list/movement endpoints, `016` quantity nullable), migration `014_add_user_branding`, dashboard pages + profile, MUI v7 + Tailwind v4 system setup (`@mui/material-nextjs`, `@tailwindcss/postcss`, `globals.css`, theme rewrite), dashboard frontend (orders/stock/products/printers lists, orders table, LayerBarChart, auth + providers rework), 2 dashboard test suites + budget factory
- Landing redesign (this session): `/` rebuilt on the Boneyard DNA (Split Diptych: hero + launcher panel + steps + feature rows), pure black/white replaced with gray-900/gray-50 tokens, IBM Plex Mono → Overpass Mono, zero arbitrary Tailwind values, Hallmark stamp + `.hallmark/log.json`
- `app_entry` feature spec written by `spec_author` (R1–R7): `/` simplified to a non-selling entry point, `FlayerLogo` component with theme tokens, dashboard Logotype fallback; frontend-only (full-stack exception documented)
- Added agent skills: `hallmark`, `material-ui-nextjs`, `material-ui-tailwind` (skills-lock.json updated)

Output: commits made per logical group; `app_entry` waiting for human approval.

## Session 15 — 2026-08-10

**Feature:** `dashboard` (human manual pass)
**Transition:** `in_progress` → `done`

- Human completed the dashboard manual pass (UI/branding checks) themselves and marked the feature `done` in `feature_list.json`
- Manual verification checklist checked in `progress/impl_dashboard.md`
- Both deps (`stock_management`, `generate_budget`) done → `reports` now unblocked; `app_entry` still awaiting human approval

Output: dashboard done; repo clean.

## Session 16 — 2026-08-12

**Feature:** `region_parameters` (+ ongoing UX work)
**Transition:** `spec_ready` → `done`

- Implemented (uncommitted, awaiting split into commits): 6 currencies (EUR/BRL/GBP/MXN per-currency seeds, migration `017` budget_parameters + `018` currencies), `users.currency` + budget parameter upserts, profile block "Parámetros del Maker", BudgetForm preselect, docs/data_model update
- Reviewer (agent) full traceability R1–R17: 203 passed, coverage api/budget.py 96% / budget_service.py 93% / api/auth.py 97%, tsc clean → verdict APPROVED inline in `progress/impl_region_parameters.md` (no review doc per rule)
- Also this session (UI polish, not SDD-tracked): shared `Pagination` component (10/50/100, defaults: orders 10, rest 50) applied to orders/filaments/supplies/movements; orders + profile pages 2-column layouts; profile "Información del Maker" card; business_name on User (migration `019`) + browser tab title "Business Name — Flayer"; orders page design pass (card header w/ live count, empty-state invite, outlined type chips)
- Fixed duplicated `usePagination` hooks-order violation in FilamentsPage (hook after early return)

Output: `region_parameters` marked `done` in `feature_list.json`; `current.md` updated.

## Session 17 — 2026-08-12

**Feature:** `brand_identity` (manual pass) + `create_order` R7 (hardening)
**Transition:** brand_identity `in_progress` → `done`; create_order `spec_ready` → `done`

- brand_identity manual pass completed:
  - Hero restructured: full-width `bg-plate` section, nozzle SVG (evenodd cutout), rounded bar, responsive `sm`/`lg`
  - FlayerLogo component + SVG assets (iso_black, iso_white, logo)
  - Dashboard layout: Logotype in sidebar + app bar
  - Logo cache-bust fix: `storage_service.py` `get_file_url` appends `?v={mtime}`
  - Manual entries updated: removed "Panel del taller", added "Pedidos" + "Productos"
  - Cleaned up unused CSS animations (print-line-strip, nozzle-fade)
- create_order R7 store-token hardening implemented:
  - `public_store.py`: `token=None` → 404 "Invalid store token" (removed `ANONYMOUS_USER_ID`)
  - `orders.py`: removed anonymous user fabrication (user not found → 404)
  - `StoreTokenFactory` created, 4 new 404 tests (missing/unknown token for orders + products)
  - Fixed 3 logo URL assertions for cache-bust param
  - 207/207 tests pass
- Specs updated: brand_identity (renamed from app_entry), create_order R7 tasks marked done, dash_enhancement new spec

Output: both features marked `done` in `feature_list.json`; ready to commit.

## Session 18 — 2026-09-09

**Feature:** `generate_budget` (R12–R15 margin/post-processing revision) + `create_order` (R8–R24 revision approval)
**Transition:** `generate_budget` `in_progress` → `done`; `create_order` `spec_ready` (approved, awaiting pipeline)

- generate_budget review rejected (first pass): R11 missing from R→test traceability map; R13–R15 frontend requirement clauses had no automated tests (no frontend test harness existed)
- Implementer follow-up fixed all findings: added R11 traceability entries; added minimal Vitest + Testing Library harness (`vitest.config.ts`, `vitest.setup.ts`, deps in `package.json`, `pnpm test`) and component tests for BudgetForm (R13 preset buttons ↔ numeric margin input + custom `6` behavior; R14 post-processing toggle-off zero submit; R15 no ML price line) and BudgetBreakdown (R15)
- Re-review APPROVED 2026-09-09: 214 backend tests passed (88% coverage), `pnpm test` 5 passed, tsc clean, build clean; fresh inline `## Reviewer verdict` appended to `progress/impl_generate_budget.md`; rejection record retained in `progress/review_generate_budget.md`
- create_order spec revision (R8–R24) prepared and amended (delivery-cost = `embalaje` + `Precio Envio` only; `3d printing` defaults selected for `print`); human APPROVED

Output: `generate_budget` marked `done`; `create_order` advanced to `in_progress` (implementation).

## Session 19 — 2026-09-09

**Feature:** `create_order` (R8-R24 revision)
**Transition:** `in_progress` → `done`

- Implemented approved R8-R24 revision via implementer (TDD, task by task):
  - Backend: migration `021_add_order_intake_fields` (7 columns + backfill + check constraints, no `peso`), model/schema validators (category, min one print service, product forces services false, delivery type), `PATCH /api/orders/{id}/delivery-cost` (401/404/409/422), `GET /api/orders/{id}` returns new fields
  - Frontend: `OrderForm.tsx` category-first rewrite (`print`/`product`, `3d printing` default-selected, dimensions helper text, delivery selector), internal form mirrored, `DeliveryCostDialog` (embalaje + Precio Envio only), order detail shows `Agregar costo de Entrega` only for `Delivery` orders; Vitest tests (OrderForm, DeliveryCostDialog, order detail page)
  - Tests: backend 230 passed, frontend 22 passed; coverage orders.py 74%/model 100%/schemas 98%; tsc clean, build clean, ruff clean
- Reviewer rejected once (R18/R19 button visibility untested) → fixed with `dashboard/orders/[id]/page.test.tsx` → re-review APPROVED 2026-09-09 (inline verdict in `progress/impl_create_order.md`; rejection record in `progress/review_create_order.md`)
- Human completed manual Layer-3 verification (migration `021` upgrade + delivery-cost endpoint behavior + form/detail flow) → feature closed

Output: `create_order` marked `done` in `feature_list.json`.

## Session 20 — 2026-09-09

**Feature:** `order_status` (budget-gate revision) + feature list additions
**Transition:** no feature status change (order_status remains `done`)

- order_status revision: `quoting → printing` now rejected with 409 when the order has no generated budget (R8/R9 in `specs/order_status`); guard runs before filament lookup/stock deduction; order detail disables "Iniciar impresión" until a budget exists
- Tests: no-budget rejection, budget-present transition, stock printing tests updated with budget fixtures
- Feature list: added `multi_language` (pending; depends on authentication, dashboard) and `export_final_budget` (pending; depends on generate_budget)

Output: all work committed (generate_budget + region_parameters revision, order_status budget gate, create_order R8-R24, meta/feature-list).

## Session 21 — 2026-09-10

**Feature:** `dash_enhancement`
**Transition:** `spec_ready` → `in_progress` → `done`

- Spec revised: expanded from favicon-only to 30 requirements (R1-R30) covering favicon, global feedback popups, closeable low-stock notifications, table-card filters, unified Historial movement filtering, error pages/error normalization, responsive CRUD drawers, creative detail cards, full responsive pass, and Hallmark audit
- Implementation: backend (favicon column/endpoints, low-stock products, unified movement API, dashboard summary extensions), frontend (feedback provider, error normalizer, favicon wiring, Perfil card, inline filters, unified Historial multi-select, CRUD drawers, detail card redesign, 404/503/error states, responsive patterns)
- Tests: 239 backend tests pass, 40 frontend tests pass, `npx tsc --noEmit` clean, `npm run build` clean
- Reviewer: APPROVED (2026-09-10) with note that 5 browser-viewport verification tasks (R28-R29) remain open for manual human pass

Output: `dash_enhancement` marked `done` in `feature_list.json`.

## Session 22 — 2026-09-10

**Feature:** `dash_enhancement` (post-closeout DB fix)
**Transition:** none (`done` unchanged)

- Reported `ProgrammingError: column users.favicon_path does not exist` at login on the dev DB (running server had the new ORM model, Dev DB was missing the column)
- Root cause: favicon column was added to the `User` model + an inline `ALTER TABLE ... IF NOT EXISTS` band-aid in `main.py`, but no alembic migration was written (repo convention: every schema change ships a migration; dev DB was tracked at `021`)
- Fix: added alembic `022_add_user_favicon` (adds nullable `users.favicon_path`, chained on `021`), ran `poetry run alembic upgrade head` (dev DB now `022`), removed the redundant inline ALTER from `main.py`
- Verified: login ORM query now succeeds (no column error); only pre-existing auth rejection remains

Output: dev DB reconciled via migration `022`.

## Session 23 — 2026-09-10

**Feature:** `dash_enhancement` (favicon disappears on navigation)
**Transition:** none (`done` unchanged)

- Reported: after uploading a custom favicon it disappears when navigating between pages
- Root cause: `AuthProvider` applied the favicon only when `user.favicon_url` changed, but Next.js re-renders `<head>` from route metadata on every client-side navigation (restoring the default `icons.icon: '/logo.svg'` from `layout.tsx`), so the favicon reverted and nothing re-applied it
- Fix: `auth-context.tsx` now depends on `usePathname()` — the favicon (and browser title) re-apply on every route change
- Added regression test simulating a head wipe + navigation; 41 frontend tests pass, `tsc` clean, production build clean

## Session 24 — 2026-09-25

**Feature:** `printer_queue`
**Transition:** `in_progress` → `done`

`implementer` wrote:
- Backend: `printer_queue_items` migration `023`, `PrinterQueueItem` model, schemas, `PrinterQueueService`, and 5 endpoints (`GET /api/printer-queue`, `GET /api/printer-queue/eligible-orders`, `POST /api/printer-queue/items`, `PATCH .../move`, `PATCH .../status`), all tenant-scoped
- Order-status integration: `PATCH /api/orders/{id}/status` accepts an optional `printer_id` for `printing` and creates the linked queue item in the same transaction; non-printing order transitions close the linked queue item
- Frontend: `/dashboard/printer-queue` page (selected printer, long cards, 2x3-dot drag grabber, drag-order memory in `localStorage`, move/complete/cancel, manual add, inline errors, pagination at 10), sidebar `Cola` nav item, and a printer-selection modal on the order detail `printing` action
- Redesign decisions: completing a linked queue item moves its order to `ready`; orders only enter a queue from the order detail modal, never from the queue page; drag order is frontend-local (no backend `position` column or reorder endpoint)

`reviewer` (agent, mutation-testing based): APPROVED after 5 rounds — `progress/review_printer_queue.md`
- Rounds 1-4 rejected for coverage gaps: R8 `delivered` cleanup, R9 inactive-printer/no-mutation, R6/R7 memory pruning, R14 saved-order-before-pagination and next-page, R10 read isolation, R5 `created_at` fallback, R12 refetch, R11 grabber/summary/layout/source-chip, and R12 "no backend reorder request"
- Round 4 surfaced a real implementation gap: the R12 removal/exit animation did not exist. Implemented `animateOutThenRefresh` (`exitingIds` + `REMOVAL_ANIMATION_MS`) so completed/cancelled/moved cards fade and slide out before the refetch, and deferred invalidation accordingly
- Final verification: 260 backend tests pass (89% coverage), 65 frontend tests across 14 files, `pnpm build` and `tsc --noEmit` clean, `ruff` clean on touched files
- 7 non-blocking recommendations recorded in the review doc; no mutant survived the final suite

Output: `printer_queue` marked `done` in `feature_list.json`.

## Session 25 — 2026-09-28

**Feature:** `printer_queue`
**Transition:** `done` → committed

- Committed the completed `printer_queue` feature after SDD closeout: specs, implementation docs, review record, migration/model/schemas/service/API, order-status integration, frontend queue UI, order-detail printer modal, tests, data model docs, and project status files.
- Pre-commit SDD harness verification: `./init.sh` passed.

Output: feature ready in git history.

## Session 26 — 2026-09-28

**Feature:** `registration`
**Transition:** `spec_ready` → `done`

- Spec revised and approved for public signup: `/register`, normalized unique emails, required currency, frontend-only placeholder language selector, email OTP send/resend/verify, and dashboard redirect after successful OTP verification.
- Implementer wrote backend registration changes (`POST /api/auth/register` public signup, currency persistence, password hashing, OTP creation/email, unverified auth cookie, rollback on OTP email failure), frontend `/register`, auth-context registration support, and registration/OTP tests.
- Post-approval access fixes added visible account creation links from `/` to `/register` and from `/login` via `No tienes cuenta? Crear una`; R12/R13 specs, tests, and traceability added. Later post-approval fixes restored missing profile color and business-name fields in `/register`, sending selected `primary_color` and trimmed `business_name`.
- Reviewer APPROVED with no recommended changes; later R12/R13, profile-color, and business-name re-reviews also APPROVED. Verdicts recorded inline in `progress/impl_registration.md`.
- Verification: 264 backend tests pass with 95% total coverage under `poetry run pytest --cov`; touched backend files `api/auth.py` 100% and `schemas/auth.py` 95%; frontend targeted tests 10 passed, full frontend tests 73 passed, `npx tsc --noEmit` passed, `npm run build` passed, `./init.sh` passed. Frontend lint tooling is unavailable in the current repo config (`next lint` unsupported by current Next CLI; `npx eslint .` missing `@eslint/eslintrc`).

Output: `registration` marked `done` in `feature_list.json`.

## Session 27 — 2026-09-28

**Feature:** `registration`
**Transition:** `done` → `done` (post-approval refinement)

- Replaced the duplicate-email registration message `Email already registered` with `Este email ya está siendo usado.` in `src/backend/api/auth.py`, after human feedback that the error must state the email is already in use.
- Updated `specs/registration/requirements.md` (R4) and `specs/registration/design.md` to pin the user-facing message, and recorded the refinement in `progress/impl_registration.md` with a DUPLICATE EMAIL RE-REVIEW APPROVED verdict.
- Pinned the message at both boundaries: `test_register_duplicate_normalized_email_does_not_mutate_or_send_email` now asserts the response `detail`, and the register page test mocks/asserts the Spanish copy.
- Fixed 3 failing register page tests caused by stale `/Nombre del taller/` queries; tests now match the shipped `Nombre del Negocio` label.
- Verification: `poetry run pytest -q` → 264 passed; `poetry run pytest tests/integration/test_auth.py -q` → 18 passed; `npm test` → 75 passed (18 files); `npx tsc --noEmit` → passed; `./init.sh` → Verification OK. Frontend lint tooling still unavailable in the current repo config.

Output: no status transition; `registration` remains `done` and uncommitted.

## Session 28 — 2026-10-09

**Feature:** `registration`
**Transition:** `done` → committed

- Human approved the final registration implementation, including the public signup flow, profile color/business-name capture, duplicate-email copy, register/login visual treatment, and inline email OTP verification.
- Final auth UI refinement removed the standalone `/verify-otp` page from the app route tree. Successful login and registration now continue in-place by revealing the shared OTP card; successful OTP verification still redirects to `/dashboard`.
- Verification for the final refinement: `npm test -- src/app/login/page.test.tsx src/app/register/page.test.tsx` passed (14 tests), and `npm run build` passed with no `/verify-otp` route generated.

Output: registration approved by the human and ready to commit.

## Session 29 — 2026-10-09

**Feature:** `email_notifications`
**Transition:** `pending` → `spec_ready` → `in_progress` → `done`

`spec_author` wrote:
- `specs/email_notifications/requirements.md` (R1-R7): branded order-received, status-change, budget-notification (quoting→printing only) emails; safe no-op for missing recipients; manual-order skip flag; order status history timeline cards in order detail
- `specs/email_notifications/design.md`: email design system (logo, brand color, brand inks, monospace IDs, HTML+text multipart), email service interface update, `order_status_history` table population, `GET /api/orders/{id}/history` endpoint, frontend timeline cards
- `specs/email_notifications/tasks.md` (14 tasks)

Human approved spec 2026-10-09.

`implementer` wrote:
- Email design system in `src/backend/services/email_templates/__init__.py` with brand ink computation (WCAG 5.5:1)
- Updated `SmtpEmailService` with multipart/alternative emails: `send_order_received`, `send_order_status_change`, `send_budget_notification` (user passed explicitly, no new DB session)
- `order_status_history` model + migration `bb9b92020296` (table pre-existed, migration stamped)
- `PATCH /api/orders/{id}/status`: records history row on every transition, calls `send_order_status_change`, calls `send_budget_notification` on quoting→printing
- `GET /api/orders/{id}/history` endpoint with operator names, chronological order
- `POST /api/public/orders` and `POST /api/orders`: pass `user` to `send_order_received`
- Frontend: `fetchOrderStatusHistory` in `api.ts`, order detail page timeline cards (status badge, timestamp, operator, current status highlighted)
- Test mocks updated for new email service signatures

`reviewer` (agent): APPROVED 2026-10-09
- All 264 backend tests pass, 97 frontend tests pass (1 pre-existing home page failure)
- TypeScript build passes, `./init.sh` passes
- Traceability R1-R7 verified in `progress/impl_email_notifications.md`
- Minor non-blocking lint issues (unused imports) noted for follow-up
- No review doc created per clean-approval policy; verdict inline in `progress/impl_email_notifications.md`

Output: `email_notifications` marked `done` in `feature_list.json`.

## Session 29 (updated) — 2026-10-09

**Feature:** `email_notifications`
**Transition:** `pending` → `spec_ready` → `in_progress` → `done`

`spec_author` wrote:
- `specs/email_notifications/requirements.md` (R1-R9): branded order-received (print + product variants), status-change, combined status+budget notification (quoting→printing only) emails; safe no-op for missing recipients; manual-order skip flag; order status history timeline cards; work type display names; product order product cards
- `specs/email_notifications/design.md`: email design system (business logo from storage_service with cache-busting fallback to Flayer isotype, brand color, brand inks per-scheme for AA/AAA contrast, monospace IDs, HTML+text multipart following Mailmunch best practices), combined status+budget email, `order_status_history` table population, `GET /api/orders/{id}/history` endpoint, frontend timeline cards, work type display names, product order cards
- `specs/email_notifications/tasks.md` (17 tasks)

Human approved spec 2026-10-09.

`implementer` wrote:
- Email design system in `src/backend/services/email_templates/__init__.py` with brand ink computation (WCAG 5.5:1) and Mailmunch best practices (600px max width, single column, generous white space, card-based sections, clear hierarchy, strategic CTA, professional footer with unsubscribe)
- Budget totals computed from raw data in `_compute_budget_totals()` (filament, electricity, amortization, subtotal, error margin, post-processing, margin multiplier)
- Product cards renderer with images, quantities, unit prices, line totals, grand total
- Work type display name mapping: `impresion_3d` → "Impresión 3D", `diseno_3d` → "Diseño 3D", `product` → "Producto"
- Updated `SmtpEmailService` with multipart/alternative emails: `send_order_received` (print + product variants), `send_order_status_change`, `send_status_change_with_budget` (combined for quoting→printing)
- `order_status_history` model + migration `bb9b92020296` (table pre-existed, migration stamped)
- `PATCH /api/orders/{id}/status`: records history row on every transition, calls `send_order_status_change`, calls `send_status_change_with_budget` on quoting→printing
- `GET /api/orders/{id}/history` endpoint with operator names, chronological order
- `POST /api/public/orders` and `POST /api/orders`: pass `user` to `send_order_received`
- Frontend: `fetchOrderStatusHistory` in `api.ts`, order detail page timeline cards (status badge, timestamp, operator, current status highlighted with ring)
- Test mocks updated for new email service signatures
- Business logo from `user.logo_path` via `storage_service.get_file_url()` with cache-busting, fallback to Flayer isotype

`reviewer` (agent): APPROVED 2026-10-09 (updated)
- All 265 backend tests pass, 97 frontend tests pass (1 pre-existing home page failure)
- TypeScript build passes, `./init.sh` passes
- Traceability R1-R9 verified in `progress/impl_email_notifications.md`
- No review doc created per clean-approval policy; verdict inline in `progress/impl_email_notifications.md`

Output: `email_notifications` marked `done` in `feature_list.json`.

## Session 30 — 2026-10-16

**Feature:** `email_notifications` (approved revision)
**Transition:** `done` → approved revisions committed

- Budget email breakdown reworked per human requirements: `Filamento (g)` / `Costos Fijos` (electricity + amortization + error margin joined) / `Precio de la pieza impresa` / `Costos extra` / `Subtotal` / `TOTAL` (final price); no earning-margin disclosure (multiplier, margin type and "Costo Final" annotation removed from the customer view)
- Single source of truth for budget math: new `compute_budget_breakdown(db, budget)` in `budget_service` (same parameter/machine fallback as budget creation); GET response, order-status email and dashboard share it — fixed the email TOTAL mismatch (order `8a1d74df…` showed $23.356,00 vs dashboard $24.159,75: NULL machine snapshot read as 0 instead of falling back to currency defaults 120W/4320h/$150000)
- Frontend calc display: "Margen de error (X%)" row showed `subtotal_with_error` instead of the error amount (BudgetBreakdown + BudgetForm preview) → now `subtotal_with_error − subtotal`; preview row relabeled `Subtotal + margen (Nx)` to match dashboard
- Email subjects: `Pedido para <cliente>` (order-id fallback) replacing `Pedido <id>` for all three order emails
- Email assets: absolute logo/product-image URLs via `_absolute_asset_url` (email clients resolve no relative src); `get_base_url()` now reads `FRONTEND_URL` (was dead `app_base_url` getattr); missing logo file on disk falls back to default mark instead of crashing the send
- Order detail: order-history query invalidated on status change (fresh JIT timeline card)
- Verified: 265 backend tests, 97/98 frontend (1 pre-existing `page.test.tsx` failure), tsc clean, ruff clean, render script incl. replay of order `8a1d74df…` (rows reconcile, TOTAL = 24159.75, no margin leakage, absolute logo)

Output: human approved ("The feature is approved"); committed in this session.

## Session 31 — 2026-10-16

**Feature:** none (post-done human fixes on `stock_management` + `dash_enhancement`)
**Transition:** three verified fixes committed; specs updated inline, no SDD cycle

`implementer` (agent):

- `stock_management` — filament uniqueness is now `user_id + color_name +
  brand + filament_type` (migration `024`, model constraint
  `uq_filament_user_color_brand_type`); same name + brand allowed when the
  material differs. `POST /api/filaments` and `PATCH /api/filaments/{id}`
  (previously unchecked) both reject duplicates with 409. New tests: duplicate
  409 (with type in the message), same name + different brand → 201, same name
  + brand + different type → 201, patch-to-duplicate → 409, patch to same name
  + different type → 200.
- `stock_management` — Add Filamento price default flip-flopped between 19000
  (open) and 25 (after save) regardless of currency; now driven by the operator
  currency via `FILAMENT_DEFAULT_PRICE_PER_KG` (ARS 19000, USD/EUR 25, BRL 130,
  GBP 20, MXN 450), with the symbol in the field label and untouched-field
  tracking so an async currency load still corrects the default.
- `dash_enhancement` — favicon persistence fixed on two fronts: (1)
  `storage_service.get_file_url` returned `stat()` on missing files, so a stale
  DB path 500'd `GET /api/auth/me` and reset the session/tab; it now returns
  null. (2) Next.js metadata re-injects `/logo.svg` on client navigations and
  the old `applyFavicon` only mutated the first icon link, leaving a competing
  link behind; it now collapses to a single `link[rel~="icon"]` and
  `AuthProvider` re-asserts via a head `MutationObserver`. Favicon-only
  validation accepts SVG/ICO/GIF/AVIF (logo/product stay JPEG/PNG/WebP) and
  `/uploads` is served with nosniff, sandboxing CSP and same-origin CORP.

Output: three commits (`fix: stock_management - …` ×2, `fix: dash_enhancement - …`).
Verified: 272 backend tests, 101 frontend tests (1 pre-existing unrelated
`page.test.tsx` R20 failure), ruff, tsc, `pnpm build`.

## Session 32 — 2026-11-15

**Feature:** `codebase` (no SDD cycle — cleanup/refactor)
**Transition:** maintenance session, committed as one codebase refactor

`leader`/`implementer`:
- Startup no longer creates tables or seeds statuses; dev relies on
  `make dev` running `alembic upgrade head` + seed. Added migration `025`
  for the previously unmigrated `otp_codes` and `store_tokens` tables and
  made `alembic/env.py` import all models via `backend.models`.
- Rewrote `scripts/seed.py` as an idempotent, feature-complete demo seed
  (statuses, budget parameters per currency, store token, filaments,
  supplies, products, printers, maintenance, customers, orders across all
  statuses, notes, status history, budget, printer queue, stock and product
  movements). Removed the obsolete `migrate_supply_movements` script.
- Extracted JWT/cookie helpers into `services/token_service.py`; `auth.py`
  and `deps.py` now decode the token once and share the same helpers.
  `update_me` applies only the fields present in the payload.
- Collapsed per-currency budget constants into a frozen `CurrencyDefaults`
  dataclass and a single `CURRENCY_DEFAULTS` map.
- Unified stock operations in `services/stock_service.py`
  (`deduct/reverse/adjust` for filaments and products, `adjust_supply`),
  removing `product_stock_service.py` and updating API call sites.
- Collapsed storage content-type sets and extension mapping into one
  `ALLOWED_CONTENT_TYPES` map of `ContentTypeSpec`, preserving
  favicon-only formats.
- Moved all frontend tests to `src/frontend/tests/` mirroring the app tree,
  switched them to `@/` imports, and scoped Vitest `include` to `tests/`.

Verified: 272 backend tests pass; frontend 101/102 (same pre-existing
`page.test.tsx` R20 failure); `tsc --noEmit` clean. Ruff reports only the
pre-existing E712/F821/F401 warnings in untouched files.

Output: one commit (`refactor: codebase - …`).

## Session 33 — 2026-11-15

**Feature:** `codebase` (agent guidance — no SDD cycle)
**Transition:** maintenance session, docs-only commit

`implementer`:
- Added a `Coding baselines (always apply)` section to
  `.agents/agents/implementer.md`, loaded with the context-efficiency rules.
  Captures the standing conventions from the cleanup commit: single source of
  truth, thin routers/service-owned logic, schema-driven writes, migrations
  over startup `create_all`, idempotent seeds, typed code with no dead/parallel
  paths, behavior-preserving refactors, mirrored frontend test layout, and no
  edits to generated files.

Output: one commit (`docs: codebase - …`).

## Session 34 — 2026-11-15

**Feature:** `reports`
**Transition:** `spec_ready` → `in_progress` → `done`

- `spec_author` / human refinement: authored and revised spec (R1–R32) for date-ranged analytics, CSV export, and Financial Progress. Zero DB schema changes.
- `implementer`: implemented backend endpoints (`GET /api/reports/overview`, `GET /api/reports/export`), reporting service, Pydantic response models, frontend page (`/dashboard/reports`), API client, chart metric support, and layout nav item. Verified with 45 backend integration tests, frontend tests, `tsc`, and build.
- `reviewer`: reviewed traceability R1–R32, verified zero schema changes, all tests pass.

Output: marked `done` in `feature_list.json`.

## Session 35 — 2026-11-21

**Feature:** `reports` (plus maintenance refactors — no SDD cycle)
**Transition:** committing accumulated working-tree work in logical groups

Organized the uncommitted changes into five commits:

- `refactor: codebase - order statuses as StrEnum` — backend `OrderStatuses`
  enum replacing string literals across models, schemas, APIs, services, seeds
  and tests; matching frontend enum in `utils/order.ts`; orders API cleanup
  (shared fixed-product resolver, lean list query, delivery-cost response).
- `feat: reports - analytics dashboard with charts, CSV export and financial
  progress` — reports backend/service/schemas, Nivo charts and podium/treemap
  frontend, `seed_performance.py` + `make seed-performance`, specs and
  verification docs, `feature_list.json` → `done`.
- `refactor: frontend - unify dialogs into right-side drawers` — shared
  `RightDrawer`, `PrinterFormDrawer` replacing `PrinterFormDialog`, and
  BudgetForm/printer/product/stock/queue forms migrated to drawers.
- `feat: email_notifications - branded HTML OTP verification email` —
  `render_otp_email_template` and multipart `send_otp` with tests.
- `docs: progress - record reports session and commit organization`.

Verified: 322 backend tests pass; frontend 115/116 with the same pre-existing
`tests/app/page.test.tsx` R20 hero failure noted in `progress/current.md`.

## Session 36 — 2026-11-23

**Feature:** `order_payments`
**Transition:** `spec_ready` → `in_progress`, plus implementation revisions

- Specified and implemented cumulative payment amount tracking, derived payment
  summaries, currency consistency, delivery/payment-gated closure, closure
  emails, history entries, and current status/reporting integration (R1–R22).
- Added quick payment entry from the order table and dashboard recent orders.
  Hid that list action for `Nuevo`, and made payment editable from
  `Presupuestando` for print orders and `Listo` for product orders (R23–R28).
- Fixed filament deduction when the saved decimal grams value is used during a
  transition to printing.
- Updated order details into a responsive two-column print layout. Order,
  payment, delivery, and history appear alongside the budget on wide screens.
- Verified the backend and database migrations, affected frontend/backend
  tests, production build, and Firefox flows. One pre-existing homepage hero
  assertion remains failing in the full frontend suite.

**Review:** independently approved R1–R28 on 2026-11-23. The full backend
suite passed (357 tests, 91% total coverage). Payment related frontend suites
passed; the full run retained one unrelated existing homepage hero assertion
failure.

**Transition:** `in_progress` → `done` after independent review approval.

**Output:** implementation approved. Commit in logical groups covering payment
implementation and specifications, plus the separate stock deduction fix.

## 2026-11-23 — order_payments circular indicator revision

**Transition:** `in_progress` → `done` after independent review approval.

**Summary:** Added the accessible circular paid-percentage display to the shared
payment form in order detail and row dialogs (R29–R30). The final-total-unavailable
message remains text. All 30 affected frontend tests and 33 payment backend tests
passed; the broader frontend run retained the documented unrelated homepage
hero assertion failure. The production frontend build passed.

## 2026-11-23 — order_payments circular indicator commit

**Transition:** Reviewed `order_payments` revision committed after approval.

**Summary:** Committed the R29–R30 spec, shared payment indicator, affected
frontend tests, and implementation record as one logical group. The earlier
independent review approved the revision.

## 2026-11-23 — create_order intake references and insights

**Transition:** `spec_ready` → `in_progress` after human approval → `done`
after independent re-review.

**Summary:** Added optional model links, model files and reference images for
print orders; pickup and needed-by date; and a referral question with tenant
scoped statistics in Reportes. Upload validation now rejects unsupported
types, excessive total size and excessive decoded image dimensions, with
cleanup on failure. The backend suite passed 374 tests (91% coverage); the
frontend passed 146 tests with the previously documented homepage assertion
failure. Build and TypeScript passed. Live fresh migration and browser/Mailpit
checks remain unverified and are recorded in `progress/impl_create_order.md`.

## 2026-11-29 — create_order completion

**Transition:** `in_progress` → `done` after independent approval and human
confirmation of live browser verification.

**Summary:** Completed fresh expiring order links, multi-link model references,
bounded uploads with a 202 MiB Next proxy limit, responsive attachment grids,
invalid-link warnings, and paginated product cards in both order forms.
Backend, frontend, migration, build, and focused concurrency checks are
recorded in `progress/impl_create_order.md`.

## 2026-11-29 — order_retention spec

**Transition:** `pending` → `spec_ready`.

**Summary:** Drafted a daily cleanup spec for closed or cancelled orders after
five calendar months, preserving report inputs and safely removing managed
attachments. Awaiting human approval in `specs/order_retention/`.

## 2026-11-29 — create_order attachment storage path

**Transition:** Order attachments moved to the dedicated `uploads/order_attachments`
directory while keeping public static access blocked.

**Summary:** New files use the shared uploads folder under a private
subdirectory. Authenticated downloads are unchanged, and legacy files move
into the new folder on access. Five existing local files were migrated.
All 59 order integration tests passed.

## 2026-12-07 — export_final_budget completion

**Transition:** `in_progress` → `done` with owner acceptance.

**Summary:** Added authenticated PDF export for product and print quotes,
print receipt costing and shipping, budget and additional notes, centered
payment terms, and order detail controls for editing and downloading.

## 2026-12-07 — budget cost label

**Transition:** Follow-up to the completed budget workflow.

**Summary:** Clarified the dashboard budget breakdown label to identify
extra costs as supplies (`Costos extra (Insumos)`).

## 2026-12-07 — homepage print mark test

**Transition:** Test maintenance.

**Summary:** Matched the homepage test to the bar's current markup and brand
color class. Both focused homepage tests passed.

## 2026-12-07 — order_retention completion

**Transition:** `in_progress` → `done` after independent review.

**Summary:** Added indexed retention selection, bounded backfill, durable local
attachment deletion with retries, and a notice on affected orders. Migration
verification used an isolated database. Apply and scheduling remain disabled.

## 2026-12-07 — order_retention owner approval

**Transition:** Owner approved the retention feature for commit.

**Summary:** A local tenant pilot cleaned one eligible order. Retained orders
keep saved additional notes and payment conditions visible as read-only text.
The API rejects later edits. Automatic scheduling remains opt-in.
