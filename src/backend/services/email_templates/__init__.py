from decimal import Decimal
from typing import Optional, List, Dict, Any
from backend.config import settings


def get_base_url() -> str:
    """Get the base URL for absolute asset links."""
    return getattr(settings, 'app_base_url', 'http://localhost:3000').rstrip('/')


def brand_ink_light(brand_color: str) -> str:
    """Compute brand ink for light backgrounds (WCAG AA 5.5:1 minimum)."""
    return _compute_ink(brand_color, toward_black=True)


def brand_ink_dark(brand_color: str) -> str:
    """Compute brand ink for dark backgrounds (WCAG AA 5.5:1 minimum)."""
    return _compute_ink(brand_color, toward_black=False)


def _compute_ink(hex_color: str, toward_black: bool) -> str:
    """Compute a legible ink color for the given brand color and backdrop."""
    try:
        h, s, v = _hex_to_hsv(hex_color)
    except Exception:
        return '#111827' if toward_black else '#F9FAFB'

    saturation = max(s, 45)
    backdrop = '#FFFFFF' if toward_black else '#23272E'
    bg_lum = _luminance(*_hex_to_rgb(backdrop))

    if toward_black:
        saturations = [saturation, saturation * 0.7, saturation * 0.45, saturation * 0.25, 0]
        values = [96, 92, 88, 82, 76, 68, 60, 52]
    else:
        saturations = [saturation, min(saturation + 20, 100), 100]
        values = [40, 34, 28, 22, 16, 10, 6]

    for sat in saturations:
        for val in values:
            candidate_hex = _hsv_to_hex(h, sat, val)
            cand_lum = _luminance(*_hex_to_rgb(candidate_hex))
            contrast = (max(cand_lum, bg_lum) + 0.05) / (min(cand_lum, bg_lum) + 0.05)
            if contrast >= 5.5:
                return candidate_hex

    return '#111827' if toward_black else '#F9FAFB'


def _hex_to_hsv(hex_color: str) -> tuple:
    """Convert hex to HSV (h: 0-360, s: 0-100, v: 0-100)."""
    hex_color = hex_color.lstrip('#')
    r, g, b = int(hex_color[0:2], 16), int(hex_color[2:4], 16), int(hex_color[4:6], 16)
    r, g, b = r / 255.0, g / 255.0, b / 255.0
    mx, mn = max(r, g, b), min(r, g, b)
    diff = mx - mn
    if diff == 0:
        h = 0
    elif mx == r:
        h = (60 * ((g - b) / diff) + 360) % 360
    elif mx == g:
        h = (60 * ((b - r) / diff) + 120) % 360
    else:
        h = (60 * ((r - g) / diff) + 240) % 360
    s = 0 if mx == 0 else (diff / mx) * 100
    v = mx * 100
    return h, s, v


def _hsv_to_hex(h: float, s: float, v: float) -> str:
    """Convert HSV to hex."""
    s, v = s / 100.0, v / 100.0
    c = v * s
    x = c * (1 - abs((h / 60) % 2 - 1))
    m = v - c
    if h < 60:
        r, g, b = c, x, 0
    elif h < 120:
        r, g, b = x, c, 0
    elif h < 180:
        r, g, b = 0, c, x
    elif h < 240:
        r, g, b = 0, x, c
    elif h < 300:
        r, g, b = x, 0, c
    else:
        r, g, b = c, 0, x
    r, g, b = int((r + m) * 255), int((g + m) * 255), int((b + m) * 255)
    return f'#{r:02X}{g:02X}{b:02X}'


def _hex_to_rgb(hex_color: str) -> tuple:
    hex_color = hex_color.lstrip('#')
    return int(hex_color[0:2], 16), int(hex_color[2:4], 16), int(hex_color[4:6], 16)


def _luminance(r: int, g: int, b: int) -> float:
    def channel(c: int) -> float:
        v = c / 255.0
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)


def format_currency(amount: float, currency: str) -> str:
    """Format amount with currency symbol."""
    symbols = {
        'ARS': '$', 'USD': 'US$', 'EUR': '€',
        'BRL': 'R$', 'GBP': '£', 'MXN': 'MX$'
    }
    symbol = symbols.get(currency, '$')
    formatted = f"{amount:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{symbol} {formatted}"


