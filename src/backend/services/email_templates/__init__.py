from typing import Optional, List, Dict, Any
from backend.config import settings

# Hallmark · genre: modern-minimal · tone: utilitarian · scope: email-template
# Locked token block — email clients cannot read CSS custom properties, so the
# design tokens live here as Python constants. Every colour and font in the
# rendered HTML must reference one of these names; no mid-render hex values.
CANVAS = '#F1F3F5'
PAPER = '#FFFFFF'
SNOW = '#F9FAFB'
LINE = '#D9DEE4'
RULE = '#E5E7EB'
INK = '#111827'
INK_2 = '#4A5058'
MUTED = '#6B7280'
FONT_SANS = "'Overpass', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif"
FONT_MONO = "'SF Mono', 'Fira Code', 'Fira Mono', Menlo, Consolas, monospace"
RADIUS = '8px'
RADIUS_SM = '6px'
RADIUS_CARD = '10px'
SHADOW = '0 1px 3px rgba(17, 24, 39, 0.08)'
BODY_SIZE = '16px'


def get_base_url() -> str:
    """Public base URL for links/images inside emails (FRONTEND_URL setting)."""
    return settings.frontend_url.rstrip('/')


def _absolute_asset_url(url: Optional[str], base_url: str) -> Optional[str]:
    """Email clients cannot resolve relative paths — make asset URLs absolute."""
    if not url:
        return None
    if url.startswith(("http://", "https://")):
        return url
    return f"{base_url}/{url.lstrip('/')}"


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
    Render a branded email following the locked email design system.

    Hallmark · genre: modern-minimal · tone: utilitarian · scope: email-template
    Structure: masthead (logo + wordmark) → 4px brand rule → title → hairline
    meta card (order ID) → message → neutral callout → extra content → footer
    strip. Single column, 600px max width, five type sizes (24/20/16/14/12),
    heading/body weight contrast 700/400, mono outlier for IDs and figures.

    Email clients cannot read CSS custom properties, so the token block at the
    top of this module is the single source of colour and type values.

    Returns (html_body, text_body).
    """
    base_url = get_base_url()
    logo_src = _absolute_asset_url(logo_url, base_url) or f"{base_url}/iso_black.svg"
    ink = brand_ink_light(brand_color)

    # Preheader text for inbox preview (hidden in email body, padded with
    # zero-width chars so clients don't pull body text into the preview line)
    preheader_text = preheader or f"{title} — Pedido {order_id}"
    preheader_html = (
        f'<div style="display: none; max-height: 0; overflow: hidden; font-size: 1px; '
        f'line-height: 1px; color: {PAPER};">{preheader_text}'
        '&nbsp;&zwnj;&nbsp;&zwnj;&nbsp;&zwnj;&nbsp;&zwnj;</div>'
    )

    # HTML version — 600px container, single column, token-driven inline styles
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
    <style>
        /* Hallmark · genre: modern-minimal · tone: utilitarian · scope: email-template · enrichment: none */
        /* Hallmark · pre-emit critique: P4 H5 E5 S4 R5 V5 · mono role: data (IDs, money, grams) */
        /* Tokens: CANVAS/PAPER/SNOW/LINE/RULE/INK/INK_2/MUTED + FONT_SANS/FONT_MONO (module constants). */
        a:hover {{ color: {INK} !important; }}
        @media only screen and (max-width: 620px) {{
            .shell {{ padding: 16px 8px !important; }}
            .head-pad, .body-pad, .foot-pad {{ padding-left: 20px !important; padding-right: 20px !important; }}
            .h1 {{ font-size: 21px !important; }}
            .head-wordmark {{ white-space: normal !important; }}
            .foot-cell {{ display: block !important; width: auto !important; text-align: left !important; white-space: normal !important; padding: 0 0 8px !important; }}
        }}
    </style>
</head>
<body style="margin: 0; padding: 0; font-family: {FONT_SANS}; background-color: {CANVAS}; color: {ink}; line-height: 1.6; -webkit-text-size-adjust: 100%; text-size-adjust: 100%;">
    {preheader_html}
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin: 0; padding: 0; width: 100%; background-color: {CANVAS};">
        <tr>
            <td class="shell" align="center" style="padding: 40px 16px;">
                <!--[if mso]>
                <table role="presentation" width="600" cellpadding="0" cellspacing="0" align="center"><tr><td>
                <![endif]-->
                <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width: 600px; margin: 0 auto; background-color: {PAPER}; border-radius: {RADIUS_CARD}; overflow: hidden; box-shadow: {SHADOW};">

                    <!-- MASTHEAD: logo + wordmark, then the one 4px brand rule -->
                    <tr>
                        <td class="head-pad" style="padding: 24px 40px 20px; background-color: {PAPER};">
                            <table role="presentation" width="100%" cellpadding="0" cellspacing="0">
                                <tr>
                                    <td style="vertical-align: middle;">
                                        <img src="{logo_src}" alt="{business_name}" style="height: 36px; width: auto; display: block; max-width: 200px;" />
                                    </td>
                                    <td class="head-wordmark" align="right" valign="middle" style="font-family: {FONT_SANS}; font-size: 14px; font-weight: 600; letter-spacing: -0.01em; color: {ink}; white-space: nowrap; padding-left: 16px;">{business_name}</td>
                                </tr>
                            </table>
                        </td>
                    </tr>
                    <tr>
                        <td style="background-color: {brand_color}; font-size: 0; line-height: 0; height: 4px; mso-line-height-rule: exactly; padding: 0;">&nbsp;</td>
                    </tr>

                    <!-- BODY: title → meta card → message → callout → extra content -->
                    <tr>
                        <td class="body-pad" style="padding: 36px 40px 40px; background-color: {PAPER};">

                            <h1 class="h1" style="margin: 0 0 20px; font-family: {FONT_SANS}; font-size: 24px; line-height: 1.25; font-weight: 700; letter-spacing: -0.02em; color: {ink}; overflow-wrap: anywhere; min-width: 0;">{title}</h1>

                            <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin: 0 0 24px; border: 1px solid {LINE}; border-radius: {RADIUS}; background-color: {SNOW}; overflow: hidden;">
                                <tr>
                                    <td style="padding: 16px 20px;">
                                        <p style="margin: 0 0 4px; font-family: {FONT_SANS}; font-size: 12px; font-weight: 600; letter-spacing: 0.08em; text-transform: uppercase; color: {MUTED};">Número de pedido</p>
                                        <p style="margin: 0; font-family: {FONT_MONO}; font-size: {BODY_SIZE}; font-weight: 500; color: {ink}; font-variant-numeric: tabular-nums;">{order_id}</p>
                                    </td>
                                </tr>
                            </table>

                            <p style="margin: 0 0 16px; font-family: {FONT_SANS}; font-size: {BODY_SIZE}; line-height: 1.6; color: {ink};">Hola,</p>
                            <p style="margin: 0; font-family: {FONT_SANS}; font-size: {BODY_SIZE}; line-height: 1.6; color: {ink};">{message}</p>

                            {render_callout_html(next_step, ink) if next_step else ''}

                            {extra_content or ''}

                            <hr style="margin: 32px 0 24px; border: none; border-top: 1px solid {RULE};" />

                            <p style="margin: 0; font-family: {FONT_SANS}; font-size: 14px; line-height: 1.5; color: {MUTED};">{footer_text or f'— {business_name}'}</p>

                        </td>
                    </tr>

                    <!-- FOOTER: wordmark, auto-message, unsubscribe -->
                    <tr>
                        <td class="foot-pad" style="padding: 20px 40px; background-color: {SNOW}; border-top: 1px solid {RULE};">
                            <table role="presentation" width="100%" cellpadding="0" cellspacing="0">
                                <tr>
                                    <td class="foot-cell" style="vertical-align: top; padding-right: 20px;">
                                        <p style="margin: 0 0 4px; font-family: {FONT_SANS}; font-size: 14px; font-weight: 600; letter-spacing: -0.01em; color: {INK_2};">{business_name}</p>
                                        <p style="margin: 0; font-family: {FONT_SANS}; font-size: 12px; line-height: 1.5; color: {MUTED};">Este es un mensaje automático, por favor no responda a este correo.</p>
                                    </td>
                                    <td class="foot-cell" align="right" valign="top" style="width: 1%; white-space: nowrap; padding-left: 20px;">
                                        <p style="margin: 0; font-family: {FONT_SANS}; font-size: 12px; line-height: 1.5;">
                                            <a href="{base_url}/unsubscribe" style="color: {INK_2}; text-decoration: underline;">Cancelar suscripción</a>
                                        </p>
                                    </td>
                                </tr>
                            </table>
                        </td>
                    </tr>

                </table>
                <!--[if mso]>
                </td></tr></table>
                <![endif]-->
            </td>
        </tr>
    </table>
</body>
</html>"""

    # Plain text version - clean, scannable
    text_parts = [title, "", "Hola,", "", _html_to_text(message), "", f"Pedido: {order_id}"]
    if next_step:
        text_parts.extend(["", next_step])
    if extra_content:
        text_parts.append(_html_to_text(extra_content))
    text_parts.extend([
        "",
        footer_text or f"— {business_name}",
        "",
        "---",
        "Este es un mensaje automático, por favor no responda a este correo.",
        f"Cancelar suscripción: {base_url}/unsubscribe",
    ])

    return html, "\n".join(text_parts)


