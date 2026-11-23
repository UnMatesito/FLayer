from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, field_validator

from backend.schemas.auth import Currency

MAX_PAID_AMOUNT = Decimal("9999999999.99")
CENT = Decimal("0.01")


class OrderPaymentUpdate(BaseModel):
    paid_amount: Decimal
    currency: Currency

    @field_validator("paid_amount", mode="before")
    @classmethod
    def validate_amount(cls, value: object) -> Decimal:
        if not isinstance(value, Decimal) or not value.is_finite() or not 0 <= value <= MAX_PAID_AMOUNT:
            raise ValueError("Ingresá un importe entre 0 y 9999999999.99")
        rounded = value.quantize(CENT)
        if rounded != value:
            raise ValueError("Ingresá un importe con hasta dos decimales")
        return rounded


class OrderPaymentSummary(BaseModel):
    """Public representation of the payment summary, serialized as JSON numbers."""

    paid_amount: float
    currency: Currency
    total_amount: float | None
    payment_percentage: float | None
    outstanding_amount: float | None
    overpaid_amount: float | None
    is_paid_in_full: bool


class OrderPaymentResponse(OrderPaymentSummary):
    id: UUID
