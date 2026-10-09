from typing import Optional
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
) -> tuple[str, str]:
    """
    Render a branded email template.
    Returns (html_body, text_body).
    """
    base_url = get_base_url()
    logo_src = logo_url if logo_url else f'{base_url}/iso_black.svg'
    ink_light = brand_ink_light(brand_color)
    ink_dark = brand_ink_dark(brand_color)

    # HTML version
    html = f"""<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title}</title>
</head>
<body style="margin: 0; padding: 0; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif; background-color: #F3F4F6; line-height: 1.6;">
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width: 600px; margin: 0 auto; padding: 24px;">
        <tr>
            <td style="background-color: #FFFFFF; border-radius: 12px; overflow: hidden; box-shadow: 0 1px 3px rgba(0,0,0,0.1);">
                <!-- Header with brand color -->
                <table role="presentation" width="100%" cellpadding="0" cellspacing="0">
                    <tr>
                        <td style="background-color: {brand_color}; padding: 24px 32px;">
                            <table role="presentation" width="100%" cellpadding="0" cellspacing="0">
                                <tr>
                                    <td style="vertical-align: middle;">
                                        <img src="{logo_src}" alt="{business_name}" style="height: 32px; width: auto; display: block;" />
                                    </td>
                                </tr>
                            </table>
                        </td>
                    </tr>
                </table>

                <!-- Content -->
                <table role="presentation" width="100%" cellpadding="0" cellspacing="0">
                    <tr>
                        <td style="padding: 32px;">
                            <h1 style="margin: 0 0 16px; font-size: 22px; font-weight: 600; color: {ink_light};">{title}</h1>

                            <p style="margin: 0 0 24px; font-size: 15px; color: {ink_light};">Hola,</p>

                            <p style="margin: 0 0 8px; font-size: 15px; color: {ink_light};">{message}</p>

                            <table role="presentation" cellpadding="0" cellspacing="0" style="margin: 24px 0; background-color: #F9FAFB; border-radius: 8px; border-left: 4px solid {brand_color};">
                                <tr>
                                    <td style="padding: 16px 20px;">
                                        <p style="margin: 0 0 4px; font-size: 13px; font-weight: 600; color: {ink_light}; text-transform: uppercase; letter-spacing: 0.05em;">Pedido</p>
                                        <p style="margin: 0; font-family: 'SF Mono', 'Fira Code', 'Fira Mono', Menlo, Consolas, monospace; font-size: 15px; font-weight: 500; color: {ink_light};">{order_id}</p>
                                    </td>
                                </tr>
                            </table>

                            {f'<p style="margin: 24px 0 0; padding: 16px; background-color: {brand_color}15; border-radius: 8px; border: 1px solid {brand_color}40; font-size: 14px; color: {brand_color}; font-weight: 500;">{next_step}</p>' if next_step else ''}

                            <hr style="margin: 32px 0; border: none; border-top: 1px solid #E5E7EB;" />

                            <p style="margin: 0; font-size: 13px; color: #6B7280;">{footer_text or f'— {business_name}'}</p>
                        </td>
                    </tr>
                </table>

                <!-- Footer -->
                <table role="presentation" width="100%" cellpadding="0" cellspacing="0">
                    <tr>
                        <td style="background-color: #F9FAFB; padding: 20px 32px; border-top: 1px solid #E5E7EB;">
                            <p style="margin: 0; font-size: 12px; color: #9CA3AF; text-align: center;">Este es un mensaje automático, por favor no responda a este correo.</p>
                        </td>
                    </tr>
                </table>
            </td>
        </tr>
    </table>
</body>
</html>"""

    # Plain text version
    text = f"""{title}

Hola,

{message}

Pedido: {order_id}

{next_step or ''}

— {business_name}

---
Este es un mensaje automático, por favor no responda a este correo.
"""

    return html, text