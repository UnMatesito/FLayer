import json
import logging
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.deps import get_current_user
from backend.database import get_db
from backend.models.budget import Budget
from backend.models.customer import Customer
from backend.models.filament import Filament
from backend.models.order import Order
from backend.models.order_status import OrderStatus, OrderStatuses
from backend.models.order_status_history import OrderStatusHistory
from backend.models.user import User
from backend.schemas.order import (
    OrderDetailResponse, OrderResponse, PaymentAgreementUpdate, QuoteNotesUpdate,
)
from backend.schemas.order_payment import OrderPaymentResponse, OrderPaymentUpdate
from backend.schemas.order_status import (
    OrderStatusHistoryEntry,
    OrderStatusResponse,
    StatusUpdateRequest,
    StatusUpdateResponse,
    VALID_TRANSITIONS,
)
from backend.services.budget_service import compute_budget_breakdown
from backend.services.email_service import email_service
from backend.services.order_payment_service import (
    get_order_payment_summary,
    get_owned_order,
    summarize_payment,
)
from backend.services.order_retention_service import TERMINAL_STATUSES, add_calendar_months
from backend.services.printer_queue_service import printer_queue_service
from backend.services.stock_service import stock_service

logger = logging.getLogger(__name__)

router = APIRouter()


async def _read_payment_update(request: Request) -> OrderPaymentUpdate:
    # Decode numbers from the body before a binary float can round away precision.
    try:
        payload = json.loads(await request.body(), parse_float=Decimal, parse_int=Decimal)
        return OrderPaymentUpdate.model_validate(payload)
    except (ValueError, InvalidOperation) as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Ingresá un importe válido con hasta dos decimales y una moneda admitida.",
        ) from exc


@router.get("/api/orders/{order_id}", response_model=OrderDetailResponse)
async def get_order_detail(
    order_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> OrderDetailResponse:
    order = await get_owned_order(db, order_id, current_user.id)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")

    result = await db.execute(
        select(Customer).where(Customer.id == order.customer_id)
    )
    customer = result.scalar_one_or_none()

    order.customer_name = customer.name if customer else ""
    payment = await get_order_payment_summary(db, order, current_user.currency)
    return OrderDetailResponse(
        **OrderResponse.model_validate(order).model_dump(),
        customer_email=customer.email if customer else "",
        **payment.to_response().model_dump(),
    )


async def _update_customer_text(
    order_id: UUID, current_user: User, db: AsyncSession, field: str, value: str | None
) -> OrderDetailResponse:
    order = await get_owned_order(db, order_id, current_user.id, lock=True)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.production_inputs_removed_at is not None:
        raise HTTPException(
            status_code=409,
            detail="Se aplicó la retención del pedido. Las notas y condiciones de pago son de solo lectura.",
        )
    if field == "quote_notes" and order.order_category != "print":
        raise HTTPException(status_code=409, detail="Additional notes are only available for print orders")
    setattr(order, field, value)
    await db.commit()
    await db.refresh(order)
    customer = (await db.execute(select(Customer).where(Customer.id == order.customer_id))).scalar_one_or_none()
    order.customer_name = customer.name if customer else ""
    payment = await get_order_payment_summary(db, order, current_user.currency)
    return OrderDetailResponse(
        **OrderResponse.model_validate(order).model_dump(),
        customer_email=customer.email if customer else "",
        **payment.to_response().model_dump(),
    )


@router.patch("/api/orders/{order_id}/quote-notes", response_model=OrderDetailResponse)
async def update_quote_notes(
    order_id: UUID,
    body: QuoteNotesUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> OrderDetailResponse:
    return await _update_customer_text(order_id, current_user, db, "quote_notes", body.quote_notes)


@router.patch("/api/orders/{order_id}/payment-agreement", response_model=OrderDetailResponse)
async def update_payment_agreement(
    order_id: UUID,
    body: PaymentAgreementUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> OrderDetailResponse:
    return await _update_customer_text(
        order_id, current_user, db, "payment_agreement", body.payment_agreement
    )
@router.patch(
    "/api/orders/{order_id}/payment",
    response_model=OrderPaymentResponse,
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "application/json": {
                    "schema": {
                        "type": "object",
                        "required": ["paid_amount", "currency"],
                        "properties": {
                            "paid_amount": {"type": "number"},
                            "currency": {"type": "string"},
                        },
                    },
                },
            },
        },
    },
)
async def update_order_payment(
    order_id: UUID,
    current_user: User = Depends(get_current_user),
    body: OrderPaymentUpdate = Depends(_read_payment_update),
    db: AsyncSession = Depends(get_db),
) -> OrderPaymentResponse:
    order = await get_owned_order(db, order_id, current_user.id, lock=True)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    if order.status == OrderStatuses.NEW:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Avanzá el estado del pedido para registrar un pago.",
        )
    if order.status in (OrderStatuses.CLOSED, OrderStatuses.CANCELLED):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="El pago ya no se puede editar.")

    payment = await get_order_payment_summary(db, order, current_user.currency)
    if body.currency != payment.currency:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="La moneda del pedido cambió.")

    order.paid_amount = body.paid_amount
    order.payment_currency = body.currency if body.paid_amount > 0 else None
    if order.payment_currency is None:
        payment = await get_order_payment_summary(db, order, current_user.currency)
    else:
        payment = summarize_payment(body.paid_amount, payment.currency, payment.total_amount)
    await db.commit()
    return OrderPaymentResponse(id=order_id, **payment.to_response().model_dump())


