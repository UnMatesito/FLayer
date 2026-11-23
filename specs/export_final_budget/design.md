# Design — export_final_budget

## Tables

Reference: `docs/data_model.md`.

| Table | Use in this feature |
|---|---|
| `orders` | Tenant + status gate, order data, new nullable `quote_notes`, and recorded payment amount and currency supplied by `order_payments` |
| `budgets` | Latest version (`ORDER BY version DESC LIMIT 1`), `final_price`, `currency`, `version`, `created_at` |
| `customers` | Customer name, email, and optional **client contact phone** (`customers.phone`) on the PDF (via `orders.customer_id`) |
| `users` | Business identity (`business_name`, fallback `name`), business email (`email`), optional uploaded logo (`logo_path`), and brand accent (`primary_color`) |

Add a migration and model field for nullable `orders.quote_notes` (TEXT).
Existing orders start with no quote notes. Export reads stored values and
never writes. The `order_payments` dependency owns the payment percentage
field and the `closed` status.

### Editing customer-facing notes

Return `quote_notes: string | null` in the authenticated order detail response.
`PATCH /api/orders/{order_id}/quote-notes` accepts
`{"quote_notes": "..."}` or `{"quote_notes": null}` and returns the updated
order details. The handler loads the order by ID and authenticated owner, trims
surrounding whitespace, validates a maximum of 2,000 characters after trimming,
and stores blank or null text as null. Unknown or foreign orders return 404,
and invalid input on an owned order returns 422. The usual order detail screen
provides a multiline `Notas para el cliente` input using this response and
mutation, with save and error feedback. Update the order detail cache from the
successful response.

The customer-facing field keeps published text independent of the operator-only
`budgets.notes` and `order_notes`. This supports both print and product orders,
including a product order without a budget.

### What “final/exportable” means (per category)

`generate_budget/design.md` described a `budgets.status` column, but the shipped
`budgets` model has **no** status/sent columns. Approval is expressed by the
order lifecycle: a non-product order cannot move `quoting → printing` without a
budget (`api/order_status.py`). The export gate therefore branches on
`orders.order_category`:

| `order_category` | Exportable statuses | Requires budget? | Grand total source |
|---|---|---|---|
| `product` | `quoting`, `printing`, `ready`, `delivered`, `closed` | No | `Σ(quantity × unit_price)` = `orders.total` |
| `print` | `printing`, `ready`, `delivered`, `closed` | Yes (latest version) | `budgets.final_price` |

`new` and `cancelled` are never exportable. A `print` order in `quoting` is not
exportable because its budget is not final; a `product` order in `quoting` is
exportable because its total is fixed at creation. These status sets are
flagged in the open questions for confirmation.

## Endpoint

| Method | Route | Auth | Purpose |
|---|---|---|---|
| `GET` | `/api/orders/{order_id}/budget/export?format=pdf` | Required (`get_current_user`) | Download the final budget as a PDF |

`format` is a query parameter typed `Literal["pdf"]` with alias `format`,
default `"pdf"`. FastAPI rejects any other value with `422` before the handler
runs. This pins CSV out of scope without adding a second code path.

### Request

```
GET /api/orders/3f0c.../budget/export
Cookie: access_token=<JWT>
```

### Response 200

```
Content-Type: application/pdf
Content-Disposition: attachment; filename="Presupuesto_MateDesigns_Dante_v2.pdf"
Content-Length: <bytes>
```

Body: a server-rendered PDF (see layout below).

### Filename contract (authoritative — R11)

Both the `Content-Disposition` header filename and the frontend-saved filename
MUST be exactly:

```
Presupuesto_<Business>_<Client>_v<version>.pdf
```

- `<Business>` = `slug(B)` where `B = users.business_name or users.name`. The
  `users.business_name` column is nullable (`src/backend/models/user.py`), so a
  blank/null value falls back to `users.name`.
- `<Client>` = `slug(customers.name)`. The shipped `customers` model has a
  **single** `name` column (`src/backend/models/customer.py`), not separate
  first/last fields, so the full stored name is slugged as one token.
