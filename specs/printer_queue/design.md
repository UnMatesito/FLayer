# Design - printer_queue

## Tables (see `docs/data_model.md` for conventions)

### `printer_queue_items` (new, created by this feature)

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | UUID | PK, `DEFAULT gen_random_uuid()` | |
| `user_id` | UUID | NOT NULL, FK -> `users(id)` | Multi-tenant scope |
| `printer_id` | UUID | NOT NULL, FK -> `printers(id)` | Printer that owns the queue item |
| `order_id` | UUID | nullable, FK -> `orders(id)` | Present for `source='order'` |
| `source` | VARCHAR(20) | NOT NULL, CHECK in `order`, `manual` | Queue item origin |
| `title` | VARCHAR(160) | nullable | Required for manual items; optional snapshot for order items |
| `notes` | TEXT | nullable | Operator notes for manual work or queue context |
| `status` | VARCHAR(20) | NOT NULL, default `queued`, CHECK in `queued`, `done`, `cancelled` | Active reads use `queued` only |
| `created_at` | TIMESTAMPTZ | NOT NULL, `DEFAULT now()` | |
| `updated_at` | TIMESTAMPTZ | NOT NULL, `DEFAULT now()` | |
| `completed_at` | TIMESTAMPTZ | nullable | Set when status leaves `queued` |

Indexes:

- `(user_id, printer_id, status, created_at)` for board reads.
- `(user_id, status)` for eligible/active item lookup.
- Partial unique index on `order_id WHERE status='queued' AND order_id IS NOT NULL` so an order can be active in only one printer queue.

Validation rules:

- `source='order'` requires `order_id` and rejects manual-only payloads without a printing order.
- `source='manual'` requires a trimmed non-empty `title` and stores `order_id=NULL`.
- Queue endpoints always verify `printer.user_id`, `order.user_id`, and `queue_item.user_id` against `current_user.id`.
- Inactive printers cannot receive new or moved queue items.

## Endpoints

| Method | Route | Auth | Usage |
|---|---|---|---|
| `GET` | `/api/printer-queue` | Required | Board grouped by active printer (R1, R10) |
| `GET` | `/api/printer-queue/eligible-orders` | Required | Printing orders not yet queued (R2, R10) |
| `POST` | `/api/printer-queue/items` | Required | Add order or manual item (R3, R4, R9, R10) |
| `PATCH` | `/api/printer-queue/items/{item_id}/move` | Required | Move item to another printer (R6, R9, R10) |
| `PATCH` | `/api/printer-queue/items/{item_id}/status` | Required | Mark `done` or `cancelled` (R7, R9, R10) |

### `GET /api/printer-queue` response

```json
{
  "printers": [
    {
      "printer": { "id": "uuid", "name": "Bambu A1", "image_url": null },
      "items": [
        {
          "id": "uuid",
          "printer_id": "uuid",
          "source": "order",
          "order_id": "uuid",
          "title": "Pedido #a1b2c3d4",
          "customer_name": "Ana Perez",
          "order_description": "20 llaveros PLA negro",
          "notes": null,
          "status": "queued",
          "created_at": "2026-09-25T10:00:00Z",
          "updated_at": "2026-09-25T10:00:00Z"
        }
      ]
    }
  ]
}
```

Order item display data is derived with an `orders -> customers` join at read time so customer/order edits stay current. Manual items return `customer_name=null`, `order_description=null`, and the stored `title`. Backend order is always `created_at ASC`; the frontend may apply its saved drag order after fetching.

### `GET /api/printer-queue/eligible-orders` response

Returns current user's `printing` orders without a queued item, ordered by `orders.updated_at ASC` then `created_at ASC` so older printing work appears first.

```json
[
  {
    "id": "uuid",
    "short_id": "a1b2c3d4",
    "customer_name": "Ana Perez",
    "description": "20 llaveros PLA negro",
    "updated_at": "2026-09-25T10:00:00Z"
  }
]
```

### `POST /api/printer-queue/items` request

Order item:

```json
{ "printer_id": "uuid", "order_id": "uuid" }
```

Manual item:

```json
{ "printer_id": "uuid", "title": "Cambio de nozzle", "notes": "Antes del pedido urgente" }
```

Rules:

- If `order_id` is present, the order must belong to the user, have `status='printing'`, and not already have an active queue item.
- If `order_id` is omitted, `title` is required after trim.
Default queue order is the queue item's `created_at ASC`. No backend `position` or reorder endpoint exists in this feature.

### `PATCH /api/printer-queue/items/{item_id}/move` request

```json
{ "printer_id": "target-printer-uuid" }
```

Moves an active item to another active printer owned by the user. The item's `created_at` is not changed; default ordering remains based on when the queue item was created.

### `PATCH /api/printer-queue/items/{item_id}/status` request

```json
{ "status": "done" }
```

Allowed statuses are `done` and `cancelled`. The endpoint sets `completed_at=now()` and removes the item from active board reads. When a `done` item is linked to an order still in `printing`, the service also sets `orders.status='ready'` before committing.

## Order status integration

`PATCH /api/orders/{order_id}/status` calls a queue service helper after a successful order status change:

