"""
Accessible themes — WCAG AA compliant.
Min font: 13px body, 15px labels, 18px headings, 24px+ stat numbers.
Contrast: every theme's text colours are at least 4.5:1 on its four
surfaces (data/themes.py); text on a fill or a tint goes through
on_fill() / readable() below.

Author: Ethan O'Brien
Date: 2026-08-20
"""

# ── Palette ───────────────────────────────────────────────────────────────────
# The default theme's colours, until apply_theme() sets the chosen one
# (data/themes.py has every theme; both apps share them).
from dnd_app.data.themes import THEMES as _THEMES
BG, SURF, SURF2, SURF3, BORDER, BORDER2 = (_THEMES["(Dark) Obsidian"][k] for k in
                                           ("BG", "SURF", "SURF2", "SURF3", "BORDER", "BORDER2"))
TEXT, TEXT2, TEXT3 = (_THEMES["(Dark) Obsidian"][k] for k in ("TEXT", "TEXT2", "TEXT3"))
GOLD, GOLD2, INDIGO, IND2, TEAL, TEAL2 = (_THEMES["(Dark) Obsidian"][k] for k in
                                          ("GOLD", "GOLD2", "INDIGO", "IND2", "TEAL", "TEAL2"))
CRIMSON, CRIM2, PURPLE, PURP2, AMBER, AMBE2 = (_THEMES["(Dark) Obsidian"][k] for k in
                                               ("CRIMSON", "CRIM2", "PURPLE", "PURP2", "AMBER", "AMBE2"))
GREEN, GREEN2, PANELDK = (_THEMES["(Dark) Obsidian"][k] for k in ("GREEN", "GREEN2", "PANELDK"))

def qa(color: str, alpha) -> str:
    """Qt-style alpha hex: Qt QSS parses 8-digit hex as #AARRGGBB (alpha FIRST),
    unlike CSS #RRGGBBAA. qa(TEAL, 0x33) -> "#3318b28a"."""
    a = alpha if isinstance(alpha, str) else f"{alpha:02x}"
    return f"#{a}{color.lstrip('#')}"


# ── Readable text (WCAG AA: 4.5:1) ─────────────────────────────────────────
# Every theme's text colours pass on its four surfaces (data/themes.py);
# these cover text on anything else -- a solid accent fill (a badge, a
# selected row, a hovered button) or a button's tint of its own colour.
def _rgb(c: str):
    h = c.lstrip("#")
    if len(h) == 8:   # #AARRGGBB: the colour, its alpha left to tint()
        h = h[2:]
    if len(h) == 3:
        h = "".join(ch * 2 for ch in h)
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _hex(rgb) -> str:
    return "#" + "".join(f"{max(0, min(255, round(v))):02x}" for v in rgb)


