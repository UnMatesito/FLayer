# Requirements - printer_queue

## R1. List per-printer queues

GIVEN an authenticated operator has active printers and queued items
WHEN they request the printer queue board
THEN the response returns one queue per active printer owned by the operator
AND each queue's items are ordered by ascending `created_at`
AND inactive printers are excluded from the board

## R2. List eligible printing orders

GIVEN the operator has orders in multiple statuses
WHEN they request queue-eligible orders
THEN only the operator's orders with `status='printing'` are returned
AND orders that already have an active queue item are excluded
AND non-printing orders are excluded

## R3. Add a printing order to a printer queue

GIVEN an operator owns an active printer and an unqueued order with `status='printing'`
WHEN they add that order to the printer queue
THEN a queue item is created for that printer with `source='order'`
AND the item's `created_at` determines its default queue order
AND the item response includes order customer, order description, and order id

## R4. Add a manual queue item

GIVEN an operator owns an active printer
WHEN they add a manual queue item with a non-empty title and optional notes
THEN a queue item is created for that printer with `source='manual'`
AND the item's `created_at` determines its default queue order
AND the item is visible even though it is not linked to an order

## R5. Remember a dragged printer queue order

GIVEN a printer queue has two or more active items
WHEN the operator drags items into a custom order for that printer
THEN the frontend stores the ordered item ids for that printer
AND a later page reload displays the items in the stored order instead of the default `created_at` order
AND new or missing items fall back to their relative `created_at` order

## R6. Move a queued item to another printer

GIVEN an operator owns two active printers and an active queue item
WHEN they move the item from one printer to another printer
THEN the item's `printer_id` changes to the target printer
AND the default order for both printers remains based on each active item's `created_at`
AND the frontend queue-order memory is updated so the moved item no longer appears in the source printer memory

## R7. Complete or cancel queue items

GIVEN an active queue item exists
WHEN the operator marks it complete or cancels it
THEN the item status changes to `done` or `cancelled`
AND the item no longer appears in active queue reads
AND the frontend queue-order memory ignores the completed or cancelled item on the next render

## R7a. Completing a linked order marks the order ready

GIVEN an active queue item is linked to an order with `status='printing'`
WHEN the operator marks that queue item complete
THEN the queue item status changes to `done`
AND the linked order status changes to `ready`
AND the item no longer appears in active queue reads

## R8. Linked orders leave the active queue when no longer printing

GIVEN an active queue item is linked to an order with `status='printing'`
WHEN that order transitions to `ready`, `delivered`, or `cancelled`
THEN the linked queue item is removed from active queue reads
AND the item is recorded as `done` for `ready` or `delivered`, or `cancelled` for `cancelled`

## R9. Validation failures preserve existing queues

GIVEN the operator submits a queue mutation
WHEN the target printer is inactive or foreign, the queue item is foreign, the order is foreign,
    the order is not in `printing`, the order is already queued, or a manual title is empty
THEN the request is rejected with HTTP 404, 409, or 422 according to the error type
AND no queue item is changed

## R10. Tenant isolation

GIVEN queues, printers, and orders exist for multiple users
WHEN an authenticated operator lists queues, lists eligible orders, creates items,
    moves items, completes items, or cancels items
THEN only records owned by that operator can be read or changed
AND attempts to target another user's records return 404 Not Found

## R11. UI - printer queue board

GIVEN the operator opens `/dashboard/printer-queue`
WHEN the page loads
THEN the UI selects an active registered printer by default
AND the selected printer's queue is shown as a vertical list of long cards
AND each queue card displays a 2x3-dot drag grabber, source label (`Pedido` or `Manual`), title,
    notes or order summary
AND changing the selected printer shows that printer's queue
AND an empty selected-printer queue shows an empty state with an action to add a manual item

## R12. UI - add, reorder, move, and finish work

GIVEN the operator is on the printer queue board
WHEN they add a manual item, drag an item by its grabber,
    move an item to another printer, mark an item complete, or cancel an item
THEN the UI calls the matching queue endpoint for backend mutations
AND drag-only reordering updates the frontend queue-order memory without a backend reorder request
AND the queue board refreshes without a full page reload
AND queue card movement uses visible animations for drag, drop, insert, and removal states
AND validation errors are shown inline without losing the current board

## R13. UI - start printing with printer selection

GIVEN the operator opens an order detail page for a non-product order in `quoting` with a budget
WHEN they press the `printing` status action
THEN a modal opens with active registered printers
AND submitting a printer transitions the order to `printing`
AND creates an active queue item for the selected printer
AND the order is not added to the queue from the printer queue page

## R14. UI - queue pagination

GIVEN the selected printer has more than 10 active queue items
WHEN the operator opens the printer queue page
THEN the UI shows 10 queue items by default
AND pagination controls let the operator move through the remaining items
AND drag-order memory is applied before pagination slices the visible items