- `quoting -> printing` with `printer_id`: creates the linked queue item for the selected printer.
- `printing -> ready`: linked queued item becomes `done`.
- `printing -> cancelled`: linked queued item becomes `cancelled`.
- Any future path where a linked queued order leaves `printing`: linked queued item leaves active board reads.

The helper is idempotent. If no queued item exists for the order, it does nothing.

## Frontend

### Route

Add `/dashboard/printer-queue` and a sidebar item labelled `Cola` under `Equipo`, near `Impresoras`.

### Board behavior

- Uses TanStack Query key `['printer-queue']` for the queue board.
- The sidebar `Cola` item navigates to `/dashboard/printer-queue`.
- The page renders a printer selector at the top. If active printers exist, the default selected printer is the last locally selected printer when still active; otherwise it is the first active printer returned by the board response. If no active printers exist, the page shows an empty state linking to `/dashboard/printers`.
- The main queue view shows only the selected printer's queue, keeping the page focused while still allowing the operator to switch printers for organization.
- The selected printer's items render as a vertical queue of long horizontal cards: drag handle, order/manual label, main title, secondary summary, and right-side actions.
- Each item card has a custom 2x3-dot drag grabber (`six dots`) instead of a generic icon. The grabber is the drag activation target.
- Queue cards animate with CSS transitions: slight lift/scale/shadow while dragging, gap/highlight at the drop target, smooth translate/reflow on drop, and fade/slide on completion or cancellation.
- Reordering uses native HTML drag/drop pointer events on the grabber to avoid adding a new dependency.
- Drag order memory is stored in `localStorage` under a versioned key such as `flayer-printer-queue-order:v1` with a map of `printer_id -> item_ids[]`.
- On each board load, the frontend starts from backend `created_at ASC`, then applies the saved id order for known active items; unknown/new active items remain after saved items in `created_at ASC`, and missing ids are ignored.
- Pagination uses the shared `Pagination` component with default `10` items per page. The page applies local drag-order memory first, then slices the ordered selected-printer queue for display.
- The selected printer id is stored separately in `localStorage` under a versioned key such as `flayer-printer-queue-selected-printer:v1` so the drawer route can restore the operator's last printer.
- Cards also expose small move/finish actions so keyboard and mobile users are not blocked by drag/drop.
- Adding manual work opens a dialog with `title` and `notes`.
- Mutation success invalidates both queue queries and prunes queue-order memory for moved/completed/cancelled items; mutation failure displays an inline error near the queue/dialog.

### Order detail printing modal

- `PATCH /api/orders/{order_id}/status` accepts optional `printer_id`.
- The order detail page keeps the existing `printing` action, but clicking it opens a printer-selection modal instead of immediately mutating status.
- The modal fetches active printers with `fetchPrinters()`. If none exist, it shows a link to `/dashboard/printers`.
- Submitting calls `updateOrderStatus(orderId, 'printing', undefined, undefined, printerId)`.
- On success, the order becomes `printing` and the backend creates the linked queue item. The queue page does not expose an `Agregar pedido` dialog.

## Technical decisions

**Chosen: explicit `printer_queue_items` table.**
Discarded: storing queue arrays on `printers` as JSONB. Chosen because linked order/manual items need tenant isolation, unique active order constraints, and audit-friendly status changes.

**Chosen: manual items live in the same table as order items.**
Discarded: separate `manual_print_jobs` table. Chosen because the queue behavior is identical after insertion; `source` and nullable `order_id` are enough to distinguish display and validation.

**Chosen: active order uniqueness is per order, not per printer.**
Discarded: allowing the same order in several printer queues. Chosen because the requested queue represents actual printer work; duplicating the same order would create conflicting execution order.

**Chosen: `created_at` as backend/default order.**
Discarded: a persisted `position` column. Chosen because the first/default order is the order items were added to the queue; drag order is a frontend preference and does not need to alter queue records.

**Chosen: native drag/drop with localStorage memory instead of adding a drag library or backend reorder endpoint.**
Discarded: adding `@dnd-kit` or `PATCH /reorder` for MVP. Chosen because the repo has no drag dependency today, the required interaction is simple selected-queue reordering, and the user explicitly requested ordering to remain a frontend concern with memory of the last order.

**Chosen: one selected-printer queue instead of showing every lane at once.**
Discarded: rendering every printer lane simultaneously. Chosen because the drawer entry should land on a focused printer queue with a real registered printer selected by default, while the selector still lets the operator switch between printers.

**Chosen: custom 2x3-dot grabber on long queue cards.**
Discarded: generic drag icon and compact cards. Chosen because the requested interaction should visually read like a physical queue where long work cards can be grabbed and moved.

**Chosen: order status hook removes stale queue items.**
Discarded: leaving linked items active until manually completed. Chosen because the queue is specifically for orders in `printing`; once an order is ready, delivered, or cancelled, it should not remain in a printer's active work list.

**Chosen: queued orders enter through the order detail printing action.**
Discarded: adding printing orders from the queue page UI. Chosen because printer assignment is part of starting production for an order; the queue page organizes already-assigned printer work plus manual jobs.
