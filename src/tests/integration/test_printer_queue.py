from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock

import pytest
from sqlalchemy import select

from backend.models.order import Order
from backend.models.order_status import OrderStatuses
from backend.models.printer_queue import PrinterQueueItem
from backend.services.email_service import email_service
from tests.factories.budget_factory import BudgetFactory
from tests.factories.customer_factory import CustomerFactory
from tests.factories.order_factory import OrderFactory
from tests.factories.printer_factory import PrinterFactory, PrinterQueueItemFactory
from tests.factories.user_factory import UserFactory


@pytest.fixture(autouse=True)
def mock_email():
    original = email_service.send_order_status_change
    email_service.send_order_status_change = AsyncMock()
    yield
    email_service.send_order_status_change = original


def _customer_order(db_session, user_id, status=OrderStatuses.PRINTING, description="Queue order"):
    customer = CustomerFactory.create(session=db_session, user_id=user_id, name="Queue Customer")
    order = OrderFactory.create(
        session=db_session,
        user_id=user_id,
        customer_id=customer.id,
        status=status,
        description=description,
    )
    return customer, order


def test_queue_board_requires_auth(client):
    response = client.get("/api/printer-queue")
    assert response.status_code == 401


def test_queue_board_groups_by_active_printer_and_created_at(client, auth_headers, db_session, test_user):
    printer = PrinterFactory.create(session=db_session, user_id=test_user.id, name="A Printer")
    now = datetime.now(timezone.utc)
    second = PrinterQueueItemFactory.create(
        session=db_session,
        user_id=test_user.id,
        printer_id=printer.id,
        title="Second",
        created_at=now,
        updated_at=now,
    )
    first = PrinterQueueItemFactory.create(
        session=db_session,
        user_id=test_user.id,
        printer_id=printer.id,
        title="First",
        created_at=now - timedelta(hours=1),
        updated_at=now - timedelta(hours=1),
    )

    response = client.get("/api/printer-queue", headers=auth_headers)

    assert response.status_code == 200
    queues = response.json()["printers"]
    assert len(queues) == 1
    assert queues[0]["printer"]["id"] == str(printer.id)
    assert [item["id"] for item in queues[0]["items"]] == [str(first.id), str(second.id)]


def test_queue_board_excludes_inactive_printers(client, auth_headers, db_session, test_user):
    active = PrinterFactory.create(session=db_session, user_id=test_user.id, name="Active")
    inactive = PrinterFactory.create(session=db_session, user_id=test_user.id, name="Inactive", is_active=False)
    PrinterQueueItemFactory.create(session=db_session, user_id=test_user.id, printer_id=inactive.id)

    response = client.get("/api/printer-queue", headers=auth_headers)

    assert response.status_code == 200
    ids = [queue["printer"]["id"] for queue in response.json()["printers"]]
    assert ids == [str(active.id)]


def test_eligible_orders_returns_unqueued_printing_orders_only(client, auth_headers, db_session, test_user):
    printer = PrinterFactory.create(session=db_session, user_id=test_user.id)
    _, eligible = _customer_order(db_session, test_user.id, status=OrderStatuses.PRINTING, description="Eligible")
    _, queued = _customer_order(db_session, test_user.id, status=OrderStatuses.PRINTING, description="Queued")
    _, non_printing = _customer_order(db_session, test_user.id, status=OrderStatuses.READY, description="Ready")
    PrinterQueueItemFactory.create(
        session=db_session,
        user_id=test_user.id,
        printer_id=printer.id,
        order_id=queued.id,
        source="order",
        title="Queued order",
    )

    response = client.get("/api/printer-queue/eligible-orders", headers=auth_headers)

    assert response.status_code == 200
    ids = [item["id"] for item in response.json()]
    assert str(eligible.id) in ids
    assert str(queued.id) not in ids
    assert str(non_printing.id) not in ids


def test_add_printing_order_to_printer_queue_sets_created_at_order(client, auth_headers, db_session, test_user):
    printer = PrinterFactory.create(session=db_session, user_id=test_user.id)
    customer, order = _customer_order(db_session, test_user.id, status=OrderStatuses.PRINTING, description="Order work")

    response = client.post(
        "/api/printer-queue/items",
        headers=auth_headers,
        json={"printer_id": str(printer.id), "order_id": str(order.id)},
    )

    assert response.status_code == 201
    data = response.json()
    assert data["source"] == "order"
    assert data["order_id"] == str(order.id)
    assert data["customer_name"] == customer.name
    assert data["order_description"] == "Order work"
    assert data["created_at"] is not None


