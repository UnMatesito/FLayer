import logging
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.filament import Filament
from backend.models.product import FixedProduct
from backend.models.product_stock_movement import ProductStockMovement
from backend.models.stock_movement import StockMovement
from backend.models.supply import Supply

logger = logging.getLogger(__name__)


async def _get_owned_item(
    db: AsyncSession,
    model: type,
    item_id: UUID,
    user_id: UUID,
    label: str,
):
    result = await db.execute(
        select(model).where(model.id == item_id, model.user_id == user_id)
    )
    item = result.scalar_one_or_none()
    if item is None:
        raise ValueError(f"{label} {item_id} not found")
    return item


def _warn_oversell(
    kind: str,
    item_id: UUID,
    order_id: UUID,
    required: float,
    available: float,
) -> None:
    logger.warning(
        "Stock went negative for %s %s (order %s): "
        "required %.2f, available %.2f — oversell",
        kind, item_id, order_id, required, available,
    )


class StockService:
    async def deduct_filament(
        self,
        db: AsyncSession,
        order_id: UUID,
        filament_id: UUID,
        grams: float | Decimal,
        user_id: UUID,
    ) -> None:
        filament = await _get_owned_item(db, Filament, filament_id, user_id, "Filament")

        available = float(filament.weight_grams)
        consumed_grams = float(grams)
        new_weight = available - consumed_grams
        filament.weight_grams = new_weight
        await db.flush()

        db.add(
            StockMovement(
                user_id=user_id,
                filament_id=filament_id,
                movement_type="consumption",
                quantity_grams=-consumed_grams,
                order_id=order_id,
                created_by_user_id=user_id,
            )
        )
        await db.flush()

        if new_weight < 0:
            _warn_oversell("filament", filament_id, order_id, consumed_grams, available)

    async def deduct_product(
        self,
        db: AsyncSession,
        order_id: UUID,
        product_id: UUID,
        quantity: float,
        user_id: UUID,
    ) -> None:
        product = await _get_owned_item(db, FixedProduct, product_id, user_id, "Product")

        available = float(product.stock_quantity)
        new_stock = available - quantity
        product.stock_quantity = new_stock
        await db.flush()

        db.add(
            ProductStockMovement(
                user_id=user_id,
                product_id=product_id,
                movement_type="consumption",
                quantity=-quantity,
                order_id=order_id,
                created_by_user_id=user_id,
            )
        )
        await db.flush()

        if new_stock < 0:
            _warn_oversell("product", product_id, order_id, quantity, available)

    async def reverse_filament(
        self,
        db: AsyncSession,
        order_id: UUID,
        user_id: UUID,
    ) -> None:
        result = await db.execute(
            select(StockMovement).where(
                StockMovement.order_id == order_id,
                StockMovement.movement_type == "consumption",
                StockMovement.filament_id.is_not(None),
            )
        )

        for movement in result.scalars().all():
            filament_result = await db.execute(
                select(Filament).where(
                    Filament.id == movement.filament_id,
                    Filament.user_id == user_id,
                )
            )
            filament = filament_result.scalar_one_or_none()
            if filament is None:
                continue

            reversed_grams = abs(float(movement.quantity_grams or 0))
            filament.weight_grams = float(filament.weight_grams) + reversed_grams
            await db.flush()

            db.add(
                StockMovement(
                    user_id=user_id,
                    filament_id=movement.filament_id,
                    movement_type="reversal",
                    quantity_grams=reversed_grams,
                    order_id=order_id,
                    created_by_user_id=user_id,
                )
            )
            await db.flush()

    async def reverse_product(
        self,
        db: AsyncSession,
        order_id: UUID,
        user_id: UUID,
    ) -> None:
        result = await db.execute(
            select(ProductStockMovement).where(
                ProductStockMovement.order_id == order_id,
                ProductStockMovement.movement_type == "consumption",
            )
        )

        for movement in result.scalars().all():
            product_result = await db.execute(
                select(FixedProduct).where(
                    FixedProduct.id == movement.product_id,
                    FixedProduct.user_id == user_id,
                )
            )
            product = product_result.scalar_one_or_none()
            if product is None:
                continue

            reversed_quantity = abs(float(movement.quantity))
            product.stock_quantity = float(product.stock_quantity) + reversed_quantity
            await db.flush()

            db.add(
                ProductStockMovement(
                    user_id=user_id,
                    product_id=movement.product_id,
                    movement_type="reversal",
                    quantity=reversed_quantity,
                    order_id=order_id,
                    created_by_user_id=user_id,
                )
            )
            await db.flush()

    async def adjust_filament(
        self,
        db: AsyncSession,
        filament_id: UUID,
        delta_grams: float,
        user_id: UUID,
        notes: str | None = None,
    ) -> tuple[float, UUID]:
        filament = await _get_owned_item(db, Filament, filament_id, user_id, "Filament")

        filament.weight_grams = float(filament.weight_grams) + delta_grams
        await db.flush()

        movement = StockMovement(
            user_id=user_id,
            filament_id=filament_id,
            movement_type="adjustment",
            quantity_grams=delta_grams,
            created_by_user_id=user_id,
            notes=notes,
        )
        db.add(movement)
        await db.flush()

        return float(filament.weight_grams), movement.id

    async def adjust_supply(
        self,
        db: AsyncSession,
        supply_id: UUID,
        delta: float,
        user_id: UUID,
        notes: str | None = None,
    ) -> tuple[float, UUID]:
        supply = await _get_owned_item(db, Supply, supply_id, user_id, "Supply")

        new_quantity = float(supply.quantity) + delta
        if new_quantity < 0:
            raise ValueError("Stock cannot be negative")

        supply.quantity = new_quantity
        await db.flush()

        movement = StockMovement(
            user_id=user_id,
            supply_id=supply_id,
            movement_type="adjustment",
            quantity=delta,
            unit=supply.unit,
            created_by_user_id=user_id,
            notes=notes,
        )
        db.add(movement)
        await db.flush()

        return float(supply.quantity), movement.id

    async def adjust_product(
        self,
        db: AsyncSession,
        product_id: UUID,
        delta_quantity: float,
        user_id: UUID,
        notes: str | None = None,
    ) -> tuple[float, UUID]:
        product = await _get_owned_item(db, FixedProduct, product_id, user_id, "Product")

        product.stock_quantity = float(product.stock_quantity) + delta_quantity
        await db.flush()

        movement = ProductStockMovement(
            user_id=user_id,
            product_id=product_id,
            movement_type="adjustment",
            quantity=delta_quantity,
            created_by_user_id=user_id,
            notes=notes,
        )
        db.add(movement)
        await db.flush()

        return float(product.stock_quantity), movement.id


stock_service = StockService()