@router.patch("/api/orders/{order_id}/status", response_model=StatusUpdateResponse)
async def update_order_status(
    order_id: UUID,
    body: StatusUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Order:
    order = await get_owned_order(db, order_id, current_user.id, lock=True)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")

    current_status = order.status
    new_status = body.status

    allowed = VALID_TRANSITIONS.get(current_status, set())
    if new_status not in allowed:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot transition from '{current_status}' to '{new_status}'. "
                   f"Valid targets: {', '.join(sorted(allowed)) if allowed else 'none (terminal state)'}",
        )

    if new_status == OrderStatuses.CLOSED:
        payment = await get_order_payment_summary(db, order, current_user.currency)
        if not payment.is_paid_in_full:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Para cerrar el pedido, el importe pagado debe cubrir el total final.",
            )
        order.payment_currency = payment.currency

    # Check budget gate for quoting -> printing
    budget = None
    if new_status == OrderStatuses.PRINTING and current_status == OrderStatuses.QUOTING:
        budget_result = await db.execute(
            select(Budget)
            .where(
                Budget.order_id == order_id,
                Budget.user_id == current_user.id,
            )
            .order_by(Budget.version.desc())
            .limit(1)
        )
        budget = budget_result.scalar_one_or_none()
        if budget is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot start printing before generating a budget",
            )

    if new_status == OrderStatuses.PRINTING:
        filament_id = body.filament_id or order.filament_id
        grams = body.grams or order.grams_estimated

        if grams is None and current_status == OrderStatuses.QUOTING and budget is not None:
            if budget.manual_grams is not None:
                grams = float(budget.manual_grams)
            elif budget.filament_items:
                grams = sum(
                    float(item.get("grams", 0))
                    for item in budget.filament_items
                )
                if grams and not filament_id and budget.filament_items:
                    first = budget.filament_items[0]
                    pid = first.get("product_id")
                    if pid:
                        filament_id = UUID(pid)

        if filament_id is not None and grams is not None:
            filament_result = await db.execute(
                select(Filament).where(
                    Filament.id == filament_id,
                    Filament.user_id == current_user.id,
                )
            )
            filament = filament_result.scalar_one_or_none()
            if filament is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Filament not found",
                )

            if float(filament.weight_grams) < grams:
                logger.warning(
                    "Insufficient stock for order %s: required %.2fg, available %.2fg",
                    order_id, grams, float(filament.weight_grams),
                )

            if body.filament_id is not None:
                order.filament_id = filament_id
            if body.grams is not None:
                order.grams_estimated = grams

            await stock_service.deduct_filament(
                db=db,
                order_id=order_id,
                filament_id=filament_id,
                grams=grams,
                user_id=current_user.id,
            )

    if new_status == OrderStatuses.READY:
        if order.line_items:
            for item in order.line_items:
                try:
                    await stock_service.deduct_product(
                        db=db,
                        order_id=order_id,
                        product_id=UUID(item["product_id"]),
                        quantity=item["quantity"],
                        user_id=current_user.id,
                    )
                except ValueError as e:
                    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
        elif order.fixed_product_id is not None:
            try:
                await stock_service.deduct_product(
                    db=db,
                    order_id=order_id,
                    product_id=order.fixed_product_id,
                    quantity=1,
                    user_id=current_user.id,
                )
            except ValueError as e:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))

    if new_status == OrderStatuses.CANCELLED:
        if current_status == OrderStatuses.PRINTING:
            await stock_service.reverse_filament(
                db=db,
                order_id=order_id,
                user_id=current_user.id,
            )
        if current_status == OrderStatuses.READY and (order.line_items or order.fixed_product_id is not None):
            await stock_service.reverse_product(
                db=db,
                order_id=order_id,
                user_id=current_user.id,
            )

    # Record status history before commit
    history_time = datetime.now(timezone.utc)
    history_entry = OrderStatusHistory(
        order_id=order_id,
        from_status=current_status,
        to_status=new_status,
        changed_by_user_id=current_user.id,
        created_at=history_time.replace(tzinfo=None),
    )
    db.add(history_entry)

    order.status = new_status
    order.retention_due_at = add_calendar_months(history_time) if new_status in TERMINAL_STATUSES else None
    if new_status == OrderStatuses.PRINTING and body.printer_id is not None:
        await printer_queue_service.queue_order_for_printing(
            db=db,
            user_id=current_user.id,
            printer_id=body.printer_id,
            order=order,
        )
    await printer_queue_service.close_for_order_status(db, current_user.id, order_id, new_status)

    await db.commit()
    await db.refresh(order)

    # Send notifications after successful commit
    result = await db.execute(
        select(Customer).where(Customer.id == order.customer_id)
    )
    customer = result.scalar_one_or_none()
    if customer:
        if current_status == OrderStatuses.QUOTING and new_status == OrderStatuses.PRINTING:
            # Combined status change + budget email for quoting → printing
            budget_result = await db.execute(
                select(Budget)
                .where(
                    Budget.order_id == order_id,
                    Budget.user_id == current_user.id,
                )
                .order_by(Budget.version.desc())
                .limit(1)
            )
            latest_budget = budget_result.scalar_one_or_none()
            if latest_budget:
                breakdown = await compute_budget_breakdown(db, latest_budget)
                await email_service.send_status_change_with_budget(
                    order, new_status, latest_budget, customer.email, current_user,
                    customer.name, breakdown,
                )
            else:
                # Fallback: just status change email if no budget found (shouldn't happen due to budget gate)
                await email_service.send_order_status_change(
                    order, new_status, customer.email, current_user, customer.name,
                )
        else:
            # Regular status change email for all other transitions
            await email_service.send_order_status_change(
                order, new_status, customer.email, current_user, customer.name,
            )

    return order


