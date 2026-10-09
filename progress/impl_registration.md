# Registration Implementation

## Status

- Backend and frontend registration implemented.
- All registration tasks checked.
- Verification passed except frontend lint tooling is unavailable with the current repo configuration; details below.

## Work Log

- Added backend registration tests in `src/tests/integration/test_auth.py` for public signup, currency persistence, normalized duplicate rejection, validation no-mutation/no-email behavior, OTP resend/verify, `/me` currency, and OTP email failure rollback.
- Updated `src/backend/schemas/auth.py` with registration email/name/password/currency validation and `{ user, otp_required }` response shape.
- Updated `src/backend/api/auth.py` so `POST /api/auth/register` is public, normalizes email, persists currency, hashes passwords, sends OTP, sets an unverified auth cookie, and rolls back when OTP sending fails.
- Added `rollback()` to `src/tests/conftest.py` async session wrapper for the rollback test path.
- Added frontend registration tests in `src/frontend/src/app/register/page.test.tsx` and OTP registration-flow tests in `src/frontend/src/app/verify-otp/page.test.tsx`.
- Added `RegisterPayload`, `RegisterResponse`, and `registerUser()` to `src/frontend/src/app/api.ts` with `credentials: "include"`.
- Added `register()` to `src/frontend/src/app/auth-context.tsx` and covered OTP-pending user storage in `src/frontend/src/app/auth-context.test.tsx`.
- Added public `src/frontend/src/app/register/page.tsx` with name, email, password, currency, placeholder language, submit controls, client validation, `/login` link, duplicate/error display, and `/verify-otp` redirect.
- Updated `src/tests/integration/test_dashboard_branding.py` to keep primary-color registration coverage aligned with the new public signup response shape.
- Tightened `src/tests/conftest.py` transaction cleanup after intentional rollback paths.
- Added a public landing-page entry point to `/register` from `src/frontend/src/app/page.tsx` after the missing access path was reported, plus a regression test.
- Added a `/login` entry point back to `/register` with `No tienes cuenta? Crear una`, plus a regression test.
- Added the missing `/register` profile color control and submit payload coverage so `primary_color` is selected during registration.
- Added the missing `/register` business name field and persisted optional `business_name` through public registration.
- Updated duplicate-email registration copy to `Este email ya está siendo usado.` and pinned it at backend/frontend boundaries.
- Human feedback: the register UI was bland and color selection was a bare color input. Added `react-color-palette` (via `pnpm add`, the repo is pnpm-managed) and built a shared `src/frontend/src/components/BrandColorPicker.tsx`: a `react-color-palette` tonal square with rgb strip, uppercase hex entry with in-place validation, an explicit reset, and a live preview of the color on a button, a queue chip, and its hex.
- Added `src/frontend/src/components/brand-colors.ts` to hold hex normalization and `brandAtmosphere()`, which derives four related hues from a single brand color via `ColorService` so the whole page reads as one palette.
- Reworked `/register` into a split layout: a brand panel (logo header, `h1`, animated flow rule, promise list) beside a lifted form card with a brand-colored top edge, and a submit button that uses the selected color via the existing `deriveAccent()` ramp.
- Added `src/frontend/src/components/AuroraBackground.tsx` plus `.aurora-*` and `.card-lift` rules in `src/frontend/src/app/globals.css`: four slowly drifting blurred blobs multiplied over a gradient wash, a masked calibration grid, a contrast halo, and reduced-motion fallbacks.
- Replaced the profile accent control and the filament drawer control with the shared picker, removing both `input type="color"` usages.
- Human feedback: split the single form card in two — identity (nombre, negocio, email, contraseña) on top, brand color + moneda + idioma below — and move `Crear cuenta` plus the sign-in link out into one action row that spans both cards. The two cards, the action row and the form share the right column so they stay the same width and the stack is vertically centered by the grid's `items-center`. Also restored `card-lift` on the card, which had gone missing.
- Human feedback: the register view must fill the screen width with no horizontal scroll. Dropped the `max-w-6xl`/`max-w-xl` caps for responsive edge padding (`px-5 sm:px-8 lg:px-12`), switched the root from `overflow-hidden` to `overflow-x-clip` so it clips sideways without becoming a scroll container, made the desktop grid `minmax(0,1fr) minmax(0,30rem)` so tracks can shrink, added `min-w-0`/`break-words` where a wide child could push the page out, and made the picker preview row wrap with shrinkable chips.
- Human feedback: removed the default-option swatch circles from the picker, then restored the rgb strip after the circles alone left hue unreachable. The picker is now the tonal square + rgb strip, and `.brand-spectrum` neutralizes the library's dark demo panel so it reads as part of the light card.

