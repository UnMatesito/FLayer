import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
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
from backend.schemas.order import OrderDetailResponse
from backend.schemas.order_status import (
    OrderStatusHistoryEntry,
    OrderStatusResponse,
    StatusUpdateRequest,
    StatusUpdateResponse,
    VALID_TRANSITIONS,
)
from backend.services.budget_service import compute_budget_breakdown
from backend.services.email_service import email_service
from backend.services.printer_queue_service import printer_queue_service
from backend.services.stock_service import stock_service

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/api/orders/{order_id}", response_model=OrderDetailResponse)
async def get_order_detail(
    order_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Order:
    result = await db.execute(
        select(Order).where(Order.id == order_id, Order.user_id == current_user.id)
    )
    order = result.scalar_one_or_none()
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")

    result = await db.execute(
        select(Customer).where(Customer.id == order.customer_id)
    )
    customer = result.scalar_one_or_none()

    order.customer_name = customer.name if customer else ""
    order.customer_email = customer.email if customer else ""
    return order


@router.patch("/api/orders/{order_id}/status", response_model=StatusUpdateResponse)
async def update_order_status(
    order_id: UUID,
    body: StatusUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Order:
    result = await db.execute(
        select(Order).where(Order.id == order_id, Order.user_id == current_user.id)
    )
    order = result.scalar_one_or_none()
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
    history_entry = OrderStatusHistory(
        order_id=order_id,
        from_status=current_status,
        to_status=new_status,
        changed_by_user_id=current_user.id,
    )
    db.add(history_entry)

    order.status = new_status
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
