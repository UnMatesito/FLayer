# Requirements — email_notifications

## R1. Order received email — Branded template

GIVEN a public customer submits a valid order and client notification is not skipped
WHEN the order is created
THEN the system sends an email to the customer using the branded order-received template
AND the email includes the order id, customer-facing order status, business name, business logo, and order summary.

## R2. Manual order skip — No customer email

GIVEN an operator creates an internal order with `skip_client_notification=true`
WHEN the order is created
THEN the system does not send the order-received email
AND the order is still created successfully.

## R3. Status change email — Customer-facing status labels

GIVEN an order changes to `quoting`, `printing`, `ready`, `delivered`, or `cancelled`
WHEN the status change commits successfully
THEN the system sends a branded status email to the customer
AND the email includes the order id, the customer-facing status label, and the next-step message for that status.

## R4. Failed status change — No email

GIVEN an operator attempts an invalid order status transition
WHEN the API rejects the transition
THEN the system does not send any status-change email
AND the order status remains unchanged.

## R5. Combined status change + budget email — On quoting → printing transition

GIVEN an order has a generated budget and is in `quoting` status
WHEN the operator changes the order status to `printing`
THEN the system sends a SINGLE branded email to the customer (not two separate emails)
AND the email includes the status change notification (new status: "En impresión")
AND the email includes a budget breakdown showing:
  - Order id
  - Final price and currency
  - Filament total (sum of filament costs)
  - Electricity total
  - Amortization total
  - Subtotal
  - Subtotal with error margin
  - Post-processing total (if > 0)
  - Total before margin
  - Final price
AND the email hides private cost details: variable costs, fixed costs, individual filament item prices, machine lifespan, spare parts cost
AND the email includes a short next-step instruction.

## R5a. Budget generation/update — No client email

GIVEN an operator generates or updates a budget for an order
WHEN the budget operation completes successfully
THEN the system does not send any email to the customer
AND the budget is persisted normally.

## R6. Missing customer email — Safe no-op

GIVEN an email notification event is triggered for an order without a customer email
WHEN the notification service handles the event
THEN the system logs that the notification was skipped
AND the API operation still succeeds.

## R7. Order status history — Timeline in order detail

GIVEN an authenticated operator opens the order detail page
WHEN the page loads
THEN the UI shows a timeline/history of all status changes for that order
AND each entry shows the status, timestamp, and operator who made the change
AND the entries are ordered chronologically (oldest first or newest first).

## R8. Work type display names — Customer-friendly

GIVEN a customer email is generated for any order
WHEN the email includes the work type
THEN the work type is displayed using customer-friendly labels:
  - `impresion_3d` → "Impresión 3D"
  - `diseno_3d` → "Diseño 3D"
  - `product` → "Producto"

## R9. Product order email — Product cards

GIVEN a customer submits a product order (order_category = 'product')
WHEN the order-received email is sent
THEN the email includes product cards for each line item showing:
  - Product image (if available)
  - Product name
  - Quantity
  - Unit price
  - Line total (quantity × unit price)
AND the email includes a grand total of all products
AND the email does NOT include a budget section (product orders have no budget)
AND the email does NOT include filament/electricity/amortization breakdown.