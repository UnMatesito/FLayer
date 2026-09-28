# Implementation - printer_queue

## Status

Implemented. Automated backend/frontend verification passed; human confirmed implementation completed.

## Work log

- Started implementation from `specs/printer_queue/{requirements,design,tasks}.md`.
- Added backend queue table, model, schemas, service, API routes, and order-status cleanup integration.
- Added backend integration tests for R1-R10; targeted and full backend suites pass after Docker services started.
- Added frontend API client functions, dashboard nav item, selected-printer queue page, localStorage drag-order memory, add dialogs, move/complete/cancel actions, and Vitest coverage for R11-R12.
- Redesign implemented: completing a linked queue item now moves its order to `ready`; `quoting -> printing` can receive `printer_id` and creates the linked queue item transactionally; the queue page no longer adds orders directly; the order detail page opens a printer-selection modal for starting printing.
- Added selected-printer queue pagination: saved drag order is applied first, then 10 items are shown by default through the shared `Pagination` component.
- Review round 1 was REJECTED for coverage gaps (R8 `delivered` cleanup, R9 inactive-printer/no-mutation assertions, R6/R7 local order-memory pruning). Added `test_order_delivered_closes_linked_queue_item_done`, `test_inactive_printer_rejected_without_changing_queue`, no-mutation assertions in the three existing R9 tests, and three frontend pruning tests. No implementation bug was exposed.
- Review round 2 was REJECTED for one new gap: R14 clause "drag-order memory is applied before pagination slices the visible items" had no test. Added `R14 applies saved drag order before pagination slices the visible items` (12 items, seeded reversed memory, asserts the reordered first 10) and `R14 paginates to the next page of the selected-printer queue` for the next-page control clause. Mutation-proven: reversing `applySavedOrder`/`slice` and removing the next-page control both make these fail.
- Review round 3 was REJECTED on mutation testing (5 gaps, 3 blocking): R10 read isolation, R5 created_at fallback clause, R12 refetch-without-reload clause, plus R12 animation states and the R11 source chip. Added `test_queue_reads_exclude_other_users_records`, `R5 falls back to created_at order for items missing from saved memory`, `R12 refetches the queue board after complete and move mutations without remounting`, `R12 refetches the queue board after creating a manual item`, `R12 animates cards for base, dragging, and drop-target states`, and `R11 labels each card source as Pedido or Manual`. No implementation bug was exposed in any round.
- Review round 4 was REJECTED on mutation testing (5 gaps). One was a real implementation gap: R12/design.md specify a removal/exit animation that did not exist. Implemented `animateOutThenRefresh` (`exitingIds` + `REMOVAL_ANIMATION_MS`) so completed/cancelled/moved cards fade and slide out before the board refetches, and deferred invalidation accordingly. Added tests: `R12 animates a card out before removing it on completion`, `R11 lays cards out as a vertical list of long cards`, `R11 renders a 2x3 grid of six dots on each drag grabber`, `R11 shows order description, then notes, then a fallback per card`, and negative assertions that drag reorder issues no backend mutation. Also corrected stale/overstated traceability entries and test counts.

## Files modified

- `docs/data_model.md`
- `feature_list.json`
- `project_state.md`
- `progress/current.md`
- `specs/printer_queue/tasks.md`
- `src/alembic/versions/023_create_printer_queue_items.py` (NEW)
- `src/backend/api/order_status.py`
- `src/backend/api/printer_queue.py` (NEW)
- `src/backend/main.py`
- `src/backend/models/__init__.py`
- `src/backend/models/printer_queue.py` (NEW)
- `src/backend/schemas/printer_queue.py` (NEW)
- `src/backend/services/printer_queue_service.py` (NEW)
- `src/tests/factories/printer_factory.py`
- `src/tests/integration/test_printer_queue.py` (NEW)
- `src/frontend/src/app/api.ts`
- `src/frontend/src/app/dashboard/layout.tsx`
- `src/frontend/src/app/dashboard/orders/[id]/page.tsx`
- `src/frontend/src/app/dashboard/orders/[id]/page.test.tsx`
- `src/frontend/src/app/dashboard/printer-queue/page.tsx` (NEW)
- `src/frontend/src/app/dashboard/printer-queue/page.test.tsx` (NEW)
- `src/backend/schemas/order_status.py`

## Traceability R<n> -> test

Frontend test names below are exact; all live in `src/frontend/src/app/dashboard/printer-queue/page.test.tsx` unless noted.

