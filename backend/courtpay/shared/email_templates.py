"""HTML email templates shared by every transactional sender.

Email is not the browser: no flexbox or grid, no external stylesheet, no web
font, and several clients strip ``<style>`` entirely. So the layout is built
from ``role="presentation"`` tables with inline styles, and the only ``<style>``
block is the dark-mode override that clients without it can safely ignore.

The palette is the app's own, flattened from the OKLCH tokens in
``frontend/app/globals.css`` to the hex values an email client understands:

    --background  #f2f5f8   --foreground      #0c121a
    --card        #ffffff   --muted-foreground #5d646f
    --border      #e3e8ee   --muted           #ebeff4
    --primary     #21bb6f   --primary-foreground #021709
    --signal-warning #e38f00

Sender modules own their copy; this module owns the chrome so the password
reset, the verification code and the notification digest all arrive looking
like the same product.
"""

from __future__ import annotations

import html
from dataclasses import dataclass
from email.message import EmailMessage
from pathlib import Path

CANVAS = "#f2f5f8"
CARD = "#ffffff"
INK = "#0c121a"
MUTED = "#5d646f"
BORDER = "#e3e8ee"
SURFACE = "#ebeff4"
BRAND = "#21bb6f"
BRAND_INK = "#021709"
WARNING = "#e38f00"
LOGO_CID = "courtpay-logo"
LOGO_PATH = Path(__file__).with_name("logo-mark.png")

FONT_STACK = (
    "'Outfit', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, "
    "Helvetica, Arial, sans-serif"
)
MONO_STACK = (
    "'SFMono-Regular', ui-monospace, Menlo, Consolas, 'Liberation Mono', monospace"
)

# 560px is the width that survives Outlook's preview pane, Gmail's mobile
# view and a phone without a horizontal scroll.
CONTENT_WIDTH = 560

DARK_MODE_CSS = """
@media (prefers-color-scheme: dark) {
  .cp-canvas { background: #0f141c !important; }
  .cp-card { background: #161c26 !important; border-color: #26303d !important; }
  .cp-ink { color: #eef2f7 !important; }
  .cp-muted { color: #9aa5b3 !important; }
  .cp-surface { background: #1e2530 !important; }
  .cp-divider { border-color: #26303d !important; }
  .cp-link { color: #9aa5b3 !important; }
}
"""


@dataclass(frozen=True)
class EmailBody:
    """Both parts of a ``multipart/alternative`` message."""

    plain: str
    html: str


def escape(value: str) -> str:
    """Escape untrusted text for the HTML part."""
    return html.escape(value, quote=True)


def format_vnd(amount: int) -> str:
    return f"{amount:,} VND"


def paragraph(text: str) -> str:
    """A body paragraph. *text* is trusted HTML; escape before calling."""
    return (
        f'<p class="cp-ink" style="margin:0 0 14px;font-family:{FONT_STACK};'
        f'font-size:15px;line-height:1.65;color:{INK}">{text}</p>'
    )


def muted(text: str) -> str:
    return (
        f'<p class="cp-muted" style="margin:0 0 14px;font-family:{FONT_STACK};'
        f'font-size:13px;line-height:1.6;color:{MUTED}">{text}</p>'
    )


def code_block(code: str, *, note: str | None = None) -> str:
    """The verification code, set large and spaced so it reads off a phone."""
    note_row = ""
    if note:
        note_row = (
            f'<p class="cp-muted" style="margin:10px 0 0;font-family:{FONT_STACK};'
            f'font-size:12px;line-height:1.5;color:{MUTED};text-align:center">'
            f"{note}</p>"
        )
    return (
        f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" '
        f'border="0" style="margin:4px 0 20px"><tr>'
        f'<td class="cp-surface" bgcolor="{SURFACE}" align="center" style="background:{SURFACE};'
        f'border-radius:10px;padding:18px 12px">'
        f'<span style="font-family:{MONO_STACK};font-size:30px;font-weight:600;'
        f'letter-spacing:8px;color:{INK}" class="cp-ink">{escape(code)}</span>'
        f"{note_row}</td></tr></table>"
    )


def amount_block(label: str, amount: int) -> str:
    """A single figure with its label — the email's stat tile."""
    return (
        f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" '
        f'border="0" style="margin:0 0 16px"><tr>'
        f'<td class="cp-surface" bgcolor="{SURFACE}" style="background:{SURFACE};border-radius:10px;'
        f'padding:14px 16px">'
        f'<span class="cp-muted" style="display:block;font-family:{FONT_STACK};'
        f'font-size:12px;line-height:1.6;color:{MUTED}">{escape(label)}</span>'
        f'<span class="cp-ink" style="display:block;font-family:{FONT_STACK};'
        f"font-size:22px;font-weight:600;line-height:1.3;color:{INK};"
        f'font-variant-numeric:tabular-nums">{format_vnd(amount)}</span>'
        f"</td></tr></table>"
    )


