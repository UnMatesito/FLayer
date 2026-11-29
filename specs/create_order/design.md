# Design — create_order

## Tables (see `docs/data_model.md` for the full schema)

- `customers` (new for this feature)
- `orders` (new for this feature — only columns used up to `status='new'`)
- `order_notes` (new, though not used until the operator adds a note)

`order_status_history` is not created here — that belongs to `order_status`. However,
the `orders.status` column does exist from this feature (default `'new'`).

## Endpoints

| Method | Route | Usage |
|---|---|---|
| `POST` | `/api/public/orders` | Public form (R1, R2, R3, R4) |
| `POST` | `/api/orders` | Manual creation, requires auth (R5) |
| `GET` | `/api/orders?status=active` | Active orders table (R6) |
| `GET` | `/api/orders/{id}` | Order details, requires auth (R18, R19) |
| `PATCH` | `/api/orders/{id}/delivery-cost` | Save delivery-cost fields, requires auth (R22, R23) |

### `POST /api/public/orders` — Request

```json
{
  "customer": { "name": "...", "email": "...", "phone": "..." },
  "work_type": "impresion_3d | diseno_3d",
  "description": "...",
  "files": [{ "filename": "...", "url": "..." }]
}
```

### Validations (R3, R4)

- Email: standard regex + Pydantic `EmailStr`
- Name: non-empty, trimmed
- File: max size 200MB validated before upload (client + server)

## Technical decisions

**Customer is created or reused (not always new).**
Discarded alternative: create a new `customer` for every order. Chosen:
lookup by `email` within the same `user_id`; if exists, reuse
(`UNIQUE(user_id, email)` on `customers`). Avoids duplicate returning customers.

**Files: reference only, no actual upload in this feature.**
The `files` field on `orders` is JSONB with `{filename, url}`. Actual upload
to storage (S3/local) is an infrastructure concern that does not block
this feature — MVP can accept an external link (Drive, WeTransfer) as
a valid `url`. If self-hosted upload is added later, it's an additional
endpoint that populates the same field.

**"Already notified the client" (R5) is a checkbox, not real dedup logic.**
Discarded alternative: track whether the email was sent and prevent
duplicates automatically. Chosen: trust the operator because MVP is
single-user and volume is low (~3 orders/month). Revisit if multi-user.

## Email trigger

This feature calls `email_service.send_order_received(order)` but
**does not implement the email service itself** — that's the responsibility of
`email_notifications`. Here, a simple mock/interface is used:
`EmailService.send(template, to, context)` with real implementation
injected later. Tests for this feature mock `EmailService`.

## Store-token hardening (R7, revision 2026-08-12)

The public endpoints were originally designed to accept token-less intake via
`ANONYMOUS_USER_ID` in `public_store.resolve_user_id_from_token`. Human
decision: intake is only via the shared store link (token) or manual entry —
the anonymous mode is plumbing for a flow that no longer exists and it
fabricates user rows. Defense-in-depth closes it:

- `public_store.py` — `resolve_user_id_from_token`: `token=None` → 404
  "Invalid store token", same response as an unknown token (no scraping
  signal). `ANONYMOUS_USER_ID` removed.
- `orders.py` — `create_public_order`: drop the fabricated-anonymous-user
  branch (lines 172–182); a token whose user is missing → 404, never fabricate.
- `products.py` — `list_public_products` needs no local change (it routes
  through the shared resolver, which now 404s token-less calls).
- Store-token endpoints (owner-only), internal endpoints (cookie auth), email
  flow: untouched.

**Test impact**: the three schema-level 422 tests (invalid email, empty name,
>10 files) validate before the handler runs, so they stay token-less and keep
passing. The four 201 tests in `TestCreateOrderPublic` must attach a valid
store token (new `StoreTokenFactory` + fixture). New tests: missing-token →
404 and unknown-token → 404 for both `/api/public/orders` and
`/api/public/products`.

## Revision 2026-09-09 — intake category and delivery-cost capture (R8-R24)

### Data model changes

Reference `docs/data_model.md`; do not redefine the full `orders` table here.
This revision extends `orders` because the new fields belong to the order
intake and details lifecycle owned by `create_order`.

- Add `orders.order_category` with allowed values `print` and `product`.
- Add `orders.needs_3d_printing` and `orders.needs_3d_modelling` booleans.
- Add `orders.dimensions` as nullable free text.
- Add `orders.type_of_delivery` with allowed values `Presencial acordado` and
  `Delivery`.
