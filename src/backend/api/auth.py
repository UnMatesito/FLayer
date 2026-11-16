import secrets
from datetime import datetime, timedelta, timezone

import bcrypt
from fastapi import APIRouter, Depends, File, HTTPException, Request, Response, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.deps import get_current_user, get_verified_user
from backend.database import get_db
from backend.models.otp_code import OtpCode
from backend.models.user import User
from backend.schemas.auth import (
    LoginRequest,
    LoginResponse,
    LogoutResponse,
    OtpSendResponse,
    OtpVerifyRequest,
    OtpVerifyResponse,
    ProfileUpdate,
    RegisterRequest,
    RegisterResponse,
    UserResponse,
)
from backend.services import storage_service
from backend.services.email_service import email_service
from backend.services.token_service import (
    clear_token_cookie,
    create_access_token,
    set_token_cookie,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])

OTP_EXPIRE_MINUTES = 10


def _user_response(user: User) -> UserResponse:
    logo_url = storage_service.get_file_url(user.logo_path, cache_bust=True) if user.logo_path else None
    favicon_url = storage_service.get_file_url(user.favicon_path, cache_bust=True) if user.favicon_path else None
    return UserResponse(
        id=user.id,
        email=user.email,
        name=user.name,
        business_name=user.business_name,
        primary_color=user.primary_color,
        logo_url=logo_url,
        favicon_url=favicon_url,
        currency=user.currency,
    )


async def _create_and_send_otp(user: User, db: AsyncSession) -> str:
    code = f"{secrets.randbelow(1000000):06d}"
    otp = OtpCode(
        user_id=user.id,
        code=code,
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=OTP_EXPIRE_MINUTES),
    )
    db.add(otp)
    await db.flush()
    await email_service.send_otp(user.email, code)
    return code


@router.post("/login", response_model=LoginResponse)
async def login(
    body: LoginRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> LoginResponse:
    result = await db.execute(select(User).where(User.email == body.email))
    user = result.scalar_one_or_none()
    if user is None or not bcrypt.checkpw(body.password.encode(), user.hashed_password.encode()):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )

    token = create_access_token(user, otp_verified=False)
    set_token_cookie(response, token)

    await _create_and_send_otp(user, db)
    await db.commit()

    return LoginResponse(
        user=_user_response(user),
        otp_required=True,
    )


@router.post("/otp/send", response_model=OtpSendResponse)
async def send_otp(
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> OtpSendResponse:
    await _create_and_send_otp(current_user, db)
    await db.commit()
    return OtpSendResponse()


@router.post("/otp/verify", response_model=OtpVerifyResponse)
async def verify_otp(
    body: OtpVerifyRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> OtpVerifyResponse:
    now = datetime.now(timezone.utc)
    result = await db.execute(
        select(OtpCode).where(
            OtpCode.user_id == current_user.id,
            OtpCode.code == body.code,
            OtpCode.used_at.is_(None),
            OtpCode.expires_at > now,
        ).order_by(OtpCode.created_at.desc())
    )
    otp = result.scalar_one_or_none()
    if otp is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired OTP code",
        )

    otp.used_at = now
    await db.flush()

    token = create_access_token(current_user, otp_verified=True)
    set_token_cookie(response, token)
    await db.commit()

    return OtpVerifyResponse()


@router.get("/me", response_model=UserResponse)
async def get_me(
    current_user: User = Depends(get_verified_user),
) -> UserResponse:
    return _user_response(current_user)


@router.patch("/me", response_model=UserResponse)
async def update_me(
    body: ProfileUpdate,
    current_user: User = Depends(get_verified_user),
    db: AsyncSession = Depends(get_db),
) -> UserResponse:
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(current_user, field, value)
    await db.commit()
    await db.refresh(current_user)
    return _user_response(current_user)


@router.post("/me/logo", response_model=UserResponse)
async def upload_logo(
    file: UploadFile = File(...),
    current_user: User = Depends(get_verified_user),
    db: AsyncSession = Depends(get_db),
) -> UserResponse:
    try:
        storage_service.validate_image(file)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(e))

    if current_user.logo_path:
        storage_service.delete_file(current_user.logo_path)

    path = await storage_service.save_logo(file, current_user.id)
    current_user.logo_path = path
    await db.commit()
    await db.refresh(current_user)
    return _user_response(current_user)


@router.delete("/me/logo", response_model=UserResponse)
async def delete_logo(
    current_user: User = Depends(get_verified_user),
    db: AsyncSession = Depends(get_db),
) -> UserResponse:
    if current_user.logo_path:
        storage_service.delete_file(current_user.logo_path)
        current_user.logo_path = None
        await db.commit()
        await db.refresh(current_user)
    return _user_response(current_user)


@router.post("/me/favicon", response_model=UserResponse)
async def upload_favicon(
    file: UploadFile = File(...),
    current_user: User = Depends(get_verified_user),
    db: AsyncSession = Depends(get_db),
) -> UserResponse:
    try:
        storage_service.validate_favicon(file)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(e))

    if current_user.favicon_path:
        storage_service.delete_file(current_user.favicon_path)

    path = await storage_service.save_favicon(file, current_user.id)
    current_user.favicon_path = path
    await db.commit()
    await db.refresh(current_user)
    return _user_response(current_user)


@router.delete("/me/favicon", response_model=UserResponse)
async def delete_favicon(
    current_user: User = Depends(get_verified_user),
    db: AsyncSession = Depends(get_db),
) -> UserResponse:
    if current_user.favicon_path:
        storage_service.delete_file(current_user.favicon_path)
        current_user.favicon_path = None
        await db.commit()
        await db.refresh(current_user)
    return _user_response(current_user)


@router.post("/register", response_model=RegisterResponse, status_code=201)
async def register(
    body: RegisterRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> RegisterResponse:
    normalized_email = body.email.strip().lower()
    result = await db.execute(
        select(User).where(func.lower(func.trim(User.email)) == normalized_email)
    )
    if result.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Este email ya está siendo usado.",
        )

    hashed = bcrypt.hashpw(body.password.encode(), bcrypt.gensalt()).decode()
    user = User(
        email=normalized_email,
        name=body.name,
        business_name=body.business_name,
        hashed_password=hashed,
        primary_color=body.primary_color,
        currency=body.currency,
    )
    db.add(user)

    try:
        await db.flush()
        await _create_and_send_otp(user, db)
    except Exception as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not send verification code",
        ) from exc

    token = create_access_token(user, otp_verified=False)
    set_token_cookie(response, token)
    await db.commit()
    await db.refresh(user)

    return RegisterResponse(
        user=_user_response(user),
        otp_required=True,
    )


@router.post("/logout", response_model=LogoutResponse)
async def logout(
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> LogoutResponse:
    clear_token_cookie(response)
    return LogoutResponse()
