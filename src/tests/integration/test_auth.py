from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock

import bcrypt
from jose import jwt
from sqlalchemy import func, select

from backend.config import settings
from backend.models.otp_code import OtpCode
from backend.models.user import User


VALID_HASH = "$2b$12$.P8W/jo02Xq/Kt.rrHLjouk6NVatKdD9Ghh34J0Jl4AIJuqQHE4BG"


class TestLogin:
    def test_login_valid_credentials(self, client, db_session):
        user = User(
            email="test@example.com",
            name="Test User",
            hashed_password=VALID_HASH,
        )
        db_session.add(user)
        db_session.flush()

        from backend.services.email_service import email_service
        original = email_service.send_otp
        email_service.send_otp = AsyncMock()

        try:
            resp = client.post(
                "/api/auth/login",
                json={"email": "test@example.com", "password": "admin123"},
            )
        finally:
            email_service.send_otp = original

        assert resp.status_code == 200
        data = resp.json()
        assert data["otp_required"] is True
        assert data["user"]["email"] == "test@example.com"
        assert data["user"]["name"] == "Test User"
        assert "access_token" in resp.cookies

        cookie = resp.cookies["access_token"]
        payload = jwt.decode(
            cookie, settings.secret_key, algorithms=[settings.jwt_algorithm]
        )
        assert payload["otp_verified"] is False
        assert payload["sub"] == str(user.id)

    def test_login_invalid_credentials(self, client, db_session):
        user = User(
            email="test@example.com",
            name="Test User",
            hashed_password=VALID_HASH,
        )
        db_session.add(user)
        db_session.flush()

        resp = client.post(
            "/api/auth/login",
            json={"email": "test@example.com", "password": "wrongpassword"},
        )
        assert resp.status_code == 401

        resp = client.post(
            "/api/auth/login",
            json={"email": "nonexistent@example.com", "password": "any"},
        )
        assert resp.status_code == 401

    def test_login_sends_otp(self, client, db_session):
        user = User(
            email="otp-test@example.com",
            name="OTP Test",
            hashed_password=VALID_HASH,
        )
        db_session.add(user)
        db_session.flush()

        from backend.services.email_service import email_service
        original = email_service.send_otp
        mock = AsyncMock()
        email_service.send_otp = mock

        try:
            resp = client.post(
                "/api/auth/login",
                json={"email": "otp-test@example.com", "password": "admin123"},
            )
            assert resp.status_code == 200
            mock.assert_awaited_once()
        finally:
            email_service.send_otp = original


