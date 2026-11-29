"""Public form links remain independent until explicit rotation."""

import asyncio
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from httpx2 import ASGITransport, AsyncClient
from sqlalchemy import Update, delete, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.main import app
from backend.models.order import Order
from backend.models.store_token import StoreToken
from backend.models.user import User
from backend.services import order_attachment_service, store_token_service
from backend.services.store_token_service import StoreTokenService
from backend.services.token_service import create_access_token
from tests.factories.schema_factories import PublicOrderCreateFactory
from tests.factories.store_token_factory import StoreTokenFactory
from tests.factories.user_factory import UserFactory


def test_each_creation_returns_a_fresh_link_and_preserves_previous_intake(
    client, db_session, auth_headers,
):
    first = client.post("/api/store-token", headers=auth_headers)
    second = client.post("/api/store-token", headers=auth_headers)
    assert first.status_code == second.status_code == 201
    assert first.json()["token"] != second.json()["token"]
    assert first.json()["url"] != second.json()["url"]

    for token in (first.json()["token"], second.json()["token"]):
        assert client.get("/api/public/products", params={"token": token}).status_code == 200
        body = PublicOrderCreateFactory.build(token=token)
        assert client.post("/api/public/orders", json=body.model_dump(mode="json")).status_code == 201

    rows = db_session.scalars(select(StoreToken)).all()
    assert len(rows) == 2
    assert all(row.revoked_at is None for row in rows)


def test_latest_active_link_and_rotation(client, db_session, auth_headers):
    first = client.get("/api/store-token", headers=auth_headers)
    second = client.post("/api/store-token", headers=auth_headers)
    assert first.status_code == 200
    assert second.status_code == 201
    assert first.json()["token"] != second.json()["token"]
    assert client.get("/api/store-token", headers=auth_headers).json()["token"] == second.json()["token"]

    rotated = client.post("/api/store-token/regenerate", headers=auth_headers)
    assert rotated.status_code == 200
    assert rotated.json()["token"] not in (first.json()["token"], second.json()["token"])
    assert client.get("/api/store-token", headers=auth_headers).json()["token"] == rotated.json()["token"]

    for token in (first.json()["token"], second.json()["token"]):
        response = client.get("/api/public/products", params={"token": token})
        assert response.status_code == 404
        assert response.json()["detail"] == "Invalid store token"
    assert client.get("/api/public/products", params={"token": rotated.json()["token"]}).status_code == 200
    assert len(db_session.scalars(select(StoreToken)).all()) == 3


def test_creation_requires_auth_and_is_tenant_scoped(
    client, db_session, auth_headers, admin_auth_headers, test_user, admin_user,
):
    assert client.post("/api/store-token").status_code == 401
    own = client.post("/api/store-token", headers=auth_headers)
    other = client.post("/api/store-token", headers=admin_auth_headers)
    assert own.status_code == other.status_code == 201
    assert own.json()["token"] != other.json()["token"]
    rows = {row.token: row.user_id for row in db_session.scalars(select(StoreToken)).all()}
    assert rows[own.json()["token"]] == test_user.id
    assert rows[other.json()["token"]] == admin_user.id

    assert client.post("/api/store-token/regenerate", headers=auth_headers).status_code == 200
    assert client.get("/api/public/products", params={"token": other.json()["token"]}).status_code == 200


def test_latest_link_uses_id_to_break_equal_timestamp_ties(
    client, db_session, auth_headers, test_user,
):
    timestamp = datetime.now(timezone.utc)
    StoreTokenFactory.create(
        session=db_session, id=uuid.UUID(int=1), user_id=test_user.id,
        token="first", created_at=timestamp,
    )
    StoreTokenFactory.create(
        session=db_session, id=uuid.UUID(int=2), user_id=test_user.id,
        token="second", created_at=timestamp,
    )
    assert client.get("/api/store-token", headers=auth_headers).json()["token"] == "second"


