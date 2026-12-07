# Requirements — export_final_budget

## Scope and format decision

The export format is a **server-rendered PDF** of the order's final budget.
CSV export is **out of scope** (reports already owns CSV export, and a budget is
a client-facing document). The endpoint accepts only `format=pdf`; any other
value is rejected.

There is no `budgets.status` column in the shipped schema. Export eligibility
is determined by the order's category and current status: product orders only
in `new`, and print orders only in `quoting` (see `design.md`).

The PDF is a **client-facing quote**. It contains the business identity, the
customer name and contact details (email, phone only when present), the order
reference/description, the budget version/date, and the final price in the
budget's currency. It may include the order's owner-authored payment agreement.
It does **not** show tax, quote validity, or signature. Product PDFs do not
show maker cost lines. Print PDFs show the specific cost breakdown requested
in R22–R25; the margin multiplier and any manual price remain unprinted.

The PDF has **two variants**, selected solely by `orders.order_category`.
**Product** orders export the bought products with a per-line subtotal
(`quantity × unit_price`) and a grand total equal to the sum of those line
totals. **Print** orders use a receipt-style summary with the full
customer-submitted description, service type, delivery type, the R22–R24
cost groups, shipping when recorded, and a final total per R24. It has no
item grid or invented per-service price allocation. Additional notes are
editable and printed for print orders only. Both variants retain their
order-specific payment agreement (R13, R15–R21).

## Requirements

R1. GIVEN an authenticated operator who owns an order whose
    `order_category = 'print'` and whose status is `quoting`, and whose latest budget version is `v` in currency `ARS` or
    `USD`
    WHEN the operator requests `GET /api/orders/{order_id}/budget/export`
    THEN the response is `200` with `Content-Type: application/pdf`
    AND the response carries the `Content-Disposition` filename contract
        defined in R11
    AND the body starts with `%PDF-` and contains the customer name, the
        business name, the budget version, and the final price formatted per
        the currency rule in R13 (e.g. `$ 21.855` for ARS,
        `USD 21,855.00` for USD)
    AND the exported final price and version are those of the latest budget
        version, not an older version

R2. GIVEN a request to `GET /api/orders/{order_id}/budget/export` without a
    valid authentication cookie
    WHEN the endpoint is called
    THEN the response is `401`
    AND no PDF body is returned

R3. GIVEN operator A is authenticated and the order belongs to operator B
    WHEN operator A requests `GET /api/orders/{order_id}/budget/export` for
        operator B's order
    THEN the response is `404`
    AND no PDF body is returned
    AND the response body contains no order, customer, or budget data

R4. GIVEN an authenticated operator who owns an order whose
    `order_category = 'print'` in an exportable status (R5) that has no budget
    row
    WHEN the operator requests `GET /api/orders/{order_id}/budget/export`
    THEN the response is `404` with detail `No budget found for this order`
    AND no PDF body is returned
    AND this requirement does not apply to `order_category = 'product'`
        orders, which export without a budget (R13, R15)

R5. GIVEN an authenticated operator who owns an order in a status that is not
    exportable for its category — `order_category = 'print'` with any status
    other than `quoting`; or `order_category = 'product'` with any status
    other than `new` — even if a budget row exists
    WHEN the operator requests `GET /api/orders/{order_id}/budget/export`
    THEN the response is `409`
    AND no PDF body is returned
    AND only `print` in `quoting` and `product` in `new` are exportable

R6. GIVEN an authenticated operator who owns an exportable order (R4/R5)
    WHEN the operator requests
        `GET /api/orders/{order_id}/budget/export?format=csv` (or any value
        other than `pdf`)
    THEN the response is `422`
    AND no PDF body is returned

R7. GIVEN the operator is viewing the order detail page for an order that is
    exportable for its category (R5) — a `product` order in `new`, or a
    `print` order in `quoting` with a budget
    WHEN the order detail page renders
    THEN an `Exportar PDF` button is visible (in the `Presupuesto` card for a
        `print` order; in the `Pedido` card header for a `product` order)
    AND for a non-exportable order (R5), or a `print` order without a budget,
        the `Exportar PDF` button is
        not rendered
    AND the button is shown/hidden from `orders.order_category`, not from
        `orders.work_type`

R8. GIVEN the `Exportar PDF` button is visible
    WHEN the operator activates it
    THEN the page requests `GET /api/orders/{order_id}/budget/export` with
        credentials
    AND it downloads the returned blob under the filename contract defined
        in R11