- Add nullable delivery-cost fields on `orders`: `delivery_embalaje`,
  `delivery_precio_envio` as numeric/decimal values.

Existing persisted orders are a concrete compatibility case because this is a
revision to a done feature. Migration should backfill `order_category='print'`,
derive `needs_3d_printing` / `needs_3d_modelling` from the existing
`work_type` values where possible, and set `type_of_delivery='Presencial acordado'`
for existing rows.

### Updated order creation request

`POST /api/public/orders` and `POST /api/orders` accept the new fields in
addition to the existing customer, description, and files fields:

```json
{
  "order_category": "print | product",
  "needs_3d_printing": true,
  "needs_3d_modelling": false,
  "dimensions": "largo x ancho x alto en mm",
  "type_of_delivery": "Presencial acordado | Delivery"
}
```

For `print`, at least one of `needs_3d_printing` or `needs_3d_modelling` is
required. When a customer selects `print`, the UI defaults
`needs_3d_printing=true` and `needs_3d_modelling=false`; the customer can change
either checkbox before submitting. For `product`, both print-service booleans are
ignored server-side and stored as `false`.

### Delivery-cost endpoint

`PATCH /api/orders/{id}/delivery-cost` requires an authenticated operator and is
valid only when the order's `type_of_delivery` is `Delivery`.

Request:

```json
{
  "embalaje": 0,
  "precio_envio": 0
}
```

Response: the updated order details payload, including the stored delivery-cost
fields. Numeric values reject non-numeric input and negative values. The endpoint
replaces the two delivery-cost values together so the modal can be edited after
the first save without adding a second table.

### UI flow

```
/order-form
  -> select order category: print | product
  -> print: show 3d printing / 3d modelling checkboxes
  -> product: hide print service checkboxes
  -> show shared details, Dimensions, Type of Delivery
  -> submit order
  -> operator opens order details
  -> Delivery: show Agregar costo de Entrega button
  -> modal saves embalaje, Precio Envio
```

The `Dimensions` field uses the exact helper/reference text:
`largo x ancho x alto en mm (De la pieza mas grande)`.

### Technical decisions

**Add `order_category` instead of reusing `work_type`.**
Discarded alternative: overload `work_type` with `print` and `product`.
Chosen: keep the old field stable for existing R1/R2 behavior and add a new
category because the new print flow can select both `3d printing` and
`3d modelling`.

**Use booleans for print services.**
Discarded alternative: store an array or JSONB service list. Chosen: two fixed
checkboxes are easier to validate, query, and render as explicit booleans.
`needs_3d_printing` starts selected for `print` orders because it is the default
print type; `needs_3d_modelling` starts unselected because modelling is optional
unless the customer explicitly checks it.

**Keep dimensions as free text.**
Discarded alternative: split length, width, and height into numeric columns.
Chosen: the requested input is free text and the reference text is enough for
MVP; structured dimensions can be introduced later if budget formulas need it.

**Store delivery-cost fields on `orders`.**
Discarded alternative: create a `delivery_costs` child table. Chosen: each order
has at most one current delivery-cost set in this workflow, so nullable fields on
`orders` are the smallest correct schema change.

**Show the delivery-cost action only after order creation.**
Discarded alternative: collect delivery cost during public intake. Chosen: the
human explicitly requested the button on the order details page after posting,
so delivery cost remains an operator-side action.

## Revision 2026-11-23 — print references and intake insights (R25-R41)

### Data model and compatibility

Extend `orders` (see `docs/data_model.md`) with nullable `model_link` (text),
`needed_by_date` (date), and `referral_source` (varchar code). Keep `orders.files`
JSON for attachment metadata: `{kind: "model" | "reference_image",
filename, size_bytes, storage_key}` for new uploads. Existing `{filename, url}`
entries remain readable in order details. Do not add referral data to
`customers`: the answer belongs to a specific intake, and a repeat customer
may arrive from a different source. Existing rows get null values, and the
`type_of_delivery` check gains `Lo paso a buscar` without rewriting saved
`Presencial acordado` orders. The two pickup labels remain distinct values.
Add a check for the referral codes below. No backfill guesses a source or date.

Stable referral codes and Spanish labels (shared frontend mapping):