def work_type_display_name(work_type: str) -> str:
    """Convert internal work type to customer-facing display name."""
    mapping = {
        'impresion_3d': 'Impresión 3D',
        'diseno_3d': 'Diseño 3D',
        'product': 'Producto',
    }
    return mapping.get(work_type, work_type)


def render_email_template(
    *,
    brand_color: str,
    business_name: str,
    logo_url: Optional[str],
    title: str,
    order_id: str,
    message: str,
    next_step: Optional[str] = None,
    footer_text: Optional[str] = None,
    extra_content: Optional[str] = None,
    preheader: Optional[str] = None,
) -> tuple[str, str]:
    """
    Render a branded email template following email design best practices:
    - Single column, 600px max width
    - Clear header with logo/brand
    - Generous white space (24px+ padding)
    - Card-based sections with subtle borders
    - Consistent typography: 14-16px body, 20-24px headings
    - Line height 1.6 for readability
    - Strategic CTA placement
    - Professional footer with contact info
    Returns (html_body, text_body).
    """
    base_url = get_base_url()
    logo_src = logo_url if logo_url else f'{base_url}/iso_black.svg'
    ink_light = brand_ink_light(brand_color)
    ink_dark = brand_ink_dark(brand_color)

    # Preheader text for inbox preview (hidden in email body)
    preheader_text = preheader or f"{title} — Pedido {order_id}"
    preheader_html = f'<div style="display: none; max-height: 0; overflow: hidden; font-size: 1px; line-height: 1px; color: #FFFFFF;">{preheader_text}</div>'

    # HTML version — Mailmunch best practices: 600px container, single column, generous padding
    html = f"""<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <meta name="color-scheme" content="light">
    <meta name="supported-color-schemes" content="light">
    <title>{title}</title>
    <!--[if mso]>
    <noscript>
        <xml>
            <o:OfficeDocumentSettings>
                <o:PixelsPerInch>96</o:PixelsPerInch>
            </o:OfficeDocumentSettings>
        </xml>
    </noscript>
    <![endif]-->
</head>
<body style="margin: 0; padding: 0; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif; background-color: #F3F4F6; line-height: 1.6; -webkit-text-size-adjust: 100%;">
    {preheader_html}
    <!-- Main container: 600px max, centered, generous vertical padding -->
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width: 600px; margin: 0 auto; padding: 40px 16px;">
        <tr>
            <td style="background-color: #FFFFFF; border-radius: 12px; overflow: hidden; box-shadow: 0 2px 8px rgba(0,0,0,0.08);">
                
                <!-- HEADER: Brand identity with logo -->
                <table role="presentation" width="100%" cellpadding="0" cellspacing="0">
                    <tr>
                        <td style="background: linear-gradient(135deg, {brand_color}, {_brand_variant(brand_color)}); padding: 32px 40px;">
                            <table role="presentation" width="100%" cellpadding="0" cellspacing="0">
                                <tr>
                                    <td style="vertical-align: middle;">
                                        <img src="{logo_src}" alt="{business_name}" style="height: 40px; width: auto; display: block; max-width: 200px;" />
                                    </td>
                                </tr>
                            </table>
                        </td>
                    </tr>
                </table>

                <!-- CONTENT AREA: Generous padding, clean card-based sections -->
                <table role="presentation" width="100%" cellpadding="0" cellspacing="0">
                    <tr>
                        <td style="padding: 40px;">
                            
                            <!-- Title: Clear hierarchy, 24px, semibold -->
                            <h1 style="margin: 0 0 8px; font-size: 24px; font-weight: 600; color: {ink_light}; line-height: 1.3;">{title}</h1>
                            
                            <!-- Subtitle/Order ID card: Subtle background, monospace ID -->
                            <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin: 0 0 24px;">
                                <tr>
                                    <td style="background-color: #F9FAFB; border-radius: 8px; border-left: 4px solid {brand_color}; padding: 16px 20px;">
                                        <p style="margin: 0 0 4px; font-size: 12px; font-weight: 600; color: {ink_light}; text-transform: uppercase; letter-spacing: 0.08em;">Número de pedido</p>
                                        <p style="margin: 0; font-family: 'SF Mono', 'Fira Code', 'Fira Mono', Menlo, Consolas, monospace; font-size: 16px; font-weight: 500; color: {ink_light};">{order_id}</p>
                                    </td>
                                </tr>
                            </table>

                            <!-- Greeting and message: 16px body, good line height -->
                            <p style="margin: 0 0 16px; font-size: 16px; color: {ink_light}; line-height: 1.6;">Hola,</p>
                            <p style="margin: 0 0 24px; font-size: 16px; color: {ink_light}; line-height: 1.6;">{message}</p>

                            <!-- Next step CTA card: Prominent, brand-colored background -->
                            {_render_next_step_card(brand_color, next_step) if next_step else ''}

                            <!-- Extra content (budget breakdown, product cards, etc.) -->
                            {extra_content or ''}

                            <!-- Divider with generous spacing -->
                            <hr style="margin: 32px 0; border: none; border-top: 1px solid #E5E7EB;" />

                            <!-- Footer note -->
                            <p style="margin: 0; font-size: 14px; color: #6B7280; line-height: 1.5;">{footer_text or f'— {business_name}'}</p>
                            
                        </td>
                    </tr>
                </table>

                <!-- FOOTER: Contact info, unsubscribe, legal -->
                <table role="presentation" width="100%" cellpadding="0" cellspacing="0">
                    <tr>
                        <td style="background-color: #F9FAFB; padding: 24px 40px; border-top: 1px solid #E5E7EB;">
                            <table role="presentation" width="100%" cellpadding="0" cellspacing="0">
                                <tr>
                                    <td style="vertical-align: top; padding-right: 24px;">
                                        <p style="margin: 0 0 8px; font-size: 12px; font-weight: 600; color: #374151; text-transform: uppercase; letter-spacing: 0.05em;">{business_name}</p>
                                        <p style="margin: 0 0 4px; font-size: 12px; color: #6B7280; line-height: 1.5;">Este es un mensaje automático, por favor no responda a este correo.</p>
                                    </td>
                                    <td style="vertical-align: top; text-align: right;">
                                        <p style="margin: 0; font-size: 11px; color: #9CA3AF;">
                                            <a href="{base_url}/unsubscribe" style="color: #9CA3AF; text-decoration: underline;">Cancelar suscripción</a>
                                        </p>
                                    </td>
                                </tr>
                            </table>
                        </td>
                    </tr>
                </table>

            </td>
        </tr>
    </table>
</body>
</html>"""

    # Plain text version - clean, scannable
    text_parts = [title, "", "Hola,", "", message, "", f"Pedido: {order_id}"]
    if next_step:
        text_parts.extend(["", next_step])
    if extra_content:
        text_parts.append(_html_to_text(extra_content))
    text_parts.extend(["", f"— {business_name}", "", "---", "Este es un mensaje automático, por favor no responda a este correo."])

    return html, "\n".join(text_parts)