- `<version>` = `{budget.version}` where `budget.version` is the integer column
  (`src/backend/models/budget.py`), e.g. `v1`, `v2`; `v1` for a `product` order
  with no budget row.

Sanitization (`slug(X)`), implemented once as a pure helper and reused for both
business and client:

1. `X.strip()`.
2. `unicodedata.normalize("NFKD", X)` then drop combining marks
   (`unicodedata.combining`) → ASCII folding (`á→a`, `ñ→n`, `ü→u`).
3. `re.sub(r"[^A-Za-z0-9]+", "_", X)` — every run of unsafe characters
   (spaces, `-`, `.`, `/`, `\`, `"`, `:`, …) becomes a single `_`.
4. `X.strip("_")`; case preserved.
5. Empty result → fallback: `"Flayer"` for the business, `"Cliente"` for the
   client.

Examples: business `MateDesigns` + client `Dante` + v2 →
`Presupuesto_MateDesigns_Dante_v2.pdf`; business `Mate Diseños` + client
`María  López-Gómez` + v1 →
`Presupuesto_Mate_Disenos_Maria_Lopez_Gomez_v1.pdf`; blank business + client
`///` + v3 → `Presupuesto_Flayer_Cliente_v3.pdf`.

Header construction (Starlette `Response(headers=...)`):

```python
business = user.business_name or user.name
filename = (
    f"Presupuesto_{slug(business)}_{slug(customer.name)}_v{version}.pdf"
)
headers = {"Content-Disposition": f'attachment; filename="{filename}"'}
```

The name is already restricted to `[A-Za-z0-9_]`, so no RFC 5987
`filename*=UTF-8''…` encoding is needed. The frontend reads the filename back
from this header (it does **not** reconstruct it), so R11 holds end to end.


### Status codes

| Code | Condition |
|---|---|
| `200` | Authenticated owner, exportable status for the category, `format=pdf`; for `print`, latest budget exists; for `product`, budget optional |
| `401` | Missing/invalid auth (existing `get_current_user`) |
| `404` | Order does not exist **or** belongs to another tenant |
| `404` | `print` order is exportable but has no budget (`No budget found for this order`); never for a `product` order |
| `409` | Status not exportable for the category: `print` in `new`/`quoting`/`cancelled`; `product` in `new`/`cancelled` |
| `422` | `format` is anything other than `pdf` |

404 is used for foreign-tenant orders (not 403) to avoid leaking existence,
consistent with every existing tenant-scoped endpoint.

### Handler steps

1. `get_current_user` → authenticated `User` (401 otherwise).
2. Load `Order` by `id` **and** `user_id == current_user.id` → 404.
3. Apply the category status gate (R5):
   - `order.order_category == 'product'` → allow
     `{quoting, printing, ready, delivered, closed}`;
   - `order.order_category == 'print'` → allow
     `{printing, ready, delivered, closed}`;
   otherwise `409`.
4. If `order.order_category == 'print'`: load latest `Budget` by `order_id`
   **and** `user_id` → `404` if none (R4). If `'product'`: load the latest
   budget **if it exists** (for filename version and currency) but a missing budget
   is not an error.
5. Load `Customer` by `order.customer_id` (tenant is inherited via the order;
   no cross-tenant read possible because step 2 already scoped the order).
6. Build the export view-model from stored values only:
   `business_name` (`user.business_name or user.name`), `business_email`
   (`user.email`), `logo_path` (`user.logo_path`),
   `accent` (`resolve_accent(user.primary_color)` — see R14),
   `customer.name`, `customer.email`, `customer.phone` (the client's contact
   phone captured with the customer at order creation),
   `order.id`, `order.order_category`, `order.description`,
   `order.line_items`, `order.fixed_product_id`, `order.total`,
   `order.created_at`, `order.quote_notes`, the payment fields defined by
   [order_payments](../order_payments/design.md), and —
   when a budget exists — `budget.version`, `budget.created_at`,
   `budget.final_price`, and `budget.currency`. `user` is the authenticated owner from step 1, so the accent
   is always the tenant's own brand color. Derive the variant-specific rows and
   total (see “PDF variants”). Use the shared payment summary calculation to
   derive the payment percentage from the same total source as the PDF.
7. Derive
   `filename = f"Presupuesto_{slug(business_name)}_{slug(customer.name)}_v{v}.pdf"`
   where `business_name = user.business_name or user.name`, `v = budget.version`
   when a budget exists, else `v = 1` (product without a budget); use the
   sanitization rules above.
8. Render PDF bytes with the variant chosen in step 6 and return `Response(...,
   media_type="application/pdf", headers={"Content-Disposition":
   f'attachment; filename="{filename}"'})`. No DB write, no commit.

### PDF layout (client-facing quote)

The human-supplied reportlab template is the visual reference through the
items table. The total, customer notes, and payment terms follow the table.

```
┌──────────────────────────────────────────────────────┐
│ [logo top-left, if available, if not use the standard flayer logo]                                                  │
│ ┌──────────────────────────────────────────────────┐ │
│ │              PRESUPUESTO (accent band)           │ │
│ └──────────────────────────────────────────────────┘ │
│ Presupuesto N° <version>      <business_name>        │
│ Fecha: <budget.created_at>    <business_email>       │
│                                                      │
│ Cliente:                                             │
│ <customer.name>                                      │
│ <customer.email>                                     │
│ Teléfono: <customer.phone>  (only when present)      │
│                                                      │
│ ┌──────────────┬─────────┬──────────┬─────────────┐ │
│ │ Descripción  │ Cantidad│ Precio   │ Total       │ │
│ ├──────────────┼─────────┼──────────┼─────────────┤ │
│ │ <item>       │ <qty>   │ <unit>   │ <line total>│ │
│ ├──────────────┼─────────┼──────────┼─────────────┤ │
│ │ <item>       │ <qty>   │ <unit>   │ <line total>│ │
│ └──────────────┴─────────┴──────────┴─────────────┘ │
│                                                      │
│                              TOTAL   <final_price>   │
│ Notas: <order.quote_notes>       (only if present)   │
│ Condiciones de pago                                  │
│ Pagado: <paid>%   Pendiente: <remaining>%             │
└──────────────────────────────────────────────────────┘
```

### PDF variants

The variant is selected solely by `orders.order_category`; there is no query
parameter and no second endpoint. The title band, business identity, client
block, palette, logo, fonts, notes, and payment terms are shared. Only the items table and the
totals source differ.

**Product variant (`order_category = 'product'`)**

- Columns: `Descripción | Cantidad | Precio unitario | Total`.
- Each row: `name`, `quantity`, `unit_price`, and
  `line_total = quantity × unit_price`.
- Rows come from `orders.line_items`
  (`{product_id, name, quantity, unit_price}`). `unit_price` was snapshotted at
  creation by `_validate_line_items`, so `orders.total` is already
  `Σ(quantity × unit_price)` (`src/backend/api/orders.py`).
- Single-product fallback: `line_items = None` and `fixed_product_id` set →
  one row, quantity `1`, unit price = `orders.total`, line total =
  `orders.total`.
- Grand total = `Σ line_total`, which equals `orders.total`.
- **No budget required.** If a budget exists, `budgets.version` is used for the
  filename and `Presupuesto N°`; otherwise no budget number is rendered (the
  order description is shown) and the filename version is `v1`.
- Currency comes from the shared payment summary.

**Print variant (`order_category = 'print'`)**

- Columns: `Descripción | Precio` — **no** quantity column and **no**
  `quantity × unit_price` subtotal.
- The print service line is built from `orders.description`; its price is the
  service price, not a multiplication.
- Grand total = latest `budgets.final_price`.
- A latest budget is required (`404` otherwise).
- Currency comes from the shared payment summary, which uses the saved
  payment currency when present and otherwise the required budget's currency.

Both variants exclude the internal cost/margin components (`filament_items`,
electricity, amortization, post-processing inputs, `extra_costs`,
`error_margin_percent`, `margin_multiplier`); those stay embedded in the
displayed total.

**Discarded alternative: one unified layout.** A single table with optional
quantity/subtotal columns was rejected: a `print` service has no per-unit price
or quantity, so a shared layout would either render a misleading multiplication
or force empty columns. Branching on `order_category` keeps each document
correct and testable.

**Page and palette**

- A4 portrait; 18 mm left/right margins (top/bottom 18 mm).
- Neutral palette constants (unchanged): DARK `#1F1F1F` (table header), zebra
  `#F5F5F5`, grid `#D9D9D9`, muted `#555555`.
- Accent: `accent = resolve_accent(user.primary_color)` (R14), resolved once
  from the authenticated owner's `users.primary_color`. Fallback when the value
  is null, blank, or not `#RRGGBB` is the Flayer brand orange `#E66B2E` — the
  same default the email service uses (`brand_color = user.primary_color or
  "#E66B2E"`, `src/backend/services/email_service.py`; default
  `brand_color: str = "#E66B2E"` in `email_templates/__init__.py`). That email
  default is the source of truth for the brand fallback.
- The template's original hardcoded red accent is replaced by this
  brand-derived accent; when `primary_color` is unset the fallback is
  `#E66B2E`, not red.
- `resolve_accent` normalizes exactly like the existing auth convention
  (`src/backend/schemas/auth.py`): `HEX_COLOR_PATTERN = ^#[0-9A-Fa-f]{6}$`;
  a match is uppercased (`#e4572e → #E4572E`), anything else yields the Flayer
  brand orange `#E66B2E`.
  The DB check constraint (`ck_users_primary_color_hex`) already rejects
  malformed values, but the resolver still validates defensively because the
  value is nullable and legacy/imported rows may bypass the API.
- Title band: full content width, `accent` fill, centered white `Helvetica-Bold`
  26 pt text `PRESUPUESTO`. Band text is always `#FFFFFF`, independent of the
  accent, for legibility.
- Logo: top-left, ~55 × 18 mm, aspect ratio preserved, drawn only when a
  usable raster logo exists (see “Assets”).
- Info block, two columns: left `Presupuesto N° <version>` and
  `Fecha: <DD/MM/YYYY>`; right `<business_name>` and `<business_email>`.
  Labels (`Presupuesto N°`, `Fecha:`) are drawn in `accent`; values stay DARK.
- Client block: `accent` `Cliente:` label, then the customer name prominent
  (`Helvetica-Bold`), followed by email and — only when non-null and
  non-blank — the **client's contact phone** rendered as
  `Teléfono: <phone>` (or `Teléfono de contacto: <phone>`). The phone is read
  from `customers.phone` — the value captured with the customer when the order
  was created — never from the authenticated user/business (`users`) and never
  from any other phone source. A missing phone omits the line entirely; never
  prints `None`/`null` (R12).
- Items table: columns per variant — `Descripción | Cantidad | Precio unitario
  | Total` for `product`, `Descripción | Precio` for `print`; DARK header row
  with white text, zebra `#F5F5F5` rows, `#D9D9D9` grid lines.
- Totals block: right-aligned label + value; the final `TOTAL` value is
  `accent` and bold. It equals the sum of line totals (`product`) or
  `budgets.final_price` (`print`). No per-line subtotal is shown for `print`.
- After the total, render a `Notas` block when `order.quote_notes` is populated.
  Escape PDF paragraph markup, then preserve line breaks and allow the text
  to wrap across pages.
- Follow the optional notes with `Condiciones de pago` showing `Pagado: <p>%`
  and `Pendiente: <100 - p>%`. Derive `p` at export time using the shared
  payment summary. Use exact decimal subtraction and omit trailing zeros when
  formatting percentages. When the summary has no percentage because the
  total is unavailable, show `Porcentaje de pago no disponible`.

**Fonts**

The PDF uses only the standard PDF fonts that reportlab ships with and
registers implicitly: `Helvetica` and `Helvetica-Bold`. No font files, no
`OFL.txt` license, and no font assets are vendored or downloaded, and no font
package/dependency is added. Typographic roles: regular body text and labels
use `Helvetica`; headings, emphasis, and the totals use `Helvetica-Bold`. The
built-in fonts are always available, so no fallback path is needed.

**Assets and logo handling**

- `users.logo_path` points at a tenant-uploaded raster file in `uploads/`
  (PNG/JPEG/WebP; SVG is accepted only for favicons, see
  `storage_service.validate_image`).
- Embed the logo with reportlab `Image` **only** when the file exists and its
  extension is `.png`, `.jpg`, or `.jpeg`. Otherwise render no image; the
  business name text in the info block remains the identity.
- WebP uploads are not embedded (reportlab has no native WebP reader and we do
  not add Pillow/cairosvg just for this). The repo's
  `src/frontend/public/logo.svg` is the Flayer SaaS mark, **not** the tenant's
  business logo, so it is not embedded.
- Discarded: converting `logo.svg` with `cairosvg`/`svglib` (new dependency,
  and Cairo needs system libraries in the Docker image); pre-converting the
  SaaS logo to PNG (wrong brand for tenant documents); adding Pillow solely for
  WebP logos (unnecessary for the MVP).

**Data mapping**

| PDF element | Source |
|---|---|
| Business name | `users.business_name` or `users.name` when blank/null |
| Business email | `users.email` |
| Logo | `users.logo_path` when a PNG/JPEG file exists on disk |
| Accent (band + labels + total) | `resolve_accent(users.primary_color)`, fallback `#E66B2E` (R14) |
| Variant | `orders.order_category` (`product` vs `print`) |
| Budget number | latest `budgets.version` rendered as `Presupuesto N° <version>` when a budget exists; omitted for a `product` order with no budget |
| Date | `budgets.created_at`, formatted `DD/MM/YYYY` |
| Client name | `customers.name` (via `orders.customer_id`) |
| Client email | `customers.email` |
| Client contact phone | `customers.phone` — the client's contact phone captured with the customer at order creation (`body.customer.phone`); rendered as `Teléfono: <phone>`, line omitted when null/blank (R12). Never the authenticated user/business phone. |
| Item rows (`product`) | `orders.line_items`: `name`, `quantity`, `unit_price`, `quantity × unit_price`; single `fixed_product_id` fallback: one row, quantity `1`, unit price = `orders.total` |
| Item rows (`print`) | one line from `orders.description` (no quantity and no per-line multiplication) |
| Final total (`product`) | `Σ(quantity × unit_price)` = `orders.total` |
| Final total (`print`) | `budgets.final_price` |
| Filename business | `slug(users.business_name or users.name)`, fallback `Flayer` |
| Filename client | `slug(customers.name)`, fallback `Cliente` |
| Filename version | latest `budgets.version` when a budget exists; `v1` for a product order with no budget (filename only) |
| Currency | Shared payment summary currency. Prefer the saved payment currency, then the latest budget currency, then `users.currency`. |
| Notes | `orders.quote_notes` when present |
| Payment terms | Derived payment percentage and its complement to 100 from the shared payment summary |

Internal budget components (`filament_items`, `manual_filament_cost`, hours,
electricity, amortization, `extra_costs`, post-processing inputs,
`error_margin_percent`, `margin_multiplier`) are never rendered as line items;
they are already embedded in `final_price` (R13).

**Currency formatting**

- `ARS`: `"$ " + f"{amount:,.0f}".replace(",", ".")` → `$ 21.855`.
- Any other currency: `f"{currency} {amount:,.2f}"` → `USD 21,855.00`.

## Flow

```
UI button ──▶ GET /api/orders/{id}/budget/export
                    │
                    ▼
           auth (401) ─▶ tenant-scoped order (404)
                    │
                    ▼
        status exportable for category? ──no──▶ 409
                    │yes
                    ▼
        order_category == 'print'?
             │yes                  │no ('product')
             ▼                     ▼
   latest budget? ─no─▶ 404   budget optional (v=1 if none)
             │yes                  │
             └──────────┬──────────┘
                        ▼
        build variant view-model (stored values only)
                        │
                        ▼
        reportlab render ──▶ 200 application/pdf
```

## Technical decisions

**Server-rendered PDF, not client-side.**
Chosen: render on the backend. Discarded: `jsPDF` + `html2canvas` (new
frontend dependency, browser-specific output, hard to assert content in tests)
and browser print-to-PDF (non-deterministic, requires user interaction).

**`reportlab` (new dependency).**
No PDF library exists today (`src/pyproject.toml` has none; frontend
`package.json` has none). Chosen: `reportlab` — pure-Python wheels, no system
libraries, reliable table/paragraph layout, deterministic output. Add with
`poetry add reportlab` (never edit `pyproject.toml` by hand). Discarded:
WeasyPrint (needs Cairo/Pango system packages in the Docker image), fpdf2
(weaker layout primitives for the header/total block), headless Chromium
(large image, slow, overkill).

**`pypdf` as a dev-only dependency for assertions.**
Tests parse the returned bytes to assert the business identity, customer
name/email/optional phone, version, required sections, and formatted final price
are present. Add with `poetry add --group dev pypdf`. It is never imported by
application code.

**Built-in Helvetica family.**
Chosen: use the standard `Helvetica` / `Helvetica-Bold` fonts that reportlab
registers implicitly, with `Helvetica` for body/labels and `Helvetica-Bold` for
headings, emphasis, and totals. No font files, license, or dependency is added,
and the fonts are always present. Discarded: vendoring a custom font (extra
assets + license to maintain) and fetching fonts at runtime (network dependency,
non-deterministic).

**Raster tenant logo only.**
Chosen: embed `users.logo_path` when it is a PNG/JPEG on disk. Discarded:
`cairosvg`/`svglib` for SVG (new dependency and system libraries), Pillow only
for WebP (unneeded), and embedding the frontend `logo.svg` (that is Flayer's
SaaS mark, not the tenant's brand).

**Tenant accent derived from `users.primary_color`, single color.**
Chosen: one resolved accent (`resolve_accent`) applied to the title band fill,
the info-block labels, and the final total; band text stays white. The source
is the authenticated user who owns the order (`orders.user_id`), so a PDF can
never pick up another tenant's color. Validation/normalization mirrors the
shipped auth rule (`HEX_COLOR_PATTERN`, uppercase) and the resolver returns the
Flayer brand orange `#E66B2E` for null/invalid input (R14), matching the email
service default. Discarded: a separate PDF-only red fallback — it would make
the same unset `primary_color` render red in the PDF but Flayer orange in
email, and the email default `#E66B2E` is the established brand fallback;
deriving a whole palette (per-tenant tints/shades for zebra, grid, muted) —
unpredictable contrast and more surface to test for no requested benefit;
computing a luminance-based text color — the band text is always white for a
stable, legible look; trusting only the DB check constraint — the column is
nullable and the resolver must stay safe for any stored value.

**Latest version by `MAX(version)`.**
Chosen: `ORDER BY version DESC LIMIT 1`, matching the existing budget read
endpoint. Discarded: `created_at` ordering (versions are the domain key and are
guaranteed unique per order).

**Filename from business + client + version, server-authoritative.**
Chosen: `Presupuesto_<slug(business)>_<slug(client)>_v<version>.pdf` (business =
`users.business_name or users.name`, client = `customers.name`), matching the
reportlab template's example output, built once on the backend and read back by
the frontend from `Content-Disposition`. Discarded: a customer-only name
(`presupuesto_<client>_v2.pdf` — loses the business identity the template
shows); order-id names (`Presupuesto_<order_id>_v2.pdf` — opaque to the
operator, and the previous R1/R8 draft); raw names (spaces/accents/`ñ` and
unsafe characters break or corrupt filenames across browsers and OSes); a random
UUID (not human-identifiable). The slug helper is pure and deterministic so the
exact header is assertable in tests. Because `customers` stores one `name`
column, there is no first/last split to recombine — the full name is slugged
as-is; the same applies to the single business name value.

**Approval = order status transition, no `budgets.status` column.**
Chosen: reuse `orders.status`. Discarded: adding the originally designed
`budgets.status/sent_to_client/sent_at` columns — they were never shipped, and
adding them now would create a second approval source of truth and require a
migration plus backfill. The quote-notes migration does not change how a
budget becomes final.

**Two variants keyed on `orders.order_category`.**
Chosen: branch the items table and total source on the stored category — a
`product` total is the sum of `quantity × unit_price`, a `print` total is the
budget `final_price` with no per-line multiplication. Discarded: one unified
layout with optional quantity/subtotal columns (a print service has no
quantity/unit price, so it would show misleading math or empty columns); a
separate endpoint per category (needless route duplication); a query parameter
(lets the caller pick a layout that contradicts the order data).

**Client-facing summary, not the full internal breakdown.**
Chosen: business/client identity, item lines, and total. Discarded: embedding
the full `BudgetBreakdown` lines — the document is handed to the customer, so
filament cost, electricity, amortization, extra costs, margin multiplier, and
error margin must not leak (R13).

**Generate on demand, never persist the PDF.**
Chosen: render per request. Discarded: storing PDFs in SeaweedFS — adds
staleness/versioning/cleanup concerns with no requirement for an immutable
export artifact. Rendering is cheap and the source budget is immutable once the
order leaves `quoting`.

**PDF only.**
Chosen: one format, one code path. Discarded: CSV/JSON variants — `reports`
already provides CSV export, and `?format=csv` is explicitly rejected with
`422`.

**No audit table.**
Discarded: a `budget_exports` log — no requirement asks for export history.

## Dependencies

| Where | Dependency | Status |
|---|---|---|
| Backend runtime | `reportlab` | **new** (`poetry add reportlab`) |
| Backend dev/test | `pypdf` | **new** (`poetry add --group dev pypdf`) |
| Backend assets | none | no font assets; built-in `Helvetica`/`Helvetica-Bold` |
| Frontend | none | no change |

## Frontend

### `src/frontend/src/app/api.ts`

```ts
export async function downloadBudgetPdf(
  orderId: string,
): Promise<{ blob: Blob; filename: string }> // GET /api/orders/{id}/budget/export
```

Mirror `downloadReportsCsv`: fetch with `credentials: 'include'`, throw
`errorFromResponse(res, 'No se pudo exportar el presupuesto')` on non-OK, then
read the filename from the `Content-Disposition` header with the existing
regex (`/filename="?([^";]+)"?/i`, see `src/frontend/src/app/api.ts:630`) and
return it unchanged. The frontend **does not** rebuild the name from the order
or budget — the server is the single source of truth for R11. Only if the
header is absent (a non-conforming response) fall back to
`Presupuesto_Flayer_Cliente_v1.pdf`.

### `src/frontend/src/app/dashboard/orders/[id]/page.tsx`

- Use `order.order_category` (not `order.work_type`) to pick the gate:
  `PRODUCT_EXPORT_STATUSES = [QUOTING, PRINTING, READY, DELIVERED, CLOSED]`,
  `PRINT_EXPORT_STATUSES = [PRINTING, READY, DELIVERED, CLOSED]`.
- `print`: render an `Exportar PDF` MUI `Button` (outlined, `DownloadIcon`) in
  the existing `Presupuesto` card header **only when** `budget` exists and
  `PRINT_EXPORT_STATUSES.includes(order.status)`.
- `product`: the `Presupuesto` card does not render today (`!isProduct`), and a
  product order has no budget; render the same `Exportar PDF` button in the
  `Pedido` card header when
  `PRODUCT_EXPORT_STATUSES.includes(order.status)` (budget optional).
- The button is absent for `new`/`cancelled` in both variants, for a `print`
  order in `quoting`, and for a `print` order with no budget (R7).
- Click handler: call `downloadBudgetPdf(id)`, create an object URL, trigger a
  hidden anchor download with the returned filename, then revoke the URL (R8).
- On failure: set a local error state and render an MUI `Alert severity="error"`
  (same pattern as the status-mutation error); no anchor click (R9).
- No new route or page.

## Test plan (R → test)

| R | Test |
|---|---|
| R1 | `test_export_final_budget_pdf` (two versions, ARS and USD; pypdf text + headers; ARS total `$ 21.855`, USD `USD 21,855.00`) |
| R2 | `test_export_final_budget_unauthenticated` |
| R3 | `test_export_final_budget_foreign_tenant_404` |
| R4 | `test_export_final_budget_no_budget_404` (`print` order, exportable status, no budget) |
| R5 | `test_export_final_budget_non_final_status_409` (`print`: quoting/new/cancelled; `product`: new/cancelled) |
| R6 | `test_export_final_budget_invalid_format_422` |
| R7 | frontend `page.test.tsx`: `test_export_button_visibility` |
| R8 | frontend `page.test.tsx`: `test_export_button_downloads_pdf` |
| R9 | frontend `page.test.tsx`: `test_export_button_shows_error_on_failure` |
| R10 | `test_export_final_budget_is_read_only` |
| R11 | `test_export_filename_contract` (parametrized names/versions; exact header) + frontend `test_export_button_downloads_pdf` (saved filename) |
| R12 | `test_export_final_budget_client_contact` (client contact phone `customers.phone` present; phone null/blank omits the line and never prints `None`/`null`; value sourced from the order's customer, not the authenticated user) |
| R13 | `test_export_final_budget_required_sections` (shared sections) + `test_export_product_variant_totals` (product: per-line `quantity × unit_price`, grand total = `Σ` = `orders.total`) + `test_export_print_variant_no_subtotal` (print: `Descripción | Precio`, no multiplication, total = `budgets.final_price`) + `test_export_product_fixed_product_fallback` (single `fixed_product_id`, one row qty 1, price `orders.total`) |
| R14 | `test_resolve_accent` (parametrized valid/mixed-case/null/blank/invalid) + `test_export_final_budget_custom_accent` (pypdf content stream contains the resolved accent `rg`/`RG` operator; white band text; DARK header unchanged) |
| R15 | `test_export_variant_selected_by_order_category` (same order data with `order_category` `product` vs `print` yields the respective columns/totals; no query parameter selects the variant) |
| R16 | `test_quote_notes_saved_trimmed_and_cleared` + frontend `test_quote_notes_load_save_and_clear` |
| R17 | `test_quote_notes_write_rejects_invalid_length_and_foreign_order` |
| R18 | `test_export_customer_notes` (both variants, present and blank notes, literal special characters and line breaks, internal notes absent, document order) |
| R19 | `test_export_payment_terms` (both variants with zero paid, partial payment, and closed 100%; revised print total; unavailable product percentage; derive the summary without writing changes) |

## Open questions

**Payment terms versus amount paid.** R19 proposes displaying derived paid
and outstanding percentages under `Condiciones de pago`. Confirm whether the
PDF should instead show, or also show, separately agreed terms such as
`50% al confirmar, 50% al entregar`. Resolve this before implementing R19.
Closure compares the saved amount paid with the final total using exact
currency amounts.

1. The proposed summary below the table is the grand total plus the requested
   notes and payment terms. Confirm if subtotal/tax, validity, or signature
   fields are needed.
2. Phone when null: R12 proposes omitting the line entirely (never printing
   `None`/`null`). Confirm, or specify a placeholder such as `—`.
3. `extra_costs`: R13 treats them as an internal cost already embedded in
   `final_price` and does not render them as an item line. Confirm, or specify
   whether they should appear as a separate visible line (and at what price).

4. **Statuses allowing export per category.** Confirm whether to keep `quoting`
   for product orders, and `closed` for both categories.
5. **Product order with neither `line_items` nor `fixed_product_id`.** Proposed:
   reject with `422`/`404` because there is no line data or total to render.
   Alternative: fall back to one line from `orders.description` with
   `orders.total` as its price. Confirm which behavior is wanted.
6. **Print variant columns.** Proposed: `Descripción | Precio` (no quantity
   column, no per-line multiplication). Confirm, or specify additional print
   columns (e.g. service type / delivery).

## Out of scope

- CSV/JSON budget export.
- Persisting or emailing the PDF.
- Currency conversion (the budget's own currency is printed as-is).
- Internal cost/margin breakdown in the document.
- SVG logo conversion / WebP logo embedding (raster PNG/JPEG tenant logos only).
- Export history/audit.
- Payment entry and lifecycle transitions (owned by `order_payments`).
