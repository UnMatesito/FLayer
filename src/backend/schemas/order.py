from datetime import date, datetime
from typing import Annotated, Any, Literal
from urllib.parse import urlsplit
from uuid import UUID

from pydantic import AfterValidator, BaseModel, EmailStr, Field, computed_field, field_validator, model_validator

from backend.schemas.order_payment import OrderPaymentSummary

DELIVERY_TYPES = ("Presencial acordado", "Delivery", "Lo paso a buscar")
REFERRAL_LABELS = {
    "instagram": "Instagram",
    "facebook": "Facebook",
    "google": "Google",
    "recommendation": "Recomendación",
    "walk_in": "Pasé por el local",
    "other": "Otro",
    "unknown": "No recuerdo",
}
ReferralSource = Literal[
    "instagram", "facebook", "google", "recommendation", "walk_in", "other", "unknown"
]


def validate_model_url(value: str) -> str:
    value = value.strip()
    parsed = urlsplit(value)
    if (
        len(value) > 2048
        or any(character.isspace() for character in value)
        or parsed.scheme not in {"http", "https"}
        or not parsed.hostname
    ):
        raise ValueError("Enlace al modelo debe ser una URL HTTP(S) válida de hasta 2048 caracteres")
    parsed.port  # urlsplit validates the port's syntax and range on access.
    return value


ModelLink = Annotated[str, AfterValidator(validate_model_url)]


class CustomerCreate(BaseModel):
    name: str
    email: EmailStr
    phone: str | None = None

    @field_validator("name")
    @classmethod
    def name_not_empty(cls, v: str) -> str:
        stripped = v.strip()
        if not stripped:
            raise ValueError("Name must not be empty")
        return stripped


class FileInfo(BaseModel):
    filename: str
    url: str


class LineItem(BaseModel):
    product_id: str
    name: str
    quantity: int
    unit_price: float


class OrderCreate(BaseModel):
    customer: CustomerCreate
    work_type: str
    description: str
    files: list[FileInfo] | None = None
    skip_client_notification: bool = False
    status: str | None = None
    fixed_product_id: UUID | None = None
    line_items: list[LineItem] | None = None
    total: float | None = None
    order_category: Literal["print", "product"]
    needs_3d_printing: bool = False
    needs_3d_modelling: bool = False
    dimensions: str | None = None
    type_of_delivery: Literal["Presencial acordado", "Delivery", "Lo paso a buscar"]
    model_links: list[ModelLink] = Field(default_factory=list)
    model_link: ModelLink | None = None
    needed_by_date: date | None = None
    referral_source: ReferralSource | None = None

    @model_validator(mode="before")
    @classmethod
    def prefer_model_links(cls, value: object) -> object:
        if isinstance(value, dict) and "model_links" in value and "model_link" in value:
            return {key: item for key, item in value.items() if key != "model_link"}
        return value

    @field_validator("model_link", mode="before")
    @classmethod
    def blank_legacy_model_link(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator("needed_by_date", mode="before")
    @classmethod
    def valid_needed_by_date(cls, value: object) -> object:
        if value is None or value == "":
            return None
        if isinstance(value, str):
            if len(value) != 10 or value[4] != "-" or value[7] != "-":
                raise ValueError("La fecha debe tener formato YYYY-MM-DD")
            date.fromisoformat(value)
        return value

    @field_validator("work_type")
    @classmethod
    def valid_work_type(cls, v: str, info) -> str:
        allowed = {"impresion_3d", "diseno_3d", "product"}
        if v not in allowed:
            raise ValueError(f"work_type must be one of: {', '.join(allowed)}")
        return v

    @field_validator("description")
    @classmethod
    def description_not_empty(cls, v: str) -> str:
        stripped = v.strip()
        if not stripped:
            raise ValueError("Description must not be empty")
        return stripped

    @field_validator("dimensions")
    @classmethod
    def strip_dimensions(cls, v: str | None) -> str | None:
        if v is None:
            return None
        stripped = v.strip()
        return stripped or None

    @model_validator(mode="after")
    def validate_print_services(self) -> "OrderCreate":
        if self.model_link is not None:
            self.model_links = [self.model_link]
        if self.order_category == "print" and not (
            self.needs_3d_printing or self.needs_3d_modelling
        ):
            raise ValueError(
                "print orders require at least one of needs_3d_printing "
                "or needs_3d_modelling"
            )
        if self.order_category == "product":
            if self.model_links:
                raise ValueError("Los productos no aceptan enlaces a modelos")
            self.needs_3d_printing = False
            self.needs_3d_modelling = False
        return self


class OrderResponse(BaseModel):
    id: UUID
    customer_id: UUID
    customer_name: str | None = None
    work_type: str
    description: str
    files: list[dict[str, Any]] | None
    status: str
    client_notified: bool
    order_category: str
    needs_3d_printing: bool
    needs_3d_modelling: bool
    dimensions: str | None = None
    type_of_delivery: str
    model_links: list[str]
    needed_by_date: date | None = None
    referral_source: str | None = None
    delivery_embalaje: float | None = None
    delivery_precio_envio: float | None = None
    filament_id: UUID | None = None
    grams_estimated: float | None = None
    fixed_product_id: UUID | None = None
    line_items: list[dict[str, Any]] | None = None
    total: float | None = None
    quote_notes: str | None = None
    payment_agreement: str | None = None
    production_inputs_removed_at: datetime | None = None
    has_budget: bool = False
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}

    @computed_field
    @property
    def model_link(self) -> str | None:
        return self.model_links[0] if self.model_links else None


class OrderDetailResponse(OrderResponse, OrderPaymentSummary):
    customer_name: str
    customer_email: str


class PublicOrderCreate(OrderCreate):
    token: str | None = None
    skip_client_notification: bool = False
    referral_source: ReferralSource

    @field_validator("files")
    @classmethod
    def validate_file_sizes(cls, v: list[FileInfo] | None) -> list[FileInfo] | None:
        if v and len(v) > 10:
            raise ValueError("Maximum 10 files per order")
        return v


class DeliveryCostUpdate(BaseModel):
    embalaje: float
    precio_envio: float

    @field_validator("embalaje", "precio_envio")
    @classmethod
    def non_negative(cls, v: float) -> float:
        if v < 0:
            raise ValueError("must be non-negative")
        return v


class QuoteNotesUpdate(BaseModel):
    quote_notes: str | None

    @field_validator("quote_notes")
    @classmethod
    def normalize_notes(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if len(value) > 2000:
            raise ValueError("quote_notes must be at most 2000 characters")
        return value or None


class PaymentAgreementUpdate(BaseModel):
    payment_agreement: str | None

    @field_validator("payment_agreement")
    @classmethod
    def normalize_agreement(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if len(value) > 1000:
            raise ValueError("payment_agreement must be at most 1000 characters")
        return value or None