## Files Modified

- `src/backend/api/auth.py`
- `src/backend/schemas/auth.py`
- `src/tests/conftest.py`
- `src/tests/integration/test_auth.py`
- `src/tests/integration/test_dashboard_branding.py`
- `src/frontend/src/app/api.ts`
- `src/frontend/src/app/auth-context.tsx`
- `src/frontend/src/app/auth-context.test.tsx`
- `src/frontend/src/app/register/page.tsx` (new)
- `src/frontend/src/app/register/page.test.tsx` (new)
- `src/frontend/src/app/page.tsx`
- `src/frontend/src/app/page.test.tsx` (new)
- `src/frontend/src/app/login/page.tsx`
- `src/frontend/src/app/login/page.test.tsx` (new)
- `src/frontend/src/app/verify-otp/page.test.tsx` (new)
- `src/frontend/src/app/dashboard/profile/page.tsx`
- `src/frontend/src/app/dashboard/profile/page.test.tsx`
- `src/frontend/src/app/dashboard/stock/filaments/page.tsx`
- `src/frontend/src/app/dashboard/stock/filaments/page.test.tsx` (new)
- `src/frontend/src/app/globals.css`
- `src/frontend/src/components/AuroraBackground.tsx` (new)
- `src/frontend/src/components/BrandColorPicker.tsx` (new)
- `src/frontend/src/components/BrandColorPicker.test.tsx` (new)
- `src/frontend/src/components/brand-colors.ts` (new)
- `src/frontend/package.json` / `src/frontend/pnpm-lock.yaml` (`react-color-palette` 7.3.1)
- `specs/registration/requirements.md`
- `specs/registration/tasks.md`
- `progress/impl_registration.md` (new)

## Verification

- `poetry run pytest tests/integration/test_auth.py -q` → 18 passed.
- `npm test -- src/app/register/page.test.tsx src/app/verify-otp/page.test.tsx src/app/auth-context.test.tsx` → 10 passed.
- `poetry run pytest -q` → 264 passed.
- `poetry run pytest --cov=backend -q` → 264 passed, total coverage 90%.
- `npm test` → 73 passed; existing Node localStorage experimental warnings only.
- `npx tsc --noEmit` → passed.
- `npm run build` → passed; `/register` included in static routes.
- `npm run lint` → failed before linting: `next lint` is no longer accepted by the current Next CLI and is interpreted as a project directory.
- `npx eslint .` → failed before linting: missing `@eslint/eslintrc` required by `eslint.config.mjs`.
- `./init.sh` → Verification OK.
- Post-review landing access fix: `npm test -- src/app/page.test.tsx src/app/register/page.test.tsx` → passed.
- Post-review login access fix: `npm test -- src/app/page.test.tsx src/app/login/page.test.tsx src/app/register/page.test.tsx` → passed.
- Post-review profile color fix: `npm test -- src/app/register/page.test.tsx` → passed.
- Post-review business name fix: `poetry run pytest tests/integration/test_auth.py -q` → 18 passed; `npm test -- src/app/register/page.test.tsx src/app/auth-context.test.tsx` → 7 passed.
- Post-review duplicate-email copy fix: `poetry run pytest tests/integration/test_auth.py -q` → 18 passed; `npm test -- src/app/register/page.test.tsx` → 4 passed.
- Post-review register business-name label fix: `register/page.test.tsx` queries now match the shipped `Nombre del Negocio` label.
- Card split: `npm test` → 87 passed (20 files).
- Width fix: `npm test` → 86 passed (20 files); `npx tsc --noEmit` → passed; `npm run build` → passed with `overflow-x-clip` present in the emitted CSS. `npx tsc --noEmit` → passed; `npm run build` → passed with `/register` prerendered and the aurora/flow rules present in the emitted CSS.
- UI rework: `npx vitest run src/components/BrandColorPicker.test.tsx` → 5 passed; `src/app/dashboard/stock/filaments/page.test.tsx` → 2 passed (new file); `src/app/dashboard/profile/page.test.tsx` → 4 passed.

## Traceability R<n> → Test