R9. GIVEN the `Exportar PDF` button is visible
    WHEN the export request fails (non-2xx response or network error)
    THEN the page shows an error message
    AND no file download is triggered

R10. GIVEN an authenticated operator who owns an exportable order (R4/R5)
     WHEN a successful export request completes
     THEN no `orders` or `budgets` row is modified (`status`, `final_price`, and
         `updated_at` are unchanged)
     AND no new budget version is created

R11. GIVEN an authenticated operator who owns an exportable order whose
     business is `B = users.business_name or users.name`, whose customer has
     `customers.name = N`, and whose latest budget version is the integer `v`
     when any budget row exists
     WHEN the operator requests `GET /api/orders/{order_id}/budget/export`
     THEN the response header is exactly
         `Content-Disposition: attachment; filename="Presupuesto_{slug(B)}_{slug(N)}_v{v}.pdf"`
     AND the browser-saved filename produced by the frontend download flow
         (R8) is exactly that same string
     AND `v` is the latest `budgets.version` when a budget row exists; for a
         `product` order with no budget row, `v = 1`
     AND `B` is `users.business_name` when it is non-null and non-blank,
         otherwise `users.name`; `N` is `customers.name`
     AND `slug(X)` is defined identically for both `B` and `N` as:
         1. trim leading/trailing whitespace from `X`;
         2. Unicode NFKD-normalize and remove combining marks, so accented
            letters fold to ASCII (`á→a`, `é→e`, `í→i`, `ó→o`, `ú→u`, `ñ→n`,
            `ü→u`);
         3. replace every maximal run of characters outside `[A-Za-z0-9]`
            (spaces, `-`, `.`, `/`, `\`, quotes, `:`, etc.) with a single `_`;
         4. strip leading/trailing `_`; letter case is preserved;
         5. if the result is empty (value missing or blank), use the fallback:
            `Flayer` for `slug(B)`, `Cliente` for `slug(N)`.
     Examples: business `MateDesigns`, client `Dante`, version `2` →
         `Presupuesto_MateDesigns_Dante_v2.pdf`; business `Mate Diseños`,
         client `María  López-Gómez`, version `1` →
         `Presupuesto_Mate_Disenos_Maria_Lopez_Gomez_v1.pdf`; business blank,
         client `///`, version `3` → `Presupuesto_Flayer_Cliente_v3.pdf`.
     This requirement is the authoritative filename contract; R1 (header) and
     R8 (browser-saved name) reference it and must not redefine the name.

R12. GIVEN an authenticated operator who owns an exportable order (R4/R5) whose
     customer has `customers.name = N`, `customers.email = E`, and
     `customers.phone = P` (nullable)
     WHEN the operator requests `GET /api/orders/{order_id}/budget/export`
     THEN the extracted PDF text contains `N` and `E`
     AND `P` is the **client's contact phone** — the `customers.phone` value
         captured with the customer when the order was created (the
         `body.customer.phone` sent on order creation), rendered in the client
         block as `Teléfono: <P>` (or `Teléfono de contacto: <P>`)
     AND when `P` is non-null and non-blank, the extracted PDF text contains
         `P`
     AND when `P` is null or blank, the PDF renders no phone line and the
         extracted PDF text contains neither the literal `None` nor the
         literal `null` in the client block
     AND the client contact values are read from the order's `customers` row,
         not from the authenticated user or the business (`users`) — in
         particular the phone is `customers.phone`, never the authenticated
         user's/business phone (there is no phone on `users` or `orders`)

R13. GIVEN an authenticated operator who owns an order that is exportable for
     its `order_category` per R4/R5
     WHEN the operator requests `GET /api/orders/{order_id}/budget/export`
     THEN the extracted PDF text contains these visible sections:
         1. a `PRESUPUESTO` document title;
         2. the business identity: `users.business_name` (falling back to
            `users.name`) and `users.email`;
         3. the budget number and date: the latest `budgets.version` and the
            `budgets.created_at` date when a budget row exists; for a
            `product` order with no budget row, no `Presupuesto N°` is
            rendered (the order description is shown instead) and the date is
            `orders.created_at`;
         4. a client block labelled `Cliente:` followed by the customer name
            and, per R12, the customer email and optional phone;
         5. item lines and the grand total, selected by `orders.order_category`:
            a. `product`: the item table has columns
               `Descripción | Cantidad | Precio unitario | Total`; each line
               shows its subtotal = `quantity × unit_price`; the grand total
               equals `Σ line subtotals` and equals `orders.total` for orders
               created with `line_items`; rows come from `orders.line_items`;
               if `line_items` is empty and `fixed_product_id` is null,
               export is rejected with `422`;
            b. `print`: a receipt with a serrated edge headed `Presupuesto del pedido`
               shows `Descripción` with the full customer-submitted
               `orders.description` (preserving content and compacting blank lines), `Servicio`
               derived from `needs_3d_printing` and `needs_3d_modelling`,
               and `Entrega` from `type_of_delivery`; it has no four-column
               item grid, quantity or unit-price calculation, or invented
               service/delivery price; the grand total follows R24;
         6. a final total per section 5 (`product`: Σ line subtotals;
            `print`: latest `budgets.final_price` plus recorded delivery charges).
     AND in print PDFs `budgets.extra_costs` is included once in
         `Costos Operativos` (R24); product PDFs retain their
         existing positive `Costos extra` line when a budget exists;
     AND product PDFs do not render budget cost components; print PDFs render
         only the cost components specified in R22–R24, without showing the
         margin multiplier or manual price;
     AND the final total is formatted as `$ {amount:,.0f}` with `.` as the
         thousands separator when the currency is `ARS` (e.g. `$ 21.855`), and
         as `{currency} {amount:,.2f}` for any other currency (e.g.
         `USD 21,855.00`); a print PDF uses the latest `budgets.currency` for
         every amount;
         a product PDF uses the payment summary currency, resolved from the
         saved payment currency when present, the latest budget's `currency`
         when available, or the owner's `users.currency`, in that order.

R14. GIVEN an authenticated operator who owns an exportable order (R4/R5) and
     whose `users.primary_color = C` (nullable, `String(7)`)
     WHEN the operator requests `GET /api/orders/{order_id}/budget/export`
     THEN the PDF accent color is `resolve_accent(C)`, defined as:
          1. when `C` matches `^#[0-9A-Fa-f]{6}$`, `C.upper()`;
          2. otherwise (null, blank, or any non-`#RRGGBB` string), the Flayer
             brand orange `#E66B2E` (the same default used by the email
             service's `brand_color = user.primary_color or "#E66B2E"`);
     AND the `PRESUPUESTO` band background (R13 section 1) is filled with
         `resolve_accent(C)`
     AND the primary accent text — the info-block labels (`Presupuesto N°`,
         `Fecha:`, `Cliente:`) and the final `TOTAL` value — is drawn in
         `resolve_accent(C)`
     AND the `PRESUPUESTO` text drawn on the band remains white (`#FFFFFF`)
         regardless of `resolve_accent(C)`
     AND the product table header remains DARK `#1F1F1F`, and the product
         zebra `#F5F5F5`, grid `#D9D9D9`, and muted `#555555` colors are unchanged
     AND the accent is read from the authenticated user who owns the order
         (`orders.user_id`), never from another tenant's user
     AND this is verifiable by (a) a unit test asserting `resolve_accent(C)`
         for valid, mixed-case, null, blank, and invalid inputs, and (b) an
         integration test asserting the rendered PDF content stream contains
          the `rg`/`RG` fill operator with the resolved accent's RGB components
          (e.g. `0.902 0.420 0.180` for the `#E66B2E` fallback,
          `0.486 0.227 0.929` for `#7C3AED`).

R15. GIVEN an authenticated operator who owns an order that is exportable for
     its `order_category` per R4/R5
     WHEN the operator requests `GET /api/orders/{order_id}/budget/export`
     THEN the response is `200` with `Content-Type: application/pdf` and the
         filename contract in R11
     AND the PDF variant is selected solely by `orders.order_category`:
          a. `product` → the item table columns are
             `Descripción | Cantidad | Precio unitario | Total`; each line
             total = `quantity × unit_price`; the grand total = `Σ line
             totals`; no budget is required; rows come from `orders.line_items`
             or the single `fixed_product_id` fallback (R13);
          b. `print` → a receipt-style stack has separate labelled blocks
             for `Descripción`, `Servicio`, and `Entrega`, followed by the
             R22–R24 cost groups and the grand total; `Descripción` renders the
             customer-submitted `orders.description` in full; no print item
             table or per-unit subtotal appears; the grand total follows R24; a latest budget is required (R4)
     AND the per-line data sources, fallbacks, grand-total formulas, and
         currency formatting are governed by R13
     AND product PDFs omit budget cost lines; print PDFs include only the
         requested R22–R24 cost groups and omit multiplier/manual-price inputs
     AND no query parameter or second endpoint selects the variant.

R16. GIVEN an authenticated operator who owns a print order
     WHEN the operator saves `Notas adicionales` from the order details
     THEN up to 2,000 characters are saved on the order as `quote_notes` after
         trimming surrounding whitespace, with interior line breaks preserved
     AND saving an empty or whitespace-only value clears the notes
     AND the saved value is shown when the order details are reopened.

R17. GIVEN an authenticated operator submitting a quote-notes update
     WHEN the target order belongs to another tenant, is a product order, or
          the trimmed text is longer than 2,000 characters
     THEN the API responds with `404` for the other tenant's order, `409`
          for a product order, or `422` for an invalid value on an owned
          print order
     AND the stored notes are unchanged.

R18. GIVEN an authenticated operator who owns an exportable order
     WHEN the operator exports its PDF
     THEN a print PDF shows the grand total, followed by a
          `Notas adicionales` block with `orders.quote_notes` when non-blank,
          followed by the payment terms
     AND the notes appear as literal text with their line breaks preserved
     AND empty notes omit the block; a product PDF never shows the block,
         even if legacy `quote_notes` exist on that order
     AND `order_notes` do not appear in either PDF; `budgets.notes` is governed
         by R25 for print PDFs and remains absent from product PDFs.

R19. GIVEN an authenticated operator who owns an exportable order
     WHEN the operator exports its PDF
     THEN the PDF shows `Condiciones de pago` and the order's saved
          `payment_agreement` below the items and any print notes when the
          agreement is non-blank, centered and preserving its interior line breaks
     AND a blank agreement omits that block
     AND neither product nor print PDFs show `Pagado` or `Pendiente`
         percentages or the amount paid, regardless of whether the payment
         summary has zero, partial, full, or unavailable payment progress.

R20. GIVEN an authenticated operator who owns an order
     WHEN the operator saves a `Condiciones de pago` agreement from order
          details
     THEN up to 1,000 characters are saved on that order as
          `payment_agreement` after trimming surrounding whitespace, with
          interior line breaks preserved
     AND saving an empty or whitespace-only value clears the agreement
     AND the value is scoped to that tenant's order, shown when details reopen,
         and is independent for every order
     AND an update to a foreign order returns `404`, or a trimmed value over
         1,000 characters returns `422` without changing stored data.

R21. GIVEN an authenticated operator viewing order details
     WHEN the page renders for a print order
     THEN a multiline `Notas adicionales` text area is visible with its saved
          `quote_notes`, and save/clear/error feedback
     AND when the page renders for a product order, that text area is absent
          while the product PDF and its payment-agreement editor remain usable.

R22. GIVEN an exportable print order with a latest budget whose
     `manual_filament_cost` is null and whose saved `filament_items` contain
     zero or more entries
     WHEN the operator exports its PDF
     THEN the `Filamentos` section prints one row per saved item, in saved
          order, with `product_name` (falling back to `sku`, then
          `Filamento <1-based index>`), `grams` in g, and the saved `cost`
     AND `Filamentos` is the canonical `filament_total` from
         `compute_budget_breakdown(db, latest_budget)`
     AND zero items show `Filamentos` as zero with no invented item row.

R23. GIVEN an exportable print order with a latest budget whose
     `manual_filament_cost` is non-null
     WHEN the operator exports its PDF
     THEN `Filamentos` shows one `Costo manual de filamento` row with that
          saved amount and optional `manual_grams` in g when present
     AND `Filamentos` equals the canonical `filament_total`
     AND stale saved `filament_items` are not printed or added to that total.

R24. GIVEN an exportable print order with a latest budget
     WHEN the operator exports its PDF
     THEN `Costos Operativos` shows the sum of electricity, amortization,
          the monetary error margin (`subtotal_with_error - subtotal`),
          and `budget.extra_costs`
     AND `Costos Post-procesado` shows the sum of assembly, sanding, and
         painting or varnish. Neither group lists its individual inputs
     AND for a `Delivery` order with at least one saved delivery charge,
         `Total de envío` appears next and combines packaging and shipping
     AND `TOTAL` equals the latest `budgets.final_price` plus that delivery
         amount when present. Amounts use the latest budget currency.

R25. GIVEN an exportable print order with latest `budgets.notes` and
     order-level `orders.quote_notes`
     WHEN the operator exports its PDF
     THEN a nonblank `budgets.notes` appears under `Notas del presupuesto` inside the receipt
          and a nonblank `orders.quote_notes` appears separately under
          `Notas adicionales`, each with preserved line breaks
     AND blank notes omit only their corresponding block
     AND product PDFs omit both note blocks, even if those fields contain
         legacy text.
