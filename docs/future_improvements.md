# Future Improvements — Post-MVP Ideas

Backlog of ideas that are **not** part of the MVP and are **not** tracked in
`feature_list.json`. Nothing here is committed scope. Pending features that are
already in `feature_list.json` (`multi_language`, `export_final_budget`,
`reports`, etc.) are deliberately not repeated here.

Promotion rule: when one of these ideas becomes real work, create its entry in
`feature_list.json` and run the normal SDD flow (`spec_author` →
`specs/<feature>/{requirements,design,tasks}.md` → human approval →
`implementer` → `reviewer`). Until then, this file is the only record.

Sources are noted in parentheses (spec/design doc that declared the item
out of scope).

## Reporting & finance

- **Export statistics to Excel / Google Sheets.** Spreadsheet export of the
  full report (KPIs, series, breakdowns, production, top customers, materials,
  financial block), beyond the current CSV series export. (`reports`)
- **FX normalization / per-currency multi-currency totals.** Convert every
  `budgets.currency` to one reporting currency; requires exchange-rate data.
  Today totals are nominal in `users.currency`. (`reports`, `dashboard`,
  `generate_budget`)
- **Material cost estimation / actual cost reconciliation.** Compare the
  budgeted `total_before_margin` with measured real cost; cost per filament
  movement is not historically stored. (`reports`)
- **Historical delivery-charge snapshots.** Today delivery revenue/cost uses
  the current `orders.delivery_precio_envio` / `delivery_embalaje` values.
  (`reports`)
- **Backfill historical delivered transitions.** Deliveries recorded before
  `order_status_history` existed cannot be reconstructed today. (`reports`)
- **Financial goals / targets / forecasting / progress-to-goal rings.** No goal
  storage and no forecasting in the MVP. (`reports`)
- **Scheduled / emailed reports.** Periodic report delivery to the operator.
  (`reports`)
- **Stock forecasting / historical stock trend charts.** (`stock_management`)
- **Currency conversion for printer spare parts cost** (currently used as-is in
  the budget currency). (`generate_budget`)

## Client-facing & commercial

- **Client portal.** Client login, budget review/approval, order tracking and
  status changes driven by client acceptance/payment. (`order_status`,
  `generate_budget`)
- **Invoicing / AFIP fiscal integration.** Invoices are described in the product
  vision but are not implemented; no fiscal invoice integration in the MVP.
  (`architecture`)
- **Marketplace / online store.** (`architecture`)
- **Multi-tenant SaaS / PaaS.** `user_id` is in every table, but tenancy
  (workspaces, roles, billing) is not implemented. (`architecture`)
- **Internationalization & freemium (V1.1+).** Target expansion beyond solo
  local owners. (`architecture`; language itself is the `multi_language`
  feature)

## Production & operations

- **Multi-filament orders.** An order using multiple spools; today one
  `filament_id` per order. Would need an `order_filaments` junction table.
  (`stock_management`)
- **Automatic purchase-order generation when stock is low.**
  (`stock_management`)
- **Barcode / QR scanning for filament tracking.** (`stock_management`)
- **Batch import/export of stock data.** (`stock_management`)
- **Bulk import/export of products.** (`product_management`)
- **Per-product minimum-stock threshold.** MVP rule is `stock_quantity < 1`;
  a configurable threshold needs product settings UX/schema.
  (`dash_enhancement`)
- **Printer maintenance calendar / reminders / scheduled notifications.**
  (`printer_profiles`)
- **Printer network status, firmware and remote monitoring.**
  (`printer_profiles`)
- **Printer image upload from local files / own photos.** MVP only accepts a
  pasted image URL. (`printer_profiles`)
- **Restore / reactivate archived printers.** Archive is one-way in the MVP.
  (`printer_profiles`)
- **Printer job history and per-printer analytics.** `printer_queue` covers the
  active queue; historical job records/analytics remain future work.
  (`printer_profiles`)
- **Resin printing (SLA) costs and support.** MVP is FDM only.
  (`architecture`, `generate_budget`)
- **3D printer integration / automatic grams-hours capture.** The operator
  enters data manually today. (`architecture`)
- **Automatic STL analysis / external slicer integration.**
  (`architecture`)
- **Logistic shipping management.** Manual coordination only today.
  (`architecture`)
- **Reopen / duplicate cancelled orders.** The current rule is to create a new
  order explicitly. (`order_status`, `stock_management`)
- **Per-order regional parameter overrides.** (`region_parameters`)
- **Budget PDF generation.** Cross-reference the pending `export_final_budget`
  feature, which may own this. (`generate_budget`)

## Platform, auth & UX

- **Sessions table + refresh tokens / token revocation.** JWT with 24h expiry is
  sufficient for the single-user MVP; needed for multi-tenant.
  (`authentication`)
- **SMS / TOTP second factor.** MVP uses email OTP only. (`architecture`)
- **Dark mode.** (`dashboard`)
- **Real-time / websocket updates.** Polling only today. (`dashboard`)
- **Configurable dashboard widgets / drag-and-drop.** (`dashboard`)
- **PWA icon sets, maskable icons, favicon animation, logo animation.**
  (`dash_enhancement`, `brand_identity`)
- **Database-backed email template editor / CMS.** Templates are code-defined
  and versioned with the app today. (`email_notifications`)
- **Replace remaining destructive confirmation dialogs with drawers.**
  (`dash_enhancement`)
