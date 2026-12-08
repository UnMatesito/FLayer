from datetime import date
from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.deps import get_current_user
from backend.api.public_store import resolve_user_id_from_token as _resolve_user_id_from_token
from backend.database import get_db
from backend.models.budget import Budget
from backend.models.customer import Customer
from backend.models.order import Order
from backend.models.order_status import OrderStatuses
from backend.models.product import FixedProduct
from backend.models.user import User
from backend.schemas.order import (
    DeliveryCostUpdate,
    OrderCreate,
    OrderResponse,
    PublicOrderCreate,
)
from backend.services.email_service import email_service
from backend.services.order_attachment_service import attachment_service

router = APIRouter()


async def _validate_line_items(
    db: AsyncSession,
    line_items_data: list[dict],
    user_id: UUID | None,
    user_filter: bool = False,
) -> tuple[float, list[dict]]:
    calculated = 0.0
    for item in line_items_data:
        query = select(FixedProduct).where(
            FixedProduct.id == UUID(item["product_id"]),
            FixedProduct.is_active.is_(True),
        )
        if user_filter and user_id is not None:
            query = query.where(FixedProduct.user_id == user_id)
        result = await db.execute(query)
        product = result.scalar_one_or_none()
        if product is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Product '{item['name']}' not found or inactive",
            )
        if float(product.stock_quantity) < item["quantity"]:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Insufficient stock for product '{product.name}'",
            )
        item["unit_price"] = float(product.price)
        calculated += float(product.price) * item["quantity"]
    return calculated, line_items_data


async def _resolve_fixed_product_price(
    db: AsyncSession,
    fixed_product_id: UUID,
    user_id: UUID | None = None,
    user_filter: bool = False,
) -> float:
    query = select(FixedProduct).where(
        FixedProduct.id == fixed_product_id,
        FixedProduct.is_active.is_(True),
    )
    if user_filter and user_id is not None:
        query = query.where(FixedProduct.user_id == user_id)
    result = await db.execute(query)
    product = result.scalar_one_or_none()
    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Fixed product not found or inactive",
        )
    if float(product.stock_quantity) < 1:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Product '{product.name}' is out of stock",
        )
    return float(product.price)


async def _get_or_create_customer(
    db: AsyncSession,
    user_id: UUID,
    name: str,
    email: str,
    phone: str | None,
) -> Customer:
    result = await db.execute(
        select(Customer).where(Customer.user_id == user_id, Customer.email == email)
    )
    customer = result.scalar_one_or_none()
    if customer is None:
        customer = Customer(
            user_id=user_id,
            name=name,
            email=email,
            phone=phone,
        )
        db.add(customer)
        await db.flush()
    return customer


async def _create_order_record(
    db: AsyncSession,
    user_id: UUID,
    customer_id: UUID,
    work_type: str,
    description: str,
    files_data: list[dict] | None,
    status: str,
    client_notified: bool,
    fixed_product_id: UUID | None,
    line_items_data: list[dict] | None,
    total: float | None,
    order_category: str,
    needs_3d_printing: bool,
    needs_3d_modelling: bool,
    dimensions: str | None,
    type_of_delivery: str,
    model_links: list[str],
    needed_by_date: date | None = None,
    referral_source: str | None = None,
) -> Order:
    order = Order(
        user_id=user_id,
        customer_id=customer_id,
        work_type=work_type,
        description=description,
        files=files_data,
        status=status,
        client_notified=client_notified,
        fixed_product_id=fixed_product_id,
        line_items=line_items_data,
        total=total,
        order_category=order_category,
        needs_3d_printing=needs_3d_printing,
        needs_3d_modelling=needs_3d_modelling,
        dimensions=dimensions,
        type_of_delivery=type_of_delivery,
        model_links=model_links,
        needed_by_date=needed_by_date,
        referral_source=referral_source,
    )
    db.add(order)
    await db.flush()
    if files_data:
        from backend.services.order_retention_service import assert_managed_keys_assignable

        try:
            await assert_managed_keys_assignable(db, order.id, files_data)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
    await db.commit()
    await db.refresh(order)
    return order


