# Project State

**Current feature:** `order_payments` — DONE, reviewer approved 2026-11-23.
**Status:** 16 features done, 1 cancelled, 1 spec ready, 1 pending.
**Next:** `export_final_budget` is ready for human spec review and depends on the completed payment tracking feature.

## Architecture

FastAPI + Next.js 16 + PostgreSQL (Docker) + MUI v7. SDD workflow (spec → code → review). Single-user MVP, multi-tenant ready (user_id in all tables). JWT + email OTP auth.

**Infrastructure:** `cd src && docker compose up -d` for PostgreSQL 16 + pgAdmin (:5050) + Mailpit (:8025).

## Key Decisions

- SDD: every feature specs before code, EARS notation, R→test traceability
- Soft-delete, audit log, ACID stock operations
- All features in `feature_list.json`

## Relevant files

- `progress/impl_order_payments.md`
- `specs/order_payments/{requirements,design,tasks}.md`
- `specs/export_final_budget/{requirements,design,tasks}.md`
- `specs/reports/{requirements,design,tasks}.md`
- `specs/email_notifications/{requirements,design,tasks}.md`
- `progress/review_printer_queue.md`
- `progress/impl_printer_queue.md`
- `progress/impl_registration.md`
- `specs/registration/{requirements,design,tasks}.md`
- `specs/printer_queue/{requirements,design,tasks}.md`
- `specs/dash_enhancement/{requirements,design,tasks}.md`
- `progress/impl_dash_enhancement.md`

## Blockers

PDF export requires human approval of its spec before implementation.

## Next

Review the `export_final_budget` spec and resolve its payment-terms question before implementation.
