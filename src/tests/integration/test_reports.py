import asyncio
import csv
import io
from datetime import date, datetime

import pytest
from sqlalchemy import func, select

from backend.models.budget_parameters import BudgetParameters
from backend.models.order_status import OrderStatuses
from backend.models.order_status_history import OrderStatusHistory
from backend.services.budget_service import compute_budget_breakdown
from backend.services.email_service import email_service
from backend.services.reports_service import growth_pct, previous_window
from tests.factories.budget_factory import BudgetFactory
from tests.factories.customer_factory import CustomerFactory
from tests.factories.history_factory import OrderStatusHistoryFactory
from tests.factories.order_factory import OrderFactory
from tests.factories.product_factory import FixedProductFactory
from tests.factories.stock_factories import (
    FilamentFactory,
    StockMovementFactory,
    create_consumption_movement,
)


def _dt(year: int, month: int, day: int, hour: int = 0, minute: int = 0) -> datetime:
    return datetime(year, month, day, hour, minute)


def _customer(session, user):
    return CustomerFactory.create(session=session, user_id=user.id)


def _order(
    session,
    user,
    customer,
    *,
    created_at: datetime,
    category: str = "print",
    status: OrderStatuses = OrderStatuses.DELIVERED,
    total: float | None = None,
    delivery_envio: float | None = None,
    delivery_embalaje: float | None = None,
):
    return OrderFactory.create(
        session=session,
        user_id=user.id,
        customer_id=customer.id,
        order_category=category,
        status=status,
        total=total,
        delivery_precio_envio=delivery_envio,
        delivery_embalaje=delivery_embalaje,
        created_at=created_at,
        updated_at=created_at,
    )


def _history(session, user, order, to_status: OrderStatuses, at: datetime):
    return OrderStatusHistoryFactory.create(
        session=session,
        order_id=order.id,
        to_status=to_status,
        from_status=OrderStatuses.READY if to_status == OrderStatuses.DELIVERED else OrderStatuses.NEW,
        changed_by_user_id=user.id,
        created_at=at,
    )


def _budget(session, user, order, **kwargs):
    return BudgetFactory.create(
        session=session,
        user_id=user.id,
        order_id=order.id,
        **kwargs,
    )


