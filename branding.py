"""App logo embedded as base64 so it renders regardless of asset serving."""
import base64
from pathlib import Path

_ICON_PATH = Path(__file__).parent / "assets" / "icon.png"

try:
    LOGO_B64: str | None = base64.b64encode(_ICON_PATH.read_bytes()).decode()
except OSError:
    LOGO_B64 = None


def logo(size: int) -> "object":
    import flet as ft

    if LOGO_B64:
        return ft.Image(src_base64=LOGO_B64, width=size, height=size)
    return ft.Icon(ft.Icons.PLAY_CIRCLE, size=size)


def avatar(user: dict, radius: int, api=None) -> "object":
    """Round profile picture, or an initial when the user has none.

    `user["avatar"]` is a backend URL path (/images/<hash>); the bytes are
    fetched server-side through the api client and embedded base64.
    """
    import flet as ft

    b64 = api.image_b64(user.get("avatar")) if api else None
    if b64:
        d = radius * 2
        return ft.Container(
            content=ft.Image(src_base64=b64, width=d, height=d, fit=ft.ImageFit.COVER),
            width=d, height=d, border_radius=radius,
            clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
        )
    return ft.CircleAvatar(
        content=ft.Text((user.get("username") or "?")[:1].upper(),
                        size=max(12, int(radius * 0.75))),
        radius=radius,
    )