def test_add_manual_queue_item_sets_created_at_order(client, auth_headers, db_session, test_user):
    printer = PrinterFactory.create(session=db_session, user_id=test_user.id)

    response = client.post(
        "/api/printer-queue/items",
        headers=auth_headers,
        json={"printer_id": str(printer.id), "title": "Calibrar cama", "notes": "Antes del pedido"},
    )

    assert response.status_code == 201
    data = response.json()
    assert data["source"] == "manual"
    assert data["title"] == "Calibrar cama"
    assert data["notes"] == "Antes del pedido"
    assert data["created_at"] is not None


def test_move_item_between_printers_preserves_created_at_order(client, auth_headers, db_session, test_user):
    source = PrinterFactory.create(session=db_session, user_id=test_user.id, name="Source")
    target = PrinterFactory.create(session=db_session, user_id=test_user.id, name="Target")
    created_at = datetime.now(timezone.utc) - timedelta(days=1)
    item = PrinterQueueItemFactory.create(
        session=db_session,
        user_id=test_user.id,
        printer_id=source.id,
        created_at=created_at,
        updated_at=created_at,
    )

    response = client.patch(
        f"/api/printer-queue/items/{item.id}/move",
        headers=auth_headers,
        json={"printer_id": str(target.id)},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["printer_id"] == str(target.id)
    result = db_session.execute(select(PrinterQueueItem).where(PrinterQueueItem.id == item.id))
    updated = result.scalar_one()
    assert updated.created_at == created_at.replace(tzinfo=None) or updated.created_at == created_at


def test_complete_item_hides_from_queue(client, auth_headers, db_session, test_user):
    printer = PrinterFactory.create(session=db_session, user_id=test_user.id)
    item = PrinterQueueItemFactory.create(session=db_session, user_id=test_user.id, printer_id=printer.id)

    response = client.patch(
        f"/api/printer-queue/items/{item.id}/status",
        headers=auth_headers,
        json={"status": "done"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "done"
    board = client.get("/api/printer-queue", headers=auth_headers).json()
    assert board["printers"][0]["items"] == []


def test_complete_linked_order_item_marks_order_ready(client, auth_headers, db_session, test_user):
    printer = PrinterFactory.create(session=db_session, user_id=test_user.id)
    _, order = _customer_order(db_session, test_user.id, status=OrderStatuses.PRINTING)
    item = PrinterQueueItemFactory.create(
        session=db_session,
        user_id=test_user.id,
        printer_id=printer.id,
        order_id=order.id,
        source="order",
        title="Queued order",
    )

    response = client.patch(
        f"/api/printer-queue/items/{item.id}/status",
        headers=auth_headers,
        json={"status": "done"},
    )

    assert response.status_code == 200
    updated_order = db_session.execute(select(Order).where(Order.id == order.id)).scalar_one()
    updated_item = db_session.execute(select(PrinterQueueItem).where(PrinterQueueItem.id == item.id)).scalar_one()
    assert updated_order.status == OrderStatuses.READY
    assert updated_item.status == "done"


def test_cancel_item_hides_from_queue(client, auth_headers, db_session, test_user):
    printer = PrinterFactory.create(session=db_session, user_id=test_user.id)
    item = PrinterQueueItemFactory.create(session=db_session, user_id=test_user.id, printer_id=printer.id)

    response = client.patch(
        f"/api/printer-queue/items/{item.id}/status",
        headers=auth_headers,
        json={"status": "cancelled"},
    )

    assert response.status_code == 200
    board = client.get("/api/printer-queue", headers=auth_headers).json()
    assert board["printers"][0]["items"] == []


def test_order_ready_closes_linked_queue_item_done(client, auth_headers, db_session, test_user):
    printer = PrinterFactory.create(session=db_session, user_id=test_user.id)
    _, order = _customer_order(db_session, test_user.id, status=OrderStatuses.PRINTING)
    item = PrinterQueueItemFactory.create(
        session=db_session,
        user_id=test_user.id,
        printer_id=printer.id,
        order_id=order.id,
        source="order",
        title="Queued order",
    )

    response = client.patch(f"/api/orders/{order.id}/status", headers=auth_headers, json={"status": OrderStatuses.READY})

    assert response.status_code == 200
    result = db_session.execute(select(PrinterQueueItem).where(PrinterQueueItem.id == item.id))
    updated = result.scalar_one()
    assert updated.status == "done"


def test_order_cancelled_closes_linked_queue_item_cancelled(client, auth_headers, db_session, test_user):
    printer = PrinterFactory.create(session=db_session, user_id=test_user.id)
    _, order = _customer_order(db_session, test_user.id, status=OrderStatuses.PRINTING)
    item = PrinterQueueItemFactory.create(
        session=db_session,
        user_id=test_user.id,
        printer_id=printer.id,
        order_id=order.id,
        source="order",
        title="Queued order",
    )

    response = client.patch(f"/api/orders/{order.id}/status", headers=auth_headers, json={"status": OrderStatuses.CANCELLED})

    assert response.status_code == 200
    result = db_session.execute(select(PrinterQueueItem).where(PrinterQueueItem.id == item.id))
    updated = result.scalar_one()
    assert updated.status == "cancelled"


def test_order_delivered_closes_linked_queue_item_done(client, auth_headers, db_session, test_user):
    printer = PrinterFactory.create(session=db_session, user_id=test_user.id)
    _, order = _customer_order(db_session, test_user.id, status=OrderStatuses.READY)
    item = PrinterQueueItemFactory.create(
        session=db_session,
        user_id=test_user.id,
        printer_id=printer.id,
        order_id=order.id,
        source="order",
        title="Queued order",
    )

    response = client.patch(f"/api/orders/{order.id}/status", headers=auth_headers, json={"status": OrderStatuses.DELIVERED})

    assert response.status_code == 200
    result = db_session.execute(select(PrinterQueueItem).where(PrinterQueueItem.id == item.id))
    updated = result.scalar_one()
    assert updated.status == "done"


def test_quoting_to_printing_with_printer_queues_order(client, auth_headers, db_session, test_user):
    printer = PrinterFactory.create(session=db_session, user_id=test_user.id)
    _, order = _customer_order(db_session, test_user.id, status=OrderStatuses.QUOTING)
    BudgetFactory.create(session=db_session, user_id=test_user.id, order_id=order.id)

    response = client.patch(
        f"/api/orders/{order.id}/status",
        headers=auth_headers,
        json={"status": OrderStatuses.PRINTING, "printer_id": str(printer.id)},
    )

    assert response.status_code == 200
    queued = db_session.execute(
        select(PrinterQueueItem).where(
            PrinterQueueItem.order_id == order.id,
            PrinterQueueItem.printer_id == printer.id,
            PrinterQueueItem.status == "queued",
        )
    ).scalar_one()
    assert queued.source == "order"


def test_quoting_to_printing_with_foreign_printer_404(client, auth_headers, db_session, test_user):
    other_user = UserFactory.create(session=db_session)
    foreign_printer = PrinterFactory.create(session=db_session, user_id=other_user.id)
    _, order = _customer_order(db_session, test_user.id, status=OrderStatuses.QUOTING)
    BudgetFactory.create(session=db_session, user_id=test_user.id, order_id=order.id)

    response = client.patch(
        f"/api/orders/{order.id}/status",
        headers=auth_headers,
        json={"status": OrderStatuses.PRINTING, "printer_id": str(foreign_printer.id)},
    )

    assert response.status_code == 404
    queued = db_session.execute(select(PrinterQueueItem).where(PrinterQueueItem.order_id == order.id)).first()
    assert queued is None


def test_non_printing_order_rejected_409(client, auth_headers, db_session, test_user):
    printer = PrinterFactory.create(session=db_session, user_id=test_user.id)
    _, order = _customer_order(db_session, test_user.id, status=OrderStatuses.READY)
    existing = PrinterQueueItemFactory.create(session=db_session, user_id=test_user.id, printer_id=printer.id)

    response = client.post(
        "/api/printer-queue/items",
        headers=auth_headers,
        json={"printer_id": str(printer.id), "order_id": str(order.id)},
    )

    assert response.status_code == 409
    items = db_session.execute(select(PrinterQueueItem).where(PrinterQueueItem.user_id == test_user.id)).scalars().all()
    assert [item.id for item in items] == [existing.id]


def test_already_queued_order_rejected_409(client, auth_headers, db_session, test_user):
    printer = PrinterFactory.create(session=db_session, user_id=test_user.id)
    _, order = _customer_order(db_session, test_user.id, status=OrderStatuses.PRINTING)
    existing = PrinterQueueItemFactory.create(
        session=db_session,
        user_id=test_user.id,
        printer_id=printer.id,
        order_id=order.id,
        source="order",
        title="Queued order",
    )

    response = client.post(
        "/api/printer-queue/items",
        headers=auth_headers,
        json={"printer_id": str(printer.id), "order_id": str(order.id)},
    )

    assert response.status_code == 409
    items = db_session.execute(select(PrinterQueueItem).where(PrinterQueueItem.order_id == order.id)).scalars().all()
    assert [item.id for item in items] == [existing.id]


def test_inactive_printer_rejected_without_changing_queue(client, auth_headers, db_session, test_user):
    source = PrinterFactory.create(session=db_session, user_id=test_user.id, name="Source")
    inactive = PrinterFactory.create(session=db_session, user_id=test_user.id, name="Inactive", is_active=False)
    existing = PrinterQueueItemFactory.create(session=db_session, user_id=test_user.id, printer_id=source.id)

    create_response = client.post(
        "/api/printer-queue/items",
        headers=auth_headers,
        json={"printer_id": str(inactive.id), "title": "Should fail"},
    )
    move_response = client.patch(
        f"/api/printer-queue/items/{existing.id}/move",
        headers=auth_headers,
        json={"printer_id": str(inactive.id)},
    )

    assert create_response.status_code == 404
    assert move_response.status_code == 404
    items = db_session.execute(select(PrinterQueueItem).where(PrinterQueueItem.user_id == test_user.id)).scalars().all()
    assert len(items) == 1
    assert items[0].id == existing.id
    assert items[0].printer_id == source.id
    assert items[0].status == "queued"


def test_empty_manual_title_rejected_422(client, auth_headers, db_session, test_user):
    printer = PrinterFactory.create(session=db_session, user_id=test_user.id)
    existing = PrinterQueueItemFactory.create(session=db_session, user_id=test_user.id, printer_id=printer.id)

    response = client.post(
        "/api/printer-queue/items",
        headers=auth_headers,
        json={"printer_id": str(printer.id), "title": "   "},
    )

    assert response.status_code == 422
    items = db_session.execute(select(PrinterQueueItem).where(PrinterQueueItem.user_id == test_user.id)).scalars().all()
    assert [item.id for item in items] == [existing.id]


def test_queue_reads_exclude_other_users_records(client, auth_headers, db_session, test_user):
    other_user = UserFactory.create(session=db_session)
    foreign_printer = PrinterFactory.create(session=db_session, user_id=other_user.id, name="Foreign")
    foreign_customer = CustomerFactory.create(session=db_session, user_id=other_user.id)
    foreign_order = OrderFactory.create(
        session=db_session,
        user_id=other_user.id,
        customer_id=foreign_customer.id,
        status=OrderStatuses.PRINTING,
    )
    PrinterQueueItemFactory.create(
        session=db_session,
        user_id=other_user.id,
        printer_id=foreign_printer.id,
        order_id=foreign_order.id,
        source="order",
        title="Foreign queued order",
    )
    own_printer = PrinterFactory.create(session=db_session, user_id=test_user.id, name="Own")
    own_customer = CustomerFactory.create(session=db_session, user_id=test_user.id)
    own_order = OrderFactory.create(
        session=db_session,
        user_id=test_user.id,
        customer_id=own_customer.id,
        status=OrderStatuses.PRINTING,
    )

    board_response = client.get("/api/printer-queue", headers=auth_headers)
    eligible_response = client.get("/api/printer-queue/eligible-orders", headers=auth_headers)

    assert board_response.status_code == 200
    queues = board_response.json()["printers"]
    assert [queue["printer"]["id"] for queue in queues] == [str(own_printer.id)]
    assert queues[0]["items"] == []

    assert eligible_response.status_code == 200
    assert [order["id"] for order in eligible_response.json()] == [str(own_order.id)]


def test_foreign_printer_order_item_access_returns_404(client, auth_headers, db_session, test_user):
    other_user = UserFactory.create(session=db_session)
    foreign_printer = PrinterFactory.create(session=db_session, user_id=other_user.id)
    foreign_customer = CustomerFactory.create(session=db_session, user_id=other_user.id)
    foreign_order = OrderFactory.create(
        session=db_session,
        user_id=other_user.id,
        customer_id=foreign_customer.id,
        status=OrderStatuses.PRINTING,
    )
    own_printer = PrinterFactory.create(session=db_session, user_id=test_user.id)
    foreign_item = PrinterQueueItemFactory.create(
        session=db_session,
        user_id=other_user.id,
        printer_id=foreign_printer.id,
    )

    create_response = client.post(
        "/api/printer-queue/items",
        headers=auth_headers,
        json={"printer_id": str(foreign_printer.id), "title": "Nope"},
    )
    order_response = client.post(
        "/api/printer-queue/items",
        headers=auth_headers,
        json={"printer_id": str(own_printer.id), "order_id": str(foreign_order.id)},
    )
    move_response = client.patch(
        f"/api/printer-queue/items/{foreign_item.id}/move",
        headers=auth_headers,
        json={"printer_id": str(own_printer.id)},
    )

    assert create_response.status_code == 404
    assert order_response.status_code == 404
    assert move_response.status_code == 404