def _lum(c: str) -> float:
    def f(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = _rgb("#ffffff" if c == "white" else c)
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def contrast(a: str, b: str) -> float:
    """WCAG contrast ratio of two colours (1 to 21)."""
    la, lb = _lum(a), _lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def tint(under: str, color: str, alpha: int) -> str:
    """What qa(color, alpha) looks like painted over `under`."""
    u, o, a = _rgb(under), _rgb(color), alpha / 255
    return _hex(tuple(u[i] * (1 - a) + o[i] * a for i in range(3)))


def on_fill(fill: str, page: str = None, text: str = None) -> str:
    """Text for a solid `fill`: white, the page colour (BG) or the text
    colour, whichever reads best -- dark text on a dark theme's light
    accents, white on a light theme's deep ones, the text colour on a
    surface. The page colour passes on every palette accent."""
    return max(("#ffffff", page or BG, text or TEXT), key=lambda c: contrast(c, fill))


def readable(fg: str, *bgs: str) -> str:
    """fg where it reads on every one of bgs (4.5:1); else the same hue
    moved lighter or darker, away from the backgrounds, as far as it must
    -- a coloured button's text on its own tint, say."""
    import colorsys
    if fg == "white":
        fg = "#ffffff"
    if all(contrast(fg, b) >= 4.5 for b in bgs):
        return fg
    lighter = sum(_lum(b) for b in bgs) / len(bgs) < 0.18
    r, g, b = (v / 255 for v in _rgb(fg))
    h, l0, s = colorsys.rgb_to_hls(r, g, b)
    steps = [l0 + (1 - l0) * i / 40 for i in range(1, 41)] if lighter else \
            [l0 * (1 - i / 40) for i in range(1, 41)]
    for l in steps:
        c = _hex(tuple(v * 255 for v in colorsys.hls_to_rgb(h, l, s)))
        if all(contrast(c, b) >= 4.5 for b in bgs):
            return c
    return "#ffffff" if lighter else "#000000"


# ── Font sizes (px) — WCAG compliant ─────────────────────────────────────────
# Base (100%/"Medium") sizes. The module-level FS_* names below are the
# live, scale-adjusted values every other module reads (directly via
# `from .theme import *`, or refreshed via sync_globals()) — set_font_scale()
# recomputes them in place so "Small"/"Large" in Settings actually changes
# rendered text size, instead of only being saved and never applied.
_BASE_FS = {
    "FS_TINY": 11,    # badge labels only
    "FS_SMALL": 13,   # secondary labels, hints
    "FS_BODY": 15,    # primary body text
    "FS_LABEL": 16,   # form labels, skill names
    "FS_HEAD": 18,    # section headers
    "FS_TITLE": 22,   # card titles
    "FS_STAT": 28,    # ability score numbers
    "FS_BIG": 36,     # AC, HP, major stats
}
from dnd_app.data.themes import THEMES, FONT_SCALES
_font_scale = 1.0

FS_TINY, FS_SMALL, FS_BODY, FS_LABEL, FS_HEAD, FS_TITLE, FS_STAT, FS_BIG = (
    _BASE_FS["FS_TINY"], _BASE_FS["FS_SMALL"], _BASE_FS["FS_BODY"], _BASE_FS["FS_LABEL"],
    _BASE_FS["FS_HEAD"], _BASE_FS["FS_TITLE"], _BASE_FS["FS_STAT"], _BASE_FS["FS_BIG"],
)


def set_font_scale(scale_name: str) -> None:
    """Recompute the module-level FS_* globals for the given Settings
    scale name ("Small"/"Medium (default)"/"Large"). Callers must still
    re-apply the theme (apply_theme()) and call sync_globals() in every
    already-built widget module for the change to actually render —
    this function only updates theme.py's own copy of the values.

    FS_TINY is deliberately excluded from scaling: it's used exclusively
    for badge/pill labels (source badges, reset badges, level pills) set
    in fixed-pixel containers as short as 16px tall with almost no
    padding to spare. Scaling it up would clip that text; scaling it
    down would make already-small badge text harder to read for no
    benefit. Every other size (body text, labels, headings, stat
    numbers) lives in normal flow layouts that can absorb the change."""
    global FS_SMALL, FS_BODY, FS_LABEL, FS_HEAD, FS_TITLE, FS_STAT, FS_BIG, _font_scale
    _font_scale = FONT_SCALES.get(scale_name, 1.0)
    FS_SMALL = max(1, round(_BASE_FS["FS_SMALL"] * _font_scale))
    FS_BODY  = max(1, round(_BASE_FS["FS_BODY"] * _font_scale))
    FS_LABEL = max(1, round(_BASE_FS["FS_LABEL"] * _font_scale))
    FS_HEAD  = max(1, round(_BASE_FS["FS_HEAD"] * _font_scale))
    FS_TITLE = max(1, round(_BASE_FS["FS_TITLE"] * _font_scale))
    FS_STAT  = max(1, round(_BASE_FS["FS_STAT"] * _font_scale))
    FS_BIG   = max(1, round(_BASE_FS["FS_BIG"] * _font_scale))



_active = dict(THEMES["(Dark) Obsidian"])

def apply_theme(name: str):
    global _active
    global BG,SURF,SURF2,SURF3,BORDER,BORDER2,TEXT,TEXT2,TEXT3
    global GOLD,GOLD2,INDIGO,IND2,TEAL,TEAL2,CRIMSON,CRIM2,PURPLE,PURP2,AMBER,AMBE2
    global GREEN,GREEN2,PANELDK
    t = THEMES.get(name, THEMES["(Dark) Obsidian"])
    _active = dict(t)
    BG=t["BG"]; SURF=t["SURF"]; SURF2=t["SURF2"]; SURF3=t["SURF3"]
    BORDER=t["BORDER"]; BORDER2=t["BORDER2"]
    TEXT=t["TEXT"]; TEXT2=t["TEXT2"]; TEXT3=t["TEXT3"]
    GOLD=t["GOLD"]; GOLD2=t["GOLD2"]
    INDIGO=t["INDIGO"]; IND2=t["IND2"]
    TEAL=t["TEAL"]; TEAL2=t["TEAL2"]
    CRIMSON=t["CRIMSON"]; CRIM2=t["CRIM2"]
    PURPLE=t["PURPLE"]; PURP2=t["PURP2"]
    AMBER=t["AMBER"]; AMBE2=t["AMBE2"]
    # GREEN/GREEN2 are theme-driven like every other accent color (HP
    # bars, the initiative "Adv" badge, healing toasts) rather than a
    # single fixed value, since a bright-on-dark green fails contrast
    # against a light background.
    GREEN=t.get("GREEN", GREEN); GREEN2=t.get("GREEN2", GREEN2)
    PANELDK=t.get("PANELDK", PANELDK)
    # shared.py (button/card/pill/label factories used app-wide) is a
    # plain module of functions, not a widget with its own __init__ --
    # so unlike sheet.py/wizard.py/etc it never gets a per-construction
    # sync_globals(globals()) call of its own. Its `from .theme import *`
    # only ran once, at shared.py's first import, so every color it reads
    # directly rather than receiving as a caller-supplied argument (SURF/
    # SURF2/BORDER/BORDER2/TEXT2/TEXT3/BG inside card()/hline()/_btn()'s
    # "neutral"/"ghost" variants/_pill()/pill_btn()/badge()) needs an
    # explicit sync here, at the one place a theme switch actually
    # happens, to stay current for every caller.
    import dnd_app.ui_desktop.shared as _shared
    sync_globals(_shared.__dict__)
    # Line icons are drawn in the theme accent (IND2) -- repaint every live
    # one so screens that aren't rebuilt on a theme switch (Start Menu,
    # menu bar, wizard) pick up the new colour too.
    import dnd_app.ui_desktop.icons as _icons
    _icons.refresh_all()
    # the window and taskbar icon: the d20 in this theme's colours
    # (core/app_icon.py; the default theme's is icon.ico as drawn)
    try:
        from PySide6.QtWidgets import QApplication
        from dnd_app.core.app_icon import window_icon
        app = QApplication.instance()
        if app is not None:
            icon = window_icon(name)
            app.setWindowIcon(icon)
            # (each open window too: one with an icon of its own, or on
            # Windows its taskbar button, doesn't follow the app's)
            for w in app.topLevelWidgets():
                if w.isWindow():
                    w.setWindowIcon(icon)
            # and on Windows, its pins and shortcuts -- in the menu's theme,
            # not each character's (ui_desktop/win_shortcuts.py)
            from dnd_app.ui_desktop.win_shortcuts import follow_theme
            from dnd_app.core.app_settings import get_app_theme
            follow_theme(get_app_theme())
    except Exception:
        pass
    return build_qss(t)


def sync_globals(module_globals: dict) -> None:
    """Re-inject the active theme values into a module's globals.
    Call at the start of any widget __init__ that uses ``from .theme import *``.
    """
    import dnd_app.ui_desktop.style.theme as _t
    for name, val in _active.items():
        module_globals[name] = val
    for attr in ('FS_TINY','FS_SMALL','FS_BODY','FS_LABEL','FS_HEAD',
                 'FS_TITLE','FS_STAT','FS_BIG','GREEN','GREEN2','PANELDK'):
        if hasattr(_t, attr):
            module_globals[attr] = getattr(_t, attr)


def _check_glyph(colour: str) -> str:
    """A path to a tick image in `colour` for a ticked check box (so a
    ticked box reads as ticked, not just filled). "" before a Qt application exists."""
    import os, tempfile
    from PySide6.QtGui import QGuiApplication
    if QGuiApplication.instance() is None:
        return ""
    from PySide6.QtGui import QPixmap, QPainter, QPen, QColor, QPainterPath
    from PySide6.QtCore import Qt
    folder = os.path.join(tempfile.gettempdir(), "mimic_spin_glyphs")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f"tick_{colour.lstrip('#')}.png")
    if not os.path.exists(path):
        pm = QPixmap(36, 36)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        pen = QPen(QColor(colour), 5)
        pen.setCapStyle(Qt.RoundCap); pen.setJoinStyle(Qt.RoundJoin)
        p.setPen(pen)
        tick = QPainterPath(); tick.moveTo(8, 19); tick.lineTo(15, 26); tick.lineTo(28, 10)
        p.drawPath(tick)
        p.end()
        pm.save(path)
    return path.replace("\\", "/")


