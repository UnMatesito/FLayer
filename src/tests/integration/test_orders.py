import io
import json
from PIL import Image

import pytest
from sqlalchemy import func, select

from backend.models.customer import Customer
from backend.models.order import Order
from backend.models.order_status import OrderStatuses
from tests.factories.customer_factory import CustomerFactory
from tests.factories.order_factory import OrderFactory
from tests.factories.schema_factories import OrderCreateFactory, PublicOrderCreateFactory
from tests.factories.store_token_factory import StoreTokenFactory
from backend.services import order_attachment_service
from backend.api import orders as orders_api


@pytest.fixture
def store_token_user(db_session, test_user):
    return StoreTokenFactory.create(session=db_session, user_id=test_user.id)


@pytest.fixture
def store_token(store_token_user):
    return store_token_user.token


class TestCreateOrderPublic:
    def test_create_order_impresion3d_valid(self, client, db_session, store_token):
        body = PublicOrderCreateFactory.build(
            work_type="impresion_3d", token=store_token
        )
        resp = client.post("/api/public/orders", json=body.model_dump(mode="json"))
        assert resp.status_code == 201
        data = resp.json()
        assert data["work_type"] == "impresion_3d"
        assert data["status"] == OrderStatuses.NEW
        assert data["client_notified"] is True

        result = db_session.execute(select(Customer).where(Customer.email == body.customer.email))
        customer = result.scalar_one_or_none()
        assert customer is not None

        result = db_session.execute(select(Order).where(Order.id == data["id"]))
        order = result.scalar_one_or_none()
        assert order is not None

    def test_create_order_diseno3d_valid(self, client, db_session, store_token):
        body = PublicOrderCreateFactory.build(
            work_type="diseno_3d", token=store_token
        )
        resp = client.post("/api/public/orders", json=body.model_dump(mode="json"))
        assert resp.status_code == 201
        data = resp.json()
        assert data["work_type"] == "diseno_3d"
        assert data["status"] == OrderStatuses.NEW

    def test_create_order_invalid_email(self, client, store_token):
        body = PublicOrderCreateFactory.build(token=store_token)
        payload = body.model_dump(mode="json")
        payload["customer"]["email"] = "not-an-email"
        resp = client.post("/api/public/orders", json=payload)
        assert resp.status_code == 422

    def test_create_order_empty_name(self, client, store_token):
        body = PublicOrderCreateFactory.build(token=store_token)
        payload = body.model_dump(mode="json")
        payload["customer"]["name"] = "   "
        resp = client.post("/api/public/orders", json=payload)
        assert resp.status_code == 422

    def test_create_order_file_too_large(self, client, store_token):
        body = PublicOrderCreateFactory.build(token=store_token)
        payload = body.model_dump(mode="json")
        payload["files"] = [
            {"filename": f"part{i}.stl", "url": f"https://drive.google.com/part{i}.stl"}
            for i in range(11)
        ]
        resp = client.post("/api/public/orders", json=payload)
        assert resp.status_code == 422

    def test_customer_reused_by_email(self, client, db_session, store_token):
        body = PublicOrderCreateFactory.build(token=store_token)
        payload = body.model_dump(mode="json")
        resp1 = client.post("/api/public/orders", json=payload)
        assert resp1.status_code == 201

        result = db_session.execute(select(Customer).where(Customer.email == body.customer.email))
        customers = list(result.scalars().all())
        assert len(customers) == 1

        payload["description"] = "Second order"
        resp2 = client.post("/api/public/orders", json=payload)
        assert resp2.status_code == 201

        result = db_session.execute(select(Customer).where(Customer.email == body.customer.email))
        customers = list(result.scalars().all())
        assert len(customers) == 1


class TestPublicOrderTokenRequired:
    def test_missing_token_returns_404(self, client):
        body = PublicOrderCreateFactory.build(token=None)
        resp = client.post("/api/public/orders", json=body.model_dump(mode="json"))
        assert resp.status_code == 404
        assert resp.json()["detail"] == "Invalid store token"

    def test_unknown_token_returns_404(self, client):
        body = PublicOrderCreateFactory.build(token="nonexistent_token_abc123")
        resp = client.post("/api/public/orders", json=body.model_dump(mode="json"))
        assert resp.status_code == 404
        assert resp.json()["detail"] == "Invalid store token"