def _brand_variant(brand_color: str) -> str:
    """Generate a slightly darker variant for gradient."""
    try:
        h, s, v = _hex_to_hsv(brand_color)
        return _hsv_to_hex(h, min(s + 10, 100), max(v - 15, 20))
    except Exception:
        return brand_color


def _render_next_step_card(brand_color: str, next_step: str) -> str:
    """Render a prominent next-step CTA card."""
    return f"""
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin: 24px 0;">
        <tr>
            <td style="background-color: {brand_color}15; border: 1px solid {brand_color}40; border-radius: 10px; padding: 20px;">
                <p style="margin: 0; font-size: 15px; color: {brand_color}; font-weight: 500; line-height: 1.6;">{next_step}</p>
            </td>
        </tr>
    </table>
    """


def _html_to_text(html: str) -> str:
    """Convert simple HTML to plain text for fallback."""
    import re
    text = re.sub(r'<[^>]+>', '', html)
    text = re.sub(r'\s+', ' ', text)
    return text.strip()


def _compute_budget_totals(budget) -> dict:
    """Compute budget totals from raw budget data (same logic as BudgetCalculator)."""
    # Filament total
    if budget.manual_filament_cost is not None:
        filament_total = Decimal(str(budget.manual_filament_cost))
    else:
        filament_total = sum(
            Decimal(str(item.get("cost", 0)))
            for item in (budget.filament_items or [])
        )

    # Time in hours
    hours = int(budget.hours or 0)
    minutes = int(budget.minutes or 0)
    time_hours = Decimal(str(hours)) + Decimal(str(minutes)) / Decimal("60")

    # Machine parameters (use budget snapshot or defaults)
    power_watts = Decimal(str(budget.power_watts or 0))
    lifespan_hours = Decimal(str(budget.lifespan_hours or 1))
    spare_parts_cost = Decimal(str(budget.spare_parts_cost or 0))

    electricity_price_kwh = Decimal(str(budget.electricity_price_kwh or 0))
    error_margin_percent = Decimal(str(budget.error_margin_percent or 0))
    extra_costs = Decimal(str(budget.extra_costs or 0))

    assembly_cost = Decimal(str(budget.assembly_cost or 0))
    sanding_cost = Decimal(str(budget.sanding_cost or 0))
    painting_cost = Decimal(str(budget.painting_cost or 0))

    # Calculate costs
    electricity_cost = time_hours * (power_watts / Decimal("1000")) * electricity_price_kwh
    amortization_cost = time_hours * (spare_parts_cost / lifespan_hours) if lifespan_hours > 0 else Decimal("0")
    subtotal = filament_total + electricity_cost + amortization_cost
    subtotal_with_error = subtotal * (Decimal("1") + error_margin_percent / Decimal("100"))
    post_processing_total = assembly_cost + sanding_cost + painting_cost
    total_before_margin = subtotal_with_error + extra_costs + post_processing_total

    # Margin multiplier
    margin_multiplier = Decimal(str(budget.margin_multiplier or 1))
    if budget.manual_price is not None:
        final_price = Decimal(str(budget.manual_price))
    else:
        final_price = total_before_margin * margin_multiplier

    return {
        "filament_total": float(round(filament_total, 2)),
        "electricity_cost": float(round(electricity_cost, 2)),
        "amortization_cost": float(round(amortization_cost, 2)),
        "subtotal": float(round(subtotal, 2)),
        "subtotal_with_error": float(round(subtotal_with_error, 2)),
        "post_processing_total": float(round(post_processing_total, 2)),
        "total_before_margin": float(round(total_before_margin, 2)),
        "final_price": float(round(final_price, 2)),
        "assembly_cost": float(round(assembly_cost, 2)),
        "sanding_cost": float(round(sanding_cost, 2)),
        "painting_cost": float(round(painting_cost, 2)),
        "margin_multiplier": float(margin_multiplier),
        "error_margin_percent": float(error_margin_percent),
    }