R1 -> `test_queue_board_groups_by_active_printer_and_created_at`, `test_queue_board_excludes_inactive_printers`
R2 -> `test_eligible_orders_returns_unqueued_printing_orders_only`
R3 -> `test_add_printing_order_to_printer_queue_sets_created_at_order`, `test_quoting_to_printing_with_printer_queues_order`
R4 -> `test_add_manual_queue_item_sets_created_at_order`, frontend `R4/R9/R12 rejects blank manual title and submits valid manual work`
R5 -> frontend `R5/R12 drag reorder stores per-printer order and issues no backend mutation`, `R5 falls back to created_at order for items missing from saved memory`
R6 -> `test_move_item_between_printers_preserves_created_at_order`, frontend `R6/R7/R12 move, complete, and cancel actions call matching APIs`, `R6 prunes local queue-order memory after moving an item`
R7 -> `test_complete_item_hides_from_queue`, `test_cancel_item_hides_from_queue`, frontend `R6/R7/R12 move, complete, and cancel actions call matching APIs`, `R7 prunes local queue-order memory after %s` (it.each over Completar/Cancelar)
R8 -> `test_order_ready_closes_linked_queue_item_done`, `test_order_cancelled_closes_linked_queue_item_cancelled`, `test_order_delivered_closes_linked_queue_item_done`
R9 -> `test_non_printing_order_rejected_409`, `test_already_queued_order_rejected_409`, `test_empty_manual_title_rejected_422`, `test_inactive_printer_rejected_without_changing_queue` (404 on create + move, queue unchanged), frontend `R4/R9/R12 rejects blank manual title and submits valid manual work`
R10 -> `test_queue_board_requires_auth`, `test_foreign_printer_order_item_access_returns_404`, `test_queue_reads_exclude_other_users_records`
R11 -> frontend `R11 defaults to saved active printer or first active printer`, `R11 renders selected-printer long cards with 2x3-dot grabbers`, `R11 lays cards out as a vertical list of long cards`, `R11 renders a 2x3 grid of six dots on each drag grabber`, `R11 shows order description, then notes, then a fallback per card`, `R11 labels each card source as Pedido or Manual`, `R11/R13 empty selected-printer queue shows manual action only`, `R11 changing selected printer stores selection and shows that queue`
R12 -> frontend `R4/R9/R12 rejects blank manual title and submits valid manual work`, `R5/R12 drag reorder stores per-printer order and issues no backend mutation`, `R6/R7/R12 move, complete, and cancel actions call matching APIs`, `R12 animates cards for base, dragging, and drop-target states`, `R12 animates a card out before removing it on completion`, `R12 refetches the queue board after complete and move mutations without remounting`, `R12 refetches the queue board after creating a manual item`, `R12 API errors render inline and keep the board visible`
R7a -> `test_complete_linked_order_item_marks_order_ready`
R13 -> `test_quoting_to_printing_with_printer_queues_order`, `test_quoting_to_printing_with_foreign_printer_404`, frontend `orders/[id]/page.test.tsx` `R13 opens printer modal for printing and submits selected printer`, frontend `R11/R13 empty selected-printer queue shows manual action only` (asserts no `Agregar pedido` action)
R14 -> frontend `R14 paginates selected-printer queue at 10 items by default`, `R14 paginates to the next page of the selected-printer queue`, `R14 applies saved drag order before pagination slices the visible items`

## Verification

- [x] `poetry install` completed in `src/`.
- [x] `poetry run python -m compileall backend tests/factories tests/integration/test_printer_queue.py` passed.
- [x] `poetry run python -c "from backend.main import app; print(app.title)"` passed.
- [x] `poetry run ruff check backend/api/printer_queue.py backend/api/order_status.py backend/models/printer_queue.py backend/models/__init__.py backend/schemas/printer_queue.py backend/services/printer_queue_service.py tests/factories/printer_factory.py tests/integration/test_printer_queue.py` passed.
- [x] `pnpm test -- printer-queue` passed: 14 files, 50 tests.
- [x] `pnpm build` passed.
- [x] `docker compose up -d` passed; PostgreSQL, test DB, Mailpit, pgAdmin, and S3 containers started.
- [x] `poetry run pytest tests/integration/test_printer_queue.py tests/integration/test_order_status.py -q` passed after redesign: 32 tests.
- [x] `poetry run pytest tests/ -q` passed after redesign: 257 tests.
- [x] `pnpm test -- printer-queue orders/[id]/page.test.tsx` passed after pagination: 14 files, 51 tests.
- [x] `pnpm build` passed after pagination.
- [x] Final verification after four review rounds: `poetry run pytest tests/ -q --cov=backend` → 260 passed, TOTAL 89%; `pnpm test -- printer-queue orders/[id]/page.test.tsx` → 14 files, 65 tests; `pnpm build` passed.

## Manual Verification

- [x] Human confirmed implementation completed after the queue redesign and pagination pass.
- [x] Flow covered by manual confirmation: order detail `printing` modal selects a printer, queue shows the order, queue completion moves linked order to `ready`, manual items and drag/pagination behavior remain available.