class TestPublicProductsTokenRequired:
    def test_missing_token_returns_404(self, client):
        resp = client.get("/api/public/products")
        assert resp.status_code == 404
        assert resp.json()["detail"] == "Invalid store token"

    def test_unknown_token_returns_404(self, client):
        resp = client.get("/api/public/products?token=nonexistent_token_abc123")
        assert resp.status_code == 404
        assert resp.json()["detail"] == "Invalid store token"


class TestCreateOrderInternal:
    def test_create_order_manual_skip_email(
        self, client, db_session, auth_headers
    ) -> None:
        body = OrderCreateFactory.build(skip_client_notification=True)
        resp = client.post(
            "/api/orders",
            json=body.model_dump(mode="json"),
            headers=auth_headers,
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["client_notified"] is False


class TestListOrders:
    def test_active_orders_sorted_desc(
        self,
        client,
        db_session,
        auth_headers,
        test_user,
    ) -> None:
        customer = CustomerFactory.create(session=db_session, user_id=test_user.id)
        OrderFactory.create(
            session=db_session,
            user_id=test_user.id,
            customer_id=customer.id,
            work_type="impresion_3d",
            description="First order",
            status=OrderStatuses.NEW,
        )
        OrderFactory.create(
            session=db_session,
            user_id=test_user.id,
            customer_id=customer.id,
            work_type="diseno_3d",
            description="Second order",
            status=OrderStatuses.NEW,
        )

        resp = client.get(
            "/api/orders?status=active",
            headers=auth_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 2
        dates = [d["created_at"] for d in data]
        assert dates == sorted(dates, reverse=True)


class TestCreateOrderCategoryRevision:
    def test_create_order_print_persists_new_fields(
        self, client, db_session, store_token
    ):
        body = PublicOrderCreateFactory.build(
            order_category="print",
            work_type="impresion_3d",
            needs_3d_printing=True,
            needs_3d_modelling=True,
            dimensions="100 x 50 x 30 mm",
            type_of_delivery="Delivery",
            token=store_token,
        )
        resp = client.post("/api/public/orders", json=body.model_dump(mode="json"))
        assert resp.status_code == 201
        data = resp.json()
        assert data["order_category"] == "print"
        assert data["needs_3d_printing"] is True
        assert data["needs_3d_modelling"] is True
        assert data["dimensions"] == "100 x 50 x 30 mm"
        assert data["type_of_delivery"] == "Delivery"

        result = db_session.execute(select(Order).where(Order.id == data["id"]))
        order = result.scalar_one()
        assert order.order_category == "print"
        assert order.needs_3d_printing is True
        assert order.needs_3d_modelling is True
        assert order.dimensions == "100 x 50 x 30 mm"
        assert order.type_of_delivery == "Delivery"

    def test_create_order_product_forces_services_false(
        self, client, db_session, store_token
    ):
        body = PublicOrderCreateFactory.build(
            order_category="product",
            work_type="product",
            needs_3d_printing=True,
            needs_3d_modelling=True,
            type_of_delivery="Delivery",
            token=store_token,
        )
        resp = client.post("/api/public/orders", json=body.model_dump(mode="json"))
        assert resp.status_code == 201
        data = resp.json()
        assert data["order_category"] == "product"
        assert data["needs_3d_printing"] is False
        assert data["needs_3d_modelling"] is False

        result = db_session.execute(select(Order).where(Order.id == data["id"]))
        order = result.scalar_one()
        assert order.order_category == "product"
        assert order.needs_3d_printing is False
        assert order.needs_3d_modelling is False

    def test_create_order_invalid_category_rejected(self, client, store_token):
        body = PublicOrderCreateFactory.build(token=store_token)
        payload = body.model_dump(mode="json")
        payload["order_category"] = "industrial"
        resp = client.post("/api/public/orders", json=payload)
        assert resp.status_code == 422

    def test_create_order_missing_category_rejected(self, client, db_session, store_token):
        body = PublicOrderCreateFactory.build(token=store_token)
        payload = body.model_dump(mode="json")
        payload.pop("order_category")
        resp = client.post("/api/public/orders", json=payload)
        assert resp.status_code == 422

        result = db_session.execute(select(func.count()).select_from(Order))
        assert result.scalar_one() == 0

    def test_create_order_print_without_service_rejected(self, client, store_token):
        body = PublicOrderCreateFactory.build(
            order_category="print",
            needs_3d_printing=True,
            needs_3d_modelling=False,
            token=store_token,
        )
        payload = body.model_dump(mode="json")
        payload["needs_3d_printing"] = False
        payload["needs_3d_modelling"] = False
        resp = client.post("/api/public/orders", json=payload)
        assert resp.status_code == 422

    def test_create_order_missing_delivery_type_rejected(self, client, store_token):
        body = PublicOrderCreateFactory.build(token=store_token)
        payload = body.model_dump(mode="json")
        payload.pop("type_of_delivery")
        resp = client.post("/api/public/orders", json=payload)
        assert resp.status_code == 422

    def test_create_order_invalid_delivery_type_rejected(self, client, store_token):
        body = PublicOrderCreateFactory.build(token=store_token)
        payload = body.model_dump(mode="json")
        payload["type_of_delivery"] = "Courier express"
        resp = client.post("/api/public/orders", json=payload)
        assert resp.status_code == 422


class TestCreateOrderInternalRevision:
    def test_create_internal_order_persists_revision_fields(
        self, client, db_session, auth_headers
    ):
        body = OrderCreateFactory.build(
            order_category="product",
            work_type="product",
            type_of_delivery="Presencial acordado",
        )
        resp = client.post(
            "/api/orders",
            json=body.model_dump(mode="json"),
            headers=auth_headers,
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["order_category"] == "product"
        assert data["type_of_delivery"] == "Presencial acordado"
        assert data["needs_3d_printing"] is False
        assert data["needs_3d_modelling"] is False


class TestIntakeReferences:
    def test_order_attachment_directory_is_not_publicly_served(self, client):
        response = client.get("/uploads/order_attachments/private.obj")
        assert response.status_code == 404

    def test_legacy_attachment_read_does_not_move_file(self, tmp_path, monkeypatch):
        new_root = tmp_path / "uploads" / "order_attachments"
        legacy_root = tmp_path / "private_uploads" / "order_attachments"
        legacy_root.mkdir(parents=True)
        key = "a" * 32 + ".obj"
        legacy_file = legacy_root / key
        legacy_file.write_bytes(b"v 0 0 0\n")
        monkeypatch.setattr(order_attachment_service, "PRIVATE_ROOT", new_root)
        monkeypatch.setattr(order_attachment_service, "LEGACY_PRIVATE_ROOT", legacy_root)

        path = order_attachment_service.attachment_service.safe_path(key)

        assert path == legacy_file
        assert path.read_bytes() == b"v 0 0 0\n"
        assert legacy_file.exists()
        assert not (new_root / key).exists()

    def test_print_order_without_any_reference_is_allowed(self, client, store_token):
        payload = PublicOrderCreateFactory.build(token=store_token, files=None).model_dump(mode="json")
        created = client.post("/api/public/orders", json=payload)
        assert created.status_code == 201
        assert created.json()["model_link"] is None
        assert created.json()["model_links"] == []
        assert created.json()["files"] is None

    def test_optional_print_references_and_pickup_date(self, client, store_token, auth_headers):
        body = PublicOrderCreateFactory.build(token=store_token, files=None)
        payload = body.model_dump(mode="json")
        payload.pop("model_links")
        payload.update({
            "model_link": "  https://example.com/model/1  ",
            "needed_by_date": "2026-12-15",
            "type_of_delivery": "Lo paso a buscar",
            "referral_source": "recommendation",
        })
        created = client.post("/api/public/orders", json=payload)
        assert created.status_code == 201, created.text
        data = created.json()
        assert data["model_link"] == "https://example.com/model/1"
        assert data["model_links"] == [data["model_link"]]
        assert data["needed_by_date"] == "2026-12-15"
        assert data["referral_source"] == "recommendation"
        assert data["files"] is None
        detail = client.get(f"/api/orders/{data['id']}", headers=auth_headers)
        assert detail.status_code == 200
        assert detail.json()["type_of_delivery"] == "Lo paso a buscar"
        denied = client.patch(
            f"/api/orders/{data['id']}/delivery-cost",
            json={"embalaje": 1, "precio_envio": 1}, headers=auth_headers,
        )
        assert denied.status_code == 409

    @pytest.mark.parametrize("field,value", [
        ("model_link", "ftp://example.com/model.stl"),
        ("needed_by_date", "2026-02-30"),
        ("referral_source", "tiktok"),
    ])
    def test_invalid_public_fields(self, client, store_token, field, value):
        payload = PublicOrderCreateFactory.build(token=store_token).model_dump(mode="json")
        if field == "model_link":
            payload.pop("model_links")
        payload[field] = value
        assert client.post("/api/public/orders", json=payload).status_code == 422

    def test_public_referral_required_but_internal_optional(self, client, store_token, auth_headers):
        payload = PublicOrderCreateFactory.build(token=store_token).model_dump(mode="json")
        payload.pop("referral_source")
        assert client.post("/api/public/orders", json=payload).status_code == 422
        internal = OrderCreateFactory.build().model_dump(mode="json")
        assert client.post("/api/orders", json=internal, headers=auth_headers).status_code == 201

    def test_product_rejects_model_link(self, client, store_token):
        payload = PublicOrderCreateFactory.build(
            token=store_token, order_category="product", work_type="product",
        ).model_dump(mode="json")
        payload.pop("model_links")
        payload["model_link"] = "https://example.com/a.stl"
        assert client.post("/api/public/orders", json=payload).status_code == 422

    @pytest.mark.parametrize("intake", ["public", "multipart", "internal"])
    def test_model_links_are_saved_in_order(self, client, store_token, auth_headers, tmp_path, monkeypatch, intake):
        monkeypatch.setattr(order_attachment_service, "PRIVATE_ROOT", tmp_path)
        payload = PublicOrderCreateFactory.build(token=store_token).model_dump(mode="json")
        links = ["https://example.com/first", "http://example.com/second"]
        payload.update(model_links=[f"  {links[0]} ", links[1]], model_link="ignored")
        if intake == "multipart":
            result = client.post(
                "/api/public/orders/with-attachments",
                data={"order": json.dumps(payload)},
                files={"model_files": ("part.obj", b"v 0 0 0\n", "model/obj")},
            )
            assert result.status_code == 201, result.text
            assert result.json()["files"][0]["filename"] == "part.obj"
        elif intake == "internal":
            result = client.post("/api/orders", json=payload, headers=auth_headers)
        else:
            result = client.post("/api/public/orders", json=payload)
        assert result.status_code == 201, result.text
        data = result.json()
        assert data["model_links"] == links
        assert data["model_link"] == links[0]
        detail = client.get(f"/api/orders/{data['id']}", headers=auth_headers)
        assert detail.status_code == 200
        assert detail.json()["model_links"] == links
        assert detail.json()["model_link"] == links[0]

    @pytest.mark.parametrize("legacy", [None, "   ", "https://example.com/ignored"])
    def test_empty_model_links_take_precedence(self, client, store_token, legacy):
        payload = PublicOrderCreateFactory.build(token=store_token).model_dump(mode="json")
        payload.update(model_links=[], model_link=legacy)
        result = client.post("/api/public/orders", json=payload)
        assert result.status_code == 201, result.text
        assert result.json()["model_links"] == []
        assert result.json()["model_link"] is None

    @pytest.mark.parametrize("invalid", [
        "   ", "https://:1/file", "ftp://example.com/file",
        "https://bad host/model", "https://example.com:bad/model",
        "https://example.com:65536/model", "https://example.com/" + "a" * 2048,
    ])
    def test_invalid_model_link_item_prevents_order_and_upload(
        self, client, store_token, db_session, tmp_path, monkeypatch, invalid,
    ):
        monkeypatch.setattr(order_attachment_service, "PRIVATE_ROOT", tmp_path)
        original_orders = db_session.scalar(select(func.count()).select_from(Order))
        payload = PublicOrderCreateFactory.build(token=store_token).model_dump(mode="json")
        payload["model_links"] = ["https://example.com/first", invalid]
        response = client.post(
            "/api/public/orders/with-attachments",
            data={"order": json.dumps(payload)},
            files={"model_files": ("part.obj", b"v 0 0 0\n", "model/obj")},
        )
        assert response.status_code == 422
        assert response.json()["detail"][0]["loc"] == ["model_links", 1]
        assert not list(tmp_path.iterdir())
        assert db_session.scalar(select(func.count()).select_from(Order)) == original_orders

    def test_product_rejects_model_links(self, client, db_session, store_token):
        original_orders = db_session.scalar(select(func.count()).select_from(Order))
        payload = PublicOrderCreateFactory.build(
            token=store_token, order_category="product", work_type="product",
        ).model_dump(mode="json")
        payload["model_links"] = ["https://example.com/model"]
        assert client.post("/api/public/orders", json=payload).status_code == 422
        assert db_session.scalar(select(func.count()).select_from(Order)) == original_orders

    def test_private_upload_and_authenticated_download(
        self, client, store_token, auth_headers, tmp_path, monkeypatch,
    ):
        monkeypatch.setattr(order_attachment_service, "PRIVATE_ROOT", tmp_path)
        image = io.BytesIO()
        Image.new("RGB", (2, 2), "red").save(image, format="PNG")
        payload = PublicOrderCreateFactory.build(token=store_token).model_dump(mode="json")
        response = client.post(
            "/api/public/orders/with-attachments",
            data={"order": json.dumps(payload)},
            files=[
                ("model_files", ("part.obj", b"v 0 0 0\n", "model/obj")),
                ("reference_images", ("photo.png", image.getvalue(), "image/png")),
            ],
        )
        assert response.status_code == 201, response.text
        entries = response.json()["files"]
        assert [entry["kind"] for entry in entries] == ["model", "reference_image"]
        assert all((tmp_path / entry["storage_key"]).is_file() for entry in entries)
        order_id = response.json()["id"]
        assert client.get(f"/api/orders/{order_id}/attachments/0").status_code in (401, 403)
        downloaded = client.get(f"/api/orders/{order_id}/attachments/0", headers=auth_headers)
        assert downloaded.status_code == 200
        assert downloaded.content == b"v 0 0 0\n"
        assert downloaded.headers["x-content-type-options"] == "nosniff"
        assert client.get(f"/api/orders/{order_id}/attachments/2", headers=auth_headers).status_code == 404

    def test_failed_upload_leaves_no_order_or_file(self, client, db_session, store_token, tmp_path, monkeypatch):
        monkeypatch.setattr(order_attachment_service, "PRIVATE_ROOT", tmp_path)
        payload = PublicOrderCreateFactory.build(token=store_token).model_dump(mode="json")
        response = client.post(
            "/api/public/orders/with-attachments",
            data={"order": json.dumps(payload)},
            files=[
                ("model_files", ("ok.obj", b"v 0 0 0\n", "model/obj")),
                ("reference_images", ("bad.png", b"not a png", "image/png")),
            ],
        )
        assert response.status_code == 422
        assert list(tmp_path.iterdir()) == []
        assert db_session.execute(select(func.count()).select_from(Order)).scalar_one() == 0

    def test_file_count_and_size_limits(self, client, store_token, tmp_path, monkeypatch):
        monkeypatch.setattr(order_attachment_service, "PRIVATE_ROOT", tmp_path)
        payload = PublicOrderCreateFactory.build(token=store_token).model_dump(mode="json")
        too_many = client.post(
            "/api/public/orders/with-attachments", data={"order": json.dumps(payload)},
            files=[("model_files", (f"piece{i}.obj", b"v 0 0 0\n", "model/obj")) for i in range(11)],
        )
        assert too_many.status_code == 422
        monkeypatch.setattr(order_attachment_service, "MAX_IMAGE_BYTES", 4)
        image = io.BytesIO()
        Image.new("RGB", (2, 2), "red").save(image, format="PNG")
        oversized = client.post(
            "/api/public/orders/with-attachments", data={"order": json.dumps(payload)},
            files=[("reference_images", ("photo.png", image.getvalue(), "image/png"))],
        )
        assert oversized.status_code == 413
        assert list(tmp_path.iterdir()) == []

    @pytest.mark.parametrize("filename,content_type", [
        ("piece.exe", "application/octet-stream"),
        ("piece.obj", "image/png"),
    ])
    def test_unsupported_attachment_rejected_without_order_or_file(
        self, client, db_session, store_token, tmp_path, monkeypatch, filename, content_type,
    ):
        monkeypatch.setattr(order_attachment_service, "PRIVATE_ROOT", tmp_path)
        payload = PublicOrderCreateFactory.build(token=store_token).model_dump(mode="json")
        response = client.post(
            "/api/public/orders/with-attachments", data={"order": json.dumps(payload)},
            files=[("model_files", (filename, b"v 0 0 0\n", content_type))],
        )
        assert response.status_code == 422
        assert db_session.execute(select(func.count()).select_from(Order)).scalar_one() == 0
        assert list(tmp_path.iterdir()) == []

    def test_combined_attachment_cap_cleans_staged_files(
        self, client, db_session, store_token, tmp_path, monkeypatch,
    ):
        monkeypatch.setattr(order_attachment_service, "PRIVATE_ROOT", tmp_path)
        monkeypatch.setattr(order_attachment_service, "MAX_TOTAL_BYTES", 15)
        payload = PublicOrderCreateFactory.build(token=store_token).model_dump(mode="json")
        response = client.post(
            "/api/public/orders/with-attachments", data={"order": json.dumps(payload)},
            files=[
                ("model_files", ("first.obj", b"v 0 0 0\n", "model/obj")),
                ("model_files", ("second.obj", b"v 0 0 0\n", "model/obj")),
            ],
        )
        assert response.status_code == 413
        assert db_session.execute(select(func.count()).select_from(Order)).scalar_one() == 0
        assert list(tmp_path.iterdir()) == []

    def test_image_pixel_cap_rejects_before_decode(
        self, client, db_session, store_token, tmp_path, monkeypatch,
    ):
        monkeypatch.setattr(order_attachment_service, "PRIVATE_ROOT", tmp_path)
        monkeypatch.setattr(order_attachment_service, "MAX_IMAGE_PIXELS", 100)
        image = io.BytesIO()
        Image.new("RGB", (100, 100), "red").save(image, format="PNG")

        def fail_if_decoded(_image):
            pytest.fail("oversized image was decoded before the pixel cap")

        monkeypatch.setattr(Image.Image, "load", fail_if_decoded)
        payload = PublicOrderCreateFactory.build(token=store_token).model_dump(mode="json")
        response = client.post(
            "/api/public/orders/with-attachments", data={"order": json.dumps(payload)},
            files=[("reference_images", ("large-dimensions.png", image.getvalue(), "image/png"))],
        )
        assert response.status_code == 422
        assert db_session.execute(select(func.count()).select_from(Order)).scalar_one() == 0
        assert list(tmp_path.iterdir()) == []

    def test_create_failure_removes_staged_file(self, client, store_token, tmp_path, monkeypatch):
        monkeypatch.setattr(order_attachment_service, "PRIVATE_ROOT", tmp_path)

        async def fail_create(*_args):
            raise RuntimeError("database write failed")

        monkeypatch.setattr(orders_api, "_create_public_order", fail_create)
        payload = PublicOrderCreateFactory.build(token=store_token).model_dump(mode="json")
        with pytest.raises(RuntimeError, match="database write failed"):
            client.post(
                "/api/public/orders/with-attachments", data={"order": json.dumps(payload)},
                files=[("model_files", ("part.obj", b"v 0 0 0\n", "model/obj"))],
            )
        assert list(tmp_path.iterdir()) == []

    def test_foreign_attachment_and_legacy_url_cannot_be_downloaded(
        self, client, db_session, auth_headers, other_user, test_user, tmp_path, monkeypatch,
    ):
        monkeypatch.setattr(order_attachment_service, "PRIVATE_ROOT", tmp_path)
        customer = CustomerFactory.create(session=db_session, user_id=other_user.id)
        key = "a" * 32 + ".obj"
        (tmp_path / key).write_bytes(b"v 0 0 0\n")
        foreign = OrderFactory.create(
            session=db_session, user_id=other_user.id, customer_id=customer.id,
            files=[{"kind": "model", "filename": "private.obj", "storage_key": key, "size_bytes": 8}],
        )
        assert client.get(f"/api/orders/{foreign.id}/attachments/0", headers=auth_headers).status_code == 404
        own_customer = CustomerFactory.create(session=db_session, user_id=test_user.id)
        legacy = OrderFactory.create(
            session=db_session, user_id=test_user.id, customer_id=own_customer.id,
            files=[{"filename": "old.obj", "url": "https://example.com/old.obj"}],
        )
        assert client.get(f"/api/orders/{legacy.id}/attachments/0", headers=auth_headers).status_code == 404


class TestDeliveryCost:
    def test_delivery_cost_saves_for_delivery_order(
        self, client, db_session, auth_headers, test_user
    ):
        customer = CustomerFactory.create(session=db_session, user_id=test_user.id)
        order = OrderFactory.create(
            session=db_session,
            user_id=test_user.id,
            customer_id=customer.id,
            type_of_delivery="Delivery",
        )
        resp = client.patch(
            f"/api/orders/{order.id}/delivery-cost",
            json={"embalaje": 350.0, "precio_envio": 1200.0},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["delivery_embalaje"] == 350.0
        assert data["delivery_precio_envio"] == 1200.0
        assert data["type_of_delivery"] == "Delivery"

        result = db_session.execute(select(Order).where(Order.id == order.id))
        updated = result.scalar_one()
        assert float(updated.delivery_embalaje) == 350.0
        assert float(updated.delivery_precio_envio) == 1200.0

    def test_delivery_cost_replaces_existing_values(
        self, client, db_session, auth_headers, test_user
    ):
        customer = CustomerFactory.create(session=db_session, user_id=test_user.id)
        order = OrderFactory.create(
            session=db_session,
            user_id=test_user.id,
            customer_id=customer.id,
            type_of_delivery="Delivery",
            delivery_embalaje=100.0,
            delivery_precio_envio=800.0,
        )
        resp = client.patch(
            f"/api/orders/{order.id}/delivery-cost",
            json={"embalaje": 350.0, "precio_envio": 1200.0},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["delivery_embalaje"] == 350.0
        assert data["delivery_precio_envio"] == 1200.0

    def test_delivery_cost_rejected_for_pickup_order(
        self, client, db_session, auth_headers, test_user
    ):
        customer = CustomerFactory.create(session=db_session, user_id=test_user.id)
        order = OrderFactory.create(
            session=db_session,
            user_id=test_user.id,
            customer_id=customer.id,
            type_of_delivery="Presencial acordado",
        )
        resp = client.patch(
            f"/api/orders/{order.id}/delivery-cost",
            json={"embalaje": 350.0, "precio_envio": 1200.0},
            headers=auth_headers,
        )
        assert resp.status_code == 409

        result = db_session.execute(select(Order).where(Order.id == order.id))
        updated = result.scalar_one()
        assert updated.delivery_embalaje is None
        assert updated.delivery_precio_envio is None

    def test_delivery_cost_non_numeric_rejected(
        self, client, db_session, auth_headers, test_user
    ):
        customer = CustomerFactory.create(session=db_session, user_id=test_user.id)
        order = OrderFactory.create(
            session=db_session,
            user_id=test_user.id,
            customer_id=customer.id,
            type_of_delivery="Delivery",
        )
        resp = client.patch(
            f"/api/orders/{order.id}/delivery-cost",
            json={"embalaje": "abc", "precio_envio": 1200.0},
            headers=auth_headers,
        )
        assert resp.status_code == 422

        result = db_session.execute(select(Order).where(Order.id == order.id))
        updated = result.scalar_one()
        assert updated.delivery_embalaje is None

    def test_delivery_cost_negative_rejected(
        self, client, db_session, auth_headers, test_user
    ):
        customer = CustomerFactory.create(session=db_session, user_id=test_user.id)
        order = OrderFactory.create(
            session=db_session,
            user_id=test_user.id,
            customer_id=customer.id,
            type_of_delivery="Delivery",
        )
        resp = client.patch(
            f"/api/orders/{order.id}/delivery-cost",
            json={"embalaje": -5.0, "precio_envio": 1200.0},
            headers=auth_headers,
        )
        assert resp.status_code == 422

    def test_delivery_cost_not_found(self, client, db_session, auth_headers, test_user):
        resp = client.patch(
            "/api/orders/00000000-0000-0000-0000-000000000000/delivery-cost",
            json={"embalaje": 350.0, "precio_envio": 1200.0},
            headers=auth_headers,
        )
        assert resp.status_code == 404

    def test_delivery_cost_requires_auth(
        self, client, db_session, test_user
    ):
        customer = CustomerFactory.create(session=db_session, user_id=test_user.id)
        order = OrderFactory.create(
            session=db_session,
            user_id=test_user.id,
            customer_id=customer.id,
            type_of_delivery="Delivery",
        )
        resp = client.patch(
            f"/api/orders/{order.id}/delivery-cost",
            json={"embalaje": 350.0, "precio_envio": 1200.0},
        )
        assert resp.status_code == 401