def render_budget_breakdown_html(
    *,
    brand_color: str,
    ink_color: str,
    budget,
    currency: str,
    order_category: str,
) -> str:
    """Render budget breakdown table for customer email (totals only, no private details)."""
    totals = _compute_budget_totals(budget)

    filament_total = totals["filament_total"]
    electricity_cost = totals["electricity_cost"]
    amortization_cost = totals["amortization_cost"]
    subtotal = totals["subtotal"]
    subtotal_with_error = totals["subtotal_with_error"]
    post_processing_total = totals["post_processing_total"]
    total_before_margin = totals["total_before_margin"]
    final_price = totals["final_price"]
    assembly_cost = totals["assembly_cost"]
    sanding_cost = totals["sanding_cost"]
    painting_cost = totals["painting_cost"]
    margin_multiplier = totals["margin_multiplier"]
    error_margin_percent = totals["error_margin_percent"]

    rows = [
        ("Costo de filamento", format_currency(filament_total, currency)),
        ("Costo de electricidad", format_currency(electricity_cost, currency)),
        ("Costo de amortización", format_currency(amortization_cost, currency)),
        ("Subtotal", format_currency(subtotal, currency)),
        (f"Subtotal + margen de error ({error_margin_percent:.1f}%)", format_currency(subtotal_with_error, currency)),
    ]

    if post_processing_total > 0:
        pp_rows = [
            ("  ├─ Montaje", format_currency(assembly_cost, currency)),
            ("  ├─ Lijado", format_currency(sanding_cost, currency)),
            ("  ├─ Pintado", format_currency(painting_cost, currency)),
            ("<strong>Total post-procesado</strong>", f"<strong>{format_currency(post_processing_total, currency)}</strong>"),
        ]
        for label, value in pp_rows:
            rows.append((label, value))

    rows.extend([
        ("Total antes de margen", format_currency(total_before_margin, currency)),
        (f"<strong>Precio final</strong> ({margin_multiplier:.1f}x)", f"<strong>{format_currency(final_price, currency)}</strong>"),
    ])

    # Card-style breakdown table
    html_parts = [
        f"""
        <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin: 24px 0;">
            <tr>
                <td style="background-color: #F9FAFB; border: 1px solid {brand_color}30; border-radius: 10px; padding: 24px;">
                    <p style="margin: 0 0 20px; font-size: 16px; font-weight: 600; color: {ink_color};">Detalle del presupuesto</p>
                    <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="font-size: 15px; color: {ink_color}; line-height: 1.6;">
        """
    ]

    for i, (label, value) in enumerate(rows):
        is_bold = label.startswith("<strong>") or value.startswith("<strong>")
        clean_label = label.replace("<strong>", "").replace("</strong>", "")
        clean_value = value.replace("<strong>", "").replace("</strong>", "")
        font_weight = "600" if is_bold else "400"
        border = "border-top: 1px solid #E5E7EB;" if i > 0 else ""
        html_parts.append(f"""
                    <tr style="{border}">
                        <td style="padding: 12px 0; font-weight: {font_weight};">{clean_label}</td>
                        <td style="padding: 12px 0; font-weight: {font_weight}; text-align: right; font-family: 'SF Mono', 'Fira Code', monospace;">{clean_value}</td>
                    </tr>
        """)

    html_parts.append("""
                    </table>
                </td>
            </tr>
        </table>
        """)

    return "".join(html_parts)