def test_revoked_link_rejected_by_both_order_routes(client, auth_headers):
    old = client.post("/api/store-token", headers=auth_headers).json()["token"]
    assert client.post("/api/store-token/regenerate", headers=auth_headers).status_code == 200
    body = PublicOrderCreateFactory.build(token=old)
    assert client.post("/api/public/orders", json=body.model_dump(mode="json")).status_code == 404
    assert client.post(
        "/api/public/orders/with-attachments",
        data={"order": body.model_dump_json()},
    ).status_code == 404


@pytest.fixture
def store_token_now(monkeypatch):
    now = datetime(2026, 1, 12, 15, tzinfo=timezone.utc)

    class FixedDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return now.astimezone(tz)

    monkeypatch.setattr(store_token_service, "datetime", FixedDatetime)
    return now


@pytest.mark.parametrize("offset", [-1, 0, 1], ids=["before", "at", "after"])
def test_existing_link_expires_on_all_public_routes(
    client, db_session, test_user, store_token_now, tmp_path, monkeypatch, offset,
):
    monkeypatch.setattr(order_attachment_service, "PRIVATE_ROOT", tmp_path)
    token = StoreTokenFactory.create(
        session=db_session,
        user_id=test_user.id,
        created_at=store_token_now - timedelta(hours=2, microseconds=offset),
    )
    body = PublicOrderCreateFactory.build(token=token.token, skip_client_notification=True)

    products = client.get("/api/public/products", params={"token": token.token})
    order = client.post("/api/public/orders", json=body.model_dump(mode="json"))
    multipart = client.post(
        "/api/public/orders/with-attachments",
        data={"order": body.model_dump_json()},
        files={"model_files": ("part.obj", b"v 0 0 0\n", "model/obj")},
    )

    if offset < 0:
        assert products.status_code == 200
        assert order.status_code == multipart.status_code == 201
        assert len(db_session.scalars(select(Order)).all()) == 2
        assert len(list(tmp_path.iterdir())) == 1
    else:
        for response in (products, order, multipart):
            assert response.status_code == 404
            assert response.json()["detail"] == "Invalid store token"
        assert db_session.scalars(select(Order)).all() == []
        assert list(tmp_path.iterdir()) == []


def test_dashboard_replaces_expired_form_link(
    client, db_session, auth_headers, test_user, store_token_now,
):
    expired = StoreTokenFactory.create(
        session=db_session,
        user_id=test_user.id,
        created_at=store_token_now - timedelta(hours=2),
    )

    result = client.get("/api/store-token", headers=auth_headers)

    assert result.status_code == 200
    fresh_token = result.json()["token"]
    assert fresh_token != expired.token
    assert client.get("/api/public/products", params={"token": fresh_token}).status_code == 200
    assert client.get("/api/store-token", headers=auth_headers).json()["token"] == fresh_token
    fresh = db_session.scalar(select(StoreToken).where(StoreToken.token == fresh_token))
    assert fresh.created_at == store_token_now
    assert expired.revoked_at is None


