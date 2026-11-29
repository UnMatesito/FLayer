"""Read-only report aggregation for the analytics/reporting feature.

Every value is computed at request time from existing rows. This module never
writes to the database and never persists a derived value.
"""

import calendar
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.budget import Budget
from backend.models.budget_parameters import BudgetParameters
from backend.models.customer import Customer
from backend.models.filament import Filament
from backend.models.order import Order
from backend.models.order_status import OrderStatuses
from backend.models.order_status_history import OrderStatusHistory
from backend.schemas.order import REFERRAL_LABELS
from backend.models.product import FixedProduct
from backend.models.stock_movement import StockMovement
from backend.services.budget_service import (
    CURRENCY_DEFAULTS,
    calculate_breakdown,
    resolve_machine_params,
)

CATEGORY_ORDER = ("print", "product")


def _window_bounds(date_from: date, date_to: date) -> tuple[datetime, datetime]:
    start = datetime.combine(date_from, time.min)
    end = datetime.combine(date_to + timedelta(days=1), time.min)
    return start, end


def _money(value: Decimal | float | int) -> float:
    return float(round(value, 2))


def previous_window(date_from: date, date_to: date) -> tuple[date, date]:
    """Previous inclusive window, independent of granularity (R23)."""
    last_day = calendar.monthrange(date_from.year, date_from.month)[1]
    is_whole_month = (
        date_from.day == 1
        and date_to.year == date_from.year
        and date_to.month == date_from.month
        and date_to.day == last_day
    )
    previous_end = date_from - timedelta(days=1)
    if is_whole_month:
        previous_start = previous_end.replace(day=1)
    else:
        previous_start = previous_end - timedelta(days=(date_to - date_from).days)
    return previous_start, previous_end


def growth_pct(current: float, previous: float) -> float | None:
    """Percentage change, `None` when there is no comparable baseline (R25)."""
    if previous == 0:
        return None
    return float(round((current - previous) / previous * 100, 1))


def _latest_budget_full_subquery(user_id: UUID):
    return (
        select(
            Budget.order_id,
            Budget.final_price,
            Budget.currency,
            Budget.filament_items,
            Budget.manual_filament_cost,
            Budget.manual_price,
            Budget.hours,
            Budget.minutes,
            Budget.extra_costs,
            Budget.assembly_cost,
            Budget.sanding_cost,
            Budget.painting_cost,
            Budget.margin_type,
            Budget.margin_multiplier,
            Budget.error_margin_percent,
            Budget.electricity_price_kwh,
            Budget.power_watts,
            Budget.lifespan_hours,
            Budget.spare_parts_cost,
        )
        .where(Budget.user_id == user_id)
        .distinct(Budget.order_id)
        .order_by(Budget.order_id, Budget.version.desc())
        .subquery()
    )