def render_product_cards_html(
    *,
    brand_color: str,
    ink_color: str,
    line_items: List[Dict[str, Any]],
    currency: str,
) -> str:
    """Render product cards for product orders — clean card layout with images."""
    if not line_items:
        return ""

    grand_total = 0
    cards_html = []

    for item in line_items:
        qty = int(item.get("quantity", 1))
        unit_price = float(item.get("unit_price", 0))
        line_total = qty * unit_price
        grand_total += line_total

        name = item.get("name", "Producto")
        image_url = item.get("image_url")

        card_html = f"""
        <tr>
            <td style="padding: 20px 0;">
                <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background-color: #FFFFFF; border: 1px solid #E5E7EB; border-radius: 10px; overflow: hidden;">
                    <tr>
                        <td style="width: 96px; padding: 12px;">
                            {f'<img src="{image_url}" alt="{name}" style="width: 72px; height: 72px; object-fit: cover; border-radius: 8px; display: block;" />' if image_url else f'<div style="width: 72px; height: 72px; background-color: #F3F4F6; border-radius: 8px; display: flex; align-items: center; justify-content: center; color: #9CA3AF; font-size: 11px;">Sin imagen</div>'}
                        </td>
                        <td style="padding: 12px 16px; vertical-align: top;">
                            <p style="margin: 0 0 6px; font-size: 15px; font-weight: 600; color: {ink_color};">{name}</p>
                            <p style="margin: 0 0 4px; font-size: 13px; color: #6B7280;">Cantidad: {qty}</p>
                            <p style="margin: 0; font-size: 13px; color: #6B7280;">Precio unitario: {format_currency(unit_price, currency)}</p>
                        </td>
                        <td style="width: 140px; text-align: right; padding: 12px 16px; vertical-align: middle; font-family: 'SF Mono', 'Fira Code', monospace; font-size: 15px; font-weight: 500; color: {ink_color};">
                            {format_currency(line_total, currency)}
                        </td>
                    </tr>
                </table>
            </td>
        </tr>
        """
        cards_html.append(card_html)

    # Grand total row
    total_row = f"""
    <tr>
        <td style="padding: 24px 0 0;">
            <table role="presentation" width="100%" cellpadding="0" cellspacing="0">
                <tr>
                    <td style="font-size: 16px; font-weight: 600; color: {ink_color};">Total del pedido</td>
                    <td style="font-size: 20px; font-weight: 700; color: {brand_color}; text-align: right; font-family: 'SF Mono', 'Fira Code', monospace;">{format_currency(grand_total, currency)}</td>
                </tr>
            </table>
        </td>
    </tr>
    """

    return f"""
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin: 24px 0;">
        {''.join(cards_html)}
        {total_row}
    </table>
    """