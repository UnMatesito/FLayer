import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from io import BytesIO
from pathlib import Path
from typing import Any

from fastapi import HTTPException
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.budget import Budget
from backend.models.customer import Customer
from backend.models.order import Order
from backend.models.product import FixedProduct
from backend.models.user import User
from backend.services.budget_service import compute_budget_breakdown
from backend.services.order_payment_service import get_order_payment_summary

DARK = "#1F1F1F"
ZEBRA = "#F5F5F5"
GRID = "#D9D9D9"
MUTED = "#555555"
DEFAULT_ACCENT = "#E66B2E"


@dataclass(frozen=True)
class CostLine:
    label: str
    amount: Decimal


@dataclass(frozen=True)
class PrintBudgetDetails:
    filament_lines: tuple[CostLine, ...]
    filament_total: Decimal
    operating_total: Decimal
    postproduction_total: Decimal
    budget_notes: str | None


@dataclass(frozen=True)
class BudgetExportData:
    business_name: str
    business_email: str
    logo_path: str | None
    accent: str
    customer_name: str
    customer_email: str
    customer_phone: str | None
    category: str
    description: str
    service: str
    delivery: str
    items: list[dict[str, Any]]
    total: Decimal
    currency: str
    version: int | None
    date: datetime
    extra_costs: Decimal
    quote_notes: str | None
    payment_agreement: str | None
    print_details: PrintBudgetDetails | None
    shipping_total: Decimal | None = None


def resolve_accent(primary_color: str | None) -> str:
    if primary_color and re.fullmatch(r"#[0-9A-Fa-f]{6}", primary_color):
        return primary_color.upper()
    return DEFAULT_ACCENT


def slug_name(value: str | None, fallback: str) -> str:
    normalized = unicodedata.normalize("NFKD", (value or "").strip())
    ascii_name = "".join(char for char in normalized if not unicodedata.combining(char))
    result = re.sub(r"[^A-Za-z0-9]+", "_", ascii_name).strip("_")
    return result or fallback


def budget_pdf_filename(business_name: str | None, customer_name: str | None, version: int) -> str:
    return (
        f"Presupuesto_{slug_name(business_name, 'Flayer')}_"
        f"{slug_name(customer_name, 'Cliente')}_v{version}.pdf"
    )


def _decimal(value: object) -> Decimal:
    return Decimal(str(value or 0))


def _grams(value: object) -> str:
    return format(_decimal(value).normalize(), "f") + " g"


def _filament_label(item: dict[str, Any], index: int) -> str:
    name = next(
        (str(value).strip() for value in (item.get("product_name"), item.get("sku"))
         if value is not None and str(value).strip()),
        f"Filamento {index}",
    )
    return name + (f" ({_grams(item['grams'])})" if item.get("grams") is not None else "")


async def _print_budget_details(db: AsyncSession, budget: Budget) -> PrintBudgetDetails:
    breakdown = await compute_budget_breakdown(db, budget)
    if budget.manual_filament_cost is not None:
        label = "Costo manual de filamento"
        if budget.manual_grams is not None:
            label += f" ({_grams(budget.manual_grams)})"
        filament_lines = (CostLine(label, _decimal(budget.manual_filament_cost)),)
    else:
        filament_lines = tuple(
            CostLine(_filament_label(item, index), _decimal(item.get("cost")))
            for index, item in enumerate(budget.filament_items or [], start=1)
        )
    operating_total = sum((
        _decimal(breakdown["electricity_cost"]),
        _decimal(breakdown["amortization_cost"]),
        _decimal(breakdown["subtotal_with_error"]) - _decimal(breakdown["subtotal"]),
        _decimal(budget.extra_costs),
    ), Decimal("0"))
    return PrintBudgetDetails(
        filament_lines=filament_lines,
        filament_total=_decimal(breakdown["filament_total"]),
        operating_total=operating_total,
        postproduction_total=_decimal(breakdown["post_processing_total"]),
        budget_notes=budget.notes.strip() if budget.notes and budget.notes.strip() else None,
    )


