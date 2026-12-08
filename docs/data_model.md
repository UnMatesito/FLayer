# Data Model — Central Reference

This document is the single source of truth for the complete schema. Each
`specs/<feature>/design.md` references only the tables that feature touches
and must not redefine them — if a new field is needed, propose it here first.

DB: PostgreSQL · ORM: SQLAlchemy 2.0 (async) · Migrations: Alembic

## Entities and Ownership (which feature creates them)

| Table | Created By Feature | Depends On |
|---|---|---|
| `users` | `authentication` | — |
| `sessions`, `otp_codes` | `authentication` | `users` |
| `customers` | `create_order` | `users` |
| `orders` | `create_order` | `users`, `customers` |
| `order_notes` | `create_order` | `orders` |
| `order_status_history` | `order_status` | `orders` |
| `order_attachment_deletions`, `order_retention_backfill` | `order_retention` | `orders`, `users` |
| `budgets` | `generate_budget` | `orders` |
| `budget_parameters` | `region_parameters` | `users` |
| `filaments`, `stock_movements` | `stock_management` | `users`, `orders` |
| `supplies` | `stock_management` | `users` |
| `arquiminis_orders` | `arquiminis` | `orders` |
| `fixed_products` | `product_management` | `users` |
| `uploads` (SeaweedFS) | `product_management` | — |
| `printers`, `printer_maintenance` | `printer_profiles` | `users` |
| `printer_queue_items` | `printer_queue` | `users`, `printers`, `orders` |

## Schema Conventions

- PK: `id UUID DEFAULT gen_random_uuid()`
- Every business table has `user_id` (multi-tenant ready) except child tables
  that inherit the tenant via FK (e.g., `order_notes.order_id → orders.user_id`)
- Timestamps: `created_at`, `updated_at` with `DEFAULT now()`
- Soft-delete: `is_active BOOLEAN` or `is_cancelled BOOLEAN`, never `DELETE`
- Amounts: `DECIMAL(12,2)`, never `FLOAT`
- Variable configs (slicer JSON, price matrix): `JSONB`

## `orders` (intake columns, `create_order`)

Intake fields owned by `create_order` (R8–R24, 2026-09-09):

- `order_category TEXT NOT NULL DEFAULT 'print'` — `print` | `product`
  (CHECK `ck_orders_order_category_valid`)
- `needs_3d_printing BOOLEAN NOT NULL DEFAULT false`
- `needs_3d_modelling BOOLEAN NOT NULL DEFAULT false`
- `dimensions TEXT NULL` — free-text, helper reference
  `largo x ancho x alto en mm (De la pieza mas grande)`
- `type_of_delivery TEXT NOT NULL DEFAULT 'Presencial acordado'` —
  `Presencial acordado` | `Delivery` | `Lo paso a buscar`
  (CHECK `ck_orders_delivery_type_valid`)
- `delivery_embalaje DECIMAL(12,2) NULL` — CHECK >= 0
  (`ck_orders_delivery_embalaje_non_negative`)
- `delivery_precio_envio DECIMAL(12,2) NULL` — CHECK >= 0
  (`ck_orders_delivery_envio_non_negative`)

Rules: `print` orders require at least one of `needs_3d_printing` /
`needs_3d_modelling`; `product` orders force both print-service booleans to
`false` server-side. `delivery_embalaje` / `delivery_precio_envio` are settable
only for `type_of_delivery = 'Delivery'` (operator endpoint
`PATCH /api/orders/{id}/delivery-cost`). Migration `021` backfills existing rows
with `order_category='print'`, `type_of_delivery='Presencial acordado'`, and
booleans derived from `work_type` (`impresion_3d` → printing, `diseno_3d` →
modelling).

The approved R25–R41 revision adds `model_link TEXT NULL` (absolute HTTP(S)
link for print orders), `needed_by_date DATE NULL`, and
`referral_source VARCHAR(30) NULL`. The referral check accepts
`instagram`, `facebook`, `google`, `recommendation`, `walk_in`, `other`, and
`unknown`; null remains valid for historical and internal orders. New public
orders require one of those codes. New private attachment metadata remains in
the existing `orders.files` JSON field as kind, original filename, byte size,
and random storage key. Earlier URL-only entries remain readable. Migration
`027` adds these nullable fields and expands the delivery check without
rewriting existing order rows.

Migration `029` replaces `model_link` with `model_links TEXT[] NOT NULL DEFAULT '{}'`.
It preserves existing URLs as singleton arrays and backfills missing URLs with
empty arrays. The array stores print-model URLs in submission order. The API
derives its legacy `model_link` field from the first entry.

## `orders` (payment tracking, `order_payments`)

- `paid_amount NUMERIC(12,2) NOT NULL DEFAULT 0` stores the cumulative amount
  received. Its range is 0 through 9,999,999,999.99.
- `payment_currency VARCHAR(3) NULL` stores the denomination. A positive
  `paid_amount` or `closed` status requires a supported currency code.

