# Project State

**Current feature:** none — `email_notifications` done; post-done fixes: filament duplicate rule, currency-aware filament price default, favicon persistence
**Status:** `email_notifications` `done`; ready for review; three human-reported fixes verified (see `progress/current.md`)
**Next:** pick a pending feature from `feature_list.json`

## Architecture

FastAPI + Next.js 16 + PostgreSQL (Docker) + MUI v7. SDD workflow (spec → code → review). Single-user MVP, multi-tenant ready (user_id in all tables). JWT + email OTP auth.

**Infrastructure:** `cd src && docker compose up -d` for PostgreSQL 16 + pgAdmin (:5050) + Mailpit (:8025).

## Key Decisions

- SDD: every feature specs before code, EARS notation, R→test traceability
- Soft-delete, audit log, ACID stock operations
- All features in `feature_list.json`

## Relevant files

- `specs/email_notifications/{requirements,design,tasks}.md`
- `progress/review_printer_queue.md`
- `progress/impl_printer_queue.md`
- `progress/impl_registration.md`
- `specs/registration/{requirements,design,tasks}.md`
- `specs/printer_queue/{requirements,design,tasks}.md`
- `specs/dash_enhancement/{requirements,design,tasks}.md`
- `progress/impl_dash_enhancement.md`

## Blockers

None.

## Next

Human reviews `specs/email_notifications/{requirements,design,tasks}.md` and replies `approved` or requests changes.
