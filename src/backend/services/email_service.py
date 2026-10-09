import logging
import smtplib
from abc import ABC, abstractmethod
from email.message import EmailMessage
from typing import Any, Optional

from backend.config import settings
from backend.models.budget import Budget
from backend.models.order import Order
from backend.models.user import User
from backend.services.email_templates import render_email_template
from backend.services.storage_service import get_file_url


class EmailService(ABC):
    @abstractmethod
    async def send_order_received(self, order: Order, to: str, user: User) -> None:
        ...

    @abstractmethod
    async def send_otp(self, to: str, code: str) -> None:
        ...

    @abstractmethod
    async def send_order_status_change(self, order: Order, new_status: str, to: str, user: User) -> None:
        ...

    @abstractmethod
    async def send_budget_notification(self, order: Order, budget: Budget, to: str, user: User) -> None:
        ...


class SmtpEmailService(EmailService):
    def __init__(self) -> None:
        self._host = settings.smtp_host
        self._port = settings.smtp_port
        self._from_email = settings.smtp_from_email
        self._logger = logging.getLogger(__name__)

    def _send(self, msg: EmailMessage) -> None:
        with smtplib.SMTP(self._host, self._port) as server:
            server.send_message(msg)

    def _safe_send(self, to: str, subject: str, html_body: str, text_body: str) -> bool:
        """Send email, return False if recipient is missing/blank (safe no-op)."""
        if not to or not to.strip():
            self._logger.info("Email skipped: missing recipient for subject '%s'", subject)
            return False

        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = self._from_email
        msg["To"] = to.strip()
        msg.set_content(text_body)
        msg.add_alternative(html_body, subtype="html")
        self._send(msg)
        return True

    def _get_logo_url(self, user: User) -> Optional[str]:
        """Generate absolute logo URL from user's logo_path."""
        if user.logo_path:
            return get_file_url(user.logo_path, cache_bust=True)
        return None

    async def send_order_received(self, order: Order, to: str, user: User) -> None:
        brand_color = user.primary_color or "#E66B2E"
        business_name = user.business_name or "Flayer"
        logo_url = self._get_logo_url(user)

        html_body, text_body = render_email_template(
            brand_color=brand_color,
            business_name=business_name,
            logo_url=logo_url,
            title="Recibimos tu pedido",
            order_id=str(order.id),
            message=f"Tu pedido ha sido recibido y está siendo revisado.\nTipo de trabajo: {order.work_type}",
            next_step="Te contactaremos pronto para confirmar los detalles.",
            footer_text=f"— {business_name}",
        )

        self._safe_send(to, f"Pedido {order.id} recibido", html_body, text_body)

    async def send_otp(self, to: str, code: str) -> None:
        # OTP emails remain simple and unbranded for security
        if not to or not to.strip():
            self._logger.info("OTP email skipped: missing recipient")
            return

        msg = EmailMessage()
        msg["Subject"] = "Tu código de verificación"
        msg["From"] = self._from_email
        msg["To"] = to.strip()
        msg.set_content(
            f"Tu código de verificación es: {code}\n\n"
            f"Este código expira en 10 minutos.\n\n"
            f"— Flayer Team"
        )
        self._send(msg)

    async def send_order_status_change(self, order: Order, new_status: str, to: str, user: User) -> None:
        brand_color = user.primary_color or "#E66B2E"
        business_name = user.business_name or "Flayer"
        logo_url = self._get_logo_url(user)

        status_labels = {
            "quoting": "Cotizando",
            "printing": "En impresión",
            "ready": "Listo",
            "delivered": "Entregado",
            "cancelled": "Cancelado",
        }
        status_messages = {
            "quoting": "Estamos preparando el presupuesto de tu pedido.",
            "printing": "Tu pedido ya está en producción.",
            "ready": "Tu pedido está listo para retirar o coordinar entrega.",
            "delivered": "Marcamos tu pedido como entregado.",
            "cancelled": "Tu pedido fue cancelado. Contactanos si necesitás revisarlo.",
        }

        label = status_labels.get(new_status, new_status)
        message = status_messages.get(new_status, f"El estado de tu pedido cambió a {label}.")

        html_body, text_body = render_email_template(
            brand_color=brand_color,
            business_name=business_name,
            logo_url=logo_url,
            title=f"Actualización de tu pedido: {label}",
            order_id=str(order.id),
            message=message,
            next_step=None,
            footer_text=f"— {business_name}",
        )

        self._safe_send(to, f"Pedido {order.id} — {label}", html_body, text_body)

    async def send_budget_notification(self, order: Order, budget: Budget, to: str, user: User) -> None:
        brand_color = user.primary_color or "#E66B2E"
        business_name = user.business_name or "Flayer"
        logo_url = self._get_logo_url(user)

        # Format price with currency
        currency = getattr(order, 'currency', 'ARS') or 'ARS'
        price_str = f"{budget.final_price:,.2f} {currency}".replace(",", "X").replace(".", ",").replace("X", ".")

        html_body, text_body = render_email_template(
            brand_color=brand_color,
            business_name=business_name,
            logo_url=logo_url,
            title="Tu presupuesto está listo",
            order_id=str(order.id),
            message="Tu presupuesto ha sido aprobado y el pedido pasa a producción.",
            next_step=f"Precio final: {price_str}. Tu pedido ya está en cola de impresión.",
            footer_text=f"— {business_name}",
        )

        self._safe_send(to, f"Presupuesto para pedido {order.id}", html_body, text_body)


email_service: EmailService = SmtpEmailService()