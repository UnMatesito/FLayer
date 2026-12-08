# Project State

**Latest completed feature:** `order_retention`.
**Status:** 18 features done, 1 cancelled, 1 pending.
**Next:** Retention is ready for a controlled rollout when approved.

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


## Next

Retention cleanup stays disabled until the deployment checks in
`docs/order_retention_operations.md` are completed.