async def build_budget_export_data(
    db: AsyncSession, order_id, user_id
) -> tuple[BudgetExportData, str]:
    order = (await db.execute(select(Order).where(Order.id == order_id, Order.user_id == user_id))).scalar_one_or_none()
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    allowed_status = "new" if order.order_category == "product" else "quoting"
    if order.status != allowed_status:
        raise HTTPException(status_code=409, detail="Order is not exportable in its current status")

    budget = (await db.execute(
        select(Budget).where(Budget.order_id == order.id, Budget.user_id == user_id)
        .order_by(Budget.version.desc()).limit(1)
    )).scalar_one_or_none()
    if order.order_category == "print" and budget is None:
        raise HTTPException(status_code=404, detail="No budget found for this order")

    user = (await db.execute(select(User).where(User.id == user_id))).scalar_one()
    customer = (await db.execute(select(Customer).where(Customer.id == order.customer_id))).scalar_one()
    summary = await get_order_payment_summary(db, order, user.currency)
    if order.order_category == "product":
        rows = list(order.line_items or [])
        if not rows and order.fixed_product_id is None:
            raise HTTPException(status_code=422, detail="Product order has no products")
        if not rows:
            product = (await db.execute(select(FixedProduct).where(
                FixedProduct.id == order.fixed_product_id, FixedProduct.user_id == user_id
            ))).scalar_one_or_none()
            rows = [{"name": product.name if product else order.description, "quantity": 1,
                     "unit_price": str(order.total or 0)}]
        total = sum(
            (Decimal(str(row.get("quantity", 0))) * Decimal(str(row.get("unit_price", 0))) for row in rows),
            Decimal("0"),
        )
    else:
        rows = [{"name": order.description, "quantity": 1, "unit_price": str(budget.final_price)}]
        total = Decimal(str(budget.final_price))
    print_details = await _print_budget_details(db, budget) if order.order_category == "print" else None
    shipping_total = None
    if order.order_category == "print" and order.type_of_delivery == "Delivery":
        packaging = order.delivery_embalaje
        shipping = order.delivery_precio_envio
        if packaging is not None or shipping is not None:
            shipping_total = _decimal(packaging) + _decimal(shipping)
    data = BudgetExportData(
        business_name=user.business_name.strip() if user.business_name and user.business_name.strip() else user.name,
        business_email=user.email, logo_path=user.logo_path, accent=resolve_accent(user.primary_color),
        customer_name=customer.name, customer_email=customer.email,
        customer_phone=customer.phone.strip() if customer.phone and customer.phone.strip() else None,
        category=order.order_category, description=order.description,
        service=" + ".join(label for enabled, label in (
            (order.needs_3d_printing, "Impresión 3D"),
            (order.needs_3d_modelling, "Modelado 3D"),
        ) if enabled) or "Servicio 3D",
        delivery=order.type_of_delivery, items=rows, total=total,
        currency=budget.currency if order.order_category == "print" else summary.currency,
        version=budget.version if budget else None,
        date=budget.created_at if budget else order.created_at,
        extra_costs=Decimal(str(budget.extra_costs or 0)) if budget else Decimal("0"),
        quote_notes=(order.quote_notes.strip()
                     if order.order_category == "print" and order.quote_notes and order.quote_notes.strip()
                     else None),
        payment_agreement=(order.payment_agreement.strip()
                           if order.payment_agreement and order.payment_agreement.strip() else None),
        print_details=print_details,
        shipping_total=shipping_total,
    )
    return data, budget_pdf_filename(data.business_name, data.customer_name, budget.version if budget else 1)


def _money(amount: Decimal, currency: str) -> str:
    if currency == "ARS":
        return "$ " + f"{amount:,.0f}".replace(",", ".")
    return f"{currency} {amount:,.2f}"


class ReceiptTable(Table):
    """Draw the serrated paper edge behind each portion of the cost table."""

    def draw(self):
        canvas = self.canv
        width, height = self._width, self._height
        tooth_count = max(1, round(width / (3 * mm)))
        step = width / tooth_count
        canvas.saveState()
        canvas.setStrokeColor(colors.HexColor(GRID))
        canvas.setLineWidth(0.4)
        path = canvas.beginPath()
        path.moveTo(0, height)
        path.lineTo(width, height)
        path.lineTo(width, 0)
        for index in range(tooth_count, 0, -1):
            path.lineTo((index - 0.5) * step, -1.5 * mm)
            path.lineTo((index - 1) * step, 0)
        path.close()
        canvas.drawPath(path)
        canvas.restoreState()
        super().draw()


