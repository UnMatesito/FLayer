from dataclasses import asdict, dataclass
from decimal import Decimal, ROUND_HALF_UP
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.budget import Budget
from backend.models.order import Order
from backend.schemas.order_payment import CENT, OrderPaymentSummary


@dataclass(frozen=True)
class PaymentSummary:
    paid_amount: Decimal
    currency: str
    total_amount: Decimal | None = None
    payment_percentage: Decimal | None = None
    outstanding_amount: Decimal | None = None
    overpaid_amount: Decimal | None = None
    is_paid_in_full: bool = False

    def to_response(self) -> OrderPaymentSummary:
        return OrderPaymentSummary.model_validate(asdict(self))


async def get_owned_order(
    db: AsyncSession, order_id: UUID, user_id: UUID, *, lock: bool = False
) -> Order | None:
    statement = select(Order).where(Order.id == order_id, Order.user_id == user_id)
    if lock:
        statement = statement.with_for_update()
    return (await db.execute(statement)).scalar_one_or_none()


async def get_order_payment_summary(
    db: AsyncSession, order: Order, owner_currency: str
) -> PaymentSummary:
    """Resolve an owned order's latest price and derive balances using decimal arithmetic."""
    statement = (
        select(Budget.final_price, Budget.currency)
        .where(Budget.order_id == order.id, Budget.user_id == order.user_id)
        .order_by(Budget.version.desc())
        .limit(1)
    )
    budget = (await db.execute(statement)).one_or_none()
    currency = order.payment_currency or (budget.currency if budget else owner_currency)
    source_total = order.total if order.order_category == "product" else (
        budget.final_price if budget else None
    )
    total = Decimal(str(source_total)) if source_total is not None else None
    return summarize_payment(order.paid_amount, currency, total)


def summarize_payment(paid: Decimal, currency: str, total: Decimal | None) -> PaymentSummary:
    if total is None or not total.is_finite() or total < 0:
        return PaymentSummary(paid, currency)

    balance = total - paid
    paid_in_full = balance <= 0
    percentage = Decimal("100")
    if not paid_in_full:
        percentage = min(
            Decimal("99.99"),
            (paid * 100 / total).quantize(CENT, rounding=ROUND_HALF_UP),
        )
    return PaymentSummary(
        paid, currency, total, percentage, max(balance, Decimal(0)), max(-balance, Decimal(0)),
        paid_in_full,
    )
