"""Shared revenue reporting primitives.

The "latest budget" per order and the canonical final value are used by both
the dashboard snapshot and the reports service so the definition cannot drift.
"""

from uuid import UUID

from sqlalchemy import select

from backend.models.budget import Budget


def latest_budget_subquery(user_id: UUID):
    """Latest budget version per order for one tenant (final price only)."""
    return (
        select(Budget.order_id, Budget.final_price)
        .where(Budget.user_id == user_id)
        .distinct(Budget.order_id)
        .order_by(Budget.order_id, Budget.version.desc())
        .subquery()
    )


def final_value(budget_final_price: float | None, order_total: float | None) -> float:
    """Final value of an order: latest budget final_price, else orders.total, else 0."""
    if budget_final_price is not None:
        return float(budget_final_price)
    if order_total is not None:
        return float(order_total)
    return 0.0