def detail_rows(rows: list[tuple[str, str]]) -> str:
    """Label/value pairs (bank details) as a bordered table, not a paragraph."""
    if not rows:
        return ""
    body = "".join(
        f"<tr>"
        f'<td class="cp-muted" style="padding:7px 12px 7px 0;font-family:{FONT_STACK};'
        f"font-size:12px;line-height:1.5;color:{MUTED};white-space:nowrap;"
        f'vertical-align:top">{escape(label)}</td>'
        f'<td class="cp-ink" style="padding:7px 0;font-family:{FONT_STACK};'
        f'font-size:13px;line-height:1.5;color:{INK};word-break:break-word">{escape(value)}</td>'
        f"</tr>"
        for label, value in rows
    )
    return (
        f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" '
        f'border="0" class="cp-divider" style="margin:0 0 18px;'
        f'border-top:1px solid {BORDER};border-bottom:1px solid {BORDER}"><tr><td>'
        f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" '
        f'border="0">{body}</table>'
        f"</td></tr></table>"
    )


def cta(href: str, label: str) -> str:
    """The one primary action. Emerald with dark ink, as in the app."""
    return (
        f'<table role="presentation" cellpadding="0" cellspacing="0" border="0" '
        f'align="center" style="margin:4px auto 18px"><tr>'
        f'<td align="center" bgcolor="{BRAND}" style="background:{BRAND};border-radius:10px">'
        f'<a href="{escape(href)}" target="_blank" rel="noopener noreferrer" '
        f'style="display:inline-block;padding:12px 22px;font-family:{FONT_STACK};'
        f"font-size:14px;font-weight:600;line-height:1;color:{BRAND_INK};"
        f'text-decoration:none;border-radius:10px">{escape(label)}</a>'
        f"</td></tr></table>"
    )


def note_box(paragraphs: list[str]) -> str:
    """A tinted callout for the sentence that explains what an email is *not*.

    *paragraphs* are trusted HTML; escape before calling. Plain paragraphs
    read as body copy, while a decision email has to say out loud "this is a
    confirmation, not a settlement request".
    """
    if not paragraphs:
        return ""
    note_style = (
        f"margin:0 0 8px;font-family:{FONT_STACK};font-size:13px;"
        f"line-height:1.6;color:{INK}"
    )
    body = "".join(
        f'<p class="cp-ink" style="{note_style}">{text}</p>' for text in paragraphs
    )
    return (
        f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" '
        f'border="0" class="cp-surface" bgcolor="{SURFACE}" style="margin:0 0 18px;'
        f'background:{SURFACE};border-left:3px solid {WARNING};border-radius:8px">'
        f'<tr><td style="padding:12px 14px">{body}</td></tr></table>'
    )


def cta_variant(href: str, label: str, variant: str = "primary") -> str:
    """A secondary or destructive action beside the primary one."""
    background = "#b91c1c" if variant == "destructive" else BRAND
    ink = "#ffffff" if variant == "destructive" else BRAND_INK
    return (
        f'<table role="presentation" cellpadding="0" cellspacing="0" border="0" '
        f'style="margin:0 6px 8px;display:inline-block"><tr>'
        f'<td align="center" bgcolor="{background}" style="background:{background};'
        f'border-radius:10px">'
        f'<a href="{escape(href)}" target="_blank" rel="noopener noreferrer" '
        f'style="display:inline-block;padding:12px 22px;font-family:{FONT_STACK};'
        f"font-size:14px;font-weight:600;line-height:1;color:{ink};"
        f'text-decoration:none;border-radius:10px">{escape(label)}</a>'
        f"</td></tr></table>"
    )


def fallback_link(href: str) -> str:
    """The same URL as text, for clients that refuse to open the button."""
    return (
        f'<p class="cp-muted" style="margin:0 0 4px;font-family:{FONT_STACK};'
        f'font-size:12px;line-height:1.6;color:{MUTED}">'
        f'<a href="{escape(href)}" target="_blank" rel="noopener noreferrer" '
        f'class="cp-link" style="color:{MUTED};text-decoration:underline;'
        f'word-break:break-all">'
        f"{escape(href)}</a></p>"
    )


def qr_image(src: str, caption: str) -> str:
    """A payment QR, centred with a caption.

    *src* is ``cid:…`` for an inline part: remote images are blocked by
    default in most clients, while a related part travels with the message.
    """
    return (
        f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" '
        f'border="0" style="margin:2px 0 16px"><tr><td align="center">'
        f'<img src="{escape(src)}" alt="Mã QR thanh toán" width="220" height="220" '
        f'style="display:block;width:220px;height:220px;border:1px solid {BORDER};'
        f'border-radius:10px;background:#ffffff;padding:8px">'
        f'<p class="cp-muted" style="margin:8px 0 0;font-family:{FONT_STACK};'
        f'font-size:12px;line-height:1.5;color:{MUTED}">{escape(caption)}</p>'
        f"</td></tr></table>"
    )


