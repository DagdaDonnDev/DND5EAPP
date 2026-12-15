"""Spell cards: a PDF of cards to print and cut out, one per spell, the
third choice under Export on both apps.

Each card has the spell's name, level and school (C and R tags for
concentration and ritual), casting time, range, components and duration,
what it does, what a higher slot adds, and -- if wanted -- this
character's own numbers worked out (save DC, attack, damage). A bar along
the top is in the colour of the class the spell is cast with.

    spell_choices(char)  the "which spells" options, with how many each has
    card_spells(char, which)  the spells for one of them, in level order
    card(char, name, numbers)  what one card says (a plain dict)
    export_spell_cards(char, path, which, size, numbers, save_ink)

Drawn with Qt's PDF writer (QtGui), so both apps make the same file.
"""
from __future__ import annotations

import re

from dnd_app.data.class_colors import class_color

WHICH = (
    ("ready", "Spells you can cast now (prepared, plus cantrips)"),
    ("known", "Every spell you know"),
    ("favourites", "Favourites (★)"),
)
SIZES = (
    ("playing", "Playing card · 9 a page"),
    ("index", "Index card · 4 a page"),
)
# card width x height, in mm; columns x rows on a page
_CARD = {"playing": (63.5, 88.9, 3, 3), "index": (76.2, 127.0, 2, 2)}
_PREPARE = {"Wizard", "Cleric", "Druid", "Paladin", "Artificer"}
_ORD = {1: "1st", 2: "2nd", 3: "3rd"}
_DAMAGE = ("acid|cold|fire|force|lightning|necrotic|poison|psychic|radiant|thunder"
           "|bludgeoning|piercing|slashing")


def _names(lst) -> list:
    return [x.get("name") if isinstance(x, dict) else x for x in lst or [] if x]


# ── Which spells ─────────────────────────────────────────────────────────
def card_spells(char: dict, which: str) -> list:
    """The spells for `which` ("ready", "known" or "favourites"), cantrips
    first, then by level and name."""
    from dnd_app.data.spells import get_spell
    known = list(dict.fromkeys(_names(char.get("cantrips")) + _names(char.get("spells_known"))))
    prepared = set(_names(char.get("spells_prepared")))
    always = _names(char.get("bonus_spells"))
    if which == "favourites":
        names = _names(char.get("quick_spells"))
    elif which == "known":
        names = known + [n for n in always + list(prepared) if n not in known]
    else:
        # as the Combat tab: a Wizard's, Cleric's, Druid's, Paladin's or
        # Artificer's leveled spell only once it's prepared
        mine = {c.get("class", "") for c in char.get("classes", [])} & _PREPARE
        names = []
        for n in known:
            sp = get_spell(n)
            if sp and sp["level"] and mine & set(sp.get("classes", [])) and n not in prepared:
                continue
            names.append(n)
        names += [n for n in always + sorted(prepared) if n not in names]
    spells = [get_spell(n) for n in dict.fromkeys(names)]
    spells = [s for s in spells if s]
    return [s["name"] for s in sorted(spells, key=lambda s: (s["level"], s["name"].casefold()))]


def spell_choices(char: dict) -> list:
    """[(key, label, how many)] for the "which spells" question."""
    return [(k, label, len(card_spells(char, k))) for k, label in WHICH]


# ── One card ─────────────────────────────────────────────────────────────
def _level_line(sp: dict) -> str:
    lvl, school = sp.get("level", 0), (sp.get("school") or "").lower()
    if not lvl:
        return f"{school.capitalize()} cantrip".strip()
    return f"{_ORD.get(lvl, f'{lvl}th')}-level {school}".strip()


def _casting_row(char: dict, sp: dict):
    """The spellcasting table's row this spell is cast with: a race's or
    feat's own spell, else the first class whose list has it."""
    from dnd_app.core.spellcasting import spellcasting_rows
    rows = [r for r in spellcasting_rows(char) if r.get("ability")]
    for r in rows:
        if sp["name"] in (r.get("spells") or []):
            return r
    lists = set(sp.get("classes", []))
    for r in rows:
        if r["kind"] != "class":
            continue
        cls = r["source"].split(" (")[0]
        # an Eldritch Knight or Arcane Trickster casts from the Wizard's list
        if cls in lists or ("(" in r["source"] and "Wizard" in lists):
            return r
    classes = [r for r in rows if r["kind"] == "class"]
    return classes[0] if classes else (rows[0] if rows else None)