@pytest.mark.parametrize(
    ("first_action", "second_action"),
    [("create", "create"), ("rotate", "rotate"), ("create", "rotate")],
    ids=["concurrent-creation", "overlapping-rotations", "creation-before-rotation"],
)
def test_concurrent_store_token_requests(db_engine, monkeypatch, first_action, second_action):
    with Session(db_engine) as seed:
        operator = UserFactory.create(session=seed)
        other_operator = UserFactory.create(session=seed)
        operator_ids = [operator.id, other_operator.id]
        headers, other_headers = [
            {"Authorization": f"Bearer {create_access_token(user, otp_verified=True)}"}
            for user in (operator, other_operator)
        ]
        seed.commit()

    async def run_requests():
        engine = create_async_engine(db_engine.url.set(drivername="postgresql+asyncpg"))
        first_flushed, second_connected, allow_first_commit = (
            asyncio.Event(), asyncio.Event(), asyncio.Event(),
        )
        backend_pids = {}

        class CoordinatedSession(AsyncSession):
            async def commit(self):
                if asyncio.current_task().get_name() == "first-token-request":
                    await self.flush()
                    first_flushed.set()
                    await allow_first_commit.wait()
                await super().commit()

        sessions = async_sessionmaker(engine, class_=CoordinatedSession, expire_on_commit=False)

        async def request_db():
            async with sessions() as session:
                name = asyncio.current_task().get_name()
                if name in {"first-token-request", "second-token-request"}:
                    backend_pids[name] = await session.scalar(text("SELECT pg_backend_pid()"))
                    if name == "second-token-request":
                        second_connected.set()
                yield session

        async def wait_for_second_to_finish_or_block(second):
            first_pid = backend_pids["first-token-request"]
            second_pid = backend_pids["second-token-request"]
            assert first_pid != second_pid
            async with engine.connect() as observer:
                while not second.done():
                    blockers = await observer.scalar(
                        text("SELECT pg_blocking_pids(:pid)"), {"pid": second_pid},
                    )
                    if first_pid in blockers:
                        return
                    await asyncio.sleep(0.01)

        routes = {"create": ("/api/store-token", 201), "rotate": ("/api/store-token/regenerate", 200)}
        monkeypatch.setitem(app.dependency_overrides, get_db, request_db)
        try:
            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://links.test") as http:
                async def request_token(action, operator_headers=headers):
                    route, expected_status = routes[action]
                    response = await http.post(route, headers=operator_headers)
                    assert response.status_code == expected_status
                    return response.json()["token"]

                original = await request_token("create")
                async with asyncio.TaskGroup() as group:
                    first = group.create_task(request_token(first_action), name="first-token-request")
                    await asyncio.wait_for(first_flushed.wait(), timeout=5)
                    other = await asyncio.wait_for(
                        request_token("create", other_headers), timeout=5,
                    )
                    second = group.create_task(request_token(second_action), name="second-token-request")
                    await asyncio.wait_for(second_connected.wait(), timeout=5)
                    await asyncio.wait_for(wait_for_second_to_finish_or_block(second), timeout=5)
                    allow_first_commit.set()

                first_token, second_token = first.result(), second.result()
                assert len({original, first_token, second_token, other}) == 4
                for token in (other, second_token):
                    response = await http.get("/api/public/products", params={"token": token})
                    assert response.status_code == 200
                for token in (original, first_token):
                    response = await http.get("/api/public/products", params={"token": token})
                    if second_action == "rotate":
                        assert response.status_code == 404
                        assert response.json()["detail"] == "Invalid store token"
                    else:
                        assert response.status_code == 200
        finally:
            await engine.dispose()

    try:
        asyncio.run(run_requests())
    finally:
        with db_engine.begin() as cleanup:
            cleanup.execute(delete(StoreToken).where(StoreToken.user_id.in_(operator_ids)))
            cleanup.execute(delete(User).where(User.id.in_(operator_ids)))


def test_rotation_failure_rolls_back_prior_link_revocation():
    class FailingSession:
        def __init__(self):
            self.revoked = False
            self.rollback_called = False

        async def execute(self, statement):
            if isinstance(statement, Update):
                self.revoked = True

        def add(self, link):
            pass

        async def commit(self):
            raise RuntimeError("database unavailable")

        async def rollback(self):
            self.rollback_called = True
            self.revoked = False

    session = FailingSession()
    try:
        asyncio.run(StoreTokenService(session).rotate(uuid.uuid4()))
    except RuntimeError as error:
        assert str(error) == "database unavailable"
    else:
        raise AssertionError("expected rotation to fail")
    assert session.rollback_called
    assert not session.revoked


def test_token_collision_rolls_back_and_retries_with_a_new_value():
    class CollidingSession:
        def __init__(self):
            self.links = []
            self.commits = 0
            self.rollbacks = 0

        async def execute(self, statement):
            pass

        def add(self, link):
            self.links.append(link)

        async def commit(self):
            self.commits += 1
            if self.commits == 1:
                raise IntegrityError("INSERT store_tokens", {}, Exception("duplicate token"))

        async def rollback(self):
            self.rollbacks += 1

    session = CollidingSession()
    created = asyncio.run(StoreTokenService(session).create(uuid.uuid4()))
    assert session.rollbacks == 1
    assert session.commits == 2
    assert session.links[0].token != created.token