def render_callout_html(text: str, ink_color: str = INK) -> str:
    """Neutral callout block — hairline border on all sides, no brand flood."""
    return f"""
        <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin: 24px 0 0; border: 1px solid {LINE}; border-radius: {RADIUS}; background-color: {SNOW}; overflow: hidden;">
            <tr>
                <td style="padding: 20px; font-family: {FONT_SANS}; font-size: {BODY_SIZE}; line-height: 1.6; color: {ink_color};">{text}</td>
            </tr>
        </table>
    """


def _html_to_text(html: str) -> str:
    """Convert simple HTML to plain text for fallback."""
    import re
    text = re.sub(r'<br\s*/?>', ' ', html)
    text = re.sub(r'<[^>]+>', '', text)
    text = re.sub(r'\s+', ' ', text)
    return text.strip()


def render_otp_email_template(
    *,
    code: str,
    brand_color: str = "#E66B2E",
    business_name: str = "Flayer",
    logo_url: Optional[str] = None,
) -> tuple[str, str]:
    """
    Render a branded one-time verification code email following the Hallmark email design system.

    Structure: masthead (logo + wordmark) → 4px brand rule → title → greeting & explanation
    → centered OTP code card (tabular mono, 36px, letter-spacing) with 10-minute validity
    → neutral security callout → footer strip. Single column, 600px max width.

    Returns (html_body, text_body).
    """
    base_url = get_base_url()
    logo_src = _absolute_asset_url(logo_url, base_url) or f"{base_url}/iso_black.svg"
    ink = brand_ink_light(brand_color)

    title = "Tu código de verificación"
    preheader_text = f"Tu código de verificación de {business_name} es {code}"
    preheader_html = (
        f'<div style="display: none; max-height: 0; overflow: hidden; font-size: 1px; '
        f'line-height: 1px; color: {PAPER};">{preheader_text}'
        '&nbsp;&zwnj;&nbsp;&zwnj;&nbsp;&zwnj;&nbsp;&zwnj;</div>'
    )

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
    <style>
        /* Hallmark · genre: modern-minimal · tone: utilitarian · scope: email-template · enrichment: none */
        a:hover {{ color: {INK} !important; }}
        @media only screen and (max-width: 620px) {{
            .shell {{ padding: 16px 8px !important; }}
            .head-pad, .body-pad, .foot-pad {{ padding-left: 20px !important; padding-right: 20px !important; }}
            .h1 {{ font-size: 21px !important; }}
            .head-wordmark {{ white-space: normal !important; }}
            .otp-digits {{ font-size: 30px !important; letter-spacing: 0.25em !important; padding-left: 0.25em !important; }}
            .foot-cell {{ display: block !important; width: auto !important; text-align: left !important; white-space: normal !important; padding: 0 0 8px !important; }}
        }}
    </style>