@router.get("/api/orders/{order_id}/history", response_model=list[OrderStatusHistoryEntry])
async def get_order_status_history(
    order_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[OrderStatusHistoryEntry]:
    # Verify order belongs to user
    result = await db.execute(
        select(Order).where(Order.id == order_id, Order.user_id == current_user.id)
    )
    order = result.scalar_one_or_none()
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")

    # Fetch history with operator names
    result = await db.execute(
        select(OrderStatusHistory, User.name)
        .join(User, OrderStatusHistory.changed_by_user_id == User.id)
        .where(OrderStatusHistory.order_id == order_id)
        .order_by(OrderStatusHistory.created_at.asc())
    )
    rows = result.all()

    history = []
    for entry, operator_name in rows:
        history.append(OrderStatusHistoryEntry(
            id=entry.id,
            order_id=entry.order_id,
            from_status=entry.from_status,
            to_status=entry.to_status,
            changed_by_user_id=entry.changed_by_user_id,
            changed_by_name=operator_name or "Usuario desconocido",
            created_at=entry.created_at,
        ))

    return history


@router.get("/api/order-statuses", response_model=list[OrderStatusResponse])
async def list_order_statuses(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[OrderStatus]:
    result = await db.execute(select(OrderStatus))
    return list(result.scalars().all())
