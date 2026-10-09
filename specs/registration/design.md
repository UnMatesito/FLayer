# Registration — Design

## Context

Authentication already owns `users`, login, OTP delivery, OTP verification, JWT cookies, and `/verify-otp`. This feature turns registration into a public signup flow: a new user submits account details, receives the same one-time email code used by login, verifies it, and lands on the dashboard as the authenticated user.

The registration form also includes a temporary language selector placeholder for the later `multi_language` feature.

## Tables

- `users` from `docs/data_model.md`, created by `authentication`.
- `otp_codes` from `authentication`, reused for registration verification.
- Touched `users` columns: `email`, `name`, `hashed_password`, `primary_color`, `currency`.
- No migration is expected because `users.currency` already exists with allowed values `ARS`, `USD`, `EUR`, `BRL`, `GBP`, `MXN` and default `ARS`.
- No language column or persistence is added in this feature. The language selector is frontend-only until `multi_language` defines storage and runtime behavior.

## Endpoints

### POST `/api/auth/register`

- Auth: public. No existing JWT cookie is required.
- Request:

```json
{
  "email": "new-user@example.com",
  "name": "New User",
  "business_name": "Maker Studio",
  "password": "securepass123",
  "currency": "ARS",
  "primary_color": "#E66B2E"
}
```

- Required: `email`, `name`, `password`, `currency`.
- Optional: `business_name`, `primary_color`, keeping existing branding behavior.
- Not accepted or persisted in this feature: `language`.
- Validation:
- `email` must be valid, trimmed, and unique after case normalization so two users cannot share the same email with different casing or surrounding spaces.
- `name` is trimmed and must not be empty.
- `business_name` is trimmed, may be omitted or blank, and must be at most 255 characters when provided.
- `password` must be at least 8 characters.
- `currency` must be one of `ARS`, `USD`, `EUR`, `BRL`, `GBP`, `MXN`.
- `primary_color`, when provided, must be `#RRGGBB`.
- Success behavior:
- Hash the password with the existing password hashing mechanism.
- Create the user with the selected currency.
- Create an `otp_codes` row for the new user using the existing OTP expiration policy.
- Send the one-time code to the new user's email using the existing email service.
- Set the same unverified auth cookie used by login (`otp_verified=false`) so `/api/auth/otp/verify` can verify the new account.
- Response `201`:

```json
{
  "user": {
    "id": "uuid",
    "email": "new-user@example.com",
    "name": "New User",
    "business_name": "Maker Studio",
    "primary_color": "#E66B2E",
    "currency": "ARS"
  },
  "otp_required": true
}
```

- Response `422`: duplicate normalized email with `Este email ya está siendo usado.`, or request validation failure.
- If OTP email sending fails, the registration fails and no user should remain committed.

### POST `/api/auth/otp/verify`

- Reuse the existing endpoint.
- It accepts the code from the unverified auth cookie created by login or registration.
- On success, it marks the OTP as used, sets a verified auth cookie, and enables `/api/auth/me`.
- On failure, it returns `401` and leaves the session unverified.

### POST `/api/auth/otp/send`

- Reuse the existing endpoint for resend from `/verify-otp`.
- It must work for the unverified cookie created by registration.

## Frontend

### API Client

- Add `RegisterPayload` and `RegisterResponse` types in `src/frontend/src/app/api.ts`.
- Add `registerUser(payload)` using `POST /api/auth/register` with `credentials: "include"`.
- `RegisterResponse` mirrors login response shape: `{ user, otp_required: true }`.
- Reuse existing `Currency` and `CURRENCY_OPTIONS` so backend and frontend allowed currencies stay aligned.

### Auth Context

- Add `register(payload)` to `AuthContext` or call `registerUser()` directly from the page and update context consistently with login.
- After successful registration, store the returned user in auth context as an OTP-pending user, matching login behavior.
- OTP verification continues to call existing `verifyOtp()`, refresh `/api/auth/me`, and set the verified user.

### Page

- Route: `/register`.
- Public route; authenticated verified users may be redirected to `/dashboard`.
- Form fields:
- Name: required text input.
- Business name: optional text input for `business_name`, trimmed before submit.
- Email: required email input.
- Password: required password input, minimum 8 characters.
- Profile color: color input for `primary_color`, default `#E66B2E`, sent to `POST /api/auth/register`.
- Currency: required select, options from `CURRENCY_OPTIONS`, default `ARS`.
- Language: placeholder select with `Español` and `English`, default `Español`; it updates local UI state only and is not sent to `POST /api/auth/register`.
- Submit button: disabled while the request is in flight.
- Success behavior: redirect to `/verify-otp` after `201`.
- Error state: show backend validation/duplicate-email errors without clearing valid non-password fields.
- Login link: link to `/login` for existing users.

### Landing Entry Point

- Route: `/`.
- Add a visible public CTA/link to `/register` so a new visitor can discover account creation without knowing the URL.
- Keep the existing dashboard/login access CTA so returning users still have a direct entry point.

### Login Entry Point

- Route: `/login`.
- Add the text `No tienes cuenta?` with a `Crear una` link to `/register` below the login form.
- Keep the existing login submission and OTP redirect behavior unchanged.

### Verify OTP Page

- Reuse `/verify-otp`.
- The existing submit behavior redirects to `/dashboard` after successful verification.
- Resend continues to call `/api/auth/otp/send` and now also covers newly registered users.

## Flow

```
Visitor              Frontend                 Backend                  DB / Email
   |                    |                        |                         |
   | opens /register    |                        |                         |
   |------------------->| render form            |                         |
   | submit valid data  | POST /auth/register    |                         |
   |------------------->|----------------------->| validate + normalize    |
   |                    |                        | create user + OTP ------>|
   |                    |                        | send OTP email --------->|
   |                    |<-----------------------| 201 + unverified cookie  |
   | redirected         | /verify-otp            |                         |
   | enters code        | POST /auth/otp/verify  |                         |
   |------------------->|----------------------->| mark OTP used           |
   |                    |<-----------------------| verified cookie          |
   | redirected         | /dashboard             |                         |
```

## Decisions And Alternatives

- Chose public `/register` over protected dashboard user creation because the desired flow is account signup: the person registers, receives an OTP, verifies it, and becomes authenticated.
- Chose to reuse the existing OTP table, email service, `/verify-otp` page, `/api/auth/otp/verify`, and `/api/auth/otp/send` endpoints instead of adding registration-specific OTP endpoints.
- Chose required `currency` in the register request over backend-only defaulting because currency must be selected at registration. The UI still defaults to `ARS` to keep the MVP flow fast.
- Chose a frontend-only language selector placeholder over backend persistence because `multi_language` is already a separate pending feature that should own language storage, translation loading, and profile settings behavior.
- Chose normalized email uniqueness over raw DB string comparison because two users with the same email in different casing or surrounding spaces must not exist.
- Chose a simple password rule of at least 8 characters over complex composition rules because it is clear, testable, and appropriate for the current MVP.

## Test Strategy

- Backend integration tests for successful public registration, currency persistence, hashed password storage, OTP row creation, OTP email send, unverified cookie, duplicate normalized email, invalid currency, invalid name/password/missing currency, resend OTP, successful verify leading to `/me`, and failed verify remaining unverified.
- Frontend tests for form rendering, default currency/options, default language/options, valid submission payload excluding language, redirect to `/verify-otp`, duplicate-email error display, client validation no-submit, correct OTP redirect to dashboard, invalid OTP staying on `/verify-otp` with an error, landing-page access to `/register`, and login-page access to `/register`.
