# Requirements — order_payments

Operators record the cumulative amount received for print and product orders.
The order detail derives the paid percentage from the final total. After
delivery and full payment, an operator explicitly closes the order.

```text
R1. GIVEN an existing order when the migration runs, or an order created after it
    WHEN the owner loads GET /api/orders/{order_id} before a payment update
    THEN paid_amount is the JSON number 0
    AND existing orders retain their status, including delivered orders.

R2. GIVEN an authenticated operator who owns a print or product order in
          quoting, printing, ready, or delivered status
    WHEN PATCH /api/orders/{order_id}/payment submits a valid paid_amount and
         the current payment currency, with or without a known final total
    THEN the response is 200 and returns the saved amount and current payment summary
    AND the next detail read returns that amount, replacing any previous amount
    AND the order status and history stay unchanged and no email is sent.

R3. GIVEN an authenticated operator submitting a payment update for an owned order
    WHEN paid_amount is missing, null, non-numeric, non-finite, outside
         0–9,999,999,999.99 inclusive, or has more than two fractional digits
         after removing trailing zeroes, or currency is missing or invalid
    THEN the API returns 422 and the stored amount remains unchanged.

R4. GIVEN a well-formed payment update or request to transition to closed
    WHEN the request lacks valid authentication, or targets a missing order
         or an order owned by another tenant
    THEN the API returns 401 for invalid or missing authentication and 404 for a
         missing or foreign order
    AND the request has no effect on that order or its history.

R5. GIVEN an owned order in new, closed, or cancelled status
    WHEN its owner submits a valid payment update
    THEN the API returns 409 and keeps the saved amount, currency, and status.

R6. GIVEN an owned delivered order with a known final total and saved
          paid_amount greater than or equal to that total
    WHEN the operator submits {"status":"closed"} to the existing status endpoint
    THEN the API returns 200 with closed as the order's new status
    AND exactly one delivered → closed history entry records the operator and time
    AND any existing delivery entries and all stock quantities and movements remain intact.

R7. GIVEN an owned order that is undelivered, or a delivered order with an
          unavailable final total or paid_amount below the exact final total
    WHEN the operator submits {"status":"closed"} to the status endpoint
    THEN the API returns 409 and leaves status, payment, and history unchanged
    AND no closure email is sent.

R8. GIVEN an owned closed order
    WHEN the operator requests any status transition, including another close
    THEN the API returns 409 and neither appends history nor sends another email.

R9. GIVEN an authenticated operator submitting an internal order
    WHEN POST /api/orders specifies closed as its initial status
    THEN the API returns 422 before creating a customer or order or sending email.

R10. GIVEN a delivered order with its final total covered
     WHEN a payment correction below the final total and a close request run concurrently,
          or two close requests run concurrently
     THEN if the correction commits first, closure returns 409, and if closure
          commits first, the correction returns 409
     AND duplicate close attempts produce one 200, one 409, and one closure entry.

R11. GIVEN a delivered order whose closure commits successfully
     WHEN the existing status notification flow runs
     THEN it sends one branded Cerrado status email to a valid customer address
     AND uses the existing safe no-op for a missing recipient.

R12. GIVEN an operator viewing the Pedido tab for a print or product order
     WHEN the detail data loads
     THEN Importe pagado displays the saved amount and its currency, with an
          editable input and Guardar pago in quoting, printing, ready, and
          delivered, or a read-only amount in new, closed, and cancelled
     AND Porcentaje pagado shows the derived percentage or indicates that a
         final total is unavailable
     AND a positive overpaid amount is shown as Saldo a favor.

R13. GIVEN an operator editing Importe pagado
     WHEN they attempt to submit an invalid draft or the valid save fails
     THEN the UI shows a field validation or save error, respectively
     AND preserves the draft and uses the last confirmed value as the saved value.

R14. GIVEN an operator viewing a delivered order in the Pedido tab
     WHEN the final total is unavailable, the saved amount is below the total,
          a changed draft is unsaved, or a payment or status request is pending
     THEN Cerrar pedido is disabled and the UI shows why closure is unavailable
     AND when the final total is covered and no edit or mutation is pending,
         Cerrar pedido is enabled.

R15. GIVEN an operator viewing an order in a status other than delivered, or
           editing the status from the orders list
     WHEN the UI shows available actions
     THEN it offers no Cerrar pedido action or inline closed transition.

R16. GIVEN an operator closing an eligible order from the Pedido tab
     WHEN the status request succeeds
     THEN the view displays Cerrado, the new closure entry appears in Historial
          de Pedidos, and the action disappears.

R17. GIVEN an order with a current status of closed
     WHEN the operator views the orders list, dashboard recent orders, or the
          report status breakdown for a window containing that order
     THEN the UI labels the status Cerrado and the orders list can filter by it.

R18. GIVEN an order included in operational or financial reports after delivery
     WHEN the order closes in the same or a later reporting period
     THEN the delivery count and cycle time still derive from delivery history,
          and realized financial measures retain their existing amount and
          attribution dates
     AND current-status breakdowns count the order once under closed and keep
          it in the existing non-cancelled totals.

R19. GIVEN the detail page shows a delivered order eligible for closure
     WHEN a close request fails because the order changed since it was loaded
     THEN the page shows the error, refreshes the saved status and payment summary,
          and recalculates whether Cerrar pedido is available.

R20. GIVEN a print or product order with a saved paid_amount
     WHEN the order detail or payment endpoint returns its payment summary
     THEN the print total is the latest saved budget's final_price, and the
          product total is orders.total, with product delivery costs excluded
     AND an absent or negative total returns null for total, percentage,
         outstanding amount, and overpayment, with is_paid_in_full false
     AND a known zero total returns 100%, zero outstanding, and reports the
         order fully paid, with any positive paid amount shown as overpayment
     AND a positive total returns minimum(100, paid_amount × 100 / total),
         rounded to two decimal places half-up and limited to 99.99 while a
         positive balance remains
     AND the outstanding and overpaid amounts are the positive remainders of
         total minus paid_amount and paid_amount minus total, respectively.

R21. GIVEN a print or product order with a positive amount recorded
     WHEN a profile currency changes or an operator revises its budget
     THEN the payment retains the currency used when it was saved
     AND same-currency budget changes refresh the print total and percentage
         without modifying the recorded amount
     AND a budget creation or revision in another currency returns 409 while
         a positive payment is recorded.

R22. GIVEN a well-formed payment update for an editable owned order
     WHEN the submitted currency differs from the current payment currency
     THEN the API returns 409 and keeps the existing payment
     AND the detail page keeps the draft and requires a new edit under the
         refreshed currency before submitting it again.
```

