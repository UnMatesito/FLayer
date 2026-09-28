# Tasks - printer_queue

## Backend

### Database & models

- [x] Migration: create `printer_queue_items` with tenant, printer, optional order, source, title, notes, status, timestamps, indexes, and partial unique active-order index (R1-R10)
- [x] SQLAlchemy model: `PrinterQueueItem`; export/import it in model metadata so Alembic/test setup sees the table (R1-R10)
- [x] Pydantic schemas: board response, queue item response, eligible order response, create item request, move request, status request (R1-R10)
- [x] Queue service helpers: create item, move item, close item, close item by order transition (R3, R4, R6-R8)
- [x] Queue service revision: completing a linked order item sets the order to `ready`; `quoting -> printing` with `printer_id` creates the linked queue item (R7a, R13)

### Endpoints

- [x] `GET /api/printer-queue`: active printer board with queued items ordered by `created_at ASC`, tenant-scoped (R1, R10)
- [x] `GET /api/printer-queue/eligible-orders`: current user's unqueued `printing` orders only (R2, R10)
- [x] `POST /api/printer-queue/items`: create linked order item or manual item with validation and default `created_at` ordering (R3, R4, R9, R10)
- [x] `PATCH /api/printer-queue/items/{item_id}/move`: move active item to another active printer without changing `created_at` (R6, R9, R10)
- [x] `PATCH /api/printer-queue/items/{item_id}/status`: mark `done` or `cancelled` (R7, R9, R10)
- [x] Register printer queue router in `backend/main.py` (R1-R10)
- [x] Integrate `order_status.py` successful transitions with queue close helper (R8)
- [x] Extend `PATCH /api/orders/{order_id}/status` to accept optional `printer_id` for `printing` and create the queue item transactionally (R13)

## Backend tests

- [x] `test_queue_board_requires_auth` (R10)
- [x] `test_queue_board_groups_by_active_printer_and_created_at` (R1)
- [x] `test_queue_board_excludes_inactive_printers` (R1)
- [x] `test_eligible_orders_returns_unqueued_printing_orders_only` (R2)
- [x] `test_add_printing_order_to_printer_queue_sets_created_at_order` (R3)
- [x] `test_add_manual_queue_item_sets_created_at_order` (R4)
- [x] `test_move_item_between_printers_preserves_created_at_order` (R6)
- [x] `test_complete_item_hides_from_queue` (R7)
- [x] `test_complete_linked_order_item_marks_order_ready` (R7a)
- [x] `test_cancel_item_hides_from_queue` (R7)
- [x] `test_order_ready_closes_linked_queue_item_done` (R8)
- [x] `test_order_cancelled_closes_linked_queue_item_cancelled` (R8)
- [x] `test_order_delivered_closes_linked_queue_item_done` (R8)
- [x] `test_inactive_printer_rejected_without_changing_queue` (R9)
- [x] `test_non_printing_order_rejected_409` (R9)
- [x] `test_already_queued_order_rejected_409` (R9)
- [x] `test_empty_manual_title_rejected_422` (R9)
- [x] `test_foreign_printer_order_item_access_returns_404` (R10)
- [x] `test_queue_reads_exclude_other_users_records` (R10)
- [x] `test_quoting_to_printing_with_printer_queues_order` (R13)
- [x] `test_quoting_to_printing_with_foreign_printer_404` (R13, R10)

## Frontend

- [x] `api.ts`: add printer queue types and functions for board, eligible orders, create item, move, and status mutation (R11, R12)
- [x] `layout.tsx`: add sidebar `Cola` item under `Equipo` linking to `/dashboard/printer-queue` (R11)
- [x] Create `/dashboard/printer-queue/page.tsx`: protected responsive selected-printer queue view with loading, no-printers, empty-queue, and error states (R11)
- [x] Add printer selector: default to last locally selected active printer, otherwise first active registered printer from the board response; persist selection in `localStorage` (R11)
- [x] Add long vertical queue card UI: selected printer header, ordered cards, source label, custom 2x3-dot drag grabber, order/manual details, move/complete/cancel actions (R11, R12)
- [x] Add CSS transitions for dragging, drop target, reflow, and remove/complete/cancel states without adding a drag library (R12)
- [x] Exit animation: completed/cancelled/moved cards fade and slide out before the board refetches (R12)
- [x] Remove queue-page add-order dialog/action; orders enter queues from the order detail printing modal (R13)
- [x] Add dialog to add a manual queue item to a selected printer queue with frontend empty-title validation (R4, R9, R12)
- [x] Implement drag reorder using the card grabber and native drag/drop; persist per-printer item id order in `localStorage` and reapply it after fetches (R5, R11, R12)
- [x] Implement move-to-printer, complete, and cancel mutations with inline error feedback and query invalidation (R6, R7, R12)
- [x] Order detail page: open printer-selection modal for `printing` action, fetch active printers, submit selected `printer_id` with status update (R13)
- [x] Add queue pagination with default 10 visible items after saved drag order is applied (R14)

## Frontend tests

- [x] Queue page defaults to the last selected active printer, or the first active registered printer when no valid saved selection exists (R11)
- [x] Queue page renders a selected-printer vertical list with long cards and a 2x3-dot drag grabber (R11)
- [x] Cards lay out as a vertical list with a minimum height, and each grabber is a 2-column grid of six dots (R11)
- [x] Cards show order description, else notes, else a `Sin notas` fallback (R11)
- [x] Cards label their source as `Pedido` or `Manual` (R11)
- [x] Add manual dialog rejects blank title and submits valid title/notes (R4, R9, R12)
- [x] Order detail printing action opens printer modal and calls status update with selected printer id (R13)
- [x] Queue page does not render an add-order action/dialog (R13) — covered by `R11/R13 empty selected-printer queue shows manual action only`
- [x] Queue page shows 10 selected-printer items by default when more are queued (R14)
- [x] Queue page pagination controls move to the next page of the selected-printer queue (R14)
- [x] Queue page applies saved drag order before pagination slices visible items (R14)
- [x] Drag/drop reorder stores the new per-printer item id order in `localStorage` and issues no backend mutation (R5, R12)
- [x] Changing the selected printer stores the selection and shows that printer's queue (R11)
- [x] Complete/cancel/move action buttons call their matching API functions (R6, R7, R12)
- [x] Queue board refetches after complete/move and after manual create, without remounting (R12)
- [x] Cards expose base, dragging, and drop-target animation states (R12)
- [x] Cards exit with a fade/slide animation before the board refetches on completion (R12)
- [x] Items missing from saved drag memory fall back to `created_at` order (R5)
- [x] Local queue-order memory is pruned for the mutated item after move, complete, and cancel (R6, R7)
- [x] API errors render inline and keep the current board visible (R12)

## Verification

- [x] Backend: `pytest tests/integration/test_printer_queue.py tests/integration/test_order_status.py -q` green (R1-R10, R13)
- [x] Backend full suite: `pytest tests/ -q` green (R1-R13)
- [x] Frontend: `pnpm test -- printer-queue orders/[id]/page.test.tsx` green (R11-R14)
- [x] Frontend build: `pnpm build` green (R11, R12)
- [x] Manual: create two printers, move an order to `printing`, add it to printer A, add a manual item, drag reorder, reload and verify the custom order persists, move to printer B, complete it, then move the linked order to `ready` and verify it disappears from active queue (R1-R12)
- [x] Manual revision: from order detail, move a quoted order to `printing`, select a printer in the modal, verify it appears in that printer queue, complete the queue item, and verify the order becomes `ready` (R7a, R13)

Estimated total: ~20h (backend 8h, backend tests 5h, frontend 5h, verification 2h)
