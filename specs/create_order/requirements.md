# Requirements — create_order

> Revision 2026-08-12: R7 (store-token hardening) appended; the base feature
> (R1–R6) is done.
>
> Revision 2026-09-09: R8-R24 appended for order category selection, print
> service checkboxes, dimensions capture, delivery type, and delivery-cost
> capture after posting. Amended before approval: delivery-cost capture uses
> only `embalaje` and `Precio Envio`, and `print` defaults to `3d printing`
> selected. The base feature (R1-R7) stays intact.
>
> Revision 2026-11-23: R25-R41 cover optional print references, pickup,
> requested date, and referral-source statistics. Earlier requirements remain
> in force. R1 and R16 below were updated to reflect R27 and R31.

## R1. Public form — 3D Printing type

GIVEN a customer accesses `/order-form`
WHEN they select "3D Printing" as work type and complete Name, Email,
     Phone, and Description, optionally adding a model file or model link
THEN an order is created with `work_type='impresion_3d'`, `status='new'`
AND the "Order Received" email is sent to the customer

## R2. Public form — 3D Design type

GIVEN a customer accesses `/order-form`
WHEN they select "3D Design" as work type and complete Name, Email,
     Phone, and a detailed description of what they need
THEN an order is created with `work_type='diseno_3d'`, `status='new'`
AND the "Order Received" email is sent to the customer

## R3. Required field validation

GIVEN the form has an empty or invalid email field,
     or the name is empty
WHEN the customer tries to submit the form
THEN the form rejects the submit on the client side
AND no order is created in the database

## R4. File size validation

GIVEN a customer attaches a file larger than 200MB
WHEN they try to submit the form
THEN the system rejects the file with a clear message
AND the order is not created until the issue is resolved

## R5. Manual creation by the operator

GIVEN the operator (authenticated) is on the dashboard
WHEN he completes the internal "new order" form with the same
     fields as the public form
THEN an order is created just as if the customer had created it
AND the "Order Received" email is NOT sent twice if the customer
     was already notified by other means (checkbox "already notified the client")

## R6. Immediate dashboard visibility

GIVEN an order was created (by either of the two paths above)
WHEN the operator opens the "Active Orders" table
THEN the new order appears with: ID, customer, work type, status
     "new", creation date
AND it is sorted by creation date descending by default

## R7. Public intake requires a store token (hardening, 2026-08-12)

GIVEN a request to `POST /api/public/orders` or `GET /api/public/products`
WHEN the request carries no store token or an unknown store token
THEN the backend responds 404 "Invalid store token" — identical response in
    both cases, no signal about which case occurred
AND no order is created, no products are listed, and no anonymous user row is
    fabricated
AND when a token resolves to a user that does not exist, the same 404 applies —
    no user is created on the fly
AND intake with a valid store token works exactly as before

## Revision 2026-09-09 — intake category and delivery-cost capture

## R8. Public form — order category choices

GIVEN a customer accesses `/order-form`
WHEN the order form initially renders
THEN the form displays an order category selector with exactly `print` and
     `product` as selectable values

## R9. Public form — category required before order details

GIVEN a customer has not selected an order category on `/order-form`
WHEN the order details step would otherwise be displayed
THEN category-specific order detail inputs are not displayed

## R10. Public form — category required before submit

GIVEN a customer has not selected an order category on `/order-form`
WHEN they try to submit the form
THEN the form rejects the submit on the client side
AND no order is created in the database

## R11. Public form — print service checkboxes

GIVEN a customer selects `print` as the order category
WHEN the order details inputs are displayed
THEN the form displays checkbox inputs labeled `3d printing` and
     `3d modelling`

## R12. Public form — product hides print services

GIVEN a customer selects `product` as the order category
WHEN the order details inputs are displayed
THEN the `3d printing` and `3d modelling` checkbox inputs are not displayed

## R13. Public form — print service required

GIVEN a customer selects `print` as the order category
WHEN they clear the default `3d printing` selection and submit the form with
     neither `3d printing` nor `3d modelling` selected
THEN the form rejects the submit on the client side
AND no order is created in the database

## R14. Public form — dimensions input

GIVEN a customer has selected an order category on `/order-form`
WHEN the order details inputs are displayed
THEN the form displays a free-text `Dimensions` input with reference text
     `largo x ancho x alto en mm (De la pieza mas grande)`

## R15. Order creation — dimensions persistence

GIVEN a customer submits an order with a `Dimensions` value
WHEN the backend creates the order
THEN the order stores the submitted `Dimensions` value

## R16. Public form — delivery type choices

GIVEN a customer has selected an order category on `/order-form`
WHEN the order details inputs are displayed
THEN the form displays a `Type of Delivery` selector with exactly
     `Presencial acordado`, `Delivery`, and `Lo paso a buscar` as selectable values

## R17. Order creation — delivery type required

GIVEN a customer has selected an order category on `/order-form`
WHEN they submit the form without selecting `Type of Delivery`
THEN the form rejects the submit on the client side
AND no order is created in the database