## Scope

The recorded amount is a manual summary of payments received. Individual
transactions, currency conversion, refunds, payment providers, and reopening
orders are out of scope. [`export_final_budget` R19](../export_final_budget/requirements.md)
can read the derived payment summary for either order category. The PDF and any
separately agreed deposit or installment terms belong to the export spec.

## Revision — Payment entry from order lists

```text
R23. GIVEN a print or product order with an available payment control appears
           in Pedidos at /dashboard/orders or En el taller at /dashboard
     WHEN the operator activates the row's payment control by pointer or keyboard
     THEN a payment editor opens for that order on the current page
     AND opening or using the editor does not activate row navigation
     AND the control and editor remain usable on narrow viewports.

R24. GIVEN the operator opens the row payment editor
     WHEN the editor loads the selected order through GET /api/orders/{order_id}
     THEN it displays the summary and editable or read-only state from R12
     AND a loading or read failure is shown without offering an unconfirmed save
     AND the lists do not request payment details for unopened rows.

R25. GIVEN the operator edits the amount in the row payment editor
     WHEN they save a valid change
     THEN PATCH /api/orders/{order_id}/payment updates only the selected order
     AND the editor shows the confirmed amount, currency, and derived summary
          with save feedback and the order detail reflects the same result
     AND closure remains available only from the order detail.

R26. GIVEN a row payment editor has an unsaved draft
     WHEN validation fails, saving fails, or the API returns a currency conflict
     THEN the editor preserves the draft and displays the relevant error
     AND a currency conflict refreshes the selected order and requires editing
          the draft under the refreshed currency before it can be saved again.

R27. GIVEN a print or product order has status new (Nuevo)
     WHEN its row renders in Pedidos or En el taller
     THEN the row has no payment control.

R28. GIVEN a print order in new with no saved budget
     WHEN the operator moves it to quoting (Presupuestando) and saves an advance
          payment from the order detail before saving the first budget
     THEN the detail page displays the recorded amount and currency and shows
          that the final total is unavailable until a budget is saved.
```

## Revision — Circular payment indicator (2026-11-23)

```text
R29. GIVEN order detail or the row payment dialog displays a payment summary
           with a numeric payment_percentage
     WHEN the summary loads or a payment save returns a new summary
     THEN a circular indicator fills in proportion to the confirmed percentage
     AND the localized percentage remains visible and is available to
         assistive technology as a named value on a 0–100 scale.

R30. GIVEN the payment summary has a null payment_percentage
     WHEN it renders in order detail or the row payment dialog
     THEN it displays Total final no disponible as accessible text
     AND it exposes no numeric value or circular indicator.
```