async def _resolve_line_items_and_total(
    db: AsyncSession,
    line_items_data: list[dict] | None,
    fixed_product_id: UUID | None,
    body_total: float | None,
    user_id: UUID | None = None,
    user_filter: bool = False,
) -> tuple[list[dict] | None, float | None]:
    total = body_total
    if line_items_data:
        calculated_total, line_items_data = await _validate_line_items(
            db, line_items_data, user_id=user_id, user_filter=user_filter
        )
        total = calculated_total
    elif fixed_product_id:
        price = await _resolve_fixed_product_price(
            db, fixed_product_id, user_id=user_id, user_filter=user_filter
        )
        if total is None:
            total = price

    return line_items_data, total


@router.post("/api/public/orders", response_model=OrderResponse, status_code=201)
async def create_public_order(
    body: PublicOrderCreate,
    db: AsyncSession = Depends(get_db),
) -> Order:
    order, customer, user = await _create_public_order(body, db, [])
    if not body.skip_client_notification:
        await email_service.send_order_received(order, customer.email, user, customer.name)
    return order


async def _create_public_order(
    body: PublicOrderCreate,
    db: AsyncSession,
    stored_attachments: list[dict],
) -> tuple[Order, Customer, User]:
    if not body.work_type:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="work_type is required",
        )

    user_id = await _resolve_user_id_from_token(body.token, db)

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invalid store token",
        )

    customer = await _get_or_create_customer(
        db, user_id, body.customer.name, body.customer.email, body.customer.phone
    )

    files_data = [f.model_dump() for f in body.files] if body.files else []
    files_data.extend(stored_attachments)
    line_items_data = [item.model_dump() for item in body.line_items] if body.line_items else None

    line_items_data, total = await _resolve_line_items_and_total(
        db, line_items_data, body.fixed_product_id, body.total
    )

    order = await _create_order_record(
        db=db,
        user_id=user_id,
        customer_id=customer.id,
        work_type=body.work_type,
        description=body.description,
        files_data=files_data or None,
        status=OrderStatuses.NEW,
        client_notified=not body.skip_client_notification,
        fixed_product_id=body.fixed_product_id,
        line_items_data=line_items_data,
        total=total,
        order_category=body.order_category,
        needs_3d_printing=body.needs_3d_printing,
        needs_3d_modelling=body.needs_3d_modelling,
        dimensions=body.dimensions,
        type_of_delivery=body.type_of_delivery,
        model_links=body.model_links,
        needed_by_date=body.needed_by_date,
        referral_source=body.referral_source,
    )

    return order, customer, user


@router.post("/api/public/orders/with-attachments", response_model=OrderResponse, status_code=201)
async def create_public_order_with_attachments(
    order: str = Form(...),
    model_files: list[UploadFile] = File(default=[]),
    reference_images: list[UploadFile] = File(default=[]),
    db: AsyncSession = Depends(get_db),
) -> Order:
    try:
        body = PublicOrderCreate.model_validate_json(order)
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.errors(include_context=False)) from exc
    await _resolve_user_id_from_token(body.token, db)
    if body.order_category != "print" and (model_files or reference_images):
        raise HTTPException(status_code=422, detail="Los productos no aceptan archivos adjuntos")
    staged = await attachment_service.store(model_files, reference_images)
    try:
        created, customer, user = await _create_public_order(body, db, staged)
    except Exception:
        attachment_service.delete(staged)
        await db.rollback()
        raise
    if not body.skip_client_notification:
        await email_service.send_order_received(created, customer.email, user, customer.name)
    return created