## R18. Order details — delivery-cost action visible

GIVEN an order was created with `Type of Delivery` equal to `Delivery`
WHEN the operator opens the order details page after the order is posted
THEN the page displays a button labeled `Agregar costo de Entrega`

## R19. Order details — delivery-cost action hidden

GIVEN an order was created with `Type of Delivery` equal to
      `Presencial acordado`
WHEN the operator opens the order details page after the order is posted
THEN the page does not display a button labeled `Agregar costo de Entrega`

## R20. Delivery-cost modal — numeric delivery fields

GIVEN an order details page displays `Agregar costo de Entrega`
WHEN the operator clicks the button
THEN a modal opens with numeric inputs labeled `embalaje` and `Precio Envio`

## R21. Delivery-cost modal — invalid numeric values rejected

GIVEN the delivery-cost modal is open
WHEN the operator submits a non-numeric value for `embalaje` or `Precio Envio`
THEN the modal rejects the submit on the client side
AND the delivery-cost fields are not saved

## R22. Delivery-cost save — delivery orders only

GIVEN an authenticated operator submits numeric delivery-cost fields for an
      order whose `Type of Delivery` is `Delivery`
WHEN the backend accepts the request
THEN the order stores `embalaje` and `Precio Envio`

## R23. Delivery-cost save — pickup orders rejected

GIVEN an authenticated operator submits delivery-cost fields for an order whose
      `Type of Delivery` is `Presencial acordado`
WHEN the backend receives the request
THEN the backend rejects the request
AND the order's delivery-cost fields are not changed

## R24. Public form — default print service selection

GIVEN a customer selects `print` as the order category
WHEN the order details inputs are displayed
THEN the form initializes print-service selections as
     `needs_3d_printing=true` and `needs_3d_modelling=false`

## Revision 2026-11-23 — print references and intake insights

## R25. Print model link input

GIVEN a customer selects `print` on `/order-form`
WHEN the order details appear
THEN the form shows an optional `Enlace al modelo` URL input

## R26. Print reference upload inputs

GIVEN a customer selects `print` on `/order-form`
WHEN the order details appear
THEN the form shows optional controls for model files and reference images,
     each accepting multiple files

## R27. Optional print references

GIVEN a customer completes the other required fields for a `print` order
WHEN they submit with no model link, model file, or reference image
THEN the order is created with no print references

## R28. Print reference persistence

GIVEN a customer submits valid optional print references
WHEN the backend creates the order
THEN it stores the model link and the uploaded files' kind, original name,
     size, and private storage key on that order

## R29. Invalid model link

GIVEN a customer provides a model link without an `http` or `https` scheme
WHEN they submit a `print` order
THEN the request is rejected with a field error and no order is created

## R30. Invalid attachment

GIVEN a customer selects an unsupported file, more than ten files total,
      an image over 10 MB, or attachments over 200 MB total
WHEN they submit a `print` order
THEN the request is rejected with a specific file error and no order or
     stored attachment remains

## R31. Pickup delivery choice

GIVEN a customer has selected `print` or `product` on `/order-form`
WHEN delivery choices appear
THEN they can select `Lo paso a buscar` alongside the existing
     `Presencial acordado` and `Delivery` choices

## R32. Pickup delivery persistence

GIVEN a customer chooses `Lo paso a buscar`
WHEN the backend creates the order
THEN the order stores `type_of_delivery='Lo paso a buscar'` and the operator
     sees that choice in order details

## R33. Pickup delivery cost protection

GIVEN an order has `type_of_delivery='Lo paso a buscar'`
WHEN an operator views order details or submits a delivery-cost update
THEN the delivery-cost action is hidden and the update is rejected without
     changing stored costs

## R34. Needed-by date input

GIVEN a customer has selected `print` or `product` on `/order-form`
WHEN the order details appear
THEN the form shows an optional date input labeled `¿Cuándo lo necesitás?`

## R35. Needed-by date persistence

GIVEN a customer supplies a valid needed-by calendar date
WHEN the backend creates the order
THEN it stores that date without a time component and displays it in the
     operator's order details

## R36. Invalid needed-by date

GIVEN a customer supplies an invalid calendar date
WHEN the backend receives the order request
THEN it responds 422 and no order is created

## R37. Referral-source choices

GIVEN a customer reaches the final question on `/order-form`
WHEN the question `¿Dónde nos conociste?` appears
THEN it offers exactly one selection from `Instagram`, `Facebook`, `Google`,
     `Recomendación`, `Pasé por el local`, `Otro`, and `No recuerdo`

## R38. Required public referral answer

GIVEN a customer has not answered `¿Dónde nos conociste?`
WHEN they submit the public form
THEN the form and public API reject the request and no order is created

## R39. Referral persistence

GIVEN a customer selects a referral answer
WHEN the backend creates the order
THEN it stores the answer as a stable code on that order and displays the
     corresponding Spanish label in the operator's order details

## R40. Referral statistics