| Code | Label |
|---|---|
| `instagram` | Instagram |
| `facebook` | Facebook |
| `google` | Google |
| `recommendation` | Recomendación |
| `walk_in` | Pasé por el local |
| `other` | Otro |
| `unknown` | No recuerdo |

`referral_source` is required for **new public orders**, optional for internal
operator-created orders, and nullable for historical rows. `needed_by_date` is
optional for both categories and both creation paths. Validate it as a real
ISO `YYYY-MM-DD` calendar date; no cutoff rule is imposed because a customer
may be documenting an already discussed deadline. For `product` orders,
`model_link` and new attachments are rejected by the backend; the controls are
shown only for `print`. Preserve the existing required description and print
service rules. A print order may carry any combination of the three optional
reference inputs, including none. `model_link` accepts only absolute HTTP(S)
URLs, trimmed, up to 2048 characters. No remote URL is fetched by the server.

### API and storage

| Method | Route | Request | Response |
|---|---|---|---|
| `POST` | `/api/public/orders` | Existing JSON plus optional `model_link`, `needed_by_date`, required `referral_source` | 201 `OrderResponse`; 422 validation error |
| `POST` | `/api/public/orders/with-attachments` | Multipart `order` JSON part matching the public schema, repeated `model_files` and `reference_images` parts | 201 `OrderResponse`; 413 size error or 422 validation error |
| `POST` | `/api/orders` | Existing JSON plus optional new fields | 201 `OrderResponse`; 422 validation error |
| `GET` | `/api/orders/{id}` | Authenticated, existing | `OrderDetailResponse` includes new fields and attachment metadata |
| `GET` | `/api/orders/{id}/attachments/{index}` | Authenticated, order-owned stored attachment | File download; 404 for foreign, absent, or legacy URL-only entry |
| `GET` | `/api/reports/overview?date_from=...&date_to=...&granularity=...` | Existing authenticated query | Existing report plus `referral_sources` `{source,label,orders,share_pct}[]` |

The multipart route calls the same order creation logic as the JSON route.
Resolve the public store token before processing files, using the current token
contract. `referral_source` validation is identical on both public routes.
New stored attachments are never served from the existing public `/uploads`
mount. Save them under a private directory with random storage keys; the
download route checks the authenticated user's ownership of the order before
reading. Set download headers to attachment and `nosniff`; never trust the
original filename as a storage path. Legacy external URLs remain viewable as
links in order details and are not routed through the download endpoint.

Allow up to ten new files combined. Model files: `.stl`, `.3mf`, `.obj`;
reference images: `.jpg`, `.jpeg`, `.png`, `.webp`. Check extensions and
content type, decode images before accepting them, and check the `.3mf` ZIP
container before storage. Enforce 10 MB per image and 200 MB combined for all
new files, with streaming byte counts rather than unbounded in-memory reads.
Before decoding an image, reject dimensions above 20 million pixels to cap
decoded memory even when its compressed file is under 10 MB.
Reject empty files. Retain the original filename only as display metadata.
The multipart handler validates metadata and all file constraints before
committing; temporary files are removed on any validation, disk, or database
failure. If the transaction fails, no order or orphaned file remains. A failed
upload leaves the public form populated so the customer can retry.

The operator order detail renders the model link, needed-by date, referral
label, and attachments (image thumbnails only through an authenticated path;
model files as downloads). Both public and internal forms use the three
delivery choices; delivery-cost UI and API continue to operate only for
`Delivery`. `Presencial acordado` and `Lo paso a buscar` have no delivery cost
action.

### Referral statistics

`reports_service` groups `orders.referral_source` by the existing report date
range and `user_id`; use the same created-at boundaries as other order counts.
Return all seven codes in the fixed display order plus `{source: "missing",
label: "Sin dato"}` for null historical/internal answers. `share_pct = orders /
sum(all groups) * 100`,
rounded to one decimal; when there are no orders, every share is `0.0`.
`Reportes` displays the counts and percentages in a compact bar/list section
using its existing date filters. No materialized statistics table or saved
calculation is added. The existing reversed-range validation applies.

### Flow

```text
Public form → choose print or product → enter details and optional deadline
            → if print, optionally add model link/files/images
            → choose delivery → answer final referral question
            → submit JSON or multipart with store token
            → validate and create order + private attachments
            → operator sees references, date, source in order details
            → Reportes counts persisted referral codes by selected range
```