@router.get("/api/orders/{order_id}/attachments/{index}")
async def download_order_attachment(
    order_id: UUID,
    index: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> FileResponse:
    result = await db.execute(
        select(Order).where(Order.id == order_id, Order.user_id == current_user.id)
    )
    order = result.scalar_one_or_none()
    if order is None or index < 0 or index >= len(order.files or []):
        raise HTTPException(status_code=404, detail="Attachment not found")
    entry = (order.files or [])[index]
    key = entry.get("storage_key")
    if not key:
        raise HTTPException(status_code=404, detail="Attachment not found")
    path = attachment_service.safe_path(key)
    if path is None or not path.is_file():
        raise HTTPException(status_code=404, detail="Attachment not found")
    return FileResponse(
        path, filename=Path(entry.get("filename") or "attachment").name,
        media_type="application/octet-stream",
        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store"},
    )


@router.post("/api/orders", response_model=OrderResponse, status_code=201)
async def create_internal_order(
    body: OrderCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Order:
    if body.status == OrderStatuses.CLOSED:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Un pedido nuevo no puede empezar cerrado.",
        )
    customer = await _get_or_create_customer(
        db, current_user.id, body.customer.name, body.customer.email, body.customer.phone
    )

    files_data = [f.model_dump() for f in body.files] if body.files else None
    line_items_data = [item.model_dump() for item in body.line_items] if body.line_items else None

    line_items_data, total = await _resolve_line_items_and_total(
        db, line_items_data, body.fixed_product_id, body.total,
        user_id=current_user.id, user_filter=True,
    )

    order = await _create_order_record(
        db=db,
        user_id=current_user.id,
        customer_id=customer.id,
        work_type=body.work_type,
        description=body.description,
        files_data=files_data,
        status=body.status or OrderStatuses.NEW,
        client_notified=not body.skip_client_notification,
        fixed_product_id=body.fixed_product_id,
        line_items_data=line_items_data,
        total=total,
        order_category=body.order_category,
        needs_3d_printing=body.needs_3d_printing,
        needs_3d_modelling=body.needs_3d_modelling,
        dimensions=body.dimensions,
        type_of_delivery=body.type_of_delivery,
        model_links=body.model_links,
        needed_by_date=body.needed_by_date,
        referral_source=body.referral_source,
    )

    if not body.skip_client_notification:
        await email_service.send_order_received(order, customer.email, current_user, customer.name)

    return order


@router.get("/api/orders", response_model=list[OrderResponse])
async def list_orders(
    status_filter: str | None = Query(None, alias="status"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[Order]:
    query = select(Order).where(Order.user_id == current_user.id)

    if status_filter == "active":
        query = query.where(Order.status == OrderStatuses.NEW)

    query = query.order_by(Order.created_at.desc())

    result = await db.execute(query)
    orders = result.scalars().all()

    for order in orders:
        cust_result = await db.execute(
            select(Customer).where(Customer.id == order.customer_id)
        )
        customer = cust_result.scalar_one_or_none()
        order.customer_name = customer.name if customer else None

        budget_result = await db.execute(
            select(Budget.id).where(Budget.order_id == order.id).limit(1)
        )
        order.has_budget = budget_result.scalar_one_or_none() is not None

    return list(orders)


@router.patch("/api/orders/{order_id}/delivery-cost", response_model=OrderResponse)
async def update_delivery_cost(
    order_id: UUID,
    body: DeliveryCostUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Order:
    result = await db.execute(
        select(Order).where(Order.id == order_id, Order.user_id == current_user.id)
    )
    order = result.scalar_one_or_none()
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")

    if order.type_of_delivery != "Delivery":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Delivery cost can only be set for orders with type_of_delivery 'Delivery'",
        )

    order.delivery_embalaje = body.embalaje
    order.delivery_precio_envio = body.precio_envio
    await db.commit()
    await db.refresh(order)

    cust_result = await db.execute(
        select(Customer).where(Customer.id == order.customer_id)
    )
    customer = cust_result.scalar_one_or_none()
    order.customer_name = customer.name if customer else None

    budget_result = await db.execute(
        select(Budget.id).where(Budget.order_id == order.id).limit(1)
    )
    order.has_budget = budget_result.scalar_one_or_none() is not None

    return order