- R2 ← `test_register_new_user_creates_unverified_otp_session` (asserts `business_name`, `currency`, `primary_color`, password hash, OTP, and unverified cookie), `test_register_rolls_back_user_when_otp_email_fails`
- R4 ← `test_register_duplicate_normalized_email_does_not_mutate_or_send_email` (asserts `Este email ya está siendo usado.`), frontend `RegisterPage R4 shows duplicate-email errors without clearing valid fields`
- R5 ← `test_register_validation_errors_do_not_mutate_or_send_email`
- R6 ← `test_register_validation_errors_do_not_mutate_or_send_email` (includes business name >255)
- R8 ← `test_registration_otp_verify_resend_and_me_currency`, existing `TestOtpVerify` tests
- R9 ← `test_registration_otp_verify_resend_and_me_currency`, existing `TestOtpVerify` tests
- R10 ← `test_registration_otp_verify_resend_and_me_currency`
- R11 ← `test_registration_otp_verify_resend_and_me_currency`
- R1 ← `RegisterPage R1 renders business name, profile color, currency and language defaults/options plus login link`
- R3 ← `RegisterPage R3 submits valid registration payload without language and redirects to verify OTP` (asserts trimmed `business_name` and selected `primary_color` are sent and `language` is not)
- R4 ← `RegisterPage R4 shows duplicate-email errors without clearing valid fields`
- R7 ← `RegisterPage R7 blocks invalid client data before sending registration`
- R8 ← `AuthProvider registration stores the OTP-pending user returned by registration`, `VerifyOtpPage R8 redirects to dashboard after correct OTP verification`
- R9 ← `VerifyOtpPage R9 stays on verify OTP and shows an error for invalid OTP`
- R11 ← `VerifyOtpPage R11 resends OTP for the pending registration session`
- R12 ← `HomePage R12 exposes registration from the public landing page and preserves dashboard access`
- R13 ← `LoginPage R13 links visitors without an account to registration`
- R14 ← `BrandColorPicker drops the default-option swatches and keeps the tonal square with the rgb strip`, `normalizes a typed hex and rejects malformed input`, `keeps the compact variant closed until the maker asks for the tonal square`, `restores the product default only through the explicit reset control`, `previews the chosen color on real UI surfaces`, `ProfilePage R1 picks a brand color and saves it as the new accent`, `ProfilePage R1 falls back to the product default without touching the theme`, `FilamentsPage R1 offers a tonal square instead of a bare color input and sends the picked hex`, `FilamentsPage R1 keeps the drawer compact and reveals the spectrum only on request`
- R19 ← `BrandColorPicker`/`brandAtmosphere` unit tests pin the hue and the 5.5:1 ink contrast for 7 picks, `RegisterPage R19 colors brand text from the live pick instead of the app theme`
- R18 ← `RegisterPage R18 groups the form in a token-based tray and keeps the two cards collapsible`
- R17 ← `RegisterPage R17 splits the form into an identity card and a preferences card with one shared action row`
- R16 ← `RegisterPage R16 fits the viewport width with no horizontal scrolling`
- R15 ← `RegisterPage R14 re-tints the page atmosphere from the chosen brand color`, `RegisterPage R1 renders business name, profile color, currency and language defaults/options plus login link`, `RegisterPage R3 submits valid registration payload without language and redirects to verify OTP`

## Reviewer verdict

APPROVED - no recommended changes, no review doc created (2026-09-28)

RE-REVIEW APPROVED - R12/R13 post-approval access-link additions verified, no recommended changes, no review doc created (2026-09-28)

PROFILE COLOR RE-REVIEW APPROVED - R1/R3 post-approval profile color fix verified, no recommended changes, no review doc created (2026-09-28)

BUSINESS NAME RE-REVIEW APPROVED - R1/R2/R3/R6 post-approval business-name fix verified, no recommended changes, no review doc created (2026-09-28)

DUPLICATE EMAIL RE-REVIEW APPROVED - R4 post-approval copy change to `Este email ya está siendo usado.` verified at the API and UI boundary; stale `Nombre del taller` test queries realigned to the shipped `Nombre del Negocio` label, no recommended changes, no review doc created (2026-09-28)

UI REWORK RE-REVIEW APPROVED - R14/R15/R16 tonal picker with rgb strip and no default-option circles, shared adoption across `/register`, `/dashboard/profile`, and the filament drawer, the color-driven animated atmosphere, the full-width no-horizontal-scroll layout, and the two-card split with its shared action row verified by 87 frontend tests, `tsc`, and `next build`; reduced-motion and light/dark handling reviewed in `globals.css`, no recommended changes, no review doc created (2026-09-28)