### Technical decisions

**Use a separate multipart route and shared create logic.** Discarded
alternative: change the existing JSON route to multipart, which would break
current clients and tests. The form uses multipart only when actual files are
selected; a model link without files uses JSON.

**Save referral codes on orders.** Discarded alternative: free-text answers or
customer-level source. Fixed codes make counts stable, while order-level data
captures repeat clients accurately. `Sin dato` covers old and internal orders.

**Use private attachment storage.** Discarded alternative: write customer files
to the current public `/uploads` mount. Model and reference files may be
confidential; owner-authenticated downloads maintain tenant isolation.

## Revision 2026-11-23 — fresh form link on every copy (R42–R50)

### Data model and migration

`store_tokens` belongs to public order intake and already stores `id`,
`user_id`, `token`, and timestamps. Extend its central definition in
`docs/data_model.md` during implementation. A new Alembic revision after 027
removes the unique constraint on `store_tokens.user_id`, retains the unique
constraint on `token`, and adds nullable `revoked_at` (timestamp with time
zone). Existing rows keep their token strings. Add a
`(user_id, created_at DESC, id DESC)` index for the latest-link lookup. The
`StoreToken` ORM mapping must match. A downgrade must fail clearly rather than
silently delete links if multiple rows for one user would violate the old
constraint.

No new `orders` or `customers` fields are needed: the token identifies the
operator, and the customer supplies their own name and contact details in the
form. A generated link is intended to be shared with one client, but is not
bound to a named person or limited to one submission. Links stay reusable
until expiry (R57) or an explicit rotation revokes them.

### API contract

| Method | Route | Request | Response |
|---|---|---|---|
| `POST` | `/api/store-token` | Authenticated; no body | 201 `{token, url}` for a newly inserted token |
| `GET` | `/api/store-token` | Authenticated; no body | 200 `{token, url}` for newest active token; create one if none exists, preserving current setup behavior |
| `POST` | `/api/store-token/regenerate` | Authenticated; no body | 200 `{token, url}` after revoking all prior tokens for this operator and inserting one new active token |
| `GET` | `/api/public/products?token=...` | Existing public request | Existing success or 404 for absent, unknown, revoked, or expired token |
| `POST` | `/api/public/orders` and `/api/public/orders/with-attachments` | Existing public request with token | Existing success or 404 for absent, unknown, revoked, or expired token |

Generate each token with a cryptographically random value and insert a **new**
row inside the request transaction. The database's token uniqueness constraint
guarantees distinct successful concurrent requests; handle the negligible
collision with a bounded retry, without returning an existing token. Derive
`user_id` only from the authenticated operator, never a body parameter. The
URL uses the configured frontend origin and `/order-form?token=<token>`.
For GET, sort active rows by `created_at DESC, id DESC` so equal timestamps
have a deterministic result. Reuse the existing response shape for current
clients. Public token resolution uses the same active criteria as the
authenticated latest-link lookup and retains the same 404 message for
missing, unknown, revoked, and expired tokens. Public product and both order
routes continue to use that shared resolver.

The explicit regeneration route performs revocation and insertion in one
transaction. Ordinary copy creation never updates an existing token.
Distinct operators' rows are
unaffected. On failure, roll back so the prior links remain active.

### Operator UI

Both the text-field copy icon and `Copiar link` button call the same
create-then-copy action. Disable both while creation or clipboard writing is
pending so one deliberate activation yields one new link. On success, update
the displayed read-only URL and show `Copiado` only after
`navigator.clipboard.writeText(newUrl)` resolves. If creation fails, retain
the prior displayed URL and show an error. If clipboard writing fails, show
the newly created URL, select it for manual copying, and report the clipboard
error without a success message. The next copy action creates another URL.

Rename the existing `Regenerar token` control to `Revocar enlaces anteriores`.
Its confirmation dialog explains that previously shared links will stop
working. Confirming calls the existing regeneration endpoint and then shows
the new URL. Cancelling makes no request. This action stays distinct from
ordinary copy; the fresh-link flow does not revoke old links.

```text
Operator clicks copy → POST new token → update shown URL → write clipboard
                  ├→ success: show Copiado
                  ├→ clipboard error: keep URL, select it, show error
                  └→ API error: keep old URL, show error

Operator confirms rotation → revoke old tokens + insert new one atomically
                           → old public links return 404
```

