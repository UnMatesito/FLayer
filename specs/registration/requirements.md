# Registration — Requirements

R1. GIVEN an unauthenticated visitor
    WHEN they navigate to `/register`
    THEN they see a registration form with name, business name, email, password, profile color, currency, language, submit controls, and a link to `/login`
    AND the profile color control is selected by default
    AND the currency control offers `ARS`, `USD`, `EUR`, `BRL`, `GBP`, and `MXN` with `ARS` selected by default
    AND the language control offers `Español` and `English` with `Español` selected by default

R2. GIVEN an unauthenticated visitor
    WHEN they POST `/api/auth/register` with a unique valid email, a non-empty name, a password of at least 8 characters, and a valid currency
    THEN the backend creates a new user with a hashed password, the requested currency, the requested business name when provided, and the requested profile color when provided
    AND the backend creates and emails a one-time code for that user
    AND the response is `201` with the created user's `id`, `email`, `name`, `business_name`, `currency`, `primary_color`, and `otp_required=true`
    AND the response sets an unverified auth cookie for OTP verification

R3. GIVEN an unauthenticated visitor on `/register`
    WHEN they submit valid registration data and the backend returns `201`
    THEN the page redirects to `/verify-otp`
    AND the registration request includes the trimmed `business_name` when provided
    AND the registration request includes the selected `primary_color`
    AND the registration request does not include a language field

R4. GIVEN any existing user email
    WHEN an unauthenticated visitor POSTs `/api/auth/register` with the same email after trimming and case normalization
    THEN the backend returns `422`
    AND the response message says `Este email ya está siendo usado.`
    AND no additional user is created
    AND no one-time code email is sent

R5. GIVEN an unauthenticated visitor
    WHEN they POST `/api/auth/register` with a currency outside `ARS`, `USD`, `EUR`, `BRL`, `GBP`, or `MXN`
    THEN the backend returns `422`
    AND no user is created
    AND no one-time code email is sent

R6. GIVEN an unauthenticated visitor
    WHEN they POST `/api/auth/register` with an invalid email, empty name, business name longer than 255 characters, password shorter than 8 characters, or missing currency
    THEN the backend returns `422`
    AND no user is created
    AND no one-time code email is sent

R7. GIVEN an unauthenticated visitor on `/register`
    WHEN they submit the form with an invalid email, empty name, password shorter than 8 characters, or no currency
    THEN the page displays a validation error
    AND no registration request is sent

R8. GIVEN a visitor has submitted registration successfully and is on `/verify-otp`
    WHEN they enter the correct one-time code before it expires
    THEN the backend marks that code as used and sets a verified auth cookie
    AND the page redirects to `/dashboard`
    AND `GET /api/auth/me` returns the newly registered user's profile

R9. GIVEN a visitor has submitted registration successfully and is on `/verify-otp`
    WHEN they enter an incorrect, expired, or already-used one-time code
    THEN the backend returns `401`
    AND the page stays on `/verify-otp` with an error message
    AND `GET /api/auth/me` remains unavailable as a verified session

R10. GIVEN a user registered through `/api/auth/register` with currency `MXN`
     WHEN that user verifies the emailed one-time code successfully
     THEN `GET /api/auth/me` returns that user's profile with `currency` equal to `MXN`

R11. GIVEN a registered but OTP-unverified visitor
     WHEN they request `/api/auth/otp/send`
     THEN the backend sends a fresh one-time code to the registered email
     AND the visitor can verify with the fresh code

R12. GIVEN an unauthenticated visitor on `/`
     WHEN they look for account access actions
     THEN the page shows a visible link to `/register`
     AND the page still shows access to the existing dashboard/login flow

R13. GIVEN an unauthenticated visitor on `/login`
     WHEN they need to create an account instead of signing in
     THEN the page shows the text `No tienes cuenta?`
     AND the page shows a visible `Crear una` link to `/register`

R14. GIVEN a visitor is choosing their brand color on `/register`, `/dashboard/profile`, or the filament drawer
     WHEN they look at the color control
     THEN the control shows no default-option swatches and offers a tonal square with an rgb strip for picking
     AND a typed `#RRGGBB` value is normalized to uppercase and invalid input is rejected in place
     AND the chosen color is previewed on real UI surfaces before being saved

R15. GIVEN a visitor is on `/register`
     WHEN they change the brand color
     THEN the page background atmosphere is re-tinted from that color
     AND the form card edge, headline rule, promise markers, and submit button use the chosen color
     AND the atmosphere animation stops when the visitor prefers reduced motion

R16. GIVEN a visitor opens `/register` at any viewport width
     WHEN the page lays out
     THEN the register view spans the full screen width with responsive edge padding
     AND the view clips horizontal overflow so the page never scrolls sideways
     AND every grid track may shrink, so no field or the color picker can force the page wider than the screen

R17. GIVEN the register form holds both identity and setup fields
     WHEN the visitor fills it in
     THEN the form is split into two cards: an identity card with name, business name, email and password, and a preferences card with brand color, currency and language
     AND neither card mixes fields from the other group
     AND a single action row below both cards spans their combined width, holding the `Crear cuenta` submit button and the sign-in link
     AND the card stack is vertically centered in the right column

R18. GIVEN the register form is grouped as one object on the right of the narrative
     WHEN the form renders
     THEN the cards and the action row sit in a tray that uses only declared design tokens
     AND the two cards sit side by side above the `md` breakpoint and stack below it
     AND every grid track is declared with a zero minimum so no child can widen the page
     AND the page carries no animated brand hairline (`card-accent-edge` or `flow-rule`)

R19. GIVEN a visitor reads the register page in the light or the dark color scheme
     WHEN brand-colored type is rendered — the eyebrow, the numbered promise items and the two card eyebrows
     THEN that type is colored from the color currently being picked, not from the app theme's fixed primary
     AND the pick is walked toward black or white until the text clears 5.5:1 against that scheme's worst-case surface
     AND muted copy keeps at least 4.5:1 against the aurora in both schemes
     AND the dark scheme is selected from the OS preference on public pages that never mount the color-scheme provider