class TestOtpVerify:
    def test_otp_verify_correct(self, client, db_session):
        user = User(
            email="verify@example.com",
            name="Verify Test",
            hashed_password=VALID_HASH,
        )
        db_session.add(user)
        db_session.flush()

        otp = OtpCode(
            user_id=user.id,
            code="123456",
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
        )
        db_session.add(otp)
        db_session.flush()

        token = jwt.encode(
            {"sub": str(user.id), "otp_verified": False},
            settings.secret_key,
            algorithm=settings.jwt_algorithm,
        )

        client.cookies.set("access_token", token)
        resp = client.post(
            "/api/auth/otp/verify",
            json={"code": "123456"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["detail"] == "OTP verified"
        assert "access_token" in resp.cookies

        new_token = resp.cookies["access_token"]
        payload = jwt.decode(
            new_token, settings.secret_key, algorithms=[settings.jwt_algorithm]
        )
        assert payload["otp_verified"] is True
        assert payload["sub"] == str(user.id)

    def test_otp_verify_wrong_code(self, client, db_session):
        user = User(
            email="wrong@example.com",
            name="Wrong Test",
            hashed_password=VALID_HASH,
        )
        db_session.add(user)
        db_session.flush()

        otp = OtpCode(
            user_id=user.id,
            code="123456",
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
        )
        db_session.add(otp)
        db_session.flush()

        token = jwt.encode(
            {"sub": str(user.id), "otp_verified": False},
            settings.secret_key,
            algorithm=settings.jwt_algorithm,
        )

        client.cookies.set("access_token", token)
        resp = client.post(
            "/api/auth/otp/verify",
            json={"code": "999999"},
        )
        assert resp.status_code == 401

    def test_otp_verify_expired(self, client, db_session):
        user = User(
            email="expired@example.com",
            name="Expired Test",
            hashed_password=VALID_HASH,
        )
        db_session.add(user)
        db_session.flush()

        otp = OtpCode(
            user_id=user.id,
            code="123456",
            expires_at=datetime.now(timezone.utc) - timedelta(minutes=1),
        )
        db_session.add(otp)
        db_session.flush()

        token = jwt.encode(
            {"sub": str(user.id), "otp_verified": False},
            settings.secret_key,
            algorithm=settings.jwt_algorithm,
        )

        client.cookies.set("access_token", token)
        resp = client.post(
            "/api/auth/otp/verify",
            json={"code": "123456"},
        )
        assert resp.status_code == 401


class TestMe:
    def test_me_with_valid_token(self, client, db_session):
        user = User(
            email="me@example.com",
            name="Me Test",
            hashed_password="hash",
        )
        db_session.add(user)
        db_session.flush()

        token = jwt.encode(
            {"sub": str(user.id), "otp_verified": True},
            settings.secret_key,
            algorithm=settings.jwt_algorithm,
        )

        client.cookies.set("access_token", token)
        resp = client.get(
            "/api/auth/me",
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["email"] == "me@example.com"
        assert data["name"] == "Me Test"

    def test_update_business_name(self, client, db_session):
        user = User(
            email="biz@example.com",
            name="Biz",
            hashed_password="hash",
        )
        db_session.add(user)
        db_session.flush()

        token = jwt.encode(
            {"sub": str(user.id), "otp_verified": True},
            settings.secret_key,
            algorithm=settings.jwt_algorithm,
        )

        client.cookies.set("access_token", token)
        resp = client.patch(
            "/api/auth/me",
            json={"business_name": "  Mate Designs  "},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["business_name"] == "Mate Designs"

        resp = client.patch(
            "/api/auth/me",
            json={"business_name": "   "},
        )
        assert resp.status_code == 200
        assert resp.json()["business_name"] is None

    def test_business_name_too_long(self, client, db_session):
        user = User(
            email="bizlong@example.com",
            name="Biz Long",
            hashed_password="hash",
        )
        db_session.add(user)
        db_session.flush()

        token = jwt.encode(
            {"sub": str(user.id), "otp_verified": True},
            settings.secret_key,
            algorithm=settings.jwt_algorithm,
        )

        client.cookies.set("access_token", token)
        resp = client.patch(
            "/api/auth/me",
            json={"business_name": "x" * 256},
        )
        assert resp.status_code == 422

    def test_me_no_token(self, client):
        resp = client.get("/api/auth/me")
        assert resp.status_code == 401

    def test_me_unverified_token(self, client, db_session):
        user = User(
            email="unverified@example.com",
            name="Unverified",
            hashed_password="hash",
        )
        db_session.add(user)
        db_session.flush()

        token = jwt.encode(
            {"sub": str(user.id), "otp_verified": False},
            settings.secret_key,
            algorithm=settings.jwt_algorithm,
        )

        client.cookies.set("access_token", token)
        resp = client.get(
            "/api/auth/me",
        )
        assert resp.status_code == 401


class TestRegister:
    def test_register_new_user_creates_unverified_otp_session(self, client, db_session):
        from backend.services.email_service import email_service

        original = email_service.send_otp
        mock = AsyncMock()
        email_service.send_otp = mock

        try:
            resp = client.post(
                "/api/auth/register",
                json={
                    "email": " NewUser@Example.COM ",
                    "name": "  New User  ",
                    "business_name": "  Maker Studio  ",
                    "password": "securepass123",
                    "currency": "MXN",
                    "primary_color": "#e66b2e",
                },
            )
        finally:
            email_service.send_otp = original

        assert resp.status_code == 201
        data = resp.json()
        assert data["otp_required"] is True
        assert data["user"]["email"] == "newuser@example.com"
        assert data["user"]["name"] == "New User"
        assert data["user"]["business_name"] == "Maker Studio"
        assert data["user"]["currency"] == "MXN"
        assert data["user"]["primary_color"] == "#E66B2E"
        assert "access_token" in resp.cookies

        user = db_session.execute(
            select(User).where(User.email == "newuser@example.com")
        ).scalar_one_or_none()
        assert user is not None
        assert user.business_name == "Maker Studio"
        assert user.currency == "MXN"
        assert user.hashed_password != "securepass123"
        assert bcrypt.checkpw("securepass123".encode(), user.hashed_password.encode())

        otp = db_session.execute(
            select(OtpCode).where(OtpCode.user_id == user.id)
        ).scalar_one_or_none()
        assert otp is not None
        mock.assert_awaited_once_with("newuser@example.com", otp.code)

        payload = jwt.decode(
            resp.cookies["access_token"], settings.secret_key, algorithms=[settings.jwt_algorithm]
        )
        assert payload["sub"] == str(user.id)
        assert payload["otp_verified"] is False

    def test_register_duplicate_normalized_email_does_not_mutate_or_send_email(self, client, db_session):
        existing = User(
            email="existing@example.com",
            name="Existing",
            hashed_password="hash",
        )
        db_session.add(existing)
        db_session.flush()

        from backend.services.email_service import email_service

        original = email_service.send_otp
        mock = AsyncMock()
        email_service.send_otp = mock

        try:
            resp = client.post(
                "/api/auth/register",
                json={
                    "email": " Existing@Example.com ",
                    "name": "Duplicate",
                    "password": "securepass123",
                    "currency": "ARS",
                },
            )
        finally:
            email_service.send_otp = original

        assert resp.status_code == 422
        assert resp.json()["detail"] == "Este email ya está siendo usado."
        assert db_session.execute(select(func.count(User.id))).scalar_one() == 1
        assert db_session.execute(select(func.count(OtpCode.id))).scalar_one() == 0
        mock.assert_not_awaited()

    def test_register_validation_errors_do_not_mutate_or_send_email(self, client, db_session):
        from backend.services.email_service import email_service

        invalid_payloads = [
            {
                "email": "invalid-email",
                "name": "Valid",
                "password": "securepass123",
                "currency": "ARS",
            },
            {
                "email": "blank-name@example.com",
                "name": "   ",
                "password": "securepass123",
                "currency": "ARS",
            },
            {
                "email": "short-pass@example.com",
                "name": "Short Pass",
                "password": "short",
                "currency": "ARS",
            },
            {
                "email": "bad-currency@example.com",
                "name": "Bad Currency",
                "password": "securepass123",
                "currency": "JPY",
            },
            {
                "email": "long-business@example.com",
                "name": "Long Business",
                "business_name": "x" * 256,
                "password": "securepass123",
                "currency": "ARS",
            },
            {
                "email": "missing-currency@example.com",
                "name": "Missing Currency",
                "password": "securepass123",
            },
        ]

        original = email_service.send_otp
        mock = AsyncMock()
        email_service.send_otp = mock

        try:
            for payload in invalid_payloads:
                resp = client.post("/api/auth/register", json=payload)
                assert resp.status_code == 422
        finally:
            email_service.send_otp = original

        assert db_session.execute(select(func.count(User.id))).scalar_one() == 0
        assert db_session.execute(select(func.count(OtpCode.id))).scalar_one() == 0
        mock.assert_not_awaited()

    def test_registration_otp_verify_resend_and_me_currency(self, client, db_session):
        from backend.services.email_service import email_service

        original = email_service.send_otp
        mock = AsyncMock()
        email_service.send_otp = mock

        try:
            resp = client.post(
                "/api/auth/register",
                json={
                    "email": "otp-register@example.com",
                    "name": "OTP Register",
                    "password": "securepass123",
                    "currency": "MXN",
                },
            )
            assert resp.status_code == 201

            user = db_session.execute(
                select(User).where(User.email == "otp-register@example.com")
            ).scalar_one()

            assert client.get("/api/auth/me").status_code == 401
            assert client.post("/api/auth/otp/verify", json={"code": "000000"}).status_code == 401
            assert client.get("/api/auth/me").status_code == 401

            resend = client.post("/api/auth/otp/send")
            assert resend.status_code == 200
            assert mock.await_count == 2
            fresh_code = mock.await_args_list[1].args[1]
            fresh_otp = db_session.execute(
                select(OtpCode).where(OtpCode.user_id == user.id, OtpCode.code == fresh_code)
            ).scalar_one()

            verify = client.post("/api/auth/otp/verify", json={"code": fresh_code})
            assert verify.status_code == 200
            db_session.refresh(fresh_otp)
            assert fresh_otp.used_at is not None

            me = client.get("/api/auth/me")
            assert me.status_code == 200
            assert me.json()["email"] == "otp-register@example.com"
            assert me.json()["currency"] == "MXN"

            reused = client.post("/api/auth/otp/verify", json={"code": fresh_code})
            assert reused.status_code == 401
        finally:
            email_service.send_otp = original

    def test_register_rolls_back_user_when_otp_email_fails(self, client, db_session):
        from backend.services.email_service import email_service

        original = email_service.send_otp
        email_service.send_otp = AsyncMock(side_effect=RuntimeError("mail down"))

        try:
            resp = client.post(
                "/api/auth/register",
                json={
                    "email": "rollback@example.com",
                    "name": "Rollback",
                    "password": "securepass123",
                    "currency": "ARS",
                },
            )
        finally:
            email_service.send_otp = original

        assert resp.status_code == 500
        assert db_session.execute(select(func.count(User.id))).scalar_one() == 0
        assert db_session.execute(select(func.count(OtpCode.id))).scalar_one() == 0

    def test_register_new_user_legacy_response_removed(self, client, db_session):
        resp = client.post(
            "/api/auth/register",
            json={
                "email": "legacy@example.com",
                "name": "New User",
                "password": "securepass123",
                "currency": "ARS",
            },
        )
        assert resp.status_code == 201
        data = resp.json()
        assert set(data.keys()) == {"user", "otp_required"}


class TestLogout:
    def test_logout_clears_cookie(self, client, db_session):
        user = User(
            email="logout@example.com",
            name="Logout Test",
            hashed_password="hash",
        )
        db_session.add(user)
        db_session.flush()

        token = jwt.encode(
            {"sub": str(user.id), "otp_verified": False},
            settings.secret_key,
            algorithm=settings.jwt_algorithm,
        )

        client.cookies.set("access_token", token)
        resp = client.post(
            "/api/auth/logout",
        )
        assert resp.status_code == 200

        set_cookie = resp.headers.get("set-cookie", "")
        assert "access_token=" in set_cookie
        assert "Max-Age=0" in set_cookie or "expires=" in set_cookie.lower()


class TestOtpEmailTemplate:
    def test_render_otp_email_template_html_and_text(self):
        from backend.services.email_templates import render_otp_email_template

        html, text = render_otp_email_template(code="849201")

        # HTML assertions
        assert "849201" in html
        assert "Tu código de verificación" in html
        assert "Código de verificación" in html
        assert "10 minutos" in html
        assert "Flayer" in html
        assert "iso_black.svg" in html
        assert "#E66B2E" in html
        assert "nunca compartas este código" in html
        assert "tabular-nums" in html

        # Plain text assertions
        assert "849201" in text
        assert "Tu código de verificación es: 849201" in text
        assert "Este código expira en 10 minutos." in text
        assert "Equipo Flayer" in text

    def test_send_otp_sends_multipart_email(self):
        import asyncio
        from unittest.mock import MagicMock
        from backend.services.email_service import SmtpEmailService

        service = SmtpEmailService()
        sent_messages = []
        service._send = MagicMock(side_effect=lambda msg: sent_messages.append(msg))

        asyncio.run(service.send_otp("user@example.com", "654321"))

        assert len(sent_messages) == 1
        msg = sent_messages[0]
        assert msg["To"] == "user@example.com"
        assert msg["Subject"] == "Tu código de verificación"
        assert msg.is_multipart()

        payloads = msg.get_payload()
        assert len(payloads) == 2
        text_part = payloads[0].get_payload(decode=True).decode()
        html_part = payloads[1].get_payload(decode=True).decode()

        assert "654321" in text_part
        assert "Tu código de verificación" in text_part
        assert "654321" in html_part
        assert "Tu código de verificación" in html_part
        assert "Flayer" in html_part

    def test_send_otp_skips_blank_recipient(self):
        import asyncio
        from unittest.mock import MagicMock
        from backend.services.email_service import SmtpEmailService

        service = SmtpEmailService()
        service._send = MagicMock()

        asyncio.run(service.send_otp("", "123456"))
        asyncio.run(service.send_otp("   ", "123456"))

        service._send.assert_not_called()
