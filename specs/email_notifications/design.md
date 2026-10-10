# Design — email_notifications

## Context

Order creation and order status changes already call `email_service`. `send_budget_provided` exists but is currently a stub. The `order_status` spec explicitly deferred email template customization to this feature.

This feature turns those existing hooks into consistent branded customer notifications and adds an order status history timeline to the order detail page.

## Tables

- `users` from `docs/data_model.md`, created by `authentication`.
- `customers` and `orders` from `docs/data_model.md`, created by `create_order`.
- `budgets` from `docs/data_model.md`, created by `generate_budget`.
- `order_status_history` from `docs/data_model.md`, created by `order_status` — records every status change with `order_id`, `from_status`, `to_status`, `changed_by_user_id`, `created_at`.
- No new table is expected for this MVP slice. Templates are code-defined and versioned with the application.
- No persisted per-user notification settings are added in this feature.

## Backend

### Email service

Update `backend/services/email_service.py` so all customer notifications are rendered through shared template helpers before SMTP delivery.

**Design system for emails:**

Emails use the same visual language as the dashboard:
- Logo: Business logo from `user.logo_path` (via `storage_service.get_file_url`) — included as an `<img>` with absolute URL. Fallback to Flayer isotype (`iso_white.svg` / `iso_black.svg`) if no business logo.
- Brand color: the operator's `primary_color` (hex) — used for header bar, accent lines, CTA buttons
- Brand inks: computed per-scheme for AA/AAA contrast (light/dark) — used for headings and body text
- Typography: monospace for order IDs and numeric values; system UI font stack for body
- Layout: single-column, max-width 600px, generous padding, clear visual hierarchy
- No gradients, no decorative illustrations — clean, professional, transactional

Supported notification events:

| Event | Existing hook | Recipient | Requirement |
|---|---|---|---|
| `order_received` | `send_order_received(order, to, user)` | Customer email | R1, R2, R8, R9 |
| `order_status_change` | `send_order_status_change(order, new_status, to, user)` | Customer email | R3, R4, R5, R8 |
| (budget notification removed — merged into status change for quoting→printing) | | | |

Each rendered email includes:

- Subject.
- **HTML body** (multipart/alternative with plain-text fallback) using the design system above.
- Business name when available from `order.user.business_name` or the current user context used by the caller.
- Business logo (from `user.logo_path` via storage service, absolute URL).
- Order id (monospace).
- Event-specific message and next-step instruction.
- Footer with business contact info (from user profile).

If `to` is missing or blank, the service logs a skip and returns without raising (R6). SMTP failures still raise so the caller can keep current failure semantics.

### Combined status change + budget email (quoting → printing)

On `quoting` → `printing` transition, the status-change endpoint calls a single `send_status_change_with_budget` method that renders one email containing:

1. **Status change notification**: New status label ("En impresión") and next-step message
2. **Budget breakdown** (customer-facing, hiding private details):
   - Filament total
   - Electricity total
   - Amortization total
   - Subtotal
   - Subtotal with error margin
   - Post-processing total (only if > 0, with assembly/sanding/painting subtotals)
   - Total before margin
   - Final price + currency
3. **Hidden (not shown to customer)**: Individual filament item costs, machine lifespan hours, spare parts cost, power watts, error margin %, margin multiplier, manual filament cost, manual grams, extra costs

### Work type display names

Centralized mapping in email service or notification module:

| Internal value | Customer-facing label |
|---|---|
| `impresion_3d` | Impresión 3D |
| `diseno_3d` | Diseño 3D |
| `product` | Producto |

### Status labels and messages

| Internal status | Label | Next-step message |
|---|---|---|
| `quoting` | Cotizando | Estamos preparando el presupuesto de tu pedido. |
| `printing` | En impresión | Tu pedido ya está en producción. |
| `ready` | Listo | Tu pedido está listo para retirar o coordinar entrega. |
| `delivered` | Entregado | Marcamos tu pedido como entregado. |
| `cancelled` | Cancelado | Tu pedido fue cancelado. Contactanos si necesitás revisarlo. |

### Order received email — Product orders vs Print orders

**Print orders** (order_category = 'print'): Include work type, services (impresión 3D / diseño 3D), dimensions, delivery type, description.