Migration `026` adds the columns and the `closed` status lookup entry. The
order detail derives the percentage and balance from the latest print budget
or the product order total. Closing a delivered order records the transition
in `order_status_history` when its saved amount covers the total.

## `orders` and outbox (production-input retention, `order_retention`)

Migration `031` adds nullable `orders.retention_due_at TIMESTAMPTZ` and
`orders.production_inputs_removed_at TIMESTAMPTZ`. A matching terminal status
transition sets the due instant five UTC calendar months later. The removal
marker records committed metadata cleanup; the order and its accounting rows
remain. A partial `(retention_due_at,id)` index selects due terminal orders,
and a partial `(created_at,id)` index supports bounded legacy backfill.

`order_attachment_deletions` is a durable outbox with `id`, owning
`origin_order_id` and `user_id`, `backend_identity`, exact `storage_key`, state,
attempts, next attempt and lease times, error code, and timestamps. Unique
`(backend_identity,storage_key)` is a permanent tombstone against key reuse.
Pending claims are indexed by state/time; an active-only created-time index
supports queue age. A JSONB GIN expression index on `orders.files` supports
exact-key reference checks across tenants.

`order_retention_backfill` is a singleton with a fixed `(created_at,id)` high
water, durable cursor pair, and completion flag. Migration does not create
state rows or clean data; the operator command performs opt-in backfill.

## Relationship Diagram (High Level)

```
users ──┬── customers ──── orders ──┬── order_notes
        │                          ├── order_status_history
        │                          ├── budgets
        │                          └── arquiminis_orders
        │
        ├── budget_parameters
        ├── filaments ──── stock_movements ──(order_id)──> orders
        ├── supplies
        ├── printers ──── printer_maintenance
        │      └── printer_queue_items ──(order_id)──> orders
        └── fixed_products
```

## `printer_queue_items` (printer queue, `printer_queue`)

Universal per-printer queue entries for active print work. Items can link to an
order currently in `printing` or represent manual, non-order printer work.

- `user_id` scopes every item to the operator.
- `printer_id` points to the active printer queue the item belongs to.
- `order_id` is nullable and present only for `source='order'`.
- `source` is `order` or `manual`.
- `title` is required for manual items and used as an order display snapshot.
- `notes` stores optional queue context.
- `status` is `queued`, `done`, or `cancelled`; active board reads use `queued`.
- `created_at` is the backend/default queue order. Drag order memory is frontend-local.
- A partial unique index on active `order_id` prevents the same order from being
  queued more than once while active.

## `store_tokens` (public order form links, `create_order`)

Each row is one shareable form link. `user_id` identifies the operator whose
public products and orders the link accesses; multiple rows can belong to the
same operator. `token` remains globally unique and is never derived from client
details. `created_at` and `id` order active links for the operator's latest-link
view. Every link expires two hours after its original `created_at`, including
links issued before expiry was introduced. Public and authenticated lookups
require `revoked_at IS NULL` and a creation time newer than the two-hour cutoff.
Explicit rotation marks one operator's previous rows revoked and inserts a
fresh active row in the same transaction. A partial
`(user_id, created_at DESC, id DESC)` index supports the active latest-link
lookup.

## Critical Query: Stock Deduction (Atomic Transaction)

```sql
BEGIN;
UPDATE filaments SET weight_grams = weight_grams - :grams
  WHERE id = :filament_id AND user_id = :user_id;
INSERT INTO stock_movements (filament_id, movement_type, quantity_grams, order_id, created_by_user_id)
  VALUES (:filament_id, 'consumption', -:grams, :order_id, :user_id);
COMMIT;
```

This transaction is mandatory for `stock_management` and `order_status`
(trigger: order transitions to `ready`). Cancellation reverses with positive
`quantity_grams`, same pattern.

## Budget Formula (Reference — details in `specs/generate_budget/design.md`)

```
filament_cost          = (grams / 1000) × price_per_kg
electricity_cost       = (hours + min/60) × (watts / 1000) × price_kwh
amortization_cost      = (hours + min/60) × (parts_cost / machine_lifespan_hours)
subtotal               = sum of the 3 above
subtotal_with_error    = subtotal × (1 + error_margin_percent / 100)
post_processing_total  = assembly_cost + sanding_cost + painting_cost
total_before_margin    = subtotal_with_error + extra_costs + post_processing_total
final_price            = total_before_margin × margin_multiplier
```

`margin_multiplier` is selected per budget from fixed presets (`2.0` alto
volumen / descuento, `2.5` volumen medio, `3.0` mayorista, `3.5` intermedio,
`4.0` minorista, `5.0` llaveros / piezas chicas) or from a custom value. The
regional `budget_parameters` table now configures only `electricity_price_kwh`
and `error_margin_percent` per `(user_id, currency)`, seeded on first access and
editable via the Perfil page. `users.currency` (default `'ARS'`) drives the
budget currency default when the form omits `currency`. `budgets` snapshots
`electricity_price_kwh`, `error_margin_percent`, `margin_multiplier`, and the
post-processing inputs at calculation time (`NULL` electricity snapshot = a
pre-`region_parameters` budget → falls back to the seeded value at read).
