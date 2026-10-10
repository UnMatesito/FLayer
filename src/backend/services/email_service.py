import logging
import smtplib
from abc import ABC, abstractmethod
from email.message import EmailMessage
from typing import Any, Optional

from backend.config import settings
from backend.models.budget import Budget
from backend.models.order import Order
from backend.models.user import User
from backend.services.email_templates import (
    render_email_template,
    render_budget_breakdown_html,
    render_product_cards_html,
    work_type_display_name,
    format_currency,
    brand_ink_light,
)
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
    async def send_status_change_with_budget(self, order: Order, new_status: str, budget: Budget, to: str, user: User) -> None:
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
        currency = getattr(order, 'currency', 'ARS') or 'ARS'

        # Determine order type and render appropriate content
        if order.order_category == 'product':
            # Product order: render product cards
            line_items = []
            if order.line_items:
                for item in order.line_items:
                    line_items.append({
                        "name": item.get("name", "Producto"),
                        "quantity": item.get("quantity", 1),
                        "unit_price": item.get("unit_price", 0),
                        "image_url": item.get("image_url"),
                    })
            extra_content = render_product_cards_html(
                brand_color=brand_color,
                ink_color=brand_ink_light(brand_color),
                line_items=line_items,
                currency=currency,
            )
            work_type_label = "Productos"
            message = f"Tu pedido de productos ha sido recibido y está siendo procesado."
        else:
            # Print order: show work type and services
            work_type_label = work_type_display_name(order.work_type)
            services = []
            if order.needs_3d_printing:
                services.append("Impresión 3D")
            if order.needs_3d_modelling:
                services.append("Diseño 3D")
            services_text = ", ".join(services) if services else "Por definir"
            message = f"Tu pedido de <strong>{work_type_label}</strong> ha sido recibido y está siendo revisado.<br>Servicios: {services_text}"
            extra_content = None

        html_body, text_body = render_email_template(
            brand_color=brand_color,
            business_name=business_name,
            logo_url=logo_url,
            title="Recibimos tu pedido",
            order_id=str(order.id),
            message=message,
            next_step="Te contactaremos pronto para confirmar los detalles.",
            footer_text=f"— {business_name}",
            extra_content=extra_content,
            preheader=f"Pedido {order.id} recibido — {business_name}",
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
            extra_content=None,
            preheader=f"Pedido {order.id}: {label} — {business_name}",
        )

        self._safe_send(to, f"Pedido {order.id} — {label}", html_body, text_body)

    async def send_status_change_with_budget(self, order: Order, new_status: str, budget: Budget, to: str, user: User) -> None:
        """Send combined status change + budget breakdown email for quoting → printing transition."""
        brand_color = user.primary_color or "#E66B2E"
        business_name = user.business_name or "Flayer"
        logo_url = self._get_logo_url(user)
        currency = getattr(order, 'currency', 'ARS') or 'ARS'

        status_labels = {
            "printing": "En impresión",
        }
        status_messages = {
            "printing": "Tu pedido ya está en producción.",
        }

        label = status_labels.get(new_status, new_status)
        message = status_messages.get(new_status, f"El estado de tu pedido cambió a {label}.")

        # Render budget breakdown (customer-facing totals only)
        budget_html = render_budget_breakdown_html(
            brand_color=brand_color,
            ink_color=brand_ink_light(brand_color),
            budget=budget,
            currency=currency,
            order_category=order.order_category,
        )

        # Combine status message + budget breakdown
        extra_content = f"""
        <p style="margin: 0 0 16px; font-size: 16px; color: {brand_ink_light(brand_color)}; line-height: 1.6;">
            {message}
        </p>
        {budget_html}
        <p style="margin: 24px 0 0; padding: 16px; background-color: {brand_color}15; border-radius: 8px; border: 1px solid {brand_color}40; font-size: 14px; color: {brand_color}; font-weight: 500;">
            Tu pedido ya está en cola de impresión. Te notificaremos cuando esté listo.
        </p>
        """

        html_body, text_body = render_email_template(
            brand_color=brand_color,
            business_name=business_name,
            logo_url=logo_url,
            title=f"Actualización de tu pedido: {label} + Presupuesto",
            order_id=str(order.id),
            message=f"El estado de tu pedido cambió a <strong>{label}</strong> y el presupuesto está listo.",
            next_step=None,
            footer_text=f"— {business_name}",
            extra_content=extra_content,
            preheader=f"Pedido {order.id}: {label} + Presupuesto — {business_name}",
        )

        self._safe_send(to, f"Pedido {order.id} — {label} + Presupuesto", html_body, text_body)


email_service: EmailService = SmtpEmailService()