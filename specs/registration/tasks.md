# Registration — Tasks

## Backend

- [x] Update `RegisterRequest` and registration response schemas to require/return `currency`, trim non-empty `name`, trim optional `business_name`, enforce password length >= 8, and keep existing `primary_color` validation; estimate 1-2h (R2, R5, R6)
- [x] Change `POST /api/auth/register` from verified-user-only to public signup that normalizes email, persists `users.currency` and optional `users.business_name`, hashes the password, and rejects duplicate normalized emails without mutation; estimate 2-3h (R2, R4, R5, R6)
- [x] Extend registration success behavior to create/send an OTP, set an unverified auth cookie, return `{ user, otp_required: true }`, and roll back user creation if OTP email sending fails; estimate 2-3h (R2)
- [x] Verify existing `/api/auth/otp/verify` and `/api/auth/otp/send` work for registration-created unverified cookies; adjust only if needed; estimate 1-2h (R8, R9, R11)
- [x] Add backend integration tests for successful public registration with currency persistence, hashed password storage, OTP row creation, OTP email send, response shape, and unverified cookie; estimate 2-3h (R2)
- [x] Add backend integration tests for duplicate normalized email, invalid currency, blank name, short password, missing currency, and no-mutation/no-email behavior; estimate 2-3h (R4, R5, R6)
- [x] Add backend integration tests for correct OTP verification enabling `/api/auth/me`, invalid/expired/used OTP rejection, resend OTP after registration, and `/me` returning selected currency; estimate 2-3h (R8, R9, R10, R11)

## Frontend

- [x] Add `RegisterPayload`, `RegisterResponse`, and `registerUser()` to the frontend API client using `credentials: "include"`; estimate 1h (R2, R3, R4, R5)
- [x] Add registration support to auth context or the registration page so a successful response stores the OTP-pending user consistently with login; estimate 1-2h (R2, R3, R8)
- [x] Build public `/register` with name, business name, email, password, profile color, currency, placeholder language fields, submit controls, and a `/login` link using existing MUI/Tailwind patterns and `CURRENCY_OPTIONS`; estimate 2-3h (R1, R7)
- [x] Add client-side validation and disabled/loading state so invalid form data does not send a registration request; estimate 1-2h (R7)
- [x] Add registration submit behavior that excludes language from the API payload, redirects to `/verify-otp` on success, and shows duplicate/validation errors on failure; estimate 1-2h (R3, R4, R5)
- [x] Reuse `/verify-otp` for registered users and ensure successful verification redirects to `/dashboard`, invalid code stays on `/verify-otp`, and resend works; estimate 1-2h (R8, R9, R11)
- [x] Add a visible `/register` CTA from the public landing page while preserving the existing dashboard/login access; estimate 1h (R12)
- [x] Add a `No tienes cuenta? Crear una` link from `/login` to `/register`; estimate 1h (R13)
- [x] Add frontend tests for rendering business name, profile color default, currency options/default, language options/default, valid submit payload including `business_name` and `primary_color` and excluding language, redirect to `/verify-otp`, duplicate-email error display, and client validation no-submit; estimate 2-3h (R1, R3, R4, R7)
- [x] Add frontend tests for correct OTP redirect to dashboard, invalid OTP error/no-redirect, and resend after registration; estimate 2-3h (R8, R9, R11)
- [x] Add frontend test for landing-page access to `/register`; estimate 1h (R12)
- [x] Add frontend test for login-page access to `/register`; estimate 1h (R13)

## Verification

- [x] Run targeted backend auth/registration tests and update `progress/impl_registration.md` with R-to-test traceability; estimate 1h (R2, R4, R5, R6, R8, R9, R10, R11)
- [x] Run targeted frontend registration/auth tests and update `progress/impl_registration.md` with R-to-test traceability; estimate 1h (R1, R3, R4, R7, R8, R9, R11, R12, R13)
- [x] Run full backend test suite, frontend test suite, type check, lint, and build before review; estimate 2-3h (R1, R2, R3, R4, R5, R6, R7, R8, R9, R10, R11, R12, R13)

## Post-approval UI rework

- [x] Add `react-color-palette` to the frontend and build a shared `BrandColorPicker` with a tonal square plus rgb strip, a compact/full mode, hex entry, and a live UI preview; estimate 2-3h (R14)
- [x] Drop the default-option swatch circles from the picker after human feedback, keeping the rgb strip for hue selection; estimate 30m (R14)
- [x] Replace the bare `type="color"` inputs in `/register`, `/dashboard/profile`, and the filament drawer with the shared picker; estimate 1-2h (R14)
- [x] Rework `/register` into a split brand panel plus lifted form card with an `h1`, promise list, and logo header; estimate 2h (R15)
- [x] Add the aurora atmosphere layer derived from the selected color, with reduced-motion support; estimate 2-3h (R15)
- [x] Add frontend tests for presets, hex normalization, compact spectrum disclosure, reset, register atmosphere re-tint, profile save, and filament drawer selection; estimate 2-3h (R14, R15)
- [x] Make the register view full-width and overflow-proof: responsive padding instead of a fixed max width, `overflow-x-clip` on the view, `minmax(0, …)` grid tracks, and a wrap-safe color preview row; estimate 1h (R16)
- [x] Split the register form into an identity card and a preferences card, move the submit and sign-in actions into one shared action row spanning both cards, and center the stack in the right column; estimate 1h (R17)
- [x] Beautify the register layout onto the token system — token-based tray, side-by-side cards collapsing below `md`, `overflow-x: clip` on `html`/`body`, autocomplete and password helper, and removal of the rejected `card-accent-edge`/`flow-rule` hairlines; estimate 2h (R18)
- [x] Fix dark-mode text contrast and make brand-colored type follow the live pick: apply dark values from the OS preference on public pages, compute per-pick legible inks, and fix the `ColorService` misuse that was derailing the hue; estimate 2h (R19)