GIVEN an authenticated operator opens `Reportes` for a date range
WHEN the report loads
THEN it shows the count and share of orders for every referral choice and
     an `Sin dato` group for older orders without an answer, using only that
     operator's orders created in the selected range

## R41. Referral statistics range and isolation

GIVEN an operator requests referral statistics for a reversed date range
      or for their own valid range
WHEN the backend handles the request
THEN a reversed range returns 422, while a valid range counts only orders
     owned by that operator and returns zero for unselected choices

## Revision 2026-11-23 — fresh form link on every copy

## R42. Fresh link per copy

GIVEN an authenticated operator views `Formulario de pedidos`
WHEN they activate either `Copiar link` control
THEN the backend creates a new, previously unused token for that operator
AND the clipboard receives the URL containing that new token
AND the displayed URL changes to the same newly generated URL

## R43. Earlier links remain usable

GIVEN an operator has copied two different form links that have not expired
      under R57 and have not been revoked
WHEN a customer uses either link to load public products or submit a valid order
THEN both links resolve to that operator and the requests follow the existing
     public intake rules

## R44. Copy failure after token creation

GIVEN the backend returns a new form URL but clipboard access fails
WHEN the operator activates a copy control
THEN the new URL remains visible and selectable for manual copying
AND the UI reports the clipboard failure without showing `Copiado`

## R45. Link creation failure

GIVEN the authenticated link-creation request fails
WHEN the operator activates a copy control
THEN the clipboard and displayed URL remain unchanged
AND the UI shows an error without showing `Copiado`

## R46. Authentication and tenant isolation

GIVEN a request to create a new form link lacks valid operator authentication
WHEN the backend handles it
THEN it rejects the request without creating a token
AND an authenticated operator can create links only for their own account

## R47. Concurrent copy requests

GIVEN two authenticated link-creation requests for the same operator arrive
WHEN both complete successfully
THEN each response contains a different token that remains valid independently

## R48. Explicit rotation of existing links

GIVEN an operator explicitly calls the existing token-regeneration endpoint
WHEN it succeeds
THEN every earlier link for that operator is revoked and a new link is returned
AND public requests using a revoked link return the existing 404 `Invalid store token`

## R49. Latest active link compatibility

GIVEN an operator has multiple unexpired, unrevoked form links
WHEN an authenticated client calls the existing `GET /api/store-token`
THEN it returns that operator's most recently created unexpired, unrevoked link
AND it leaves all existing links intact

## R50. Rotation confirmation

GIVEN an operator views the existing regeneration action
WHEN they choose to revoke earlier links
THEN the UI explains that previously shared links will stop working and
     requires confirmation before calling the regeneration endpoint

## Revision 2026-11-29 — multiple print model links

R51–R56 extend the single-link behavior in R25 and R27–R29.

## R51. Add and remove model links

GIVEN a customer or operator has selected a print order in an order creation form
WHEN they add or remove a model link field
THEN the form adds an empty field or removes the selected field
AND other entered URLs retain their values and order

## R52. Persist optional model links

GIVEN a print order includes zero or more valid model URLs
WHEN it is created through public JSON, public multipart, or operator JSON intake
THEN the order stores and returns every supplied URL in input order
AND an order submitted without links stores and returns an empty list

## R53. Validate each model link

GIVEN a submitted model-link list contains an invalid URL, a blank item,
      or a URL longer than 2048 characters after trimming
WHEN the API validates the order
THEN it returns a 422 error for the corresponding item and creates no order
     or stored attachment

## R54. Reject model links for product orders

GIVEN a product order includes at least one model link
WHEN the API validates the order
THEN it returns 422 and creates no order

## R55. Preserve single-link compatibility

GIVEN a print order has a model link saved before this revision or a client
      submits the existing single-link field
WHEN the order is read after the migration or created through the API
THEN the URL is available in the model-link list
AND the existing single-link response field returns the first URL, or null
    when the order has no model links

## R56. View each model link

GIVEN an operator opens an order with two or more model links
WHEN the order details display the model references
THEN every saved link appears in saved order and can be opened independently

## Revision 2026-11-29 — two-hour order form links

## R57. Automatic expiry

GIVEN a public form token was issued at time T, including tokens issued
      before this revision
WHEN public product lookup or either public order creation route validates it
THEN an unrevoked token remains usable before T + 2 hours
AND at or after T + 2 hours the route returns the existing 404
    `Invalid store token` without creating an order or storing attachments

## R58. Replace expired dashboard links

GIVEN an operator has no unexpired, unrevoked form link
WHEN their authenticated client calls `GET /api/store-token`
THEN the backend issues and returns a fresh link with a new two-hour window

## R59. Explain link expiry

GIVEN an operator views `Formulario de pedidos`
WHEN the sharing controls appear
THEN the panel states that each link expires two hours after creation

## Out of scope for this feature

- Budget calculation → feature `generate_budget`
- Status transitions beyond `new` → feature `order_status`
- ArquiMinis special case → feature `arquiminis`