def _spin_glyphs(colour: str) -> tuple[str, str]:
    """Paths to small "-" and "+" images in `colour` for the spin box
    buttons (QSS can only show an image there, not text), drawn once per
    colour into a cache folder. ("", "") before a Qt application exists."""
    import os, tempfile
    from PySide6.QtGui import QGuiApplication
    if QGuiApplication.instance() is None:
        return "", ""
    from PySide6.QtGui import QPixmap, QPainter, QPen, QColor
    from PySide6.QtCore import Qt
    folder = os.path.join(tempfile.gettempdir(), "mimic_spin_glyphs")
    os.makedirs(folder, exist_ok=True)
    paths = []
    for kind in ("minus", "plus"):
        path = os.path.join(folder, f"{kind}_{colour.lstrip('#')}.png")
        if not os.path.exists(path):
            pm = QPixmap(24, 24)
            pm.fill(Qt.transparent)
            p = QPainter(pm)
            p.setRenderHint(QPainter.Antialiasing)
            pen = QPen(QColor(colour), 3)
            pen.setCapStyle(Qt.RoundCap)
            p.setPen(pen)
            p.drawLine(5, 12, 19, 12)
            if kind == "plus":
                p.drawLine(12, 5, 12, 19)
            p.end()
            pm.save(path)
        paths.append(path.replace("\\", "/"))
    return paths[0], paths[1]


