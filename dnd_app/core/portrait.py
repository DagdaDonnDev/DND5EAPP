"""A character's portrait, for both apps: the round picture beside the
class cards (desktop's sheet header, the top of Android's sheet pages)
and on the start screen.

What it shows, in order:
  1. the player's own picture, if they chose one;
  2. otherwise their first class's emblem (data/icon_data.CLASS_EMBLEMS)
     on a disc in that class's colour;
  3. otherwise (no class yet, or a homebrew one) their initials.

The picture is kept inside the character file as char["portrait"]:
    {"image": base64 JPEG (or PNG, if it has see-through parts),
     "x": 0..1, "y": 0..1, "zoom": 1..4}
shrunk to MAX_SIDE pixels on its longest side, so it travels with the
character to the other app and stays small (a few dozen KB). x and y are
where the circle's centre sits on the picture, as fractions of its width
and height; zoom 1 is the largest circle that fits.
"""
import base64

from dnd_app.data.class_colors import class_color, needs_outline
from dnd_app.data.icon_data import CLASS_EMBLEMS

MAX_SIDE = 640
MAX_ZOOM = 4.0
EMBLEM_SCALE = 0.56     # how much of the disc the emblem fills


# ── What to show (plain data, no Qt) ─────────────────────────────────────
def first_class(char: dict) -> str:
    """The class the character started with -- its emblem is theirs."""
    for c in char.get("classes") or []:
        if isinstance(c, dict) and c.get("class"):
            return c["class"]
    return ""


def emblem(char: dict) -> str:
    """The icon name of the character's class emblem ("" for none)."""
    return CLASS_EMBLEMS.get(first_class(char), ("",))[0]


def initials(name: str) -> str:
    """"Vessa Thornwood" -> "VT"; one word -> its first letter."""
    words = [w for w in (name or "").replace("-", " ").split() if w[:1].isalpha()]
    if not words:
        return "?"
    if len(words) == 1:
        return words[0][0].upper()
    return (words[0][0] + words[-1][0]).upper()


def has_picture(char: dict) -> bool:
    p = char.get("portrait")
    return isinstance(p, dict) and bool(p.get("image"))


def crop(char: dict) -> tuple:
    """(x, y, zoom) of the picture's circle, kept in range."""
    p = char.get("portrait") or {}
    def num(key, default, lo, hi):
        try:
            return max(lo, min(hi, float(p.get(key, default))))
        except (TypeError, ValueError):
            return default
    return num("x", 0.5, 0.0, 1.0), num("y", 0.5, 0.0, 1.0), num("zoom", 1.0, 1.0, MAX_ZOOM)


def set_crop(char: dict, x: float, y: float, zoom: float) -> None:
    if has_picture(char):
        char["portrait"].update(x=round(max(0.0, min(1.0, x)), 4), y=round(max(0.0, min(1.0, y)), 4),
                                zoom=round(max(1.0, min(MAX_ZOOM, zoom)), 3))


def clear_picture(char: dict) -> None:
    """Back to the class emblem."""
    char.pop("portrait", None)


def circle_rect(width: int, height: int, x: float, y: float, zoom: float) -> tuple:
    """The square (left, top, side) on a width x height picture that the
    circle covers: side is the short edge / zoom, centred on (x, y) as far
    as the picture allows."""
    side = min(width, height) / max(1.0, zoom)
    left = min(max(x * width - side / 2, 0.0), width - side)
    top = min(max(y * height - side / 2, 0.0), height - side)
    return left, top, side


# ── Colours of the emblem disc ──────────────────────────────────────────
def _rgb(c: str):
    h = c.lstrip("#")[-6:]
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _mix(a: str, b: str, t: float) -> str:
    ra, rb = _rgb(a), _rgb(b)
    return "#" + "".join(f"{round(x * (1 - t) + y * t):02x}" for x, y in zip(ra, rb))