def _first_class(char: dict) -> str:
    cls = char.get("classes") or []
    return cls[0].get("class", "") if cls else ""


def card(char: dict, name: str, numbers: bool = True) -> dict:
    """What a card says: name, level (e.g. "3rd-level evocation"), tags
    ("C", "R"), facts [(label, value)], mine (this character's numbers,
    "" without), text, higher, colour (the class's), footer."""
    from dnd_app.data.spells import get_spell
    from dnd_app.data.spell_upcast import AT_HIGHER_LEVELS
    sp = get_spell(name) or {"name": name, "level": 0}
    row = _casting_row(char, sp)
    cls = row["source"].split(" (")[0] if row and row["kind"] == "class" else _first_class(char)
    text = sp.get("desc", "")
    mine = ""
    if numbers and row:
        bits = []
        save = re.search(r"\b(STR|DEX|CON|INT|WIS|CHA)\b\s+save", text, re.I)
        if save:
            bits.append(f"{save.group(1).upper()} save DC {row['dc']}")
        elif re.search(r"\bsave\b", text, re.I):
            bits.append(f"Save DC {row['dc']}")
        if re.search(r"\battack", text, re.I) and not save:
            bits.append(f"Spell attack +{row['attack']}")
        try:
            if not sp.get("level"):
                from dnd_app.core.actions import _append_cantrip_scaling_note
                more = _append_cantrip_scaling_note(name, "", char).strip()
                if more:
                    bits.append(more.rstrip("."))
            else:
                dmg = re.search(r"(\d+d\d+(?:\s*\+\s*\d+)?)\s+(" + _DAMAGE + r")\b", text, re.I)
                if dmg:
                    bits.append(f"{dmg.group(1)} {dmg.group(2).lower()}")
        except Exception:
            pass
        mine = " · ".join(bits)
    tags = [t for t, on in (("C", sp.get("concentration")), ("R", sp.get("ritual"))) if on]
    facts = [("Casting time", sp.get("cast_time", "")), ("Range", sp.get("range", "")),
             ("Components", sp.get("components", "")), ("Duration", sp.get("duration", ""))]
    footer = " · ".join(x for x in ((char.get("name") or "").strip(),
                                    row["source"] if row else cls) if x)
    return {"name": sp.get("name", name), "level": _level_line(sp), "tags": tags, "facts": facts,
            "mine": mine, "text": text, "higher": AT_HIGHER_LEVELS.get(sp.get("name", name), ""),
            "colour": class_color(cls) if cls else "#4a5890", "footer": footer}


# ── Colours on paper ─────────────────────────────────────────────────────
def _lum(hex_colour: str) -> float:
    h = hex_colour.lstrip("#")[:6]
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * out[0] + 0.7152 * out[1] + 0.0722 * out[2]


def _ink(hex_colour: str, min_ratio: float = 4.5) -> str:
    """The class colour darkened until it reads on white paper."""
    h = hex_colour.lstrip("#")[:6]
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    for _ in range(40):
        c = f"#{r:02x}{g:02x}{b:02x}"
        if 1.05 / (_lum(c) + 0.05) >= min_ratio:
            return c
        r, g, b = int(r * 0.9), int(g * 0.9), int(b * 0.9)
    return "#000000"


# ── The PDF ──────────────────────────────────────────────────────────────
def _page_size():
    """Letter in the US and Canada, A4 everywhere else."""
    from PySide6.QtCore import QLocale
    from PySide6.QtGui import QPageSize
    us = QLocale.system().territory() in (QLocale.UnitedStates, QLocale.Canada)
    return QPageSize(QPageSize.Letter if us else QPageSize.A4)


