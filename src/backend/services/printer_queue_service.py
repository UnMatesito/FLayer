from datetime import datetime, timezone
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.customer import Customer
from backend.models.order import Order
from backend.models.order_status import OrderStatuses
from backend.models.printer import Printer
from backend.models.printer_queue import PrinterQueueItem
from backend.schemas.printer_queue import (
    EligibleOrderResponse,
    PrinterQueueBoardResponse,
    PrinterQueueResponse,
    QueueItemResponse,
)
from backend.services.email_service import email_service


class PrinterQueueService:
    async def build_board(self, db: AsyncSession, user_id: UUID) -> PrinterQueueBoardResponse:
        printer_result = await db.execute(
            select(Printer)
            .where(Printer.user_id == user_id, Printer.is_active == True)  # noqa: E712
            .order_by(Printer.name.asc())
        )
        printers = list(printer_result.scalars().all())

        item_result = await db.execute(
            select(PrinterQueueItem, Order, Customer)
            .outerjoin(Order, PrinterQueueItem.order_id == Order.id)
            .outerjoin(Customer, Order.customer_id == Customer.id)
            .where(
                PrinterQueueItem.user_id == user_id,
                PrinterQueueItem.status == "queued",
            )
            .order_by(PrinterQueueItem.created_at.asc(), PrinterQueueItem.id.asc())
        )
        items_by_printer: dict[UUID, list[QueueItemResponse]] = {p.id: [] for p in printers}
        for item, order, customer in item_result.all():
            if item.printer_id not in items_by_printer:
                continue
            items_by_printer[item.printer_id].append(self._item_response(item, order, customer))

        return PrinterQueueBoardResponse(
            printers=[
                PrinterQueueResponse(
                    printer=printer,
                    items=items_by_printer[printer.id],
                )
                for printer in printers
            ]
        )

    async def list_eligible_orders(self, db: AsyncSession, user_id: UUID) -> list[EligibleOrderResponse]:
        queued_order_ids = select(PrinterQueueItem.order_id).where(
            PrinterQueueItem.user_id == user_id,
            PrinterQueueItem.status == "queued",
            PrinterQueueItem.order_id.is_not(None),
        )
        result = await db.execute(
            select(Order, Customer)
            .join(Customer, Order.customer_id == Customer.id)
            .where(
                Order.user_id == user_id,
                Order.status == OrderStatuses.PRINTING,
                Order.id.not_in(queued_order_ids),
            )
            .order_by(Order.updated_at.asc(), Order.created_at.asc())
        )
        return [
            EligibleOrderResponse(
                id=order.id,
                short_id=str(order.id)[:8],
                customer_name=customer.name,
                description=order.description,
                updated_at=order.updated_at,
            )
            for order, customer in result.all()
        ]

    async def create_item(
        self,
        db: AsyncSession,
        user_id: UUID,
        printer_id: UUID,
        order_id: UUID | None = None,
        title: str | None = None,
        notes: str | None = None,
    ) -> QueueItemResponse:
        await self._get_active_printer(db, user_id, printer_id)

        order = None
        customer = None
        source = "manual"
        item_title = title
        if order_id is not None:
            source = "order"
            order, customer = await self._get_printing_order(db, user_id, order_id)
            existing = await db.execute(
                select(PrinterQueueItem.id).where(
                    PrinterQueueItem.order_id == order_id,
                    PrinterQueueItem.status == "queued",
                )
            )
            if existing.scalar_one_or_none() is not None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Order is already queued",
                )
            item_title = title or f"Pedido #{str(order.id)[:8]}"

        item = PrinterQueueItem(
            user_id=user_id,
            printer_id=printer_id,
            order_id=order_id,
            source=source,
            title=item_title,
            notes=notes,
        )
        db.add(item)
        await db.commit()
        await db.refresh(item)
        return self._item_response(item, order, customer)

    async def move_item(
        self,
        db: AsyncSession,
        user_id: UUID,
        item_id: UUID,
        printer_id: UUID,
    ) -> QueueItemResponse:
        await self._get_active_printer(db, user_id, printer_id)
        item = await self._get_active_item(db, user_id, item_id)
        item.printer_id = printer_id
        await db.commit()
        await db.refresh(item)
        order, customer = await self._get_order_and_customer_for_item(db, item)
        return self._item_response(item, order, customer)

    async def update_item_status(
        self,
        db: AsyncSession,
        user_id: UUID,
        item_id: UUID,
        new_status: str,
    ) -> QueueItemResponse:
        item = await self._get_active_item(db, user_id, item_id)
        order, customer = await self._get_order_and_customer_for_item(db, item)
        if new_status == "done" and order is not None and order.status == OrderStatuses.PRINTING:
            order.status = OrderStatuses.READY
        await self._close_item(db, item, new_status)
        await db.commit()
        await db.refresh(item)
        if new_status == "done" and order is not None and customer is not None:
            await email_service.send_order_status_change(order, OrderStatuses.READY, customer.email)
        return self._item_response(item, order, customer)

    async def queue_order_for_printing(
        self,
        db: AsyncSession,
        user_id: UUID,
        printer_id: UUID,
        order: Order,
    ) -> None:
        await self._get_active_printer(db, user_id, printer_id)
        if order.status != OrderStatuses.PRINTING:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Only printing orders can be queued",
            )
        existing = await db.execute(
            select(PrinterQueueItem.id).where(
                PrinterQueueItem.order_id == order.id,
                PrinterQueueItem.status == "queued",
            )
        )
        if existing.scalar_one_or_none() is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Order is already queued",
            )
        db.add(
            PrinterQueueItem(
                user_id=user_id,
                printer_id=printer_id,
                order_id=order.id,
                source="order",
                title=f"Pedido #{str(order.id)[:8]}",
            )
        )
        await db.flush()

    async def close_for_order_status(
        self,
        db: AsyncSession,
        user_id: UUID,
        order_id: UUID,
        new_order_status: str,
    ) -> None:
        if new_order_status == OrderStatuses.PRINTING:
            return
        queue_status = "cancelled" if new_order_status == OrderStatuses.CANCELLED else "done"
        result = await db.execute(
            select(PrinterQueueItem).where(
                PrinterQueueItem.user_id == user_id,
                PrinterQueueItem.order_id == order_id,
                PrinterQueueItem.status == "queued",
            )
        )
        item = result.scalar_one_or_none()
        if item is not None:
            await self._close_item(db, item, queue_status)

    async def _get_active_printer(self, db: AsyncSession, user_id: UUID, printer_id: UUID) -> Printer:
        result = await db.execute(
            select(Printer).where(
                Printer.id == printer_id,
                Printer.user_id == user_id,
                Printer.is_active == True,  # noqa: E712
            )
        )
        printer = result.scalar_one_or_none()
        if printer is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Printer not found")
        return printer

    async def _get_printing_order(
        self,
        db: AsyncSession,
        user_id: UUID,
        order_id: UUID,
    ) -> tuple[Order, Customer]:
        result = await db.execute(
            select(Order, Customer)
            .join(Customer, Order.customer_id == Customer.id)
            .where(Order.id == order_id, Order.user_id == user_id)
        )
        row = result.one_or_none()
        if row is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
        order, customer = row
        if order.status != OrderStatuses.PRINTING:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Only printing orders can be queued",
            )
        return order, customer

    async def _get_active_item(self, db: AsyncSession, user_id: UUID, item_id: UUID) -> PrinterQueueItem:
        result = await db.execute(
            select(PrinterQueueItem).where(
                PrinterQueueItem.id == item_id,
                PrinterQueueItem.user_id == user_id,
                PrinterQueueItem.status == "queued",
            )
        )
        item = result.scalar_one_or_none()
        if item is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Queue item not found")
        return item

    async def _get_order_and_customer_for_item(
        self,
        db: AsyncSession,
        item: PrinterQueueItem,
    ) -> tuple[Order | None, Customer | None]:
        if item.order_id is None:
            return None, None
        result = await db.execute(
            select(Order, Customer)
            .join(Customer, Order.customer_id == Customer.id)
            .where(Order.id == item.order_id)
        )
        row = result.one_or_none()
        if row is None:
            return None, None
        return row

    async def _close_item(self, db: AsyncSession, item: PrinterQueueItem, new_status: str) -> None:
        item.status = new_status
        item.completed_at = datetime.now(timezone.utc)
        await db.flush()

    def _item_response(
        self,
        item: PrinterQueueItem,
        order: Order | None,
        customer: Customer | None,
    ) -> QueueItemResponse:
        return QueueItemResponse(
            id=item.id,
            printer_id=item.printer_id,
            source=item.source,
            order_id=item.order_id,
            title=item.title or (f"Pedido #{str(item.order_id)[:8]}" if item.order_id else "Trabajo manual"),
            customer_name=customer.name if customer else None,
            order_description=order.description if order else None,
            notes=item.notes,
            status=item.status,
            created_at=item.created_at,
            updated_at=item.updated_at,
        )


printer_queue_service = PrinterQueueService()