def _contrast(a: str, b: str) -> float:
    def lum(c):
        out = []
        for v in _rgb(c):
            v /= 255
            out.append(v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4)
        return 0.2126 * out[0] + 0.7152 * out[1] + 0.0722 * out[2]
    la, lb = lum(a), lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def disc_colours(class_name: str, surf: str, bg: str, border: str) -> tuple:
    """(fill, ring, ink) for a class's emblem disc on a theme: the disc is
    the surface tinted with the class colour, ringed in that colour (or
    the theme's border where the colour would vanish, as the class cards
    do), and the emblem is the class colour where it stands out on the
    disc, else white or the page colour, whichever reads better.
    Android's MPortrait.qml works this out the same way."""
    colour = class_color(class_name)
    fill = _mix(surf, colour, 0.30)
    ring = border if needs_outline(colour, surf) else colour
    if _contrast(colour, fill) >= 3:
        ink = colour
    else:
        ink = max(("#ffffff", bg), key=lambda c: _contrast(c, fill))
    return fill, ring, ink


# ── The picture (Qt: QtGui only, which both apps have) ──────────────────
def picture_from_bytes(data: bytes):
    """A picture file's bytes -> char["portrait"] (None if it isn't a
    picture Qt can read). Turned upright by its EXIF orientation, shrunk
    to MAX_SIDE and stored as JPEG, or PNG when it has see-through parts."""
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice, Qt
    from PySide6.QtGui import QImageReader
    buf = QBuffer()
    buf.setData(QByteArray(data))
    buf.open(QIODevice.ReadOnly)
    reader = QImageReader(buf)
    reader.setAutoTransform(True)
    img = reader.read()
    if img.isNull():
        return None
    if max(img.width(), img.height()) > MAX_SIDE:
        img = img.scaled(MAX_SIDE, MAX_SIDE, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    alpha = img.hasAlphaChannel()
    out = QBuffer()
    out.open(QIODevice.WriteOnly)
    img.save(out, "PNG" if alpha else "JPEG", -1 if alpha else 85)
    return {"image": base64.b64encode(bytes(out.data())).decode("ascii"),
            "x": 0.5, "y": 0.5, "zoom": 1.0}


def picture(char: dict):
    """The stored picture as a QImage (None if there isn't one)."""
    if not has_picture(char):
        return None
    from PySide6.QtGui import QImage
    try:
        raw = base64.b64decode(char["portrait"]["image"])
    except (ValueError, TypeError):
        return None
    img = QImage.fromData(raw)
    return None if img.isNull() else img


def circle_image(char: dict, px: int, source=None):
    """The picture cut to a circle, px across, with see-through corners
    (None when the character has no picture). `source` is the decoded
    picture, if the caller already has it."""
    from PySide6.QtCore import QRectF, Qt
    from PySide6.QtGui import QImage, QPainter, QPainterPath
    img = source if source is not None else picture(char)
    if img is None:
        return None
    left, top, side = circle_rect(img.width(), img.height(), *crop(char))
    out = QImage(px, px, QImage.Format_ARGB32_Premultiplied)
    out.fill(Qt.transparent)
    p = QPainter(out)
    p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    clip = QPainterPath()
    clip.addEllipse(QRectF(0, 0, px, px))
    p.setClipPath(clip)
    p.drawImage(QRectF(0, 0, px, px), img, QRectF(left, top, side, side))
    p.end()
    return out


def circle_png_url(char: dict, px: int) -> str:
    """circle_image() as a data: URL, for a QML Image ("" for none)."""
    img = circle_image(char, px)
    if img is None:
        return ""
    from PySide6.QtCore import QBuffer, QIODevice
    buf = QBuffer()
    buf.open(QIODevice.WriteOnly)
    img.save(buf, "PNG")
    return "data:image/png;base64," + base64.b64encode(bytes(buf.data())).decode("ascii")


def picture_url(char: dict) -> str:
    """The whole stored picture as a data: URL ("" for none) -- for
    Android's Move or zoom, which shows all of it."""
    if not has_picture(char):
        return ""
    img = char["portrait"]["image"]
    kind = "png" if img.startswith("iVBOR") else "jpeg"
    return f"data:image/{kind};base64,{img}"


def qml_info(char: dict, px: int) -> dict:
    """What Android's MPortrait.qml draws: {picture: the circle as a data:
    URL or "", emblem: an icon name or "", colour: the class colour,
    initials}."""
    return {"picture": circle_png_url(char, px), "emblem": emblem(char),
            "colour": class_color(first_class(char)), "initials": initials(char.get("name", ""))}
