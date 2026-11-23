import asyncio
from datetime import datetime
from decimal import Decimal
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import pytest
from httpx2 import ASGITransport, AsyncClient
from jose import jwt
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from backend.api import order_status as order_status_api
from backend.config import settings
from backend.database import get_db
from backend.main import app
from backend.models.customer import Customer
from backend.models.order import Order
from backend.models.order_status_history import OrderStatusHistory
from backend.models.product_stock_movement import ProductStockMovement
from backend.models.user import User
from backend.services.email_service import email_service
from tests.factories.budget_factory import BudgetFactory
from tests.factories.customer_factory import CustomerFactory
from tests.factories.history_factory import OrderStatusHistoryFactory
from tests.factories.order_factory import OrderFactory
from tests.factories.product_factory import FixedProductFactory
from tests.factories.user_factory import UserFactory


@pytest.fixture
def make_order(db_session, test_user):
    customer = CustomerFactory.create(session=db_session, user_id=test_user.id)

    def create(**fields):
        defaults = {"order_category": "product", "work_type": "product", "total": Decimal("100")}
        return OrderFactory.create(
            session=db_session, user_id=test_user.id, customer_id=customer.id, **(defaults | fields)
        )

    return create


def test_default_payment_and_status_catalog(client, auth_headers, make_order):
    order = make_order(status="delivered")
    url = f"/api/orders/{order.id}"
    response = client.get(url, headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["paid_amount"] == 0
    assert response.json()["status"] == "delivered"
    assert "closed" in {item["name"] for item in client.get(
        "/api/order-statuses", headers=auth_headers
    ).json()}


@pytest.mark.parametrize(
    ("total", "paid", "percentage", "pending", "credit", "paid_in_full"),
    [(None, 5, None, None, None, False), (-1, 5, None, None, None, False),
     (0, 0, 100, 0, 0, True), (10000, 9999.99, 99.99, 0.01, 0, False),
     (80, 40, 50, 40, 0, False), (80, 90, 100, 0, 10, True)],
)
def test_product_payment_summary(
    client, auth_headers, db_session, make_order, total, paid, percentage, pending, credit, paid_in_full
):
    order = make_order(
        total=total, paid_amount=paid, payment_currency="USD" if paid else None,
        delivery_embalaje=10, delivery_precio_envio=15,
    )
    BudgetFactory.create(session=db_session, order_id=order.id, user_id=order.user_id,
                         currency="USD", final_price=999)
    data = client.get(f"/api/orders/{order.id}", headers=auth_headers).json()
    assert data["currency"] == "USD"
    assert data["total_amount"] == (total if total is not None and total >= 0 else None)
    assert data["payment_percentage"] == percentage
    assert data["outstanding_amount"] == pending
    assert data["overpaid_amount"] == credit
    assert data["is_paid_in_full"] is paid_in_full


def test_payment_replaced_and_latest_budget_updates_summary(
    client, auth_headers, db_session, make_order, monkeypatch
):
    notify = AsyncMock()
    monkeypatch.setattr(email_service, "send_order_status_change", notify)
    order = make_order(order_category="print", work_type="impresion_3d", status="quoting")
    url = f"/api/orders/{order.id}"
    currency = "ARS"
    payment = {"paid_amount": 40.25, "currency": currency}
    response = client.patch(f"{url}/payment", json=payment, headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["paid_amount"] == 40.25
    assert response.json()["total_amount"] is None
    assert response.json()["payment_percentage"] is None
    assert client.get(url, headers=auth_headers).json()["paid_amount"] == 40.25
    BudgetFactory.create(session=db_session, order_id=order.id, user_id=order.user_id,
                         currency=currency, final_price=100, version=1)
    BudgetFactory.create(session=db_session, order_id=order.id, user_id=order.user_id,
                         currency=currency, final_price=80, version=2)
    detail = client.get(url, headers=auth_headers).json()
    assert detail["payment_percentage"] == 50.31
    assert detail["paid_amount"] == 40.25
    correction = client.patch(f"{url}/payment", json=payment | {"paid_amount": 20}, headers=auth_headers)
    assert correction.json()["payment_percentage"] == 25
    assert client.get(url, headers=auth_headers).json()["status"] == "quoting"
    assert client.get(f"{url}/history", headers=auth_headers).json() == []
    notify.assert_not_awaited()


@pytest.mark.parametrize("category", ["print", "product"])
def test_new_order_payment_rejected_until_first_editable_status(
    client, auth_headers, make_order, category, monkeypatch,
):
    notify = AsyncMock()
    monkeypatch.setattr(email_service, "send_order_status_change", notify)
    order = make_order(
        order_category=category,
        work_type="impresion_3d" if category == "print" else "product",
        status="new",
        paid_amount=10,
        payment_currency="ARS",
    )
    url = f"/api/orders/{order.id}"
    payment = {"paid_amount": 40, "currency": "ARS"}
    response = client.patch(f"{url}/payment", json=payment, headers=auth_headers)
    assert response.status_code == 409
    detail = client.get(url, headers=auth_headers).json()
    assert (detail["status"], detail["paid_amount"], detail["currency"]) == ("new", 10, "ARS")
    assert client.get(f"{url}/history", headers=auth_headers).json() == []
    notify.assert_not_awaited()

    first_editable = "quoting" if category == "print" else "ready"
    transition = client.patch(f"{url}/status", json={"status": first_editable}, headers=auth_headers)
    assert transition.status_code == 200
    notify.reset_mock()

    advance = client.patch(f"{url}/payment", json=payment, headers=auth_headers)
    assert advance.status_code == 200
    detail = client.get(url, headers=auth_headers).json()
    assert (detail["status"], detail["paid_amount"], detail["currency"]) == (first_editable, 40, "ARS")
    expected_total, expected_percentage = (None, None) if category == "print" else (100, 40)
    assert (detail["total_amount"], detail["payment_percentage"]) == (expected_total, expected_percentage)
    history = client.get(f"{url}/history", headers=auth_headers).json()
    assert [(entry["from_status"], entry["to_status"]) for entry in history] == [("new", first_editable)]
    notify.assert_not_awaited()


@pytest.mark.parametrize("value", ['"100"', "true", "null", "-1", "1e25", "NaN", "Infinity",
                                    "99.999999999999999999", "10000000000", "1.001"])
def test_payment_rejects_invalid_exact_amount(client, auth_headers, make_order, value):
    order = make_order(status="ready")
    url = f"/api/orders/{order.id}"
    response = client.patch(
        f"{url}/payment", content=f'{{"currency":"ARS","paid_amount":{value}}}',
        headers=auth_headers | {"Content-Type": "application/json"},
    )
    assert response.status_code == 422
    assert client.get(url, headers=auth_headers).json()["paid_amount"] == 0


@pytest.mark.parametrize("status", ["delivered", "ready", "cancelled"])
def test_closure_requires_delivery_and_exact_amount(client, auth_headers, make_order, status):
    order = make_order(total=10000, status=status)
    url = f"/api/orders/{order.id}"
    assert client.patch(f"{url}/status", json={"status": "closed"}, headers=auth_headers).status_code == 409
    if status == "cancelled":
        assert client.patch(f"{url}/payment", json={"paid_amount": 1, "currency": "ARS"},
                            headers=auth_headers).status_code == 409
        return
    assert client.patch(f"{url}/payment", json={"paid_amount": 9999.99, "currency": "ARS"},
                        headers=auth_headers).status_code == 200
    assert client.patch(f"{url}/status", json={"status": "closed"}, headers=auth_headers).status_code == 409
    assert client.patch(f"{url}/payment", json={"paid_amount": 10000, "currency": "ARS"},
                        headers=auth_headers).status_code == 200
    assert client.patch(f"{url}/status", json={"status": "closed"}, headers=auth_headers).status_code == (
        200 if status == "delivered" else 409
    )


def test_payment_and_closure_authentication_and_ownership(
    client, auth_headers, admin_auth_headers, make_order
):
    order = make_order(status="delivered")
    url = f"/api/orders/{order.id}"
    cases = [
        ("/payment", {"paid_amount": 100, "currency": "ARS"}),
        ("/status", {"status": "closed"}),
    ]
    for suffix, body in cases:
        assert client.patch(url + suffix, json=body).status_code == 401
        assert client.patch(url + suffix, json=body, headers=admin_auth_headers).status_code == 404
        assert client.patch(
            f"/api/orders/{uuid4()}{suffix}", json=body, headers=auth_headers,
        ).status_code == 404
    response = client.get(url, headers=auth_headers).json()
    assert (response["paid_amount"], response["status"]) == (0, "delivered")
    assert client.get(f"{url}/history", headers=auth_headers).json() == []


def test_paid_currency_survives_profile_and_budget_changes(
    client, auth_headers, db_session, make_order, test_user
):
    order = make_order(order_category="print", work_type="impresion_3d", status="quoting")
    url = f"/api/orders/{order.id}"
    test_user.currency = "USD"
    db_session.flush()
    assert client.patch(
        f"{url}/payment", json={"paid_amount": 40, "currency": "USD"}, headers=auth_headers,
    ).status_code == 200
    test_user.currency = "EUR"
    db_session.flush()
    assert client.get(url, headers=auth_headers).json()["currency"] == "USD"
    assert client.patch(
        f"{url}/payment", json={"paid_amount": 5, "currency": "EUR"}, headers=auth_headers,
    ).status_code == 409
    budget = {"manual_price": 100, "manual_filament_cost": 1}
    assert client.post(f"{url}/budget", json=budget | {"currency": "EUR"}, headers=auth_headers).status_code == 409
    created = client.post(f"{url}/budget", json=budget, headers=auth_headers)
    assert created.status_code == 201, created.text
    assert created.json()["currency"] == "USD"
    assert client.get(url, headers=auth_headers).json()["payment_percentage"] == 40
    assert client.put(f"{url}/budget", json={"currency": "EUR"}, headers=auth_headers).status_code == 409
    assert client.put(f"{url}/budget", json={"manual_price": 80}, headers=auth_headers).status_code == 200
    assert client.get(url, headers=auth_headers).json()["payment_percentage"] == 50
    reset = client.patch(f"{url}/payment", json={"paid_amount": 0, "currency": "USD"}, headers=auth_headers)
    assert reset.status_code == 200
    db_session.refresh(order)
    assert order.payment_currency is None
    assert client.put(f"{url}/budget", json={"currency": "EUR"}, headers=auth_headers).status_code == 200
    assert client.get(url, headers=auth_headers).json()["currency"] == "EUR"


def test_payment_upper_boundary_and_required_fields(client, auth_headers, make_order):
    order = make_order(status="ready")
    route = f"/api/orders/{order.id}/payment"
    for invalid in ({"currency": "ARS"}, {"paid_amount": 100}, {"paid_amount": 100, "currency": "ZZZ"}):
        assert client.patch(route, json=invalid, headers=auth_headers).status_code == 422
    response = client.patch(
        route, content='{"paid_amount":9999999999.9900,"currency":"ARS"}',
        headers=auth_headers | {"Content-Type": "application/json"},
    )
    assert response.status_code == 200
    assert response.json()["paid_amount"] == 9999999999.99


def test_cannot_create_closed_order(client, auth_headers, db_session, monkeypatch):
    notify = AsyncMock()
    monkeypatch.setattr(email_service, "send_order_received", notify)
    order_count = db_session.scalar(select(func.count()).select_from(Order))
    customer_count = db_session.scalar(select(func.count()).select_from(Customer))
    response = client.post("/api/orders", headers=auth_headers, json={
        "customer": {"name": "New customer", "email": "order-payments@example.com"},
        "work_type": "product", "order_category": "product", "description": "Test",
        "type_of_delivery": "Presencial acordado", "status": "closed",
    })
    assert response.status_code == 422
    assert db_session.scalar(select(func.count()).select_from(Order)) == order_count
    assert db_session.scalar(select(func.count()).select_from(Customer)) == customer_count
    notify.assert_not_awaited()


@pytest.mark.parametrize(("paid", "email"), [(0, ""), (125, "closed@example.com")])
def test_close_preserves_delivery_stock_and_notifies_once(
    client, auth_headers, db_session, make_order, test_user, monkeypatch, paid, email,
):
    total = 100 if paid else 0
    product = FixedProductFactory.create(session=db_session, user_id=test_user.id, stock_quantity=5)
    order = make_order(
        status="delivered", total=total, fixed_product_id=product.id,
        paid_amount=paid, payment_currency="ARS" if paid else None,
    )
    history = OrderStatusHistoryFactory.create(
        session=db_session, order_id=order.id, changed_by_user_id=order.user_id,
        from_status="ready", to_status="delivered", created_at=datetime(2026, 10, 25),
    )
    db_session.add(ProductStockMovement(
        user_id=order.user_id, product_id=product.id, movement_type="consumption", quantity=1,
        order_id=order.id, created_by_user_id=order.user_id,
    ))
    order.customer.email = email
    test_user.business_name = "Taller de prueba"
    db_session.flush()

    def observe_committed_status(message):
        assert db_session.get(Order, order.id).status == "closed"
        entry = db_session.scalar(select(OrderStatusHistory).where(
            OrderStatusHistory.order_id == order.id, OrderStatusHistory.to_status == "closed",
        ))
        assert entry.from_status == "delivered"
        assert entry.changed_by_user_id == test_user.id
        assert entry.created_at is not None
        assert "Cerrado" in message["Subject"]
        assert "Taller de prueba" in message.get_body(preferencelist=("plain",)).get_content()
        assert "el pago está completo" in message.get_body(preferencelist=("plain",)).get_content()

    send = Mock(side_effect=observe_committed_status)
    monkeypatch.setattr(email_service, "_send", send)
    url = f"/api/orders/{order.id}"
    assert client.patch(f"{url}/status", json={"status": "closed"}, headers=auth_headers).status_code == 200
    assert client.patch(f"{url}/status", json={"status": "closed"}, headers=auth_headers).status_code == 409
    assert client.patch(f"{url}/status", json={"status": "ready"}, headers=auth_headers).status_code == 409
    assert client.patch(
        f"{url}/payment", json={"paid_amount": 0, "currency": "ARS"}, headers=auth_headers,
    ).status_code == 409
    assert send.call_count == int(bool(email))
    entries = client.get(f"{url}/history", headers=auth_headers).json()
    assert [entry["to_status"] for entry in entries] == ["delivered", "closed"]
    assert entries[0]["id"] == str(history.id)
    assert db_session.scalar(select(func.count()).select_from(ProductStockMovement).where(
        ProductStockMovement.order_id == order.id,
    )) == 1
    db_session.refresh(product)
    assert product.stock_quantity == 5
    test_user.currency = "USD"
    db_session.flush()
    detail = client.get(url, headers=auth_headers).json()
    assert (detail["currency"], detail["paid_amount"]) == ("ARS", paid)


def test_delivered_print_order_with_no_budget_cannot_close(client, auth_headers, make_order, monkeypatch):
    notify = AsyncMock()
    monkeypatch.setattr(email_service, "send_order_status_change", notify)
    order = make_order(
        order_category="print", status="delivered", paid_amount=100, payment_currency="ARS",
    )
    url = f"/api/orders/{order.id}"
    assert client.patch(f"{url}/status", json={"status": "closed"}, headers=auth_headers).status_code == 409
    assert client.get(f"{url}/history", headers=auth_headers).json() == []
    notify.assert_not_awaited()


@pytest.mark.parametrize(
    ("first_action", "second_action"),
    [("payment", "status"), ("status", "payment"), ("status", "status")],
)
def test_concurrent_correction_and_close_are_serialized(
    db_engine, monkeypatch, first_action, second_action,
):
    from sqlalchemy.orm import Session

    with Session(db_engine) as seed:
        user = UserFactory.create(session=seed)
        customer = CustomerFactory.create(session=seed, user_id=user.id)
        order = OrderFactory.create(
            session=seed, user_id=user.id, customer_id=customer.id,
            order_category="product", status="delivered", total=100,
            paid_amount=100, payment_currency="ARS",
        )
        user_id, customer_id, order_id = user.id, customer.id, order.id
        seed.commit()

    notify = AsyncMock()
    monkeypatch.setattr(email_service, "send_order_status_change", notify)
    token = jwt.encode(
        {"sub": str(user_id), "otp_verified": True}, settings.secret_key,
        algorithm=settings.jwt_algorithm,
    )
    headers = {"Authorization": f"Bearer {token}"}
    values = {"payment": {"paid_amount": 40, "currency": "ARS"}, "status": {"status": "closed"}}

    async def run_requests():
        engine = create_async_engine(db_engine.url.set(drivername="postgresql+asyncpg"))
        sessions = async_sessionmaker(engine, expire_on_commit=False)
        first_locked, second_started, allow_first = asyncio.Event(), asyncio.Event(), asyncio.Event()
        get_owned_order = order_status_api.get_owned_order

        async def request_db():
            async with sessions() as session:
                yield session

        async def coordinate_order_lock(*args, **kwargs):
            name = asyncio.current_task().get_name()
            if name == "second-payment-test":
                second_started.set()
            result = await get_owned_order(*args, **kwargs)
            if name == "first-payment-test":
                first_locked.set()
                await allow_first.wait()
            return result

        app.dependency_overrides[get_db] = request_db
        monkeypatch.setattr(order_status_api, "get_owned_order", coordinate_order_lock)
        try:
            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://payments.test") as http:
                async def patch(action):
                    return await http.patch(f"/api/orders/{order_id}/{action}", json=values[action], headers=headers)

                async with asyncio.TaskGroup() as group:
                    first = group.create_task(patch(first_action), name="first-payment-test")
                    await asyncio.wait_for(first_locked.wait(), timeout=4)
                    second = group.create_task(patch(second_action), name="second-payment-test")
                    await asyncio.wait_for(second_started.wait(), timeout=4)
                    assert not second.done()
                    allow_first.set()
                assert first.result().status_code == 200
                assert second.result().status_code == 409
        finally:
            app.dependency_overrides.pop(get_db, None)
            await engine.dispose()

    try:
        asyncio.run(run_requests())
        with Session(db_engine) as check:
            saved = check.get(Order, order_id)
            history = check.scalars(select(OrderStatusHistory).where(
                OrderStatusHistory.order_id == order_id,
            )).all()
            if first_action == "payment":
                assert (saved.status, saved.paid_amount, len(history)) == ("delivered", 40, 0)
                notify.assert_not_awaited()
            else:
                assert (saved.status, saved.paid_amount, len(history)) == ("closed", 100, 1)
                notify.assert_awaited_once()
    finally:
        with db_engine.begin() as transaction:
            transaction.execute(delete(Order).where(Order.id == order_id))
            transaction.execute(delete(Customer).where(Customer.id == customer_id))
            transaction.execute(delete(User).where(User.id == user_id))
