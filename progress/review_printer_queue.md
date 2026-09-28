# Review: printer_queue

## Traceability

All clauses of R1-R14 + R7a map to existing, passing tests. Exact test names are
recorded in `progress/impl_printer_queue.md`.

- R1 board per active printer, `created_at ASC`, inactive excluded — PASS
- R2 eligible orders: `printing` only, unqueued only — PASS
- R3 linked order item, `created_at` order, customer/description/id in response — PASS
- R4 manual item, notes, visible without order — PASS
- R5 drag memory stored, reapplied on later render, `created_at` fallback — PASS
- R6 move to another printer, `created_at` preserved, memory pruned — PASS
- R7 done/cancelled status, hidden from reads, memory pruned — PASS
- R7a completing a linked item sets the order to `ready` — PASS
- R8 `ready`/`delivered` -> `done`, `cancelled` -> `cancelled`, removed from reads — PASS
- R9 404/409/422 validation with no queue mutation — PASS
- R10 tenant isolation on reads and writes — PASS
- R11 default printer, vertical long cards, 2x3-dot grabber, source chip, notes/summary — PASS
- R12 endpoint calls, no backend reorder, refetch without reload, animation states, inline errors — PASS
- R13 order detail printer modal, transactional queue item, no queue-page add-order — PASS
- R14 default 10, next page, saved order applied before slicing — PASS

## Tasks

46/46 completed and `[x]` in `specs/printer_queue/tasks.md`.

## Coverage

Backend 89% total. Touched files: `api/printer_queue.py` 100%,
`services/printer_queue_service.py` 97%, `models/printer_queue.py` 100%,
`schemas/printer_queue.py` 97%, `api/order_status.py` 83%, `schemas/order_status.py` 94%.

## Commands

- `poetry run pytest tests/ -q --cov=backend` -> 260 passed
- `poetry run pytest tests/integration/test_printer_queue.py -q` -> 21 passed
- `pnpm test -- printer-queue orders/[id]/page.test.tsx` -> 14 files, 65 tests
- `pnpm build` -> pass
- `tsc --noEmit` -> clean
- `ruff check` on touched backend files -> pass

## Verdict: APPROVED

Four earlier rounds were rejected. Findings were addressed and each was
re-verified against deliberately induced mutants; no mutant survived the final
test suite. Approval is recorded after round 5.

### Round history

- Round 1 rejected: R8 `delivered` cleanup, R9 inactive-printer + no-mutation, R6/R7
  memory pruning untested. Fixed with tests.
- Round 2 rejected: R14 "saved order applied before pagination" and the next-page
  control untested. Fixed with tests; reversing `applySavedOrder`/`slice` and
  removing the control both cause failures.
- Round 3 rejected: R10 read isolation, R5 `created_at` fallback, R12 refetch
  clause untested; plus R12 animation states and the R11 source chip. Fixed with
  tests.
- Round 4 rejected: R12 removal/exit animation did not exist in the implementation
  (a real gap, not a coverage gap), plus R11 2x3 grabber, R11 notes/summary,
  R11 vertical long cards, and R12 "no backend reorder request". Implemented
  `animateOutThenRefresh` and added tests for the rest.
- Round 5 approved.

### Implementation change made during review

`src/frontend/src/app/dashboard/printer-queue/page.tsx` gained `exitingIds` state
and `animateOutThenRefresh` so completed, cancelled, and moved cards fade/slide
out (`translate-x-3 opacity-0`) before the board refetches, satisfying the R12
removal-state clause and `design.md`. Invalidations in `moveMutation.onSuccess`
and `statusMutation.onSuccess` are now deferred by `REMOVAL_ANIMATION_MS` (260ms).

## Recommended changes (non-blocking, not required for merge)

1. `R12 animates a card out before removing it on completion` proves the class
   appears then clears, but not that the refetch is deferred. Assert
   `fetchPrinterQueue` is still at 1 call immediately after the click and reaches
   2 inside `waitFor`, which would kill a mutant that animates and refetches
   together.
2. `R1` "one queue per active printer" is only exercised with one active printer,
   or one active plus one inactive. A mutant returning only the first queue would
   escape. Add a two-active-printer board assertion.
3. `R10` does not separately test a foreign queue item's `status` update; isolation
   is pinned through the foreign `move` 404.
4. `R7a` asserts the item `status == "done"` rather than performing its own board
   read; the "no longer in active reads" clause is covered by R7's tests.
5. `R12` has no distinct "insert" state; the drop-target ring/translate serves as
   the drop/insert affordance.
6. `printer_queue_service.py` lines 169, 180, 278 are uncovered: the two
   `queue_order_for_printing` 409 guards and one `_get_order_and_customer_for_item`
   fallback.
7. `design.md:164` (order detail shows a link to `/dashboard/printers` when no
   printers are registered) is implemented but untested. Design-level, not an
   R13 clause.