</head>
<body style="margin: 0; padding: 0; font-family: {FONT_SANS}; background-color: {CANVAS}; color: {ink}; line-height: 1.6; -webkit-text-size-adjust: 100%; text-size-adjust: 100%;">
    {preheader_html}
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin: 0; padding: 0; width: 100%; background-color: {CANVAS};">
        <tr>
            <td class="shell" align="center" style="padding: 40px 16px;">
                <!--[if mso]>
                <table role="presentation" width="600" cellpadding="0" cellspacing="0" align="center"><tr><td>
                <![endif]-->
                <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width: 600px; margin: 0 auto; background-color: {PAPER}; border-radius: {RADIUS_CARD}; overflow: hidden; box-shadow: {SHADOW};">

                    <!-- MASTHEAD: logo + wordmark, then the 4px brand rule -->
                    <tr>
                        <td class="head-pad" style="padding: 24px 40px 20px; background-color: {PAPER};">
                            <table role="presentation" width="100%" cellpadding="0" cellspacing="0">
                                <tr>
                                    <td style="vertical-align: middle;">
                                        <img src="{logo_src}" alt="{business_name}" style="height: 36px; width: auto; display: block; max-width: 200px;" />
                                    </td>
                                    <td class="head-wordmark" align="right" valign="middle" style="font-family: {FONT_SANS}; font-size: 14px; font-weight: 600; letter-spacing: -0.01em; color: {ink}; white-space: nowrap; padding-left: 16px;">{business_name}</td>
                                </tr>
                            </table>
                        </td>
                    </tr>
                    <tr>
                        <td style="background-color: {brand_color}; font-size: 0; line-height: 0; height: 4px; mso-line-height-rule: exactly; padding: 0;">&nbsp;</td>
                    </tr>

                    <!-- BODY: title → message → OTP code box → security callout -->
                    <tr>
                        <td class="body-pad" style="padding: 36px 40px 40px; background-color: {PAPER};">

                            <h1 class="h1" style="margin: 0 0 20px; font-family: {FONT_SANS}; font-size: 24px; line-height: 1.25; font-weight: 700; letter-spacing: -0.02em; color: {ink}; overflow-wrap: anywhere; min-width: 0;">{title}</h1>

                            <p style="margin: 0 0 12px; font-family: {FONT_SANS}; font-size: {BODY_SIZE}; line-height: 1.6; color: {ink};">Hola,</p>
                            <p style="margin: 0 0 24px; font-family: {FONT_SANS}; font-size: {BODY_SIZE}; line-height: 1.6; color: {ink};">Ingresá el siguiente código de 6 dígitos para continuar:</p>

                            <!-- OTP CODE CARD -->
                            <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin: 0 0 24px; border: 1px solid {LINE}; border-radius: {RADIUS}; background-color: {SNOW}; text-align: center;">
                                <tr>
                                    <td align="center" style="padding: 28px 20px;">
                                        <p style="margin: 0 0 10px; font-family: {FONT_SANS}; font-size: 11px; font-weight: 700; letter-spacing: 0.12em; text-transform: uppercase; color: {MUTED};">Código de verificación</p>
                                        <div class="otp-digits" style="font-family: {FONT_MONO}; font-size: 36px; font-weight: 700; letter-spacing: 0.35em; color: {ink}; padding-left: 0.35em; line-height: 1.2; font-variant-numeric: tabular-nums;">{code}</div>
                                        <p style="margin: 14px 0 0; font-family: {FONT_SANS}; font-size: 13px; color: {MUTED};">Válido por <strong>10 minutos</strong></p>
                                    </td>
                                </tr>
                            </table>

                            {render_callout_html("Si no solicitaste este código, podés ignorar este correo de forma segura. Por tu seguridad, nunca compartas este código con nadie.", ink)}

                            <hr style="margin: 32px 0 24px; border: none; border-top: 1px solid {RULE};" />

                            <p style="margin: 0; font-family: {FONT_SANS}; font-size: 14px; line-height: 1.5; color: {MUTED};">— Equipo {business_name}</p>

                        </td>
                    </tr>

                    <!-- FOOTER: wordmark + security disclaimer -->
                    <tr>
                        <td class="foot-pad" style="padding: 20px 40px; background-color: {SNOW}; border-top: 1px solid {RULE};">
                            <table role="presentation" width="100%" cellpadding="0" cellspacing="0">
                                <tr>
                                    <td class="foot-cell" style="vertical-align: top;">
                                        <p style="margin: 0 0 4px; font-family: {FONT_SANS}; font-size: 14px; font-weight: 600; letter-spacing: -0.01em; color: {INK_2};">{business_name}</p>
                                        <p style="margin: 0; font-family: {FONT_SANS}; font-size: 12px; line-height: 1.5; color: {MUTED};">Este es un mensaje automático de seguridad, por favor no responda a este correo.</p>
                                    </td>
                                </tr>
                            </table>
                        </td>
                    </tr>

                </table>
                <!--[if mso]>
                </td></tr></table>
                <![endif]-->
            </td>
        </tr>
    </table>