class ReportsService:
    """Tenant-scoped, batched analytics over existing tables (no writes)."""

    async def build_series(
        self,
        db: AsyncSession,
        user_id: UUID,
        date_from: date,
        date_to: date,
        granularity: str,
    ) -> list[dict]:
        start, end = _window_bounds(date_from, date_to)
        lb = (
            select(Budget.order_id, Budget.final_price)
            .where(Budget.user_id == user_id)
            .distinct(Budget.order_id)
            .order_by(Budget.order_id, Budget.version.desc())
            .subquery()
        )
        bucket = func.date_trunc(granularity, Order.created_at)
        stmt = (
            select(
                bucket.label("bucket"),
                func.count(Order.id).label("orders"),
                func.coalesce(
                    func.sum(func.coalesce(lb.c.final_price, Order.total, 0.0)),
                    0.0,
                ).label("revenue"),
            )
            .outerjoin(lb, lb.c.order_id == Order.id)
            .where(
                Order.user_id == user_id,
                Order.status != OrderStatuses.CANCELLED,
                Order.created_at >= start,
                Order.created_at < end,
            )
            .group_by(bucket)
            .order_by(bucket)
        )
        rows = (await db.execute(stmt)).all()

        if granularity == "month":
            keyed = {
                row.bucket.date().replace(day=1): (row.orders, float(row.revenue))
                for row in rows
            }
            cursor = date_from.replace(day=1)
            last = date_to.replace(day=1)
            series: list[dict] = []
            while cursor <= last:
                orders, revenue = keyed.get(cursor, (0, 0.0))
                series.append(
                    {
                        "date": cursor.strftime("%Y-%m"),
                        "orders": orders,
                        "revenue": _money(revenue),
                    }
                )
                cursor = (
                    cursor.replace(year=cursor.year + 1, month=1)
                    if cursor.month == 12
                    else cursor.replace(month=cursor.month + 1)
                )
            return series

        keyed_day = {row.bucket.date(): (row.orders, float(row.revenue)) for row in rows}
        series = []
        cursor = date_from
        while cursor <= date_to:
            orders, revenue = keyed_day.get(cursor, (0, 0.0))
            series.append(
                {
                    "date": cursor.isoformat(),
                    "orders": orders,
                    "revenue": _money(revenue),
                }
            )
            cursor += timedelta(days=1)
        return series

    async def _top_products(
        self,
        db: AsyncSession,
        user_id: UUID,
        start: datetime,
        end: datetime,
    ) -> list[dict]:
        stmt = select(Order.line_items, Order.fixed_product_id).where(
            Order.user_id == user_id,
            Order.status != OrderStatuses.CANCELLED,
            Order.created_at >= start,
            Order.created_at < end,
        )
        rows = (await db.execute(stmt)).all()

        fixed_ids = {
            row.fixed_product_id
            for row in rows
            if not row.line_items and row.fixed_product_id is not None
        }
        fixed_products: dict[UUID, FixedProduct] = {}
        if fixed_ids:
            product_rows = (
                await db.execute(
                    select(FixedProduct).where(FixedProduct.id.in_(fixed_ids))
                )
            ).scalars().all()
            fixed_products = {product.id: product for product in product_rows}

        aggregate: dict[str, dict] = {}

        def add(product_id: str | None, name: str, quantity: int, revenue: float) -> None:
            key = product_id or name
            entry = aggregate.setdefault(
                key,
                {"product_id": product_id, "name": name, "quantity": 0, "revenue": 0.0},
            )
            entry["quantity"] += quantity
            entry["revenue"] += revenue

        for row in rows:
            if row.line_items:
                for item in row.line_items:
                    quantity = int(item.get("quantity") or 0)
                    if quantity <= 0:
                        continue
                    add(
                        str(item.get("product_id")) if item.get("product_id") else None,
                        item.get("name") or "Producto",
                        quantity,
                        float(item.get("unit_price") or 0) * quantity,
                    )
            elif row.fixed_product_id is not None:
                product = fixed_products.get(row.fixed_product_id)
                add(
                    str(row.fixed_product_id),
                    product.name if product else "Producto",
                    1,
                    float(product.price) if product else 0.0,
                )

        return sorted(
            aggregate.values(),
            key=lambda item: (item["revenue"], item["quantity"]),
            reverse=True,
        )[:5]

    async def _delivered_stats(
        self,
        db: AsyncSession,
        user_id: UUID,
        start: datetime,
        end: datetime,
    ) -> tuple[int, float]:
        delivered_at = func.min(OrderStatusHistory.created_at).label("delivered_at")
        stmt = (
            select(Order.id, Order.created_at, delivered_at)
            .join(Order, Order.id == OrderStatusHistory.order_id)
            .where(
                Order.user_id == user_id,
                OrderStatusHistory.to_status == OrderStatuses.DELIVERED,
                OrderStatusHistory.created_at >= start,
                OrderStatusHistory.created_at < end,
            )
            .group_by(Order.id, Order.created_at)
        )
        rows = (await db.execute(stmt)).all()
        if not rows:
            return 0, 0.0
        cycles = [
            (row.delivered_at - row.created_at).total_seconds() / 86400
            for row in rows
        ]
        return len(rows), float(round(sum(cycles) / len(cycles), 1))

    async def _load_parameters(self, db: AsyncSession, user_id: UUID) -> dict[str, Decimal]:
        rows = (
            await db.execute(
                select(BudgetParameters).where(BudgetParameters.user_id == user_id)
            )
        ).scalars().all()
        return {
            row.currency: Decimal(str(row.electricity_price_kwh))
            for row in rows
        }

    def _cost_before_margin(
        self,
        row,
        parameters: dict[str, Decimal],
    ) -> Decimal:
        currency = row.currency
        if row.electricity_price_kwh is not None:
            electricity = Decimal(str(row.electricity_price_kwh))
        elif currency in parameters:
            electricity = parameters[currency]
        else:
            electricity = CURRENCY_DEFAULTS.get(
                currency, CURRENCY_DEFAULTS["ARS"]
            ).electricity_price_kwh

        if row.power_watts is not None:
            machine = {
                "power_watts": Decimal(str(row.power_watts)),
                "lifespan_hours": Decimal(str(row.lifespan_hours)),
                "spare_parts_cost": Decimal(str(row.spare_parts_cost)),
            }
        else:
            machine = resolve_machine_params(None, currency)

        breakdown = calculate_breakdown(
            filament_items=list(row.filament_items or []),
            manual_filament_cost=(
                Decimal(str(row.manual_filament_cost))
                if row.manual_filament_cost is not None
                else None
            ),
            hours=row.hours,
            minutes=row.minutes,
            extra_costs=Decimal(str(row.extra_costs)),
            assembly_cost=Decimal(str(row.assembly_cost)),
            sanding_cost=Decimal(str(row.sanding_cost)),
            painting_cost=Decimal(str(row.painting_cost)),
            margin_type=row.margin_type,
            margin_multiplier=Decimal(str(row.margin_multiplier)),
            manual_price=(
                Decimal(str(row.manual_price))
                if row.manual_price is not None
                else None
            ),
            currency=currency,
            electricity_price_kwh=electricity,
            error_margin_percent=Decimal(str(row.error_margin_percent)),
            power_watts=machine["power_watts"],
            lifespan_hours=machine["lifespan_hours"],
            spare_parts_cost=machine["spare_parts_cost"],
        )
        return Decimal(str(breakdown["total_before_margin"]))

    async def _financial_window(
        self,
        db: AsyncSession,
        user_id: UUID,
        date_from: date,
        date_to: date,
        parameters: dict[str, Decimal],
        delivered_orders: int,
    ) -> dict:
        start, end = _window_bounds(date_from, date_to)
        lb = _latest_budget_full_subquery(user_id)
        printing = (
            select(
                OrderStatusHistory.order_id,
                func.min(OrderStatusHistory.created_at).label("first_printing"),
            )
            .where(OrderStatusHistory.to_status == OrderStatuses.PRINTING)
            .group_by(OrderStatusHistory.order_id)
            .subquery()
        )
        delivered_exists = (
            select(OrderStatusHistory.id)
            .where(
                OrderStatusHistory.order_id == Order.id,
                OrderStatusHistory.to_status == OrderStatuses.DELIVERED,
            )
            .exists()
        )
        stmt = (
            select(
                Order.id.label("order_id"),
                Order.delivery_precio_envio,
                Order.delivery_embalaje,
                lb.c.final_price,
                lb.c.currency,
                lb.c.filament_items,
                lb.c.manual_filament_cost,
                lb.c.manual_price,
                lb.c.hours,
                lb.c.minutes,
                lb.c.extra_costs,
                lb.c.assembly_cost,
                lb.c.sanding_cost,
                lb.c.painting_cost,
                lb.c.margin_type,
                lb.c.margin_multiplier,
                lb.c.error_margin_percent,
                lb.c.electricity_price_kwh,
                lb.c.power_watts,
                lb.c.lifespan_hours,
                lb.c.spare_parts_cost,
            )
            .join(printing, printing.c.order_id == Order.id)
            .outerjoin(lb, lb.c.order_id == Order.id)
            .where(
                Order.user_id == user_id,
                Order.order_category == "print",
                Order.status != OrderStatuses.CANCELLED,
                printing.c.first_printing >= start,
                printing.c.first_printing < end,
                delivered_exists,
            )
        )
        rows = (await db.execute(stmt)).all()

        revenue = Decimal("0")
        cost = Decimal("0")
        cohort_orders = 0
        unbudgeted = 0

        for row in rows:
            if row.final_price is None:
                unbudgeted += 1
                continue
            cohort_orders += 1
            revenue += Decimal(str(row.final_price)) + Decimal(
                str(row.delivery_precio_envio or 0)
            )
            cost += self._cost_before_margin(row, parameters) + Decimal(
                str(row.delivery_embalaje or 0)
            )

        revenue_value = _money(revenue)
        cost_value = _money(cost)
        gross_profit = _money(revenue_value - cost_value)
        margin_pct = (
            float(round(gross_profit / revenue_value * 100, 1))
            if revenue_value != 0
            else 0.0
        )
        average_ticket = (
            float(round(revenue_value / cohort_orders, 2))
            if cohort_orders
            else 0.0
        )

        return {
            "revenue": revenue_value,
            "cost": cost_value,
            "gross_profit": gross_profit,
            "margin_pct": margin_pct,
            "average_ticket": average_ticket,
            "cohort_orders": cohort_orders,
            "delivered_orders": delivered_orders,
            "unbudgeted_delivered": unbudgeted,
        }

    async def build_overview(
        self,
        db: AsyncSession,
        user_id: UUID,
        date_from: date,
        date_to: date,
        granularity: str,
    ) -> dict:
        start, end = _window_bounds(date_from, date_to)
        lb = (
            select(Budget.order_id, Budget.final_price)
            .where(Budget.user_id == user_id)
            .distinct(Budget.order_id)
            .order_by(Budget.order_id, Budget.version.desc())
            .subquery()
        )

        kpi_stmt = (
            select(
                func.count(Order.id)
                .filter(Order.status != OrderStatuses.CANCELLED)
                .label("orders"),
                func.coalesce(
                    func.sum(func.coalesce(lb.c.final_price, Order.total, 0.0)).filter(
                        Order.status != OrderStatuses.CANCELLED
                    ),
                    0.0,
                ).label("revenue"),
                func.count(Order.id)
                .filter(Order.status == OrderStatuses.CANCELLED)
                .label("cancelled_orders"),
            )
            .outerjoin(lb, lb.c.order_id == Order.id)
            .where(
                Order.user_id == user_id,
                Order.created_at >= start,
                Order.created_at < end,
            )
        )
        kpi_row = (await db.execute(kpi_stmt)).one()
        orders = int(kpi_row.orders)
        cancelled_orders = int(kpi_row.cancelled_orders)
        revenue = _money(float(kpi_row.revenue))
        average_ticket = float(round(revenue / orders, 2)) if orders else 0.0
        denominator = orders + cancelled_orders
        cancellation_rate = (
            float(round(cancelled_orders / denominator * 100, 1))
            if denominator
            else 0.0
        )

        series = await self.build_series(db, user_id, date_from, date_to, granularity)

        category_stmt = (
            select(
                Order.order_category.label("category"),
                func.count(Order.id).label("orders"),
                func.coalesce(
                    func.sum(func.coalesce(lb.c.final_price, Order.total, 0.0)), 0.0
                ).label("revenue"),
            )
            .outerjoin(lb, lb.c.order_id == Order.id)
            .where(
                Order.user_id == user_id,
                Order.status != OrderStatuses.CANCELLED,
                Order.created_at >= start,
                Order.created_at < end,
            )
            .group_by(Order.order_category)
        )
        category_rows = {row.category: row for row in (await db.execute(category_stmt)).all()}
        by_category = [
            {
                "category": category,
                "orders": int(category_rows[category].orders) if category in category_rows else 0,
                "revenue": _money(
                    float(category_rows[category].revenue) if category in category_rows else 0.0
                ),
            }
            for category in CATEGORY_ORDER
        ]

        status_stmt = (
            select(
                Order.status.label("status"),
                func.count(Order.id).label("orders"),
                func.coalesce(
                    func.sum(func.coalesce(lb.c.final_price, Order.total, 0.0)), 0.0
                ).label("revenue"),
            )
            .outerjoin(lb, lb.c.order_id == Order.id)
            .where(
                Order.user_id == user_id,
                Order.status != OrderStatuses.CANCELLED,
                Order.created_at >= start,
                Order.created_at < end,
            )
            .group_by(Order.status)
        )
        status_rows = {row.status: row for row in (await db.execute(status_stmt)).all()}
        by_status = [
            {
                "status": status,
                "orders": int(status_rows[status].orders),
                "revenue": _money(float(status_rows[status].revenue)),
            }
            for status in OrderStatuses
            if status in status_rows
        ]

        referral_stmt = (
            select(Order.referral_source, func.count(Order.id))
            .where(
                Order.user_id == user_id,
                Order.created_at >= start,
                Order.created_at < end,
            )
            .group_by(Order.referral_source)
        )
        referral_counts = dict((await db.execute(referral_stmt)).all())
        referral_total = sum(referral_counts.values())
        referral_sources = [
            {
                "source": source,
                "label": label,
                "orders": int(referral_counts.get(source, 0)),
                "share_pct": round(referral_counts.get(source, 0) / referral_total * 100, 1)
                if referral_total else 0.0,
            }
            for source, label in [*REFERRAL_LABELS.items(), ("missing", "Sin dato")]
        ]
        referral_sources[-1]["orders"] = int(referral_counts.get(None, 0))
        referral_sources[-1]["share_pct"] = (
            round(referral_counts.get(None, 0) / referral_total * 100, 1)
            if referral_total else 0.0
        )

        delivered_orders, average_cycle_days = await self._delivered_stats(
            db, user_id, start, end
        )

        top_stmt = (
            select(
                Customer.id.label("customer_id"),
                Customer.name.label("customer_name"),
                func.count(Order.id).label("orders"),
                func.coalesce(
                    func.sum(func.coalesce(lb.c.final_price, Order.total, 0.0)), 0.0
                ).label("revenue"),
            )
            .join(Order, Order.customer_id == Customer.id)
            .outerjoin(lb, lb.c.order_id == Order.id)
            .where(
                Order.user_id == user_id,
                Order.status != OrderStatuses.CANCELLED,
                Order.created_at >= start,
                Order.created_at < end,
            )
            .group_by(Customer.id, Customer.name)
            .order_by(
                func.coalesce(
                    func.sum(func.coalesce(lb.c.final_price, Order.total, 0.0)), 0.0
                ).desc(),
                Customer.name.asc(),
            )
            .limit(5)
        )
        top_rows = (await db.execute(top_stmt)).all()
        top_customers = [
            {
                "customer_id": row.customer_id,
                "customer_name": row.customer_name,
                "orders": int(row.orders),
                "revenue": _money(float(row.revenue)),
            }
            for row in top_rows
        ]
        top_products = await self._top_products(db, user_id, start, end)

        grams_sum = func.abs(
            func.coalesce(func.sum(StockMovement.quantity_grams), 0)
        )
        materials_stmt = (
            select(
                Filament.filament_type,
                Filament.brand,
                Filament.color_name,
                Filament.color_hex,
                grams_sum.label("grams"),
                func.count(StockMovement.id).label("movements"),
            )
            .join(Filament, Filament.id == StockMovement.filament_id)
            .where(
                StockMovement.user_id == user_id,
                StockMovement.movement_type == "consumption",
                StockMovement.filament_id.is_not(None),
                StockMovement.created_at >= start,
                StockMovement.created_at < end,
            )
            .group_by(
                Filament.filament_type,
                Filament.brand,
                Filament.color_name,
                Filament.color_hex,
            )
            .order_by(
                grams_sum.desc(),
                Filament.filament_type.asc(),
                Filament.brand.asc(),
                Filament.color_name.asc(),
            )
        )
        material_rows = (await db.execute(materials_stmt)).all()
        by_filament = [
            {
                "filament_type": row.filament_type,
                "brand": row.brand,
                "color_name": row.color_name,
                "color_hex": row.color_hex,
                "grams": _money(float(row.grams)),
                "movements": int(row.movements),
            }
            for row in material_rows
        ]
        total_grams = _money(sum(item["grams"] for item in by_filament))

        parameters = await self._load_parameters(db, user_id)
        previous_from, previous_to = previous_window(date_from, date_to)
        previous_start, previous_end = _window_bounds(previous_from, previous_to)
        previous_delivered, _ = await self._delivered_stats(
            db, user_id, previous_start, previous_end
        )

        current = await self._financial_window(
            db, user_id, date_from, date_to, parameters, delivered_orders
        )
        previous = await self._financial_window(
            db, user_id, previous_from, previous_to, parameters, previous_delivered
        )

        financial = {
            "current": current,
            "previous": previous,
            "growth": {
                "gross_profit_pct": growth_pct(
                    current["gross_profit"], previous["gross_profit"]
                ),
                "average_ticket_pct": growth_pct(
                    current["average_ticket"], previous["average_ticket"]
                ),
                "delivered_orders_pct": growth_pct(
                    current["delivered_orders"], previous["delivered_orders"]
                ),
            },
            "previous_range": {
                "date_from": previous_from,
                "date_to": previous_to,
            },
        }

        return {
            "range": {
                "date_from": date_from,
                "date_to": date_to,
                "granularity": granularity,
                "currency": "",
            },
            "kpis": {
                "orders": orders,
                "revenue": revenue,
                "average_ticket": average_ticket,
                "cancelled_orders": cancelled_orders,
                "cancellation_rate": cancellation_rate,
            },
            "series": series,
            "by_category": by_category,
            "by_status": by_status,
            "referral_sources": referral_sources,
            "production": {
                "delivered_orders": delivered_orders,
                "average_cycle_days": average_cycle_days,
            },
            "financial": financial,
            "top_customers": top_customers,
            "top_products": top_products,
            "materials": {
                "total_grams": total_grams,
                "by_filament": by_filament,
            },
        }


reports_service = ReportsService()
