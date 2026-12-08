from unittest.mock import AsyncMock

import pytest
from sqlalchemy import select

from backend.models.order import Order
from backend.models.order_status_history import OrderStatusHistory
from backend.models.order_status import OrderStatuses, Order_statuses, OrderStatusEnum
from backend.models.budget import Budget
from backend.services.email_service import email_service
from tests.factories.customer_factory import CustomerFactory
from tests.factories.budget_factory import BudgetFactory
from tests.factories.order_factory import OrderFactory


@pytest.fixture(autouse=True)
def mock_email():
    original_status = email_service.send_order_status_change
    original_combined = email_service.send_status_change_with_budget
    email_service.send_order_status_change = AsyncMock()
    email_service.send_status_change_with_budget = AsyncMock()
    yield
    email_service.send_order_status_change = original_status
    email_service.send_status_change_with_budget = original_combined


class TestOrderDetail:
    def test_order_detail_returns_customer_info(
        self, client, db_session, auth_headers, test_user
    ):
        customer = CustomerFactory.create(session=db_session, user_id=test_user.id)
        order = OrderFactory.create(
            session=db_session, user_id=test_user.id, customer_id=customer.id
        )

        resp = client.get(f"/api/orders/{order.id}", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["customer_name"] == customer.name
        assert data["customer_email"] == customer.email
        assert data["id"] == str(order.id)
        assert data["status"] == OrderStatuses.NEW

    def test_order_detail_not_found(
        self, client, auth_headers
    ):
        resp = client.get(
            "/api/orders/00000000-0000-0000-0000-000000000000",
            headers=auth_headers,
        )
        assert resp.status_code == 404

    def test_order_detail_returns_revision_fields(
        self, client, db_session, auth_headers, test_user
    ):
        customer = CustomerFactory.create(session=db_session, user_id=test_user.id)
        order = OrderFactory.create(
            session=db_session,
            user_id=test_user.id,
            customer_id=customer.id,
            order_category="print",
            needs_3d_printing=True,
            needs_3d_modelling=False,
            dimensions="120 x 80 x 40 mm",
            type_of_delivery="Delivery",
            delivery_embalaje=500.0,
            delivery_precio_envio=1500.0,
        )

        resp = client.get(f"/api/orders/{order.id}", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["order_category"] == "print"
        assert data["needs_3d_printing"] is True
        assert data["needs_3d_modelling"] is False
        assert data["dimensions"] == "120 x 80 x 40 mm"
        assert data["type_of_delivery"] == "Delivery"
        assert data["delivery_embalaje"] == 500.0
        assert data["delivery_precio_envio"] == 1500.0


class TestUpdateStatus:
    def test_new_to_quoting(
        self, client, db_session, auth_headers, test_user
    ):
        customer = CustomerFactory.create(session=db_session, user_id=test_user.id)
        order = OrderFactory.create(
            session=db_session, user_id=test_user.id, customer_id=customer.id, status=OrderStatuses.NEW
        )

        resp = client.patch(
            f"/api/orders/{order.id}/status",
            json={"status": OrderStatuses.QUOTING},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == OrderStatuses.QUOTING

        result = db_session.execute(select(Order).where(Order.id == order.id))
        updated = result.scalar_one()
        assert updated.status == OrderStatuses.QUOTING

    def test_quoting_to_printing(
        self, client, db_session, auth_headers, test_user
    ):
        customer = CustomerFactory.create(session=db_session, user_id=test_user.id)
        order = OrderFactory.create(
            session=db_session, user_id=test_user.id, customer_id=customer.id, status=OrderStatuses.QUOTING
        )
        BudgetFactory.create(session=db_session, user_id=test_user.id, order_id=order.id)

        resp = client.patch(
            f"/api/orders/{order.id}/status",
            json={"status": OrderStatuses.PRINTING},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["status"] == OrderStatuses.PRINTING

    def test_quoting_to_printing_without_budget_rejected(
        self, client, db_session, auth_headers, test_user
    ):
        customer = CustomerFactory.create(session=db_session, user_id=test_user.id)
        order = OrderFactory.create(
            session=db_session, user_id=test_user.id, customer_id=customer.id, status=OrderStatuses.QUOTING
        )

        resp = client.patch(
            f"/api/orders/{order.id}/status",
            json={"status": OrderStatuses.PRINTING},
            headers=auth_headers,
        )
        assert resp.status_code == 409

        result = db_session.execute(select(Order).where(Order.id == order.id))
        updated = result.scalar_one()
        assert updated.status == OrderStatuses.QUOTING

    def test_printing_to_ready(
        self, client, db_session, auth_headers, test_user
    ):
        customer = CustomerFactory.create(session=db_session, user_id=test_user.id)
        order = OrderFactory.create(
            session=db_session, user_id=test_user.id, customer_id=customer.id, status=OrderStatuses.PRINTING
        )

        resp = client.patch(
            f"/api/orders/{order.id}/status",
            json={"status": OrderStatuses.READY},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["status"] == OrderStatuses.READY

    def test_ready_to_delivered(
        self, client, db_session, auth_headers, test_user
    ):
        customer = CustomerFactory.create(session=db_session, user_id=test_user.id)
        order = OrderFactory.create(
            session=db_session, user_id=test_user.id, customer_id=customer.id, status=OrderStatuses.READY
        )

        resp = client.patch(
            f"/api/orders/{order.id}/status",
            json={"status": OrderStatuses.DELIVERED},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["status"] == OrderStatuses.DELIVERED

    def test_new_to_cancelled(
        self, client, db_session, auth_headers, test_user
    ):
        customer = CustomerFactory.create(session=db_session, user_id=test_user.id)
        order = OrderFactory.create(
            session=db_session, user_id=test_user.id, customer_id=customer.id, status=OrderStatuses.NEW
        )

        resp = client.patch(
            f"/api/orders/{order.id}/status",
            json={"status": OrderStatuses.CANCELLED},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["status"] == OrderStatuses.CANCELLED
        db_session.refresh(order)
        history = db_session.execute(
            select(OrderStatusHistory).where(OrderStatusHistory.order_id == order.id)
        ).scalar_one()
        from backend.services.order_retention_service import add_calendar_months

        assert order.retention_due_at == add_calendar_months(history.created_at)

    def test_new_to_delivered_invalid(
        self, client, db_session, auth_headers, test_user
    ):
        customer = CustomerFactory.create(session=db_session, user_id=test_user.id)
        order = OrderFactory.create(
            session=db_session, user_id=test_user.id, customer_id=customer.id, status=OrderStatuses.NEW
        )

        resp = client.patch(
            f"/api/orders/{order.id}/status",
            json={"status": OrderStatuses.DELIVERED},
            headers=auth_headers,
        )
        assert resp.status_code == 409

    def test_delivered_to_quoting_invalid(
        self, client, db_session, auth_headers, test_user
    ):
        customer = CustomerFactory.create(session=db_session, user_id=test_user.id)
        order = OrderFactory.create(
            session=db_session, user_id=test_user.id, customer_id=customer.id, status=OrderStatuses.DELIVERED
        )

        resp = client.patch(
            f"/api/orders/{order.id}/status",
            json={"status": OrderStatuses.QUOTING},
            headers=auth_headers,
        )
        assert resp.status_code == 409

    def test_cancelled_to_anything_invalid(
        self, client, db_session, auth_headers, test_user
    ):
        customer = CustomerFactory.create(session=db_session, user_id=test_user.id)
        order = OrderFactory.create(
            session=db_session, user_id=test_user.id, customer_id=customer.id, status=OrderStatuses.CANCELLED
        )

        resp = client.patch(
            f"/api/orders/{order.id}/status",
            json={"status": OrderStatuses.QUOTING},
            headers=auth_headers,
        )
        assert resp.status_code == 409

    def test_status_change_sends_email(
        self, client, db_session, auth_headers, test_user
    ):
        customer = CustomerFactory.create(
            session=db_session, user_id=test_user.id, email="client@example.com"
        )
        order = OrderFactory.create(
            session=db_session, user_id=test_user.id, customer_id=customer.id, status=OrderStatuses.NEW
        )

        email_service.send_order_status_change = AsyncMock()
        email_service.send_status_change_with_budget = AsyncMock()

        resp = client.patch(
            f"/api/orders/{order.id}/status",
            json={"status": OrderStatuses.QUOTING},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        email_service.send_order_status_change.assert_awaited_once_with(
            order, OrderStatuses.QUOTING, "client@example.com", test_user, customer.name
        )
        email_service.send_status_change_with_budget.assert_not_called()

    def test_quoting_to_printing_sends_combined_email(
        self, client, db_session, auth_headers, test_user
    ):
        customer = CustomerFactory.create(
            session=db_session, user_id=test_user.id, email="client@example.com"
        )
        order = OrderFactory.create(
            session=db_session, user_id=test_user.id, customer_id=customer.id, status=OrderStatuses.QUOTING
        )
        BudgetFactory.create(session=db_session, user_id=test_user.id, order_id=order.id)

        email_service.send_order_status_change = AsyncMock()
        email_service.send_status_change_with_budget = AsyncMock()

        resp = client.patch(
            f"/api/orders/{order.id}/status",
            json={"status": OrderStatuses.PRINTING},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        email_service.send_order_status_change.assert_not_called()
        email_service.send_status_change_with_budget.assert_awaited_once()
        # Verify the arguments
        call_args = email_service.send_status_change_with_budget.call_args
        assert call_args[0][0] == order  # order
        assert call_args[0][1] == OrderStatuses.PRINTING  # new_status
        assert isinstance(call_args[0][2], Budget)  # budget
        assert call_args[0][3] == "client@example.com"  # to
        assert call_args[0][4] == test_user  # user
        assert call_args[0][5] == customer.name  # customer_name
        breakdown = call_args[0][6]  # canonical breakdown
        assert isinstance(breakdown, dict)
        assert "final_price" in breakdown and "subtotal_with_error" in breakdown


class TestListOrderStatuses:
    def test_order_statuses_seeded(
        self, client, db_session, auth_headers, test_user
    ):
        resp = client.get("/api/order-statuses", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        names = {s["name"] for s in data}
        assert names == set(OrderStatuses)
        assert names == {"new", "quoting", "printing", "ready", "delivered", "closed", "cancelled"}

    def test_order_statuses_enum_declarations(self):
        assert OrderStatuses.NEW == "new"
        assert OrderStatuses.QUOTING == "quoting"
        assert OrderStatuses.PRINTING == "printing"
        assert OrderStatuses.READY == "ready"
        assert OrderStatuses.DELIVERED == "delivered"
        assert OrderStatuses.CLOSED == "closed"
        assert OrderStatuses.CANCELLED == "cancelled"
        assert Order_statuses is OrderStatuses
        assert OrderStatusEnum is OrderStatuses