def action_guide(rows: list[tuple[str, str]]) -> str:
    """Label/effect rows shown above the decision buttons."""
    if not rows:
        return ""
    body = "".join(
        f'<p class="cp-muted" style="margin:0 0 6px;font-family:{FONT_STACK};'
        f'font-size:13px;line-height:1.55;color:{MUTED}">'
        f'<strong class="cp-ink" style="font-weight:600;color:{INK}">'
        f"{escape(label)}</strong> — {escape(description)}</p>"
        for label, description in rows
    )
    return f'<div style="margin:0 0 12px">{body}</div>'


def add_logo(message: EmailMessage) -> None:
    """Attach the CourtPay mark so the header renders without remote images."""
    if not LOGO_PATH.exists():
        return
    for part in message.walk():
        if part.get_content_type() != "text/html":
            continue
        part.add_related(
            LOGO_PATH.read_bytes(),
            maintype="image",
            subtype="png",
            cid=f"<{LOGO_CID}>",
            disposition="inline",
            filename="courtpay-logo.png",
        )
        return


def layout(
    *,
    preheader: str,
    tag: str,
    title: str,
    body_html: str,
    footer_note: str,
    logo_cid: str | None = None,
) -> str:
    """Wrap *body_html* in the CourtPay chrome.

    *preheader* is the snippet a client shows next to the subject; it is
    hidden in the body. *tag* is the small label in the header ("Security",
    "Thông báo"). *footer_note* is the reason-this-arrived line.
    """
    logo_ref = logo_cid or (LOGO_CID if LOGO_PATH.exists() else None)
    logo_cell = (
        f'<img src="cid:{logo_ref}" width="36" height="36" alt="CourtPay" '
        f'style="display:block;width:36px;height:36px;border:0;outline:none;text-decoration:none;">'
        if logo_ref
        else f'<div style="width:36px;height:36px;background:{BRAND};border-radius:9px;text-align:center;line-height:36px;font-family:{FONT_STACK};font-size:18px;font-weight:700;color:{BRAND_INK}">C</div>'
    )
    return f"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light dark">
<meta name="supported-color-schemes" content="light dark">
<title>{escape(title)}</title>
<style>{DARK_MODE_CSS}</style>
</head>
<body class="cp-canvas" style="margin:0;padding:0;width:100%;background:{CANVAS};">
<div style="display:none;font-size:1px;line-height:1px;max-height:0;max-width:0;opacity:0;overflow:hidden;color:{CANVAS}">{escape(preheader)}</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" class="cp-canvas" bgcolor="{CANVAS}" style="background:{CANVAS};">
<tr>
<td align="center" style="padding:32px 16px;">
<table role="presentation" width="{CONTENT_WIDTH}" cellpadding="0" cellspacing="0" border="0" style="width:100%;max-width:{CONTENT_WIDTH}px;">

<tr>
<td style="padding:0 4px 18px;">
<table role="presentation" cellpadding="0" cellspacing="0" border="0"><tr>
<td width="36" valign="middle">
{logo_cell}
</td>
<td valign="middle" style="padding-left:10px;font-family:{FONT_STACK};font-size:16px;font-weight:600;color:{INK}" class="cp-ink">CourtPay</td>
<td valign="middle" style="padding-left:12px;font-family:{FONT_STACK};font-size:12px;color:{MUTED}" class="cp-muted">{escape(tag)}</td>
</tr></table>
</td>
</tr>

<tr>
<td class="cp-card" bgcolor="{CARD}" style="background:{CARD};border:1px solid {BORDER};border-radius:12px;padding:28px 28px 14px;">
<h1 class="cp-ink" style="margin:0 0 10px;font-family:{FONT_STACK};font-size:20px;line-height:1.35;font-weight:600;color:{INK}">{escape(title)}</h1>
{body_html}
</td>
</tr>

<tr>
<td class="cp-divider" style="padding:18px 4px 0;border-top:1px solid {BORDER};">
<p class="cp-muted" style="margin:14px 0 6px;font-family:{FONT_STACK};font-size:12px;line-height:1.6;color:{MUTED}">{escape(footer_note)}</p>
<p class="cp-muted" style="margin:0;font-family:{FONT_STACK};font-size:12px;line-height:1.6;color:{MUTED}">CourtPay</p>
</td>
</tr>

</table>
</td>
</tr>
</table>
</body>
</html>"""