def build_qss(t=None):  # noqa: C901
    if t is None: t = _active
    b=t["BG"]; s=t["SURF"]; s2=t["SURF2"]; s3=t["SURF3"]
    bo=t["BORDER"]; bo2=t["BORDER2"]
    tx=t["TEXT"]; tx2=t["TEXT2"]; tx3=t["TEXT3"]
    g=t["GOLD"]; g2=t["GOLD2"]
    ind=t["INDIGO"]; ind2=t["IND2"]
    cr=t["CRIMSON"]; cr2=t["CRIM2"]
    tl=t["TEAL"]; tl2=t["TEAL2"]
    pu=t["PURPLE"]; pu2=t["PURP2"]
    am=t["AMBER"]; am2=t["AMBE2"]
    pdk=t.get("PANELDK", PANELDK)
    # Determine if theme is light (Arcane Scroll) or dark
    is_light = int(b.lstrip('#')[:2], 16) > 180

    # ── Scrollbar colours adapt to accent ─────────────────────────────────────
    scroll_handle = bo2
    scroll_hover  = ind

    # Scales every hardcoded pixel size below by the active "UI text size"
    # Settings choice, the same factor applied to the FS_* constants (see
    # set_font_scale()) — without this, native Qt widgets styled directly
    # by this stylesheet (QComboBox, QPushButton, tabs, etc.) would ignore
    # the Settings toggle entirely, even though custom-built labels using
    # FS_* would still respond.
    def px(n):
        return max(1, round(n * _font_scale))

    # spin boxes read "-  value  +" like Android's: the down button on the
    # left, up on the right, each showing a glyph in the text colour
    minus_img, plus_img = _spin_glyphs(tx)
    tick_img = _check_glyph(on_fill(ind, b, tx))
    tick_qss = f"QCheckBox::indicator:checked {{ image: url({tick_img}); }}\n" if tick_img else ""
    spin_glyph_qss = (
        f"QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {{ image: url({minus_img}); width: 10px; height: 10px; }}\n"
        f"QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {{ image: url({plus_img}); width: 10px; height: 10px; }}\n"
    ) if minus_img else ""

    return f"""
/* ── Reset & Base ────────────────────────────────────────────────────────── */
* {{ font-family: 'Segoe UI', 'Ubuntu', 'Noto Sans', sans-serif; font-size: {px(15)}px; }}
QMainWindow, QDialog {{ background: {b}; color: {tx}; }}
QWidget {{ background: transparent; color: {tx}; }}
QFrame {{ background: transparent; }}
QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; border: none; }}
QSplitter {{ background: {b}; }}

/* ── Tabs ──────────────────────────────────────────────────────────────────── */
/* QTabWidget's own base background (distinct from ::pane, the content
   area below the tabs, and from QTabBar, which only paints its own
   tabs) -- without this, the strip to the right of the last tab (the
   tab bar row doesn't stretch to fill the widget's full width) falls
   back to the OS's raw default widget background, which reads as a
   stray black bar regardless of the active theme.
   Painted with PANELDK (a deliberate dark accent, not the plain page
   background) rather than {b} -- on a light theme, a gap that merely
   matched the page background still read as a stray "hole"/wrong-color
   bar at a glance, and it left every theme's own visual identity out of
   an otherwise-blank strip. PANELDK gives that strip real presence, in
   the same "recessed dark chrome" language as other panel surfaces,
   with a hue unique to each theme (see THEMES/PANELDK's own comment). */
QTabWidget {{ background: {pdk}; }}
/* Corner radii are set one corner at a time: Qt's stylesheets don't take
   CSS's four-value "border-radius: a b c d" (it rounds every corner), so
   a tab written that way came out rounded at the bottom too.
   The selected tab is joined to its page, like a folder tab: it's the
   page's own colour, and the page is pulled up 1px (top: -1px) so its top
   border runs along the bottom of the tabs -- under the selected tab that
   line is painted over in the page colour, so tab and page read as one
   piece. The other tabs keep the line, so they sit "behind" it. */
QTabWidget::pane {{ border: 1px solid {bo2}; background: {b}; border-top-left-radius: 0px; border-top-right-radius: 0px; border-bottom-right-radius: 8px; border-bottom-left-radius: 8px; top: -1px; }}
QTabBar {{ background: {pdk}; }}
QTabBar::tab {{
    background: {s}; color: {tx2}; padding: 12px 12px;
    border: 1px solid {bo}; border-bottom: 1px solid {bo2};
    border-top-left-radius: 8px; border-top-right-radius: 8px; border-bottom-right-radius: 0px; border-bottom-left-radius: 0px; font-weight: 700; font-size: {px(14)}px;
    margin-right: 2px; min-width: 60px;
}}
QTabBar::tab:selected {{ background: {b}; color: {g2}; border-color: {bo2}; border-bottom: 1px solid {b}; }}
QTabBar::tab:hover:!selected {{ background: {s2}; color: {tx}; }}

/* ── Group Boxes ───────────────────────────────────────────────────────────── */
QGroupBox {{
    background: {s}; border: 1px solid {bo}; border-radius: 10px;
    margin-top: 18px; padding: 12px 10px 10px 10px;
    font-weight: 700; font-size: {px(12)}px; color: {g};
}}
QGroupBox::title {{
    subcontrol-origin: margin; subcontrol-position: top left;
    left: 12px; top: 0px; background: {s};
    color: {g}; font-size: {px(12)}px; font-weight: 700; letter-spacing: 1px; padding: 0 6px;
}}

/* ── Input Fields ──────────────────────────────────────────────────────────── */
QLineEdit, QTextEdit, QPlainTextEdit, QSpinBox, QDoubleSpinBox, QComboBox, QListWidget {{
    background: {b}; border: 2px solid {bo};
    border-radius: 6px; color: {tx}; padding: 6px 10px;
    font-size: {px(15)}px; selection-background-color: {ind};
    min-height: 32px;
}}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus, QTextEdit:focus, QPlainTextEdit:focus {{
    border: 2px solid {ind}; background: {s};
}}
/* "-  value  +": down button on the left, up on the right, full height */
QSpinBox, QDoubleSpinBox {{ padding-left: 2px; padding-right: 2px; qproperty-alignment: AlignCenter; }}   /* Qt leaves room for both buttons itself; the number in the middle, everywhere */
QSpinBox::down-button, QDoubleSpinBox::down-button {{
    subcontrol-origin: border; subcontrol-position: center left;
    width: 24px; height: 200px; background: {bo}; border: none;
    border-top-left-radius: 5px; border-bottom-left-radius: 5px;
}}
QSpinBox::up-button, QDoubleSpinBox::up-button {{
    subcontrol-origin: border; subcontrol-position: center right;
    width: 24px; height: 200px; background: {bo}; border: none;
    border-top-right-radius: 5px; border-bottom-right-radius: 5px;
}}
QSpinBox::up-button:hover, QSpinBox::down-button:hover,
QDoubleSpinBox::up-button:hover, QDoubleSpinBox::down-button:hover {{ background: {ind}; }}
QSpinBox::up-button:disabled, QSpinBox::down-button:disabled {{ background: {s2}; }}
{spin_glyph_qss}
{tick_qss}
QComboBox {{ padding-right: 28px; }}
QComboBox::drop-down {{ border: none; width: 26px; background: {bo2}; border-top-left-radius: 0px; border-top-right-radius: 5px; border-bottom-right-radius: 5px; border-bottom-left-radius: 0px; }}
QComboBox::down-arrow {{ image: none; }}
QComboBox QAbstractItemView {{
    background: {s2}; border: 2px solid {bo2};
    selection-background-color: {ind}; color: {tx};
    outline: none; font-size: {px(15)}px; padding: 4px;
}}

/* ── Buttons ───────────────────────────────────────────────────────────────── */
QPushButton {{
    background: {s2}; border: 2px solid {bo2};
    border-radius: 7px; color: {tx}; padding: 8px 18px;
    font-weight: 700; font-size: {px(15)}px; min-height: 36px;
}}
QPushButton:hover {{ background: {qa(ind, 0x44)}; border-color: {ind}; color: {tx}; }}
QPushButton:pressed {{ background: {ind}; color: {on_fill(ind, b, tx)}; border-color: {ind2}; }}
QPushButton:checked {{ background: {ind}; color: {on_fill(ind, b, tx)}; border-color: {ind2}; }}
QPushButton:disabled {{ background: {bo}; color: {tx3}; border-color: {bo}; }}

/* ── Checkboxes & Radios ───────────────────────────────────────────────────── */
QCheckBox {{ color: {tx}; spacing: 8px; font-size: {px(15)}px; }}
QCheckBox::indicator {{
    width: 18px; height: 18px; border-radius: 4px;
    border: 2px solid {bo2}; background: {b};
}}
QCheckBox::indicator:checked {{ background: {ind}; border-color: {ind2}; }}
QCheckBox::indicator:hover {{ border-color: {ind}; }}
QRadioButton {{ color: {tx}; spacing: 8px; font-size: {px(15)}px; }}
QRadioButton::indicator {{
    width: 18px; height: 18px; border-radius: 9px;
    border: 2px solid {bo2}; background: {b};
}}
QRadioButton::indicator:checked {{ background: {ind}; border-color: {ind2}; }}

/* ── Scrollbars ────────────────────────────────────────────────────────────── */
QScrollBar:vertical {{ background: {s}; width: 10px; border-radius: 5px; margin: 0; }}
QScrollBar::handle:vertical {{ background: {scroll_handle}; border-radius: 5px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: {scroll_hover}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; background: none; }}
QScrollBar:horizontal {{ background: {s}; height: 10px; border-radius: 5px; margin: 0; }}
QScrollBar::handle:horizontal {{ background: {scroll_handle}; border-radius: 5px; min-width: 30px; }}
QScrollBar::handle:horizontal:hover {{ background: {scroll_hover}; }}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; background: none; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical,
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{ background: none; }}

/* ── Lists & Tables ────────────────────────────────────────────────────────── */
QListWidget {{ background: {b}; color: {tx}; border: 2px solid {bo}; border-radius: 6px; outline: none; font-size: {px(15)}px; }}
/* no colour on ::item -- it would override each item's own (setForeground) colour */
QListWidget::item {{ padding: 6px 10px; border-radius: 4px; }}
QListWidget::item:selected {{ background: {ind}; color: {on_fill(ind, b, tx)}; }}
QListWidget::item:hover:!selected {{ background: {s2}; }}
QTableWidget {{ background: {b}; color: {tx}; border: none; gridline-color: {bo}; font-size: {px(14)}px; }}
QTableWidget::item {{ padding: 6px 10px; border-bottom: 1px solid {bo}; color: {tx}; }}
QTableWidget::item:selected {{ background: {ind}; color: {on_fill(ind, b, tx)}; }}
QHeaderView::section {{ background: {s2}; color: {g}; font-weight: 700; padding: 8px; border: none; border-bottom: 2px solid {bo}; font-size: {px(13)}px; }}

/* ── Labels ────────────────────────────────────────────────────────────────── */
QLabel {{ color: {tx}; font-size: {px(15)}px; background: transparent; }}
QLabel[heading="true"] {{ font-size: {px(20)}px; font-weight: 700; color: {g2}; }}
QLabel[subheading="true"] {{ font-size: {px(16)}px; font-weight: 700; color: {tx}; }}

/* ── Tooltips ──────────────────────────────────────────────────────────────── */
QToolTip {{
    background: {s2}; color: {tx}; border: 1px solid {bo2};
    border-radius: 6px; padding: 6px 10px; font-size: {px(13)}px;
}}

/* ── Menus ─────────────────────────────────────────────────────────────────── */
QStatusBar {{ background: {s}; border-top: 2px solid {bo}; color: {tx2}; font-size: {px(14)}px; }}
QStatusBar::item {{ border: none; }}
QMenuBar {{ background: {s}; color: {tx}; border-bottom: 1px solid {bo}; font-size: {px(15)}px; }}
QMenuBar::item {{ background: transparent; padding: 6px 12px; }}
QMenuBar::item:selected {{ background: {ind}; color: {on_fill(ind, b, tx)}; border-radius: 4px; }}
QMenu {{ background: {s2}; border: 2px solid {bo2}; color: {tx}; padding: 4px; font-size: {px(15)}px; }}
QMenu::item {{ padding: 8px 28px 8px 14px; border-radius: 4px; color: {tx}; }}
QMenu::item:selected {{ background: {ind}; color: {on_fill(ind, b, tx)}; }}
QMenu::separator {{ height: 1px; background: {bo}; margin: 3px 0; }}

/* ── Progress & Sliders ────────────────────────────────────────────────────── */
QProgressBar {{
    background: {b}; border: 2px solid {bo}; border-radius: 8px;
    text-align: center; font-size: {px(13)}px; color: {tx}; min-height: 20px;
}}
QProgressBar::chunk {{ background: {ind}; border-radius: 6px; }}
QSlider::groove:horizontal {{ background: {bo}; height: 6px; border-radius: 3px; }}
QSlider::handle:horizontal {{ background: {ind}; width: 16px; height: 16px; margin: -5px 0; border-radius: 8px; border: 2px solid {ind2}; }}
QSlider::sub-page:horizontal {{ background: {ind}; border-radius: 3px; }}

/* ── Splitters ─────────────────────────────────────────────────────────────── */
QSplitter::handle {{ background: {bo}; }}
QSplitter::handle:horizontal {{ width: 3px; }}
QSplitter::handle:vertical {{ height: 3px; }}
QSplitter::handle:hover {{ background: {ind}; }}

/* ── Dialogs ───────────────────────────────────────────────────────────────── */
QDialogButtonBox QPushButton {{ min-width: 80px; }}
QInputDialog QLabel {{ color: {tx}; }}
"""


QSS = build_qss()