</body>
</html>"""

    # Plain-text version
    text_parts = [
        title,
        "",
        "Hola,",
        "",
        "Ingresá el siguiente código de 6 dígitos para continuar:",
        "",
        f"Tu código de verificación es: {code}",
        "",
        "Este código expira en 10 minutos.",
        "",
        "Si no solicitaste este código, podés ignorar este correo de forma segura. Por tu seguridad, nunca compartas este código con nadie.",
        "",
        f"— Equipo {business_name}",
        "",
        "---",
        "Este es un mensaje automático de seguridad, por favor no responda a este correo.",
    ]

    return html, "\n".join(text_parts)


def render_budget_breakdown_html(
    *,
    brand_color: str,
    ink_color: str,
    budget,
    breakdown: dict,
    currency: str,
    order_category: str,
) -> str:
    """
    Render budget breakdown table for customer email.

    Rows are derived from the canonical breakdown (same calculator as the
    dashboard) so both views always show identical numbers: filament, a single
    "Costos Fijos" line (electricity + amortization + error margin), the printed
    piece total, extras, the subtotal, and the TOTAL (final price). Never
    renders how the total was derived: no margin multiplier, margin type, or
    margin annotation.
    """
    filament_total = round(float(breakdown["filament_total"]), 2)
    piece_total = round(float(breakdown["subtotal_with_error"]), 2)
    fixed_costs = round(piece_total - filament_total, 2)
    extra_costs_total = round(
        float(budget.extra_costs) + float(breakdown["post_processing_total"]), 2
    )
    subtotal = round(float(breakdown["total_before_margin"]), 2)
    final_price = round(float(breakdown["final_price"]), 2)

    raw_items = budget.filament_items or []
    total_grams = sum(
        float(item.get("grams", 0)) for item in (raw_items if isinstance(raw_items, list) else [])
    )
    if total_grams <= 0 and budget.manual_grams is not None:
        total_grams = float(budget.manual_grams)
    filament_label = "Filamento" if total_grams <= 0 else f"Filamento ({total_grams:.0f} g)"

    # (label, value, emphasis): 'section' = running total of the printed piece,
    # 'total' = the TOTAL (final price — the one 2px brand rule in this card)
    rows = [
        (filament_label, format_currency(filament_total, currency), None),
        ("Costos Fijos", format_currency(fixed_costs, currency), None),
        ("Precio de la pieza impresa", format_currency(piece_total, currency), "section"),
        ("Costos extra", format_currency(extra_costs_total, currency), None),
        ("Subtotal", format_currency(subtotal, currency), None),
        ("TOTAL", format_currency(final_price, currency), "total"),
    ]

    # Hairline card, mono tabular figures, 2px brand rule marks the TOTAL
    html_parts = [
        f"""
        <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin: 24px 0 0; border: 1px solid {LINE}; border-radius: {RADIUS}; background-color: {SNOW}; overflow: hidden;">
            <tr>
                <td style="padding: 24px;">
                    <p style="margin: 0 0 16px; font-family: {FONT_SANS}; font-size: {BODY_SIZE}; font-weight: 700; color: {ink_color};">Detalle del presupuesto</p>
                    <table role="presentation" width="100%" cellpadding="0" cellspacing="0">
        """
    ]

    for i, (label, value, emphasis) in enumerate(rows):
        if emphasis == "total":
            border = f"border-top: 2px solid {brand_color};"
            font_weight = "700"
        elif emphasis == "section":
            border = f"border-top: 1px solid {RULE};" if i > 0 else ""
            font_weight = "600"
        elif i > 0:
            border = f"border-top: 1px solid {RULE};"
            font_weight = "400"
        else:
            border = ""
            font_weight = "400"
        html_parts.append(f"""
                    <tr style="{border}">
                        <td style="padding: 12px 0; font-family: {FONT_SANS}; font-size: {BODY_SIZE}; font-weight: {font_weight}; line-height: 1.5; color: {ink_color};">{label}</td>
                        <td style="padding: 12px 0; font-family: {FONT_MONO}; font-size: {BODY_SIZE}; font-weight: {font_weight}; line-height: 1.5; text-align: right; font-variant-numeric: tabular-nums; color: {ink_color};">{value}</td>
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
        image_url = _absolute_asset_url(item.get("image_url"), get_base_url())

        card_html = f"""
        <tr>
            <td colspan="2" style="padding: 8px 0;">
                <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background-color: {PAPER}; border: 1px solid {LINE}; border-radius: {RADIUS}; overflow: hidden;">
                    <tr>
                        <td style="width: 96px; padding: 12px;">
                            {f'<img src="{image_url}" alt="{name}" style="width: 72px; height: 72px; object-fit: cover; border-radius: {RADIUS_SM}; display: block;" />' if image_url else f'<div style="width: 72px; height: 72px; background-color: {CANVAS}; border-radius: {RADIUS_SM}; line-height: 72px; text-align: center; font-family: {FONT_SANS}; font-size: 12px; color: {INK_2};">Sin imagen</div>'}
                        </td>
                        <td style="padding: 12px 16px; vertical-align: top;">
                            <p style="margin: 0 0 8px; font-family: {FONT_SANS}; font-size: {BODY_SIZE}; font-weight: 600; line-height: 1.4; color: {ink_color};">{name}</p>
                            <p style="margin: 0 0 4px; font-family: {FONT_SANS}; font-size: 14px; line-height: 1.5; color: {MUTED};">Cantidad: {qty}</p>
                            <p style="margin: 0; font-family: {FONT_SANS}; font-size: 14px; line-height: 1.5; color: {MUTED};">Precio unitario: {format_currency(unit_price, currency)}</p>
                        </td>
                        <td width="150" align="right" style="text-align: right; padding: 12px 16px; vertical-align: middle; font-family: {FONT_MONO}; font-size: {BODY_SIZE}; font-weight: 500; font-variant-numeric: tabular-nums; color: {ink_color};">
                            {format_currency(line_total, currency)}
                        </td>
                    </tr>
                </table>
            </td>
        </tr>
        """
        cards_html.append(card_html)

    # Grand total row — 2px brand rule marks the total, mono tabular figure
    total_row = f"""
    <tr>
        <td style="border-top: 2px solid {brand_color}; padding: 16px 0 0; font-family: {FONT_SANS}; font-size: {BODY_SIZE}; font-weight: 600; color: {ink_color};">Total del pedido</td>
        <td align="right" style="border-top: 2px solid {brand_color}; padding: 16px 0 0; font-family: {FONT_MONO}; font-size: 20px; font-weight: 700; font-variant-numeric: tabular-nums; text-align: right; color: {ink_color};">{format_currency(grand_total, currency)}</td>
    </tr>
    """

    return f"""
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin: 24px 0 0;">
        {''.join(cards_html)}
        {total_row}
    </table>
    """