### Decisions

**Insert one row per copy.** Discarded alternative: overwrite the one row per
operator as the current regeneration route does. Overwriting invalidates
links already sent to clients, defeating the requested separate link per copy.

**Keep explicit rotation.** Discarded alternative: remove revocation entirely.
An operator still needs a way to invalidate links already shared by mistake;
the renamed action and confirmation make that behavior clear.

**Allow reuse within a link's lifetime.** Discarded alternative: consume the
token on first submission. Keeping the link reusable within its validity window
supports retries after a successful order.

## Revision 2026-11-29 — multiple print model links (R51–R56)

### Data model and compatibility

Convert `orders.model_link` from nullable text to `orders.model_links`, a
non-null PostgreSQL text array with an empty-array default. A migration
following the current head maps each existing non-null URL to a one-element
array and each null to an empty array. The new array is the sole stored source
for model URLs. Document it in `docs/data_model.md` during implementation.
A downgrade restores the scalar column when every row contains at most one
link and fails clearly if any row has more, preserving the saved URLs.

Use an ordered array on the existing order row. A separate table would add
joins and position management withodido a mano sin pasar por el formulario del clientut any per-link metadata or lifecycle.
Keeping two writable columns would allow the legacy and current values to
diverge.

### API contract

| Method and route | Request | Response |
|---|---|---|
| `POST /api/public/orders` | Existing JSON with optional `model_links: string[]` | 201 order including the full list and legacy scalar, or 422 |
| `POST /api/public/orders/with-attachments` | Same JSON in the multipart `order` field, with existing file parts | Same order response, with existing attachment errors |
| `POST /api/orders` | Existing authenticated JSON with optional `model_links: string[]` | Same order response |
| `GET /api/orders/{id}` | Existing authenticated request | Order details with both link fields |

When the request omits `model_links`, use the existing optional `model_link`
field. Omitting both, or providing only a blank or null legacy value, means
there are no links. An explicitly supplied array is authoritative, including
an empty array. Apply the same URL validation to each item: trim surrounding
whitespace and require an absolute HTTP(S) URL with a host and at most 2048
characters. Return a 422 identifying the invalid list item and validate
before saving uploaded attachments. Continue rejecting non-empty model
references for product orders. Never fetch the URLs on the server.

Order responses that expose model references return `model_links` in saved
order and derive the existing `model_link` field from its first item, or
null for an empty list. Preserve existing file metadata, upload formats,
and attachment limits.

### Forms and order details

Use the same behavior on the public and operator print order forms. Start
with an optional URL field and let the user add an empty field or remove
an individual field. Ignore blank rows in the form payload. For public
orders, send the same ordered list whether the request uses JSON or multipart.
Product orders hide the fields and submit no model references.

In order details, render each link in order as a separate clickable item.
Omit the link row when there are no model URLs. Continue using the current
external-link behavior.

```text
Enter print order → add or remove URL fields → submit ordered URLs
                                               ├─ invalid item → field error
                                               └─ valid list → save order → show each URL in details
```

## Revision 2026-11-29 — two-hour order form links (R57–R59)

Derive expiry from the existing timezone-aware `store_tokens.created_at`
in [the data model](../../docs/data_model.md). Use one shared validity rule
for public token resolution and authenticated latest-link lookup. A row is
active when `revoked_at IS NULL` and `created_at > now - 2 hours`, with
`now` evaluated at validation time in UTC. This rule applies to all existing
rows using their original creation timestamps. Opening or reusing a link
does not extend its expiry.

The routes and response shapes in the fresh-link revision still apply.
`GET /api/store-token` skips expired rows, sorts the remaining active rows
by `created_at DESC, id DESC`, and issues a fresh link when none remain.
Both copy controls still issue fresh links. Explicit regeneration can end
a link's validity before its deadline. Public product lookup and JSON and
multipart order submission use the existing 404 response for expired links.
The sharing panel adds the text `Cada enlace vence 2 horas después de crearse.`

**Validate at lookup.** A scheduled revocation job would make rejection depend
on when the job runs. Checking the existing creation timestamp enforces the
boundary directly. Reserve `revoked_at` for explicit rotation. Expiry requires
no schema change, job, or updates to existing rows.
