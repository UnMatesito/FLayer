import re
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

HEX_COLOR_PATTERN = re.compile(r"^#[0-9A-Fa-f]{6}$")

Currency = Literal["ARS", "USD", "EUR", "BRL", "GBP", "MXN"]

ALL_CURRENCIES: tuple[Currency, ...] = ("ARS", "USD", "EUR", "BRL", "GBP", "MXN")


def _validate_hex_color(v: str | None) -> str | None:
    if v is None:
        return None
    if not HEX_COLOR_PATTERN.match(v):
        raise ValueError("primary_color must be a #RRGGBB hex string")
    return v.upper()


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class OtpVerifyRequest(BaseModel):
    code: str


class OtpSendRequest(BaseModel):
    pass


class RegisterRequest(BaseModel):
    email: EmailStr
    name: str
    business_name: str | None = None
    password: str = Field(min_length=8)
    currency: Currency
    primary_color: str | None = None

    model_config = ConfigDict(extra="forbid")

    @field_validator("email", mode="before")
    @classmethod
    def trim_email(cls, v: object) -> object:
        if isinstance(v, str):
            return v.strip()
        return v

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: EmailStr) -> str:
        return str(v).strip().lower()

    @field_validator("name")
    @classmethod
    def name_not_empty(cls, v: str) -> str:
        stripped = v.strip()
        if not stripped:
            raise ValueError("Name must not be empty")
        if len(stripped) > 255:
            raise ValueError("Name must be at most 255 characters")
        return stripped

    @field_validator("business_name")
    @classmethod
    def valid_business_name(cls, v: str | None) -> str | None:
        if v is None:
            return None
        stripped = v.strip()
        if not stripped:
            return None
        if len(stripped) > 255:
            raise ValueError("Business name must be at most 255 characters")
        return stripped

    @field_validator("primary_color")
    @classmethod
    def valid_primary_color(cls, v: str | None) -> str | None:
        return _validate_hex_color(v)


class UserResponse(BaseModel):
    id: UUID
    email: str
    name: str
    business_name: str | None = None
    primary_color: str | None = None
    logo_url: str | None = None
    favicon_url: str | None = None
    currency: Currency = "ARS"

    model_config = {"from_attributes": True}


class ProfileUpdate(BaseModel):
    name: str | None = None
    business_name: str | None = None
    primary_color: str | None = None
    currency: Currency | None = None

    model_config = {"extra": "forbid"}

    @field_validator("name")
    @classmethod
    def name_not_empty(cls, v: str | None) -> str | None:
        if v is None:
            return None
        stripped = v.strip()
        if not stripped:
            raise ValueError("Name must not be empty")
        if len(stripped) > 255:
            raise ValueError("Name must be at most 255 characters")
        return stripped

    @field_validator("business_name")
    @classmethod
    def valid_business_name(cls, v: str | None) -> str | None:
        if v is None:
            return None
        stripped = v.strip()
        if not stripped:
            return None
        if len(stripped) > 255:
            raise ValueError("Business name must be at most 255 characters")
        return stripped

    @field_validator("primary_color")
    @classmethod
    def valid_primary_color(cls, v: str | None) -> str | None:
        return _validate_hex_color(v)


class LoginResponse(BaseModel):
    user: UserResponse
    otp_required: bool


class OtpVerifyResponse(BaseModel):
    detail: str = "OTP verified"


class OtpSendResponse(BaseModel):
    detail: str = "OTP sent"


class RegisterResponse(BaseModel):
    user: UserResponse
    otp_required: bool


class LogoutResponse(BaseModel):
    detail: str = "Logged out"


class DetailResponse(BaseModel):
    detail: str