def export_spell_cards(char: dict, path: str, which: str = "ready", size: str = "playing",
                       numbers: bool = True, save_ink: bool = False) -> int:
    """Write the cards to `path`. Returns how many cards (0 writes nothing)."""
    from PySide6.QtCore import QMarginsF
    from PySide6.QtGui import QPageLayout, QPainter, QPdfWriter
    names = card_spells(char, which)
    if not names:
        return 0
    cards = [card(char, n, numbers) for n in names]
    writer = QPdfWriter(path)
    writer.setResolution(300)
    writer.setTitle(f"{(char.get('name') or 'Character').strip()} - Spell cards")
    writer.setPageSize(_page_size())
    writer.setPageMargins(QMarginsF(0, 0, 0, 0), QPageLayout.Millimeter)
    p = QPainter(writer)
    if not p.isActive():
        # (Qt doesn't say why; on Android it's an older copy there that a
        # previous install of the app owns -- the caller tries another name)
        raise PermissionError(f"Couldn't write {path}")
    try:
        paint_pages(p, writer, cards, size, save_ink)
    finally:
        p.end()
    return len(cards)


def paint_pages(p, device, cards: list, size: str = "playing", save_ink: bool = False):
    """Lay the cards out on pages of `device` (a QPdfWriter, or one QImage
    page for a preview), centred; each card's outline is where to cut."""
    from PySide6.QtCore import QRectF
    w_mm, h_mm, cols, rows = _CARD.get(size, _CARD["playing"])
    px = device.logicalDpiX() / 25.4          # pixels per mm
    page_w, page_h = device.width(), device.height()
    gap = 2.0 * px
    cw, ch = w_mm * px, h_mm * px
    left = (page_w - (cols * cw + (cols - 1) * gap)) / 2
    top = (page_h - (rows * ch + (rows - 1) * gap)) / 2
    per = cols * rows
    for i, c in enumerate(cards):
        if i and i % per == 0:
            if not hasattr(device, "newPage"):
                break
            device.newPage()
        k = i % per
        rect = QRectF(left + (k % cols) * (cw + gap), top + (k // cols) * (ch + gap), cw, ch)
        _paint_card(p, rect, c, px, size, save_ink)


def _paint_card(p, rect, c: dict, px: float, size: str, save_ink: bool):
    from PySide6.QtCore import QRectF, Qt
    from PySide6.QtGui import QColor, QFont, QPen, QTextDocument, QAbstractTextDocumentLayout
    big = size == "index"
    ink = QColor("#000000") if save_ink else QColor(_ink(c["colour"]))
    bar = QColor("#000000") if save_ink else QColor(c["colour"])
    if not save_ink and _lum(c["colour"]) > 0.7:     # a white class colour on white paper
        bar = QColor(_ink(c["colour"], 1.6))
    text = QColor("#000000") if save_ink else QColor("#1d1d24")
    soft = QColor("#444444") if save_ink else QColor("#5d5d6b")
    radius = 2.2 * px

    # the card and its colour bar
    p.save()
    p.setRenderHint(p.RenderHint.Antialiasing)
    p.setPen(QPen(bar, 0.35 * px))
    p.setBrush(QColor("#ffffff"))
    p.drawRoundedRect(rect, radius, radius)
    bar_h = (1.0 if save_ink else 3.0) * px
    p.setPen(Qt.NoPen)
    p.setBrush(bar)
    p.setClipRect(QRectF(rect.x(), rect.y(), rect.width(), bar_h))
    p.drawRoundedRect(rect, radius, radius)
    p.setClipping(False)
    p.restore()

    pad = (3.2 if big else 2.6) * px
    x, y = rect.x() + pad, rect.y() + bar_h + pad * 0.7
    w = rect.width() - 2 * pad
    bottom = rect.bottom() - pad

    def font(pt, bold=False, italic=False):
        f = QFont()
        f.setPointSizeF(pt)
        f.setBold(bold)
        f.setItalic(italic)
        return f

    def line(txt, f, colour, flags=Qt.AlignLeft | Qt.AlignTop | Qt.TextWordWrap):
        nonlocal y
        p.setFont(f)
        p.setPen(colour)
        r = p.boundingRect(QRectF(x, y, w, 1000), flags, txt)
        p.drawText(QRectF(x, y, w, r.height()), flags, txt)
        y += r.height()

    # name, then level and school with its C / R tags
    line(c["name"], font(11.5 if big else 9.5, bold=True), ink)
    sub = c["level"] + ("   " + "  ".join(f"[{t}]" for t in c["tags"]) if c["tags"] else "")
    line(sub, font(8 if big else 6.6, italic=True), soft)
    y += 0.8 * px

    # the four facts, two by two, in a ruled box
    label_f, value_f = font(5.6 if big else 4.8, bold=True), font(7.4 if big else 6.2)
    col_w = (w - 1.6 * px) / 2
    box_top = y
    for row_i in range(2):
        heights = []
        for col in range(2):
            lab, val = c["facts"][row_i * 2 + col]
            cx = x + 0.8 * px + col * col_w
            p.setFont(label_f)
            p.setPen(ink)
            lr = p.boundingRect(QRectF(cx, y + 0.6 * px, col_w - px, 100), Qt.AlignLeft | Qt.AlignTop, lab.upper())
            p.drawText(lr, Qt.AlignLeft | Qt.AlignTop, lab.upper())
            p.setFont(value_f)
            p.setPen(text)
            vr = p.boundingRect(QRectF(cx, lr.bottom(), col_w - px, 1000),
                                Qt.AlignLeft | Qt.AlignTop | Qt.TextWordWrap, val or "—")
            p.drawText(vr, Qt.AlignLeft | Qt.AlignTop | Qt.TextWordWrap, val or "—")
            heights.append(vr.bottom() - y)
        y += max(heights) + 0.6 * px
        if row_i == 0:
            p.setPen(QPen(QColor("#d4d4dc"), 0.2 * px))
            p.drawLine(x, y, x + w, y)
    p.setPen(QPen(QColor("#c4c4cc") if not save_ink else QColor("#888888"), 0.25 * px))
    p.setBrush(Qt.NoBrush)
    p.drawRoundedRect(QRectF(x, box_top, w, y - box_top), 0.8 * px, 0.8 * px)
    y += 1.2 * px

    # this character's numbers, on a tinted strip
    if c["mine"]:
        f = font(7.4 if big else 6.3, bold=True)
        p.setFont(f)
        r = p.boundingRect(QRectF(x + px, y + 0.6 * px, w - 2 * px, 200),
                           Qt.AlignLeft | Qt.AlignTop | Qt.TextWordWrap, c["mine"])
        strip = QRectF(x, y, w, r.height() + 1.2 * px)
        p.setPen(Qt.NoPen if not save_ink else QPen(QColor("#000000"), 0.2 * px))
        tint = QColor(bar)
        tint.setAlphaF(0.12)
        p.setBrush(Qt.NoBrush if save_ink else tint)
        p.drawRoundedRect(strip, 0.8 * px, 0.8 * px)
        p.setPen(ink)
        p.drawText(r, Qt.AlignLeft | Qt.AlignTop | Qt.TextWordWrap, c["mine"])
        y = strip.bottom() + 1.2 * px

    # footer: whose card, along the bottom
    foot_f = font(5.0 if big else 4.4)
    p.setFont(foot_f)
    fh = p.fontMetrics().height()
    foot_y = bottom - fh
    p.setPen(QPen(QColor("#d4d4dc"), 0.2 * px))
    p.drawLine(x, foot_y - 0.6 * px, x + w, foot_y - 0.6 * px)
    p.setPen(soft)
    p.drawText(QRectF(x, foot_y, w, fh), Qt.AlignLeft | Qt.AlignVCenter,
               p.fontMetrics().elidedText(c["footer"], Qt.ElideRight, int(w)))

    # what it does, and what a higher slot adds: as large as will fit
    from html import escape
    html = f"<p style='margin:0'>{escape(c['text'])}</p>"
    if c["higher"]:
        html += (f"<p style='margin-top:4px;margin-bottom:0'><b>At higher levels.</b> "
                 f"{escape(c['higher'])}</p>")
    room = foot_y - 1.4 * px - y
    doc = QTextDocument()
    doc.documentLayout().setPaintDevice(p.device())
    doc.setDocumentMargin(0)
    doc.setTextWidth(w)
    doc.setDefaultStyleSheet(f"body {{ color: {text.name()}; }}")
    pt = 11.0 if big else 8.4
    while True:
        doc.setDefaultFont(font(pt))
        doc.setHtml(f"<body>{html}</body>")
        if doc.size().height() <= room or pt <= 4.6:
            break
        pt -= 0.2
    p.save()
    p.translate(x, y)
    p.setClipRect(QRectF(0, 0, w, room))
    ctx = QAbstractTextDocumentLayout.PaintContext()
    ctx.palette.setColor(ctx.palette.ColorRole.Text, text)
    doc.documentLayout().draw(p, ctx)
    p.restore()