def _overview(
    client,
    auth_headers,
    date_from: str = "2026-10-01",
    date_to: str = "2026-10-31",
    granularity: str = "day",
):
    response = client.get(
        "/api/reports/overview",
        params={
            "date_from": date_from,
            "date_to": date_to,
            "granularity": granularity,
        },
        headers=auth_headers,
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_referral_breakdown_counts_range_and_tenant(
    client, db_session, auth_headers, test_user, other_user,
):
    customer = _customer(db_session, test_user)
    for source, day in [("instagram", 2), ("instagram", 3), ("walk_in", 4), (None, 5)]:
        _order(db_session, test_user, customer, created_at=_dt(2026, 10, day)).referral_source = source
    _order(db_session, test_user, customer, created_at=_dt(2026, 9, 30)).referral_source = "facebook"
    foreign_customer = _customer(db_session, other_user)
    _order(db_session, other_user, foreign_customer, created_at=_dt(2026, 10, 4)).referral_source = "google"
    db_session.flush()

    rows = _overview(client, auth_headers)["referral_sources"]
    by_source = {row["source"]: row for row in rows}
    assert len(rows) == 8
    assert by_source["instagram"]["orders"] == 2
    assert by_source["instagram"]["share_pct"] == 50.0
    assert by_source["walk_in"]["orders"] == 1
    assert by_source["missing"]["label"] == "Sin dato"
    assert by_source["missing"]["share_pct"] == 25.0
    assert by_source["google"]["orders"] == 0
    assert by_source["facebook"]["orders"] == 0
    assert all(row["share_pct"] == 0 for row in _overview(
        client, auth_headers, "2026-11-01", "2026-11-30"
    )["referral_sources"])


def test_closure_preserves_report_delivery_and_financial_attribution(
    client, db_session, auth_headers, test_user, monkeypatch,
):
    monkeypatch.setattr(email_service, "_send", lambda _message: None)
    order = _order(
        db_session, test_user, _customer(db_session, test_user),
        created_at=_dt(2026, 10, 2),
    )
    _budget(db_session, test_user, order, final_price=100)
    _history(db_session, test_user, order, OrderStatuses.PRINTING, _dt(2026, 10, 3))
    _history(db_session, test_user, order, OrderStatuses.DELIVERED, _dt(2026, 10, 7))
    url = f"/api/orders/{order.id}"
    assert client.patch(
        f"{url}/payment", json={"paid_amount": 100, "currency": "ARS"}, headers=auth_headers,
    ).status_code == 200
    october_before = _overview(client, auth_headers)
    november_before = _overview(client, auth_headers, "2026-11-01", "2026-11-30")
    assert october_before["by_status"] == [{"status": "delivered", "orders": 1, "revenue": 100}]
    assert october_before["production"] == {"delivered_orders": 1, "average_cycle_days": 5}
    assert october_before["financial"]["current"]["revenue"] == 100

    assert client.patch(f"{url}/status", json={"status": "closed"}, headers=auth_headers).status_code == 200
    closure = db_session.scalar(select(OrderStatusHistory).where(
        OrderStatusHistory.order_id == order.id, OrderStatusHistory.to_status == "closed",
    ))
    closure.created_at = _dt(2026, 11, 15)
    db_session.flush()
    october_after = _overview(client, auth_headers)
    november_after = _overview(client, auth_headers, "2026-11-01", "2026-11-30")
    assert october_after["by_status"] == [{"status": "closed", "orders": 1, "revenue": 100}]
    for before, after in ((october_before, october_after), (november_before, november_after)):
        for metric in ("production", "financial", "kpis"):
            assert before[metric] == after[metric]


class TestReportsAuth:
    @pytest.mark.parametrize(
        "path", ["/api/reports/overview", "/api/reports/export"]
    )
    def test_reports_requires_auth(self, client, path):
        response = client.get(
            path,
            params={"date_from": "2026-10-01", "date_to": "2026-10-31"},
        )
        assert response.status_code == 401


class TestReportsValidation:
    @pytest.mark.parametrize(
        "path", ["/api/reports/overview", "/api/reports/export"]
    )
    @pytest.mark.parametrize(
        "params",
        [
            {"date_to": "2026-10-31"},
            {"date_from": "not-a-date", "date_to": "2026-10-31"},
            {"date_from": "2026-10-31", "date_to": "2026-10-01"},
            {
                "date_from": "2026-10-01",
                "date_to": "2026-10-31",
                "granularity": "week",
            },
        ],
    )
    def test_reports_validation(self, client, auth_headers, path, params):
        response = client.get(path, params=params, headers=auth_headers)
        assert response.status_code == 422


class TestOverviewKpis:
    def test_overview_kpis(
        self, client, auth_headers, db_session, test_user
    ):
        customer = _customer(db_session, test_user)
        _order(
            db_session,
            test_user,
            customer,
            created_at=_dt(2026, 10, 3),
            status=OrderStatuses.NEW,
            total=100.0,
        )
        quoting = _order(
            db_session,
            test_user,
            customer,
            created_at=_dt(2026, 10, 4),
            status=OrderStatuses.QUOTING,
            total=999.0,
        )
        _budget(db_session, test_user, quoting, final_price=500.0)
        _order(
            db_session,
            test_user,
            customer,
            created_at=_dt(2026, 10, 5),
            status=OrderStatuses.DELIVERED,
        )
        cancelled = _order(
            db_session,
            test_user,
            customer,
            created_at=_dt(2026, 10, 6),
            status=OrderStatuses.CANCELLED,
        )
        _budget(db_session, test_user, cancelled, final_price=700.0)
        _order(
            db_session,
            test_user,
            customer,
            created_at=_dt(2026, 9, 30),
            status=OrderStatuses.NEW,
            total=1000.0,
        )

        data = _overview(client, auth_headers)

        assert data["kpis"] == {
            "orders": 3,
            "revenue": 600.0,
            "average_ticket": 200.0,
            "cancelled_orders": 1,
            "cancellation_rate": 25.0,
        }
        assert data["range"]["currency"] == "ARS"


class TestOverviewSeries:
    @pytest.mark.parametrize("granularity", ["day", "month"])
    def test_overview_series_day_and_month_zero_filled(
        self, client, auth_headers, db_session, test_user, granularity
    ):
        customer = _customer(db_session, test_user)
        _order(
            db_session,
            test_user,
            customer,
            created_at=_dt(2026, 10, 30, 12),
            status=OrderStatuses.NEW,
            total=10.0,
        )
        _order(
            db_session,
            test_user,
            customer,
            created_at=_dt(2026, 11, 2, 12),
            status=OrderStatuses.NEW,
            total=20.0,
        )
        _order(
            db_session,
            test_user,
            customer,
            created_at=_dt(2026, 11, 1, 12),
            status=OrderStatuses.CANCELLED,
            total=500.0,
        )
        _order(
            db_session,
            test_user,
            customer,
            created_at=_dt(2026, 10, 1, 12),
            status=OrderStatuses.NEW,
            total=999.0,
        )
        _order(
            db_session,
            test_user,
            customer,
            created_at=_dt(2026, 11, 30, 12),
            status=OrderStatuses.NEW,
            total=888.0,
        )

        data = _overview(
            client,
            auth_headers,
            date_from="2026-10-30",
            date_to="2026-11-02",
            granularity=granularity,
        )
        series = data["series"]

        if granularity == "day":
            assert series == [
                {"date": "2026-10-30", "orders": 1, "revenue": 10.0},
                {"date": "2026-10-31", "orders": 0, "revenue": 0.0},
                {"date": "2026-11-01", "orders": 0, "revenue": 0.0},
                {"date": "2026-11-02", "orders": 1, "revenue": 20.0},
            ]
        else:
            assert series == [
                {"date": "2026-10", "orders": 1, "revenue": 10.0},
                {"date": "2026-11", "orders": 1, "revenue": 20.0},
            ]


class TestOverviewBreakdowns:
    def test_overview_breakdowns(
        self, client, auth_headers, db_session, test_user
    ):
        customer = _customer(db_session, test_user)
        _order(
            db_session,
            test_user,
            customer,
            created_at=_dt(2026, 10, 2),
            category="print",
            status=OrderStatuses.NEW,
            total=100.0,
        )
        delivered = _order(
            db_session,
            test_user,
            customer,
            created_at=_dt(2026, 10, 3),
            category="print",
            status=OrderStatuses.DELIVERED,
        )
        _budget(db_session, test_user, delivered, final_price=300.0)
        _order(
            db_session,
            test_user,
            customer,
            created_at=_dt(2026, 10, 4),
            category="product",
            status=OrderStatuses.READY,
            total=50.0,
        )
        cancelled = _order(
            db_session,
            test_user,
            customer,
            created_at=_dt(2026, 10, 5),
            category="product",
            status=OrderStatuses.CANCELLED,
            total=999.0,
        )
        _budget(db_session, test_user, cancelled, final_price=999.0)

        data = _overview(client, auth_headers)

        assert data["by_category"] == [
            {"category": "print", "orders": 2, "revenue": 400.0},
            {"category": "product", "orders": 1, "revenue": 50.0},
        ]
        assert data["by_status"] == [
            {"status": OrderStatuses.NEW, "orders": 1, "revenue": 100.0},
            {"status": OrderStatuses.READY, "orders": 1, "revenue": 50.0},
            {"status": OrderStatuses.DELIVERED, "orders": 1, "revenue": 300.0},
        ]

        only_print = _overview(
            client,
            auth_headers,
            date_from="2026-10-01",
            date_to="2026-10-03",
        )
        assert only_print["by_category"] == [
            {"category": "print", "orders": 2, "revenue": 400.0},
            {"category": "product", "orders": 0, "revenue": 0.0},
        ]


class TestOverviewProduction:
    def test_overview_production_cycle_time(
        self, client, auth_headers, db_session, test_user
    ):
        customer = _customer(db_session, test_user)
        pre_range = _order(
            db_session,
            test_user,
            customer,
            created_at=_dt(2026, 9, 26),
            status=OrderStatuses.DELIVERED,
        )
        _history(db_session, test_user, pre_range, OrderStatuses.DELIVERED, _dt(2026, 10, 2))
        in_range = _order(
            db_session,
            test_user,
            customer,
            created_at=_dt(2026, 10, 1),
            status=OrderStatuses.DELIVERED,
        )
        _history(db_session, test_user, in_range, OrderStatuses.DELIVERED, _dt(2026, 10, 4))
        no_transition = _order(
            db_session,
            test_user,
            customer,
            created_at=_dt(2026, 9, 1),
            status=OrderStatuses.DELIVERED,
        )
        _history(
            db_session, test_user, no_transition, OrderStatuses.DELIVERED, _dt(2026, 9, 15)
        )
        later = _order(
            db_session,
            test_user,
            customer,
            created_at=_dt(2026, 10, 5),
            status=OrderStatuses.DELIVERED,
        )
        _history(db_session, test_user, later, OrderStatuses.DELIVERED, _dt(2026, 11, 2))

        data = _overview(client, auth_headers)
        assert data["production"]["delivered_orders"] == 2
        assert data["production"]["average_cycle_days"] == 4.5

        empty = _overview(
            client,
            auth_headers,
            date_from="2026-12-01",
            date_to="2026-12-31",
        )
        assert empty["production"] == {
            "delivered_orders": 0,
            "average_cycle_days": 0.0,
        }


class TestOverviewTopCustomers:
    def test_overview_top_customers(
        self, client, auth_headers, db_session, test_user
    ):
        def make(name: str, total: float, status: OrderStatuses = OrderStatuses.NEW):
            customer = CustomerFactory.create(
                session=db_session, user_id=test_user.id, name=name
            )
            _order(
                db_session,
                test_user,
                customer,
                created_at=_dt(2026, 10, 10),
                status=status,
                total=total,
            )
            return customer

        top = make("Cinco", 500.0)
        zoe = make("Zoe", 100.0)
        ana = make("Ana", 100.0)
        fourth = make("Cuatro", 50.0)
        fifth = make("Cinco B", 25.0)
        make("Sexto", 10.0)
        make("Cancelado", 999.0, status=OrderStatuses.CANCELLED)

        data = _overview(client, auth_headers)
        names = [item["customer_name"] for item in data["top_customers"]]

        assert names == ["Cinco", "Ana", "Zoe", "Cuatro", "Cinco B"]
        assert data["top_customers"][0]["customer_id"] == str(top.id)
        assert data["top_customers"][0]["orders"] == 1
        assert data["top_customers"][0]["revenue"] == 500.0
        assert data["top_customers"][1]["customer_id"] == str(ana.id)
        assert data["top_customers"][2]["customer_id"] == str(zoe.id)
        assert fourth.id and fifth.id  # keep references used above

        empty = _overview(
            client,
            auth_headers,
            date_from="2026-12-01",
            date_to="2026-12-31",
        )
        assert empty["top_customers"] == []


class TestOverviewTopProducts:
    def test_overview_top_products(
        self, client, auth_headers, db_session, test_user
    ):
        customer = _customer(db_session, test_user)
        llavero_id = "11111111-1111-1111-1111-111111111111"
        soporte_id = "22222222-2222-2222-2222-222222222222"

        OrderFactory.create(
            session=db_session,
            user_id=test_user.id,
            customer_id=customer.id,
            order_category="product",
            status=OrderStatuses.NEW,
            total=250.0,
            created_at=_dt(2026, 10, 10),
            updated_at=_dt(2026, 10, 10),
            line_items=[
                {
                    "product_id": llavero_id,
                    "name": "Llavero",
                    "quantity": 2,
                    "unit_price": 100.0,
                },
                {
                    "product_id": soporte_id,
                    "name": "Soporte",
                    "quantity": 1,
                    "unit_price": 50.0,
                },
            ],
        )
        OrderFactory.create(
            session=db_session,
            user_id=test_user.id,
            customer_id=customer.id,
            order_category="product",
            status=OrderStatuses.DELIVERED,
            total=100.0,
            created_at=_dt(2026, 10, 11),
            updated_at=_dt(2026, 10, 11),
            line_items=[
                {
                    "product_id": llavero_id,
                    "name": "Llavero",
                    "quantity": 1,
                    "unit_price": 100.0,
                }
            ],
        )
        maceta = FixedProductFactory.create(
            session=db_session,
            user_id=test_user.id,
            name="Maceta",
            price=75.0,
        )
        OrderFactory.create(
            session=db_session,
            user_id=test_user.id,
            customer_id=customer.id,
            order_category="product",
            status=OrderStatuses.READY,
            total=75.0,
            created_at=_dt(2026, 10, 12),
            updated_at=_dt(2026, 10, 12),
            fixed_product_id=maceta.id,
        )
        OrderFactory.create(
            session=db_session,
            user_id=test_user.id,
            customer_id=customer.id,
            order_category="product",
            status=OrderStatuses.CANCELLED,
            total=999.0,
            created_at=_dt(2026, 10, 13),
            updated_at=_dt(2026, 10, 13),
            line_items=[
                {
                    "product_id": soporte_id,
                    "name": "Soporte",
                    "quantity": 10,
                    "unit_price": 99.9,
                }
            ],
        )
        OrderFactory.create(
            session=db_session,
            user_id=test_user.id,
            customer_id=customer.id,
            order_category="product",
            status=OrderStatuses.NEW,
            total=500.0,
            created_at=_dt(2026, 9, 30),
            updated_at=_dt(2026, 9, 30),
            line_items=[
                {
                    "product_id": soporte_id,
                    "name": "Soporte",
                    "quantity": 5,
                    "unit_price": 100.0,
                }
            ],
        )

        data = _overview(client, auth_headers)
        products = data["top_products"]

        assert [item["name"] for item in products] == [
            "Llavero",
            "Maceta",
            "Soporte",
        ]
        assert products[0] == {
            "product_id": llavero_id,
            "name": "Llavero",
            "quantity": 3,
            "revenue": 300.0,
        }
        assert products[1]["product_id"] == str(maceta.id)
        assert products[1]["quantity"] == 1
        assert products[1]["revenue"] == 75.0
        assert products[2]["quantity"] == 1
        assert products[2]["revenue"] == 50.0

        empty = _overview(
            client,
            auth_headers,
            date_from="2026-12-01",
            date_to="2026-12-31",
        )
        assert empty["top_products"] == []


class TestOverviewMaterials:
    def test_overview_materials_consumption_only(
        self, client, auth_headers, db_session, test_user, other_user
    ):
        grilon_a = FilamentFactory.create(
            session=db_session,
            user_id=test_user.id,
            filament_type="PLA",
            brand="Grilon3",
        )
        grilon_b = FilamentFactory.create(
            session=db_session,
            user_id=test_user.id,
            filament_type="PLA",
            brand="Grilon3",
            color_name="PLA Azul",
        )
        petg = FilamentFactory.create(
            session=db_session,
            user_id=test_user.id,
            filament_type="PETG",
            brand="Sunlu",
        )
        create_consumption_movement(
            db_session,
            user_id=test_user.id,
            filament_id=grilon_a.id,
            quantity_grams=100.0,
            created_at=_dt(2026, 10, 5),
        )
        create_consumption_movement(
            db_session,
            user_id=test_user.id,
            filament_id=grilon_b.id,
            quantity_grams=50.0,
            created_at=_dt(2026, 10, 6),
        )
        create_consumption_movement(
            db_session,
            user_id=test_user.id,
            filament_id=petg.id,
            quantity_grams=25.0,
            created_at=_dt(2026, 10, 7),
        )
        StockMovementFactory.create(
            session=db_session,
            user_id=test_user.id,
            filament_id=grilon_a.id,
            movement_type="reversal",
            quantity_grams=100.0,
            created_by_user_id=test_user.id,
            created_at=_dt(2026, 10, 8),
        )
        StockMovementFactory.create(
            session=db_session,
            user_id=test_user.id,
            filament_id=grilon_a.id,
            movement_type="adjustment",
            quantity_grams=-30.0,
            created_by_user_id=test_user.id,
            created_at=_dt(2026, 10, 9),
        )
        foreign_filament = FilamentFactory.create(
            session=db_session,
            user_id=other_user.id,
            filament_type="ABS",
            brand="Foreign",
        )
        create_consumption_movement(
            db_session,
            user_id=other_user.id,
            filament_id=foreign_filament.id,
            quantity_grams=999.0,
            created_at=_dt(2026, 10, 5),
        )

        data = _overview(client, auth_headers)
        assert data["materials"] == {
            "total_grams": 175.0,
            "by_filament": [
                {
                    "filament_type": "PLA",
                    "brand": "Grilon3",
                    "color_name": grilon_a.color_name,
                    "color_hex": grilon_a.color_hex,
                    "grams": 100.0,
                    "movements": 1,
                },
                {
                    "filament_type": "PLA",
                    "brand": "Grilon3",
                    "color_name": "PLA Azul",
                    "color_hex": grilon_b.color_hex,
                    "grams": 50.0,
                    "movements": 1,
                },
                {
                    "filament_type": "PETG",
                    "brand": "Sunlu",
                    "color_name": petg.color_name,
                    "color_hex": petg.color_hex,
                    "grams": 25.0,
                    "movements": 1,
                },
            ],
        }

        empty = _overview(
            client,
            auth_headers,
            date_from="2026-12-01",
            date_to="2026-12-31",
        )
        assert empty["materials"] == {"total_grams": 0.0, "by_filament": []}


class TestExportCsv:
    def test_export_csv_contract(
        self, client, auth_headers, db_session, test_user
    ):
        customer = _customer(db_session, test_user)
        _order(
            db_session,
            test_user,
            customer,
            created_at=_dt(2026, 10, 1, 12),
            status=OrderStatuses.NEW,
            total=100.0,
        )
        _order(
            db_session,
            test_user,
            customer,
            created_at=_dt(2026, 10, 3, 12),
            status=OrderStatuses.NEW,
            total=20.5,
        )
        _order(
            db_session,
            test_user,
            customer,
            created_at=_dt(2026, 10, 4, 12),
            status=OrderStatuses.CANCELLED,
            total=999.0,
        )

        params = {
            "date_from": "2026-10-01",
            "date_to": "2026-10-05",
            "granularity": "day",
        }
        overview = _overview(
            client,
            auth_headers,
            params["date_from"],
            params["date_to"],
            params["granularity"],
        )
        response = client.get(
            "/api/reports/export", params=params, headers=auth_headers
        )

        assert response.status_code == 200
        assert response.headers["content-type"] == "text/csv; charset=utf-8"
        assert (
            'attachment; filename="reporte_2026-10-01_2026-10-05_day.csv"'
            in response.headers["content-disposition"]
        )

        raw = response.content
        assert raw.startswith(b"\xef\xbb\xbf")
        text = raw.decode("utf-8-sig")
        assert text.splitlines()[0] == "date,orders,revenue"

        rows = list(csv.reader(io.StringIO(text)))
        assert rows[0] == ["date", "orders", "revenue"]
        assert len(rows) == 1 + len(overview["series"])
        for row, point in zip(rows[1:], overview["series"]):
            assert row[0] == point["date"]
            assert int(row[1]) == point["orders"]
            assert row[2] == f'{point["revenue"]:.2f}'


class TestTenantIsolation:
    def test_reports_tenant_isolation(
        self, client, auth_headers, db_session, test_user, other_user
    ):
        own_customer = _customer(db_session, test_user)
        _order(
            db_session,
            test_user,
            own_customer,
            created_at=_dt(2026, 10, 5),
            status=OrderStatuses.NEW,
            total=40.0,
        )

        foreign_customer = _customer(db_session, other_user)
        foreign = _order(
            db_session,
            other_user,
            foreign_customer,
            created_at=_dt(2026, 10, 6),
            category="print",
            status=OrderStatuses.DELIVERED,
            total=777.0,
            delivery_envio=10.0,
        )
        _budget(db_session, other_user, foreign, final_price=888.0)
        _history(db_session, other_user, foreign, OrderStatuses.PRINTING, _dt(2026, 10, 7))
        _history(db_session, other_user, foreign, OrderStatuses.DELIVERED, _dt(2026, 10, 8))
        foreign_filament = FilamentFactory.create(
            session=db_session,
            user_id=other_user.id,
            filament_type="ABS",
            brand="Foreign",
        )
        create_consumption_movement(
            db_session,
            user_id=other_user.id,
            filament_id=foreign_filament.id,
            quantity_grams=500.0,
            created_at=_dt(2026, 10, 9),
        )

        data = _overview(client, auth_headers)
        assert data["kpis"]["orders"] == 1
        assert data["kpis"]["revenue"] == 40.0
        assert all(
            point["orders"] in (0, 1) and point["revenue"] <= 40.0
            for point in data["series"]
        )
        assert data["top_customers"] == [
            {
                "customer_id": str(own_customer.id),
                "customer_name": own_customer.name,
                "orders": 1,
                "revenue": 40.0,
            }
        ]
        assert data["materials"] == {"total_grams": 0.0, "by_filament": []}
        assert data["production"] == {
            "delivered_orders": 0,
            "average_cycle_days": 0.0,
        }
        assert data["financial"]["current"]["cohort_orders"] == 0
        assert data["financial"]["current"]["revenue"] == 0.0

        export = client.get(
            "/api/reports/export",
            params={"date_from": "2026-10-01", "date_to": "2026-10-31"},
            headers=auth_headers,
        )
        exported = list(
            csv.reader(io.StringIO(export.content.decode("utf-8-sig")))
        )
        assert sum(int(row[1]) for row in exported[1:]) == 1
        assert all(row[2] != "888.00" for row in exported[1:])


class TestFinancialAdditive:
    def test_financial_response_is_additive(
        self, client, auth_headers, db_session, test_user
    ):
        customer = _customer(db_session, test_user)
        order = _order(
            db_session,
            test_user,
            customer,
            created_at=_dt(2026, 10, 5),
            status=OrderStatuses.DELIVERED,
        )
        _budget(db_session, test_user, order, final_price=100.0)
        _history(db_session, test_user, order, OrderStatuses.PRINTING, _dt(2026, 10, 6))
        _history(db_session, test_user, order, OrderStatuses.DELIVERED, _dt(2026, 10, 7))

        data = _overview(client, auth_headers)
        assert set(data) == {
            "as_of",
            "range",
            "kpis",
            "series",
            "by_category",
            "by_status",
            "production",
            "financial",
            "top_customers",
            "top_products",
            "materials",
            "referral_sources",
        }
        assert set(data["financial"]) == {
            "current",
            "previous",
            "growth",
            "previous_range",
        }
        assert data["kpis"]["orders"] == 1
        assert data["production"]["delivered_orders"] == 1

        export = client.get(
            "/api/reports/export",
            params={"date_from": "2026-10-01", "date_to": "2026-10-31"},
            headers=auth_headers,
        )
        assert export.content.decode("utf-8-sig").splitlines()[0] == (
            "date,orders,revenue"
        )


class TestFinancialCohort:
    def test_financial_cohort_membership(
        self, client, auth_headers, db_session, test_user
    ):
        customer = _customer(db_session, test_user)

        included = _order(
            db_session, test_user, customer, created_at=_dt(2026, 10, 1)
        )
        _budget(db_session, test_user, included, final_price=100.0)
        _history(
            db_session, test_user, included, OrderStatuses.PRINTING, _dt(2026, 10, 5)
        )
        _history(
            db_session, test_user, included, OrderStatuses.DELIVERED, _dt(2026, 10, 10)
        )

        product = _order(
            db_session,
            test_user,
            customer,
            created_at=_dt(2026, 10, 1),
            category="product",
        )
        _budget(db_session, test_user, product, final_price=200.0)
        _history(db_session, test_user, product, OrderStatuses.PRINTING, _dt(2026, 10, 5))
        _history(db_session, test_user, product, OrderStatuses.DELIVERED, _dt(2026, 10, 10))

        cancelled = _order(
            db_session,
            test_user,
            customer,
            created_at=_dt(2026, 10, 1),
            status=OrderStatuses.CANCELLED,
        )
        _budget(db_session, test_user, cancelled, final_price=300.0)
        _history(
            db_session, test_user, cancelled, OrderStatuses.PRINTING, _dt(2026, 10, 5)
        )
        _history(
            db_session, test_user, cancelled, OrderStatuses.DELIVERED, _dt(2026, 10, 10)
        )

        never_delivered = _order(
            db_session,
            test_user,
            customer,
            created_at=_dt(2026, 10, 1),
            status=OrderStatuses.READY,
        )
        _budget(db_session, test_user, never_delivered, final_price=400.0)
        _history(
            db_session, test_user, never_delivered, OrderStatuses.PRINTING, _dt(2026, 10, 5)
        )

        no_printing = _order(
            db_session, test_user, customer, created_at=_dt(2026, 10, 1)
        )
        _budget(db_session, test_user, no_printing, final_price=500.0)
        _history(
            db_session, test_user, no_printing, OrderStatuses.DELIVERED, _dt(2026, 10, 10)
        )

        no_budget = _order(
            db_session, test_user, customer, created_at=_dt(2026, 10, 1)
        )
        _history(
            db_session, test_user, no_budget, OrderStatuses.PRINTING, _dt(2026, 10, 5)
        )
        _history(
            db_session, test_user, no_budget, OrderStatuses.DELIVERED, _dt(2026, 10, 10)
        )

        financial = _overview(client, auth_headers)["financial"]["current"]
        assert financial["cohort_orders"] == 1
        assert financial["revenue"] == 100.0

        empty = _overview(
            client,
            auth_headers,
            date_from="2026-12-01",
            date_to="2026-12-31",
        )["financial"]["current"]
        assert empty["cohort_orders"] == 0

    def test_financial_earliest_printing_attribution(
        self, client, auth_headers, db_session, test_user
    ):
        customer = _customer(db_session, test_user)

        early_outside = _order(
            db_session,
            test_user,
            customer,
            created_at=_dt(2026, 10, 20),
            status=OrderStatuses.DELIVERED,
        )
        _budget(db_session, test_user, early_outside, final_price=999.0)
        _history(
            db_session, test_user, early_outside, OrderStatuses.PRINTING, _dt(2026, 9, 30)
        )
        _history(
            db_session, test_user, early_outside, OrderStatuses.PRINTING, _dt(2026, 10, 5)
        )
        _history(
            db_session, test_user, early_outside, OrderStatuses.DELIVERED, _dt(2026, 10, 25)
        )

        created_outside = _order(
            db_session,
            test_user,
            customer,
            created_at=_dt(2026, 9, 1),
            status=OrderStatuses.DELIVERED,
        )
        _budget(db_session, test_user, created_outside, final_price=100.0)
        _history(
            db_session, test_user, created_outside, OrderStatuses.PRINTING, _dt(2026, 10, 5)
        )
        _history(
            db_session, test_user, created_outside, OrderStatuses.DELIVERED, _dt(2026, 11, 1)
        )

        repeated = _order(
            db_session,
            test_user,
            customer,
            created_at=_dt(2026, 12, 1),
            status=OrderStatuses.DELIVERED,
        )
        _budget(db_session, test_user, repeated, final_price=50.0)
        _history(db_session, test_user, repeated, OrderStatuses.PRINTING, _dt(2026, 10, 6))
        _history(db_session, test_user, repeated, OrderStatuses.PRINTING, _dt(2026, 10, 20))
        _history(
            db_session, test_user, repeated, OrderStatuses.DELIVERED, _dt(2026, 10, 22)
        )

        financial = _overview(client, auth_headers)["financial"]["current"]
        assert financial["cohort_orders"] == 2
        assert financial["revenue"] == 150.0


class TestFinancialValues:
    def test_financial_revenue_cost_canonical_breakdown(
        self, client, auth_headers, db_session, test_user
    ):
        customer = _customer(db_session, test_user)
        order = _order(
            db_session,
            test_user,
            customer,
            created_at=_dt(2026, 10, 1),
            status=OrderStatuses.DELIVERED,
            total=9999.0,
            delivery_envio=20.0,
            delivery_embalaje=5.0,
        )
        _budget(
            db_session,
            test_user,
            order,
            version=1,
            final_price=100.0,
            currency="ARS",
        )
        _budget(
            db_session,
            test_user,
            order,
            version=2,
            final_price=300.0,
            currency="ARS",
            manual_filament_cost=50.0,
            hours=2,
            minutes=30,
            extra_costs=10.0,
            assembly_cost=5.0,
            sanding_cost=2.0,
            painting_cost=3.0,
            error_margin_percent=10.0,
            electricity_price_kwh=100.0,
            power_watts=200.0,
            lifespan_hours=1000.0,
            spare_parts_cost=10000.0,
        )
        _history(db_session, test_user, order, OrderStatuses.PRINTING, _dt(2026, 10, 5))
        _history(db_session, test_user, order, OrderStatuses.DELIVERED, _dt(2026, 10, 10))

        null_charges = _order(
            db_session, test_user, customer, created_at=_dt(2026, 10, 1)
        )
        _budget(db_session, test_user, null_charges, final_price=50.0)
        _history(
            db_session, test_user, null_charges, OrderStatuses.PRINTING, _dt(2026, 10, 5)
        )
        _history(
            db_session, test_user, null_charges, OrderStatuses.DELIVERED, _dt(2026, 10, 10)
        )

        financial = _overview(client, auth_headers)["financial"]["current"]
        assert financial["revenue"] == 370.0
        assert financial["cost"] == 162.5
        assert financial["gross_profit"] == 207.5
        assert financial["margin_pct"] == 56.1
        assert financial["average_ticket"] == 185.0

    def test_financial_cost_parity_with_compute_budget_breakdown(
        self, client, auth_headers, db_session, test_user
    ):
        budget_parameters = BudgetParameters(
            user_id=test_user.id,
            currency="ARS",
            electricity_price_kwh=140.0,
            error_margin_percent=5.0,
        )
        db_session.add(budget_parameters)
        db_session.flush()

        customer = _customer(db_session, test_user)
        order = _order(
            db_session,
            test_user,
            customer,
            created_at=_dt(2026, 10, 1),
            delivery_embalaje=2.5,
        )
        budget = _budget(
            db_session,
            test_user,
            order,
            final_price=500.0,
            filament_items=[
                {"product_name": "PLA", "grams": 100.0, "cost": 20.0}
            ],
            hours=3,
            minutes=15,
            extra_costs=7.0,
            assembly_cost=4.0,
            sanding_cost=1.0,
            painting_cost=2.0,
            error_margin_percent=8.0,
            margin_multiplier=4.0,
            electricity_price_kwh=None,
            power_watts=None,
        )
        _history(db_session, test_user, order, OrderStatuses.PRINTING, _dt(2026, 10, 5))
        _history(db_session, test_user, order, OrderStatuses.DELIVERED, _dt(2026, 10, 10))

        from tests.conftest import AsyncSessionWrapper

        async_db = AsyncSessionWrapper(db_session)
        reference = asyncio.run(compute_budget_breakdown(async_db, budget))

        financial = _overview(client, auth_headers)["financial"]["current"]
        assert financial["cost"] == pytest.approx(
            reference["total_before_margin"] + 2.5, abs=0.01
        )

    def test_financial_no_parameter_writes(
        self, client, auth_headers, db_session, test_user
    ):
        customer = _customer(db_session, test_user)
        order = _order(
            db_session, test_user, customer, created_at=_dt(2026, 10, 1)
        )
        _budget(
            db_session,
            test_user,
            order,
            final_price=100.0,
            hours=1,
            minutes=0,
            electricity_price_kwh=None,
            power_watts=None,
        )
        _history(db_session, test_user, order, OrderStatuses.PRINTING, _dt(2026, 10, 5))
        _history(db_session, test_user, order, OrderStatuses.DELIVERED, _dt(2026, 10, 10))

        financial = _overview(client, auth_headers)["financial"]["current"]

        params_count = db_session.execute(
            select(func.count(BudgetParameters.id)).where(
                BudgetParameters.user_id == test_user.id
            )
        ).scalar_one()
        assert params_count == 0
        assert financial["cost"] == pytest.approx(54.10, abs=0.02)

    def test_financial_gross_profit_and_margin(
        self, client, auth_headers, db_session, test_user
    ):
        customer = _customer(db_session, test_user)

        negative = _order(
            db_session, test_user, customer, created_at=_dt(2026, 10, 1)
        )
        _budget(
            db_session,
            test_user,
            negative,
            final_price=50.0,
            manual_filament_cost=100.0,
            error_margin_percent=0.0,
        )
        _history(
            db_session, test_user, negative, OrderStatuses.PRINTING, _dt(2026, 10, 5)
        )
        _history(
            db_session, test_user, negative, OrderStatuses.DELIVERED, _dt(2026, 10, 10)
        )

        october = _overview(client, auth_headers)["financial"]["current"]
        assert october["gross_profit"] == -50.0
        assert october["margin_pct"] == -100.0

        zero = _order(
            db_session, test_user, customer, created_at=_dt(2026, 11, 1)
        )
        _budget(db_session, test_user, zero, final_price=0.0)
        _history(db_session, test_user, zero, OrderStatuses.PRINTING, _dt(2026, 11, 5))
        _history(db_session, test_user, zero, OrderStatuses.DELIVERED, _dt(2026, 11, 10))

        november = _overview(
            client,
            auth_headers,
            date_from="2026-11-01",
            date_to="2026-11-30",
        )["financial"]["current"]
        assert november["revenue"] == 0.0
        assert november["margin_pct"] == 0.0

    def test_financial_unbudgeted_delivered(
        self, client, auth_headers, db_session, test_user
    ):
        customer = _customer(db_session, test_user)

        budgeted = _order(
            db_session, test_user, customer, created_at=_dt(2026, 10, 1)
        )
        _budget(db_session, test_user, budgeted, final_price=100.0)
        _history(
            db_session, test_user, budgeted, OrderStatuses.PRINTING, _dt(2026, 10, 5)
        )
        _history(
            db_session, test_user, budgeted, OrderStatuses.DELIVERED, _dt(2026, 10, 10)
        )

        unbudgeted = _order(
            db_session, test_user, customer, created_at=_dt(2026, 10, 1)
        )
        _history(
            db_session, test_user, unbudgeted, OrderStatuses.PRINTING, _dt(2026, 10, 5)
        )
        _history(
            db_session, test_user, unbudgeted, OrderStatuses.DELIVERED, _dt(2026, 10, 10)
        )

        product = _order(
            db_session,
            test_user,
            customer,
            created_at=_dt(2026, 10, 1),
            category="product",
        )
        _history(db_session, test_user, product, OrderStatuses.PRINTING, _dt(2026, 10, 5))
        _history(db_session, test_user, product, OrderStatuses.DELIVERED, _dt(2026, 10, 10))

        cancelled = _order(
            db_session,
            test_user,
            customer,
            created_at=_dt(2026, 10, 1),
            status=OrderStatuses.CANCELLED,
        )
        _history(
            db_session, test_user, cancelled, OrderStatuses.PRINTING, _dt(2026, 10, 5)
        )
        _history(
            db_session, test_user, cancelled, OrderStatuses.DELIVERED, _dt(2026, 10, 10)
        )

        early = _order(
            db_session, test_user, customer, created_at=_dt(2026, 10, 1)
        )
        _history(db_session, test_user, early, OrderStatuses.PRINTING, _dt(2026, 9, 5))
        _history(db_session, test_user, early, OrderStatuses.DELIVERED, _dt(2026, 10, 10))

        not_delivered = _order(
            db_session, test_user, customer, created_at=_dt(2026, 10, 1)
        )
        _history(
            db_session, test_user, not_delivered, OrderStatuses.PRINTING, _dt(2026, 10, 5)
        )

        financial = _overview(client, auth_headers)["financial"]["current"]
        assert financial["cohort_orders"] == 1
        assert financial["unbudgeted_delivered"] == 1
        assert (
            financial["cohort_orders"] + financial["unbudgeted_delivered"] == 2
        )
        assert financial["revenue"] == 100.0


class TestFinancialPreviousWindow:
    @pytest.mark.parametrize(
        "date_from,date_to,expected_from,expected_to",
        [
            ("2026-10-01", "2026-10-31", "2026-09-01", "2026-09-30"),
            ("2026-09-01", "2026-09-30", "2026-08-01", "2026-08-31"),
            ("2026-11-01", "2026-11-15", "2026-10-17", "2026-10-31"),
            ("2026-07-01", "2026-09-28", "2026-04-02", "2026-06-30"),
            ("2026-10-15", "2026-10-15", "2026-10-14", "2026-10-14"),
            ("2028-02-01", "2028-02-29", "2028-01-01", "2028-01-31"),
        ],
    )
    @pytest.mark.parametrize("granularity", ["day", "month"])
    def test_financial_previous_window_arithmetic(
        self,
        client,
        auth_headers,
        date_from,
        date_to,
        expected_from,
        expected_to,
        granularity,
    ):
        assert previous_window(
            date.fromisoformat(date_from), date.fromisoformat(date_to)
        ) == (
            date.fromisoformat(expected_from),
            date.fromisoformat(expected_to),
        )
        data = _overview(
            client, auth_headers, date_from, date_to, granularity
        )
        assert data["financial"]["previous_range"] == {
            "date_from": expected_from,
            "date_to": expected_to,
        }

    def test_financial_previous_values_same_rules(
        self, client, auth_headers, db_session, test_user
    ):
        customer = _customer(db_session, test_user)

        current = _order(
            db_session, test_user, customer, created_at=_dt(2026, 10, 1)
        )
        _budget(db_session, test_user, current, final_price=100.0)
        _history(
            db_session, test_user, current, OrderStatuses.PRINTING, _dt(2026, 10, 5)
        )
        _history(
            db_session, test_user, current, OrderStatuses.DELIVERED, _dt(2026, 10, 10)
        )

        previous = _order(
            db_session, test_user, customer, created_at=_dt(2026, 9, 1)
        )
        _budget(
            db_session,
            test_user,
            previous,
            final_price=200.0,
            manual_filament_cost=50.0,
            error_margin_percent=0.0,
        )
        _history(
            db_session, test_user, previous, OrderStatuses.PRINTING, _dt(2026, 9, 5)
        )
        _history(
            db_session, test_user, previous, OrderStatuses.DELIVERED, _dt(2026, 9, 20)
        )

        previous_unbudgeted = _order(
            db_session, test_user, customer, created_at=_dt(2026, 9, 1)
        )
        _history(
            db_session,
            test_user,
            previous_unbudgeted,
            OrderStatuses.PRINTING,
            _dt(2026, 9, 6),
        )
        _history(
            db_session,
            test_user,
            previous_unbudgeted,
            OrderStatuses.DELIVERED,
            _dt(2026, 9, 21),
        )

        financial = _overview(client, auth_headers)["financial"]
        assert financial["previous"] == {
            "revenue": 200.0,
            "cost": 50.0,
            "gross_profit": 150.0,
            "margin_pct": 75.0,
            "average_ticket": 200.0,
            "cohort_orders": 1,
            "delivered_orders": 2,
            "unbudgeted_delivered": 1,
        }

        empty = _overview(
            client,
            auth_headers,
            date_from="2026-12-01",
            date_to="2026-12-31",
        )["financial"]["previous"]
        assert empty == {
            "revenue": 0.0,
            "cost": 0.0,
            "gross_profit": 0.0,
            "margin_pct": 0.0,
            "average_ticket": 0.0,
            "cohort_orders": 0,
            "delivered_orders": 0,
            "unbudgeted_delivered": 0,
        }


class TestFinancialGrowth:
    def test_financial_growth_rule(
        self, client, auth_headers, db_session, test_user
    ):
        customer = _customer(db_session, test_user)

        previous = _order(
            db_session, test_user, customer, created_at=_dt(2026, 9, 1)
        )
        _budget(
            db_session,
            test_user,
            previous,
            final_price=100.0,
            manual_filament_cost=20.0,
            error_margin_percent=0.0,
        )
        _history(db_session, test_user, previous, OrderStatuses.PRINTING, _dt(2026, 9, 5))
        _history(db_session, test_user, previous, OrderStatuses.DELIVERED, _dt(2026, 9, 10))

        first = _order(
            db_session, test_user, customer, created_at=_dt(2026, 10, 1)
        )
        _budget(
            db_session,
            test_user,
            first,
            final_price=150.0,
            manual_filament_cost=30.0,
            error_margin_percent=0.0,
        )
        _history(db_session, test_user, first, OrderStatuses.PRINTING, _dt(2026, 10, 5))
        _history(db_session, test_user, first, OrderStatuses.DELIVERED, _dt(2026, 10, 10))

        second = _order(
            db_session, test_user, customer, created_at=_dt(2026, 10, 2)
        )
        _history(db_session, test_user, second, OrderStatuses.PRINTING, _dt(2026, 10, 6))
        _history(db_session, test_user, second, OrderStatuses.DELIVERED, _dt(2026, 10, 11))

        growth = _overview(client, auth_headers)["financial"]["growth"]
        assert set(growth) == {
            "gross_profit_pct",
            "average_ticket_pct",
            "delivered_orders_pct",
        }
        assert growth["gross_profit_pct"] == 50.0
        assert growth["average_ticket_pct"] == 50.0
        assert growth["delivered_orders_pct"] == 100.0
        for value in growth.values():
            assert value is None or (isinstance(value, float) and value == value)

        empty_previous = _overview(
            client,
            auth_headers,
            date_from="2026-12-01",
            date_to="2026-12-31",
        )["financial"]["growth"]
        assert empty_previous == {
            "gross_profit_pct": None,
            "average_ticket_pct": None,
            "delivered_orders_pct": None,
        }

        negative = _overview(
            client,
            auth_headers,
            date_from="2026-11-01",
            date_to="2026-11-30",
        )["financial"]["growth"]
        assert negative["gross_profit_pct"] == -100.0
        assert negative["average_ticket_pct"] == -100.0
        assert negative["delivered_orders_pct"] == -100.0

        assert growth_pct(10.0, 10.0) == 0.0
        assert growth_pct(0.0, 0.0) is None
        assert growth_pct(5.0, 0.0) is None
        assert growth_pct(0.0, 5.0) == -100.0


class TestFinancialAverageTicket:
    def test_financial_average_ticket_denominator(
        self, client, auth_headers, db_session, test_user
    ):
        customer = _customer(db_session, test_user)

        cohort = _order(
            db_session, test_user, customer, created_at=_dt(2026, 10, 1)
        )
        _budget(db_session, test_user, cohort, final_price=100.0)
        _history(db_session, test_user, cohort, OrderStatuses.PRINTING, _dt(2026, 10, 5))
        _history(db_session, test_user, cohort, OrderStatuses.DELIVERED, _dt(2026, 10, 10))

        _order(
            db_session,
            test_user,
            customer,
            created_at=_dt(2026, 10, 2),
            status=OrderStatuses.NEW,
            total=50.0,
        )

        data = _overview(client, auth_headers)
        financial = data["financial"]["current"]
        assert financial["cohort_orders"] == 1
        assert financial["average_ticket"] == 100.0
        assert data["kpis"]["orders"] == 2
        assert data["kpis"]["average_ticket"] == 75.0
        assert financial["delivered_orders"] == 1
        assert financial["average_ticket"] != data["kpis"]["average_ticket"]

        empty = _overview(
            client,
            auth_headers,
            date_from="2026-12-01",
            date_to="2026-12-31",
        )["financial"]["current"]
        assert empty["cohort_orders"] == 0
        assert empty["average_ticket"] == 0.0


class TestFinancialDeliveredVsCohort:
    def test_financial_delivered_vs_cohort_date_bases(
        self, client, auth_headers, db_session, test_user
    ):
        customer = _customer(db_session, test_user)

        printed_current = _order(
            db_session, test_user, customer, created_at=_dt(2026, 10, 1)
        )
        _budget(db_session, test_user, printed_current, final_price=100.0)
        _history(
            db_session, test_user, printed_current, OrderStatuses.PRINTING, _dt(2026, 10, 5)
        )
        _history(
            db_session,
            test_user,
            printed_current,
            OrderStatuses.DELIVERED,
            _dt(2026, 11, 10),
        )

        delivered_current = _order(
            db_session, test_user, customer, created_at=_dt(2026, 9, 1)
        )
        _budget(db_session, test_user, delivered_current, final_price=200.0)
        _history(
            db_session, test_user, delivered_current, OrderStatuses.PRINTING, _dt(2026, 9, 5)
        )
        _history(
            db_session,
            test_user,
            delivered_current,
            OrderStatuses.DELIVERED,
            _dt(2026, 10, 10),
        )

        both = _order(
            db_session, test_user, customer, created_at=_dt(2026, 10, 1)
        )
        _budget(db_session, test_user, both, final_price=300.0)
        _history(db_session, test_user, both, OrderStatuses.PRINTING, _dt(2026, 10, 5))
        _history(db_session, test_user, both, OrderStatuses.DELIVERED, _dt(2026, 10, 20))

        product = _order(
            db_session,
            test_user,
            customer,
            created_at=_dt(2026, 10, 1),
            category="product",
        )
        _history(db_session, test_user, product, OrderStatuses.PRINTING, _dt(2026, 10, 6))
        _history(
            db_session, test_user, product, OrderStatuses.DELIVERED, _dt(2026, 10, 25)
        )

        data = _overview(client, auth_headers)
        financial = data["financial"]["current"]
        assert financial["cohort_orders"] == 2
        assert financial["delivered_orders"] == 3
        assert financial["delivered_orders"] == data["production"]["delivered_orders"]


class TestFinancialTenantIsolation:
    def test_financial_tenant_isolation(
        self, client, auth_headers, db_session, test_user, other_user
    ):
        foreign_customer = _customer(db_session, other_user)

        foreign_current = _order(
            db_session, other_user, foreign_customer, created_at=_dt(2026, 10, 1)
        )
        _budget(
            db_session, other_user, foreign_current, final_price=777.0
        )
        _history(
            db_session, other_user, foreign_current, OrderStatuses.PRINTING, _dt(2026, 10, 5)
        )
        _history(
            db_session,
            other_user,
            foreign_current,
            OrderStatuses.DELIVERED,
            _dt(2026, 10, 10),
        )

        foreign_unbudgeted = _order(
            db_session, other_user, foreign_customer, created_at=_dt(2026, 10, 1)
        )
        _history(
            db_session,
            other_user,
            foreign_unbudgeted,
            OrderStatuses.PRINTING,
            _dt(2026, 10, 6),
        )
        _history(
            db_session,
            other_user,
            foreign_unbudgeted,
            OrderStatuses.DELIVERED,
            _dt(2026, 10, 11),
        )

        foreign_previous = _order(
            db_session, other_user, foreign_customer, created_at=_dt(2026, 9, 1)
        )
        _budget(
            db_session, other_user, foreign_previous, final_price=555.0
        )
        _history(
            db_session, other_user, foreign_previous, OrderStatuses.PRINTING, _dt(2026, 9, 5)
        )
        _history(
            db_session,
            other_user,
            foreign_previous,
            OrderStatuses.DELIVERED,
            _dt(2026, 9, 10),
        )

        financial = _overview(client, auth_headers)["financial"]
        assert financial["current"] == {
            "revenue": 0.0,
            "cost": 0.0,
            "gross_profit": 0.0,
            "margin_pct": 0.0,
            "average_ticket": 0.0,
            "cohort_orders": 0,
            "delivered_orders": 0,
            "unbudgeted_delivered": 0,
        }
        assert financial["previous"]["cohort_orders"] == 0
        assert financial["previous"]["revenue"] == 0.0
        assert financial["previous"]["unbudgeted_delivered"] == 0
        assert financial["growth"] == {
            "gross_profit_pct": None,
            "average_ticket_pct": None,
            "delivered_orders_pct": None,
        }


class TestFinancialCurrency:
    def test_financial_currency_nominal(
        self, client, auth_headers, db_session, test_user
    ):
        customer = _customer(db_session, test_user)

        ars = _order(
            db_session, test_user, customer, created_at=_dt(2026, 10, 1)
        )
        _budget(
            db_session, test_user, ars, final_price=100.0, currency="ARS"
        )
        _history(db_session, test_user, ars, OrderStatuses.PRINTING, _dt(2026, 10, 5))
        _history(db_session, test_user, ars, OrderStatuses.DELIVERED, _dt(2026, 10, 10))

        usd = _order(
            db_session, test_user, customer, created_at=_dt(2026, 10, 1)
        )
        _budget(
            db_session, test_user, usd, final_price=50.0, currency="USD"
        )
        _history(db_session, test_user, usd, OrderStatuses.PRINTING, _dt(2026, 10, 6))
        _history(db_session, test_user, usd, OrderStatuses.DELIVERED, _dt(2026, 10, 11))

        data = _overview(client, auth_headers)
        assert data["range"]["currency"] == "ARS"
        assert data["financial"]["current"]["revenue"] == 150.0
        assert data["financial"]["current"]["cohort_orders"] == 2