**Product orders** (order_category = 'product'): Include product cards (image, name, quantity, unit price, line total) and grand total. No budget section.

### Order status history endpoint

Add to `backend/api/order_status.py`:

- `GET /api/orders/{order_id}/history` — Auth required, returns status history for the order.

Response `200`:

```json
[
  {
    "id": "uuid",
    "order_id": "uuid",
    "from_status": "new",
    "to_status": "quoting",
    "changed_by_user_id": "uuid",
    "changed_by_name": "Operator Name",
    "created_at": "2026-10-09T12:34:56Z"
  }
]
```

The endpoint joins `order_status_history` with `users` to include the operator name. Results ordered by `created_at ASC` (oldest first).

### Status change — Record history

Update `PATCH /api/orders/{order_id}/status` to insert a row into `order_status_history` on every successful status change:

- `order_id`
- `from_status` (previous status)
- `to_status` (new status)
- `changed_by_user_id` (current operator)
- `created_at` (DB default)

This is a new behavior; the table already exists but was not being populated.

## Existing Endpoint Behavior

- Public/manual order creation keeps the existing skip flag behavior: when `skip_client_notification=true`, order creation does not call the order-received email path (R2).
- `PATCH /api/orders/{order_id}/status` continues to send emails only after a successful commit (R3, R4).
- Budget generation and revision paths do not send customer emails (R5a).
- On `quoting` → `printing` transition, the status-change endpoint calls `send_status_change_with_budget` after the commit succeeds (R5).
- Every successful status change now records a history row (R7).

## Frontend

### API client

Add to `src/frontend/src/app/api.ts`:

- `OrderStatusHistoryEntry` type.
- `fetchOrderStatusHistory(orderId)` for `GET /api/orders/{order_id}/history`.

### Order detail page — Timeline

Update `src/app/dashboard/orders/[id]/page.tsx`:

- Fetch history via `fetchOrderStatusHistory` alongside order detail.
- Display a card-based timeline component (Tailwind + MUI) showing each status change:
  - Each status change is a card with:
    - Status label (using existing `statusLabel` utility) with colored badge/dot using `statusColor`
    - Timestamp (formatted local date/time)
    - Operator name
  - Cards ordered chronologically (oldest at top, newest at bottom).
  - Adequate vertical spacing between cards to accommodate the current order status display and action buttons.
  - Current status (the latest entry) visually distinguished (e.g., highlighted border or accent).
  - Use existing `statusColor` for status badges/dots.
- No new navigation entry — integrated into existing order detail page.

## Decisions And Alternatives

- Chose code-defined templates over database-backed editable templates because MVP needs reliable branded notifications and previews, not a template CMS.
- Chose **HTML emails with plain-text fallback** (multipart/alternative) using the dashboard design system — logo, brand color, brand inks, monospace IDs — because professional transactional emails require visual hierarchy and brand consistency. Plain-text only was insufficient for the brand standard.
- Chose to combine status change + budget notification into one email on quoting→printing to avoid customer email fatigue and provide complete context in one message.
- Chose to hide private cost details (variable/fixed costs, machine params) from customer emails — only totals and final price are shown.
- Chose to populate existing `order_status_history` table instead of creating a new one — table was created by `order_status` migration but never written to.
- Chose vertical timeline in order detail over separate history page because operators need context while viewing the order.
- Chose safe no-op for missing recipient over failing business operations because missing customer email should not block order or budget workflows.

## Test Strategy

- Backend integration/unit tests for rendered order-received (print + product), status-change, combined quoting→printing with budget breakdown, missing-recipient no-op, invalid status transition no-email, skipped manual order no-email, budget generation/revision no-email, status history recording, history endpoint returns chronological entries with operator names.
- **Email template tests**: verify HTML output contains business logo (absolute URL from storage), brand color header/accent, monospace order ID, business name, correct status label, next-step message, footer with contact info, work type display names, product cards with images/quantities/totals, budget breakdown with correct visible/hidden fields. Verify plain-text fallback is present and readable.
- Frontend tests for order detail page rendering timeline with status labels, timestamps, operator names, correct chronological order, and status colors.