def render_budget_pdf(data: BudgetExportData) -> bytes:
    stream = BytesIO()
    doc = SimpleDocTemplate(stream, pagesize=A4, leftMargin=18*mm, rightMargin=18*mm,
                            topMargin=3 if data.category == "print" else 18*mm, bottomMargin=18*mm)
    accent = colors.HexColor(data.accent)
    styles = {
        "body": ParagraphStyle("body", fontName="Helvetica", fontSize=9, leading=13, textColor=colors.HexColor(DARK)),
        "small": ParagraphStyle("small", fontName="Helvetica", fontSize=8, leading=11, textColor=colors.HexColor(MUTED)),
        "heading": ParagraphStyle("heading", fontName="Helvetica-Bold", fontSize=12, leading=16, textColor=colors.HexColor(DARK)),
        "accent": ParagraphStyle("accent", fontName="Helvetica-Bold", fontSize=9, leading=12, textColor=accent),
        "white": ParagraphStyle("white", fontName="Helvetica-Bold", fontSize=15, leading=18, textColor=colors.white),
    }
    styles["receipt_total"] = ParagraphStyle(
        "receipt_total", parent=styles["heading"], alignment=2, textColor=accent,
    )
    def esc(value: object) -> str:
        return str(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    story = []
    if data.logo_path and Path(data.logo_path).is_file():
        try:
            logo = Image(data.logo_path, width=35*mm, height=18*mm, kind="proportional")
            story.extend([logo, Spacer(1, 4*mm)])
        except (OSError, ValueError):
            pass
    title = Table([[Paragraph("PRESUPUESTO", styles["white"])]], colWidths=[174*mm], rowHeights=[14*mm])
    title.setStyle(TableStyle([("BACKGROUND", (0,0),(-1,-1), accent), ("VALIGN",(0,0),(-1,-1),"MIDDLE"), ("LEFTPADDING",(0,0),(-1,-1),5*mm)]))
    story.extend([title, Spacer(1, 5*mm)])
    info = [[Paragraph(f"<b>{esc(data.business_name)}</b><br/>{esc(data.business_email)}", styles["body"]),
             Paragraph(f"<font color='{data.accent}'>Fecha:</font> {data.date:%d/%m/%Y}" +
                       (f"<br/><font color='{data.accent}'>Presupuesto N°:</font> {data.version}" if data.version is not None else ""), styles["body"])],
            [Paragraph(f"<font color='{data.accent}'>Cliente:</font><br/><b>{esc(data.customer_name)}</b><br/>{esc(data.customer_email)}" +
                       (f"<br/>Teléfono: {esc(data.customer_phone)}" if data.customer_phone else ""), styles["body"]), ""]]
    is_print = data.category == "print"
    if is_print:
        info[1][1] = [
            Paragraph("Servicio", styles["accent"]),
            Paragraph(esc(data.service), styles["body"]),
            Spacer(1, 7),
            Paragraph("Entrega", styles["accent"]),
            Paragraph(esc(data.delivery), styles["body"]),
        ]
    block = Table(info, colWidths=[126*mm, 48*mm] if is_print else [87*mm, 87*mm])
    block.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 2*mm),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3*mm),
    ]))
    story.extend([block, Spacer(1, 1 if is_print else 4*mm)])
    if data.category == "product":
        table_data = [["Descripción", "Cantidad", "Precio unitario", "Total"]]
        for row in data.items:
            quantity = Decimal(str(row.get("quantity", 0)))
            unit = Decimal(str(row.get("unit_price", 0)))
            table_data.append([Paragraph(esc(row.get("name", "Producto")), styles["body"]), str(row.get("quantity", 0)), _money(unit, data.currency), _money(quantity*unit, data.currency)])
        item_table = Table(table_data, colWidths=[78*mm, 22*mm, 37*mm, 37*mm], repeatRows=1)
        item_table.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor(DARK)),("TEXTCOLOR",(0,0),(-1,0),colors.white),
            ("FONTNAME",(0,0),(-1,0),"Helvetica-Bold"),("FONTSIZE",(0,0),(-1,-1),8),
            ("GRID",(0,0),(-1,-1),0.4,colors.HexColor(GRID)),("VALIGN",(0,0),(-1,-1),"TOP"),
            ("ALIGN",(1,1),(-1,-1),"RIGHT"),("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,colors.HexColor(ZEBRA)]),
            ("LEFTPADDING",(0,0),(-1,-1),3*mm),("RIGHTPADDING",(0,0),(-1,-1),3*mm),("TOPPADDING",(0,0),(-1,-1),3*mm),("BOTTOMPADDING",(0,0),(-1,-1),3*mm)]))
        story.extend([item_table, Spacer(1, 3*mm)])
    else:
        description = re.sub(r"\n(?:[^\S\n]*\n)+", "\n", data.description)
        story.extend([
            Paragraph("Descripción", styles["accent"]),
            Paragraph(esc(description).replace("\n", "<br/>"), styles["body"]),
            Spacer(1, 8),
        ])
        receipt_rows = [[Paragraph("Presupuesto del pedido", styles["heading"]), ""]]
        details = data.print_details
        if details is not None:
            receipt_rows.extend(
                [Paragraph(esc(line.label), styles["body"]), _money(line.amount, data.currency)]
                for line in details.filament_lines
            )
            summary_row = len(receipt_rows)
            receipt_rows.extend([
                [Paragraph("Filamentos", styles["heading"]), _money(details.filament_total, data.currency)],
                [Paragraph("Costos Operativos", styles["heading"]), _money(details.operating_total, data.currency)],
                [Paragraph("Costos Post-procesado", styles["heading"]), _money(details.postproduction_total, data.currency)],
            ])
        grand_total = data.total
        if data.shipping_total is not None:
            receipt_rows.append([
                Paragraph("Total de envío", styles["body"]),
                _money(data.shipping_total, data.currency),
            ])
            grand_total += data.shipping_total
        total_row = len(receipt_rows)
        receipt_rows.append([
            Paragraph("TOTAL", styles["accent"]),
            Paragraph(_money(grand_total, data.currency), styles["receipt_total"]),
        ])
        receipt_style = [
            ("SPAN", (0, 0), (1, 0)),
            ("ALIGN", (1, 0), (1, -1), "RIGHT"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 2*mm),
            ("RIGHTPADDING", (0, 0), (-1, -1), 2*mm),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 5),
            ("TOPPADDING", (0, total_row), (-1, total_row), 6),
            ("BOTTOMPADDING", (0, total_row), (-1, total_row), 5),
            ("LINEABOVE", (0, total_row), (-1, total_row), 0.7, accent),
        ]
        if details is not None:
            receipt_style.append(("LINEABOVE", (0, summary_row), (-1, summary_row), 0.5, colors.HexColor(GRID)))
            if details.budget_notes:
                notes_row = len(receipt_rows)
                notes = esc(details.budget_notes).replace("\n", "<br/>")
                receipt_rows.append([
                    Paragraph(
                        f"<font color='{data.accent}'><b>Notas del presupuesto</b></font><br/>{notes}",
                        styles["body"],
                    ),
                    "",
                ])
                receipt_style.append(("SPAN", (0, notes_row), (1, notes_row)))
        story.extend([
            ReceiptTable(
                receipt_rows, colWidths=[126*mm, 48*mm],
                style=TableStyle(receipt_style), splitInRow=1,
            ),
            Spacer(1, 7),
        ])
    if data.category == "product" and data.extra_costs > 0:
        extra = Table([["Costos extra", _money(data.extra_costs, data.currency)]], colWidths=[137*mm,37*mm])
        extra.setStyle(TableStyle([("ALIGN",(1,0),(1,0),"RIGHT"),("TEXTCOLOR",(0,0),(-1,-1),colors.HexColor(MUTED)),("BOTTOMPADDING",(0,0),(-1,-1),3*mm)]))
        story.extend([extra, Spacer(1, 2*mm)])
    total_table = Table([[Paragraph("TOTAL", styles["accent"]), Paragraph(f"<font color='{data.accent}'><b>{_money(data.total, data.currency)}</b></font>", styles["heading"])]], colWidths=[137*mm,37*mm])
    total_table.setStyle(TableStyle([("ALIGN",(1,0),(1,0),"RIGHT"),("LINEABOVE",(0,0),(-1,0),0.7,accent),("TOPPADDING",(0,0),(-1,-1),3*mm)]))
    if data.category == "product":
        story.extend([total_table, Spacer(1, 5*mm)])
    if data.category == "print" and data.quote_notes:
        story.append(KeepTogether([
            Paragraph("Notas adicionales", styles["accent"]),
            Paragraph(esc(data.quote_notes).replace("\n", "<br/>"), styles["body"]),
            Spacer(1, 6),
        ]))
    if data.payment_agreement:
        payment_heading = ParagraphStyle("payment_heading", parent=styles["accent"], alignment=TA_CENTER)
        payment_body = ParagraphStyle("payment_body", parent=styles["body"], alignment=TA_CENTER)
        story.append(KeepTogether([
            Paragraph("Condiciones de pago", payment_heading),
            Paragraph(esc(data.payment_agreement).replace("\n", "<br/>"), payment_body),
            Spacer(1, 3*mm),
        ]))
    doc.build(story)
    return stream.getvalue()
