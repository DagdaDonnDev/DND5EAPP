"""Shared helper widgets used across wizard and sheet.

Author: Ethan O'Brien
Date: 2026-08-20
"""
from PySide6.QtWidgets import *
from PySide6.QtCore import Qt, Signal, QVariantAnimation, QEasingCurve, QAbstractAnimation, QRectF
from PySide6.QtGui import QFont, QColor, QPainter
from dnd_app.ui_desktop.style.theme import *
from dnd_app.ui_desktop import icons as _icons
ABILITIES = ["STR","DEX","CON","INT","WIS","CHA"]
AB_FULL = {"STR":"Strength","DEX":"Dexterity","CON":"Constitution",
           "INT":"Intelligence","WIS":"Wisdom","CHA":"Charisma"}

def sign(n): return f"+{n}" if n >= 0 else str(n)


def diagnostic_log_dir() -> str:
    """Where to write crash/diagnostic log files (mimic_crash_log.txt,
    mimic_toast_log.txt) -- the folder the running executable actually
    lives in, not sys._MEIPASS (PyInstaller onefile's temp extraction
    dir, wiped after the process exits, so a log written there would
    vanish before anyone could read it) and not the user's home folder
    (harder to find than just looking next to MIMIC.exe). Falls back to
    the current working directory when running from source, unfrozen."""
    import sys, os
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.getcwd()


def write_diagnostic_log(filename: str, text: str, mode: str = "w") -> str | None:
    """Write (or append) a diagnostic log file, trying diagnostic_log_dir()
    first and falling back to the user's home folder if that write fails
    (e.g. the exe's own folder isn't writable -- Program Files, a
    read-only network share). Returns the path actually written, or None
    if both attempts failed, so a caller can tell the user exactly where
    to look rather than assuming the primary location worked."""
    import os
    for candidate_dir in (diagnostic_log_dir(), os.path.expanduser("~")):
        path = os.path.join(candidate_dir, filename)
        try:
            with open(path, mode, encoding="utf-8") as f:
                f.write(text)
            return path
        except Exception:
            continue
    return None

# Appended to a styled spin box's sheet in place of setButtonSymbols(NoButtons):
# the buttons stay but take no room. Qt 6.12 lays the number out 1 px wide
# (so it can't be seen) in a spin box with a border or padding of its own
# once its buttons are switched off.
SPIN_NO_BUTTONS = ("QSpinBox::up-button,QSpinBox::down-button{width:0px;border:none;}"
                   "QSpinBox::up-arrow,QSpinBox::down-arrow{image:none;width:0px;height:0px;}")


def stepper_qss() -> str:
    """A number with − and + either side, in the HP boxes' look: the raised
    surface, a 2px edge, a bold centred number, quiet buttons that tint on
    hover. 36px tall (the theme's 32, without its vertical padding)."""
    return (f"QSpinBox{{background:{SURF2};border:2px solid {BORDER2};border-radius:8px;"
            f"color:{TEXT};font-size:{FS_BODY}px;font-weight:700;"
            f"padding-top:0px;padding-bottom:0px;}}"
            f"QSpinBox:focus{{border-color:{INDIGO};background:{SURF2};}}"
            f"QSpinBox::up-button,QSpinBox::down-button{{background:transparent;width:30px;}}"
            f"QSpinBox::up-button:hover,QSpinBox::down-button:hover{{background:{qa(INDIGO,0x33)};}}"
            f"QSpinBox::up-button:disabled,QSpinBox::down-button:disabled{{background:transparent;}}")


def h(text, color=None, size=FS_BODY, bold=False, align=Qt.AlignLeft, wrap=True):
    """Quick label factory."""
    w = QLabel(text)
    c = color or TEXT
    # border:none -- QLabel is a QFrame subclass, so without it every label
    # inside a card picked up the card's own "QFrame{border:...}" rule and
    # drew a box around itself. A widget's own style beats inherited ones.
    s = f"color:{c};font-size:{size}px;background:transparent;border:none;"
    if bold: s += "font-weight:700;"
    w.setStyleSheet(s)
    # A horizontal-only alignment (the default AlignLeft) would also drop
    # QLabel's own vertical centring, drawing the text at the top whenever
    # the label is taller than it (header titles, "Subrace:" beside a
    # taller drop-down) -- so centre vertically unless told otherwise.
    if not (align & Qt.AlignVertical_Mask):
        align = align | Qt.AlignVCenter
    w.setAlignment(align)
    if wrap: w.setWordWrap(True)
    return w

# Every UI file used to define its own near-identical copy of this exact
# label factory under the name "_lbl" (sheet.py, wizard.py, main_window.py,
# levelup_panel.py, feature_dialog.py all had one). h() is the original of
# the bunch; this alias lets every file just `from .shared import _lbl` and
# delete its local copy, with zero call-site changes anywhere.
_lbl = h

def section_header(text, color=None):
    lbl = h(text.upper(), color or GOLD, FS_SMALL, bold=True)
    lbl.setStyleSheet(lbl.styleSheet() + f"letter-spacing:2px;padding-bottom:2px;")
    return lbl

def hline():
    f = QFrame(); f.setFrameShape(QFrame.HLine)
    f.setStyleSheet(f"color:{BORDER};background:{BORDER};max-height:1px;border:none;")
    return f

def card(accent=BORDER):
    """Styled card frame — a bordered QFrame with the standard SURF
    background. Was already defined here with a different (parent, color)
    signature, but never actually called anywhere; sheet.py had grown its
    own separate, differently-named `_card(accent=BORDER)` used 61 times
    instead. This adopts THAT signature (the one actually in use) as the
    canonical one, so sheet.py's existing `_card(...)` call sites need no
    changes — just `_card = card` after importing this."""
    f = QFrame()
    f.setStyleSheet(f"QFrame{{background:{SURF};border:1px solid {accent};border-radius:10px;}}")
    return f

# Same reasoning as _lbl above: sheet.py's own `_card` and this module's
# `card` were the same shape, just never unified. Alias, not a rename, so
# every existing `_card(...)` call site across the app keeps working.
_card = card


_DEFAULT_H = object()     # _btn's height when none is given: 28


def _btn(label, color=None, *, variant="cta", height=_DEFAULT_H, width=None,
         radius=6, padding=None, bold=True, font_size=None, tooltip="",
         enabled=True, bg_alpha=None, border_alpha=None, text_color=None,
         hover_text=None, hover_bg_alpha=None, min_height0=False,
         border_width=None):
    """Shared QPushButton factory covering the ~4 button "shapes" used
    at call sites app-wide, each a variation on one of these with only
    the accent color (and occasionally the alpha/text-color specifics
    below) actually differing. NOT a replacement for pill_btn() above
    (a distinct, already-shared solid/no-border/rounded-pill shape used
    for the most prominent CTAs like "Create New Character").

    variant="cta"     (default) — tinted background, thick 2px border
                       in the same color, hover FILLS to solid color.
                       The "Confirm"/"Level Up"/rest-button look.
                       `color` required.
    variant="chip"     — lighter tint, thin 1px border, hover tints
                       further (never fills solid). Small in-a-row
                       action buttons (Identity/Class-Manager buttons,
                       toolbar icons with a color). `color` required.
    variant="neutral"  — SURF2 background, BORDER2 border, TEXT2 text,
                       SURF3/TEXT on hover. Cancel/Back/Skip buttons.
                       `color` is ignored.
    variant="ghost"    — transparent background, thin BORDER border,
                       tints toward `color` on hover. Small icon
                       buttons (dice roll buttons). `color` required
                       (used only for the hover tint).
    variant="danger"   — same shape as "cta", defaults `color` to
                       CRIMSON when not given (destructive actions).

    Every hand-rolled call site this replaces used the same handful of
    shapes above, but not always the exact same alpha/text-color pick
    (e.g. some "cta" buttons use a brighter "2"-suffixed text color
    like CRIM2/TEAL2 instead of the base color, some hover to white
    text instead of the page background). Rather than one rigid look,
    the shape is fixed per variant and these are the parts that vary:
    bg_alpha/border_alpha/hover_bg_alpha (ints, e.g. 0x33) and
    text_color/hover_text (full color strings) override the variant's
    defaults when the original call site used something else.
    """
    # (only a height asked for is written into the style sheet: callers
    # that copy the style sheet onto a button of their own size set theirs)
    asked_h = height is not _DEFAULT_H
    if not asked_h:
        height = 28
    if variant == "danger" and color is None:
        color = CRIMSON
    if variant != "neutral" and color is None:
        raise ValueError(f"_btn(variant={variant!r}) requires a color")

    btn = QPushButton(label)
    if height: btn.setFixedHeight(height)
    if width: btn.setFixedWidth(width)
    if tooltip: btn.setToolTip(tooltip)
    if not enabled: btn.setEnabled(False)

    weight = "font-weight:700;" if bold else ""
    fs = f"font-size:{font_size}px;" if font_size else ""
    mh = "min-height:0px;" if min_height0 else ""
    if min_height0 and height and asked_h:
        # exactly `height` tall: a style sheet's min-height outranks
        # setFixedHeight, so "min-height:0" alone let the button shrink to
        # its text (a 28 drawn 22), and the app's min-height stretched others
        bw_ = (border_width if border_width is not None
               else 2 if variant in ("cta", "danger") else 1)
        pad_ = padding or {"cta": "4px 20px", "danger": "4px 20px", "chip": "2px 10px",
                           "neutral": "5px 10px", "ghost": "0px"}.get(variant, "0px")
        try:
            pv = int(str(pad_).split()[0].replace("px", ""))
        except ValueError:
            pv = 0
        inner = max(0, height - 2 * bw_ - 2 * pv)
        mh = f"min-height:{inner}px;max-height:{inner}px;"

    if variant in ("cta", "danger"):
        pad = padding or "4px 20px"
        bw = border_width if border_width is not None else 2
        bg_a = bg_alpha if bg_alpha is not None else 0x33
        border = qa(color, border_alpha) if border_alpha is not None else color
        # text that reads (WCAG AA) on the tint over a card, and on the
        # solid colour it fills to on hover
        txt = readable(text_color or color, *(tint(u, color, bg_a) for u in (SURF, SURF2, SURF3)))
        hov_txt = hover_text if hover_text is not None else BG
        if contrast(hov_txt, color) < 4.5:
            hov_txt = on_fill(color)
        btn.setStyleSheet(
            f"QPushButton{{background:{qa(color,bg_a)};border:{bw}px solid {border};"
            f"border-radius:{radius}px;color:{txt};{weight}{fs}{mh}padding:{pad};}}"
            f"QPushButton:hover{{background:{color};color:{hov_txt};}}")
    elif variant == "chip":
        pad = padding or "2px 10px"
        bw = border_width if border_width is not None else 1
        bg_a = bg_alpha if bg_alpha is not None else 0x22
        bor_a = border_alpha if border_alpha is not None else 0x66
        hov_a = hover_bg_alpha if hover_bg_alpha is not None else 0x55
        txt = readable(text_color or color, *(tint(u, color, bg_a) for u in (SURF, SURF2, SURF3)))
        hov_txt = readable(txt, *(tint(u, color, hov_a) for u in (SURF, SURF2, SURF3)))
        btn.setStyleSheet(
            f"QPushButton{{background:{qa(color,bg_a)};border:{bw}px solid {qa(color,bor_a)};"
            f"border-radius:{radius}px;color:{txt};{weight}{fs}{mh}padding:{pad};}}"
            f"QPushButton:hover{{background:{qa(color,hov_a)};border-color:{color};color:{hov_txt};}}")
    elif variant == "neutral":
        pad = padding or "5px 10px"
        btn.setStyleSheet(
            f"QPushButton{{background:{SURF2};border:1px solid {BORDER2};"
            f"border-radius:{radius}px;color:{TEXT2};{weight}{fs}{mh}padding:{pad};}}"
            f"QPushButton:hover{{background:{SURF3};color:{TEXT};}}")
    elif variant == "ghost":
        pad = padding or "0px"
        bor_a = border_alpha  # None -> plain BORDER, matching the original ghost shape
        border = qa(BORDER, bor_a) if bor_a is not None else BORDER
        hov_a = hover_bg_alpha if hover_bg_alpha is not None else 0x33
        btn.setStyleSheet(
            f"QPushButton{{background:transparent;border:1px solid {border};"
            f"border-radius:{radius}px;{fs or f'font-size:{FS_SMALL}px;'}padding:{pad};{mh or 'min-height:0px;'}}}"
            f"QPushButton:hover{{background:{qa(color,hov_a)};border-color:{color};}}")
    else:
        raise ValueError(f"_btn: unknown variant {variant!r}")
    return btn


def _pill(label, value, color, width=96):
    """Small bordered stat block: big value + title below. Generalizes
    what CharacterSheet._make_stat_pill()/_make_xp_pill() were building
    ad hoc — those become thin wrappers around this. Returns the QFrame
    with a `._val` QLabel attribute for later `.setText()` updates,
    matching the contract every existing stat-pill call site already
    depends on (AC/HP/Initiative/Prof Bonus/Speed/XP)."""
    f = QFrame()
    f.setStyleSheet(f"QFrame{{background:{SURF};border:2px solid {qa(color,0x55)};border-radius:10px;}}")
    f.setFixedHeight(52); f.setMinimumWidth(width)
    lay = QVBoxLayout(f); lay.setContentsMargins(10,4,10,4); lay.setSpacing(0)
    val = h(str(value), color, FS_TITLE, bold=True, align=Qt.AlignCenter, wrap=False)
    ttl = h(label, TEXT3, FS_TINY, align=Qt.AlignCenter, wrap=False)
    lay.addWidget(val); lay.addWidget(ttl)
    f._val = val
    return f


def exact_height(btn, height: int, border: int = 1):
    """Makes a button exactly `height` tall whatever its style sheet says
    (a style sheet's min-height outranks setFixedHeight, which is why
    buttons set to one height were drawn at another). The sizes in use:
    28 a chip or filter, 32 a button on a row, 40 an action button,
    54 the button along a page's foot."""
    inner = max(0, height - 2 * border)
    btn.setStyleSheet(btn.styleSheet() +
                      f"QPushButton{{min-height:{inner}px;max-height:{inner}px;"
                      f"padding-top:0px;padding-bottom:0px;}}")
    btn.setFixedHeight(height)
    return btn


def pill_btn(text, bg=None, fg=None, hover=None):
    """Styled button: a solid fill, its text whichever of white or the page
    colour reads on it."""
    btn = QPushButton(text)
    bg = bg or INDIGO
    h_color = hover or IND2
    fg = fg if fg is not None and contrast(fg, bg) >= 4.5 else on_fill(bg)
    btn.setStyleSheet(
        f"QPushButton{{background:{bg};border:none;border-radius:8px;color:{fg};"
        f"font-weight:700;font-size:{FS_BODY}px;padding:9px 20px;}}"
        f"QPushButton:hover{{background:{h_color};color:{on_fill(h_color)};}}"
        f"QPushButton:pressed{{background:{BG};}}"
        f"QPushButton:disabled{{background:{SURF3};color:{TEXT3};}}"
    )
    return btn

def badge(text, bg=None, size=FS_SMALL):
    bg = bg or INDIGO
    lbl = QLabel(text)
    lbl.setStyleSheet(
        f"background:{bg};color:{on_fill(bg)};font-size:{size}px;font-weight:700;"
        f"border-radius:{size}px;padding:2px 8px;"
    )
    lbl.setFixedHeight(size + 8)
    return lbl

class PulseDot(QWidget):
    """A small dot with a soft halo that breathes in and out while
    active -- marks something that needs the player's attention (the
    character sheet's Choices tab while level-up choices are pending).
    Painted directly rather than styled, so tab-bar/theme stylesheets
    can't override it; the animation only runs while it's active."""

    def __init__(self, color, diameter=8, period_ms=1400, parent=None):
        super().__init__(parent)
        self._color = QColor(color)
        self._d = diameter
        self._t = 0.0
        self.setFixedSize(diameter * 3, diameter * 3)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self._anim = QVariantAnimation(self)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setDuration(period_ms)
        self._anim.setLoopCount(-1)
        self._anim.valueChanged.connect(self._on_tick)
        self.hide()

    def _on_tick(self, value):
        self._t = float(value)
        self.update()

    def set_active(self, active: bool):
        self.setVisible(active)
        if active and self._anim.state() != QAbstractAnimation.Running:
            self._anim.start()
        elif not active:
            self._anim.stop()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        cx, cy = self.width() / 2, self.height() / 2
        out = QEasingCurve(QEasingCurve.OutCubic).valueForProgress(self._t)
        # Halo: grows and fades out each cycle.
        r = self._d / 2 * (1 + 1.4 * out)
        halo = QColor(self._color)
        halo.setAlphaF(0.55 * (1 - out))
        p.setBrush(halo)
        p.drawEllipse(QRectF(cx - r, cy - r, 2 * r, 2 * r))
        # Core dot: dims and brightens in step with the halo.
        breathe = QEasingCurve(QEasingCurve.InOutSine).valueForProgress(abs(1 - 2 * self._t))
        dot = QColor(self._color)
        dot.setAlphaF(0.45 + 0.55 * breathe)
        p.setBrush(dot)
        r = self._d / 2
        p.drawEllipse(QRectF(cx - r, cy - r, 2 * r, 2 * r))
        p.end()


class BigStatBox(QFrame):
    """Large stat display box: big number + label below."""
    def __init__(self, label, value="—", color=None, parent=None):
        super().__init__(parent)
        self._color = color or IND2
        self.setStyleSheet(
            f"QFrame{{background:{SURF2};border:2px solid {BORDER};border-radius:10px;}}"
        )
        lay = QVBoxLayout(self); lay.setContentsMargins(10,10,10,8); lay.setSpacing(2)
        self._val_lbl = QLabel(str(value))
        self._val_lbl.setAlignment(Qt.AlignCenter)
        # Most values here are short (a number, "+2", "30 ft"), but Senses
        # can be a real sentence ("Darkvision 60 ft, Blindsight 10 ft") --
        # at the fixed 20pt size that just got clipped by the box's fixed
        # width instead of wrapping. Word-wrap plus a smaller font for
        # longer text keeps every value fully visible instead of cut off.
        f = QFont(); f.setBold(True)
        f.setPointSize(20 if len(str(value)) <= 8 else 12)
        self._val_lbl.setFont(f)
        self._val_lbl.setWordWrap(True)
        self._val_lbl.setStyleSheet(f"color:{self._color};background:transparent;border:none;")
        self._ttl_lbl = QLabel(label)
        self._ttl_lbl.setAlignment(Qt.AlignCenter)
        self._ttl_lbl.setStyleSheet(f"color:{TEXT2};font-size:{FS_SMALL}px;font-weight:700;background:transparent;border:none;letter-spacing:1px;")
        lay.addWidget(self._val_lbl); lay.addWidget(self._ttl_lbl)

    def set_val(self, v):
        v = str(v)
        self._val_lbl.setText(v)
        f = self._val_lbl.font(); f.setPointSize(20 if len(v) <= 8 else 12)
        self._val_lbl.setFont(f)
    def set_color(self, c):
        self._color = c
        self._val_lbl.setStyleSheet(f"color:{c};background:transparent;border:none;")

class AbilityBlock(QFrame):
    """One ability score block: name / score / modifier."""
    changed = Signal(str, int)   # (ability, new_score)
    roll_requested = Signal(str)  # (ability) -- raw ability check, d20 + mod

    def __init__(self, ab, score=10, editable=True, parent=None):
        super().__init__(parent)
        self.ab = ab
        self._editable = editable
        self.setStyleSheet(
            f"QFrame{{background:{SURF2};border:2px solid {BORDER};border-radius:12px;}}"
            f"QFrame:hover{{border-color:{BORDER2};}}"
        )
        self.setFixedWidth(120)
        lay = QVBoxLayout(self); lay.setContentsMargins(8,8,8,10); lay.setSpacing(4)

        # Ability name
        name_lbl = h(ab, TEXT2, FS_SMALL, bold=True, align=Qt.AlignCenter, wrap=False)
        lay.addWidget(name_lbl)

        # Score spinbox or label
        if editable:
            self._score_spin = QSpinBox()
            self._score_spin.setRange(1, 20)
            self._score_spin.setValue(score)
            self._score_spin.setAlignment(Qt.AlignCenter)
            # (no NoButtons: under the theme that leaves the number a 1px
            # sliver, so the score was invisible; SPIN_NO_BUTTONS below
            # hides the buttons instead)
            self._score_spin.setStyleSheet(
                f"QSpinBox{{font-size:{FS_STAT}px;font-weight:700;color:{TEXT};"
                f"border:none;background:transparent;text-align:center;padding:0;"
                f"min-height:{FS_STAT + 12}px;}}" + SPIN_NO_BUTTONS
            )
            self._score_spin.setMinimumHeight(FS_STAT + 12)
            def _on_spin_change(v, self=self):
                mod = (v - 10) // 2
                self._mod_lbl.setText(sign(mod))
                self._mod_lbl.setStyleSheet(
                    f"color:{TEAL2 if mod >= 0 else CRIM2};font-size:{FS_TITLE}px;"
                    f"font-weight:700;background:transparent;")
                self.changed.emit(self.ab, v)
            self._score_spin.valueChanged.connect(_on_spin_change)
            lay.addWidget(self._score_spin)
        else:
            self._score_lbl = h(str(score), TEXT, FS_STAT, bold=True, align=Qt.AlignCenter)
            lay.addWidget(self._score_lbl)

        # Modifier
        mod = (score - 10) // 2
        self._mod_lbl = h(sign(mod), TEAL2 if mod >= 0 else CRIM2, FS_TITLE, bold=True, align=Qt.AlignCenter)
        lay.addWidget(self._mod_lbl)

        # Dice roll button — raw ability check (d20 + mod, no proficiency).
        # Only on the sheet's read-only blocks (editable=False): the
        # wizard's blocks (editable=True) are mid-creation, still being
        # assigned, so there's nothing real yet to roll. Same button
        # style/role as the Skills/Saves rows' roll buttons.
        self._roll_btn = None
        if not editable:
            # (a proper button: it was a 14px sliver under the modifier.
            # Its height is in the stylesheet, so a re-polish keeps it.)
            self._roll_btn = QPushButton(" Roll")
            _icons.set_button_icon(self._roll_btn, "dice", 15)
            self._roll_btn.setCursor(Qt.PointingHandCursor)
            self._roll_btn.setToolTip(f"Roll {ab} check ({sign(mod)})")
            self._roll_btn.setAccessibleName(f"Roll {ab} check")
            self._roll_btn.setStyleSheet(
                f"QPushButton{{background:{qa(TEAL,0x18)};border:1px solid {BORDER2};color:{TEXT2};"
                f"border-radius:6px;font-size:{FS_SMALL}px;font-weight:700;padding:0px;"
                f"min-height:26px;max-height:26px;}}"
                f"QPushButton:hover{{background:{qa(TEAL,0x44)};border-color:{TEAL};color:{TEXT};}}")
            self._roll_btn.clicked.connect(lambda checked=False: self.roll_requested.emit(self.ab))
            lay.addWidget(self._roll_btn)

    def set_score(self, v):
        if self._editable:
            self._score_spin.blockSignals(True)
            self._score_spin.setValue(v)
            self._score_spin.blockSignals(False)
        else:
            self._score_lbl.setText(str(v))
        mod = (v - 10) // 2
        self._mod_lbl.setText(sign(mod))
        self._mod_lbl.setStyleSheet(
            f"color:{TEAL2 if mod >= 0 else CRIM2};font-size:{FS_TITLE}px;font-weight:700;background:transparent;"
        )
        if self._roll_btn:
            self._roll_btn.setToolTip(f"Roll {self.ab} check ({sign(mod)})")

    def value(self):
        return self._score_spin.value() if self._editable else int(self._score_lbl.text())


def _spell_tooltip(spell: dict) -> str:
    """Full spell description for hover tooltips."""
    name = spell.get("name", "Spell")
    lvl = spell.get("level", 0)
    lvl_s = "Cantrip" if lvl == 0 else f"Level {lvl}"
    parts = [
        f"{name} ({lvl_s})",
        f"School: {spell.get('school', '?')}",
        f"Casting Time: {spell.get('casting_time', spell.get('cast_time', '?'))}",
        f"Range: {spell.get('range', '?')}",
        f"Components: {spell.get('components', '?')}",
        f"Duration: {spell.get('duration', '?')}",
    ]
    if spell.get("concentration"):
        parts.append("Concentration: Yes")
    if spell.get("ritual"):
        parts.append("Ritual: Yes")
    desc = spell.get("desc", "")
    if desc:
        parts.append("")
        parts.append(desc)
    higher = spell.get("higher_levels", "")
    if higher:
        parts.append("")
        parts.append(f"At Higher Levels: {higher}")
    return "\n".join(parts)


def details_markdown(text: str) -> str:
    """A description (a spell's, a magic item's) as Markdown for
    show_details(). Its own line breaks stay -- Markdown runs single lines
    together, so a list of "• ..." lines would come out as one line -- and
    a table gets the blank line before it that Markdown needs."""
    lines = (text or "").replace("\r", "").split("\n")
    out = []
    for i, line in enumerate(lines):
        line = line.rstrip()
        is_row = line.lstrip("> ").startswith("|")
        prev = out[-1] if out else ""
        if is_row and prev.strip(" >") and not prev.lstrip("> ").startswith(("|", "#")):
            out.append(">" if line.startswith(">") else "")
        nxt = lines[i + 1].strip() if i + 1 < len(lines) else ""
        if line and nxt and not is_row and not nxt.lstrip("> ").startswith("|"):
            line += "  "    # Markdown's line break
        out.append(line)
    return "\n".join(out)


def spell_details_markdown(spell: dict) -> str:
    """A spell for show_details(): what kind of spell it is, how it's
    cast, then what it does."""
    lvl = spell.get("level", 0)
    kind = ["Cantrip" if lvl == 0 else f"Level {lvl}", spell.get("school", "").title()]
    kind += [tag for tag, on in (("Ritual", spell.get("ritual")),
                                 ("Concentration", spell.get("concentration"))) if on]
    facts = [("Casting time", spell.get("casting_time", spell.get("cast_time", ""))),
             ("Range", spell.get("range", "")), ("Duration", spell.get("duration", "")),
             ("Components", spell.get("components", ""))]
    parts = [f"### {spell.get('name', 'Spell')}", "*" + " · ".join(k for k in kind if k) + "*",
             "  \n".join(f"**{k}:** {v}" for k, v in facts if v),
             details_markdown(spell.get("desc", ""))]
    higher = spell.get("higher_levels") or spell.get("higher")
    if higher:
        parts.append(f"**At higher levels:** {details_markdown(higher)}")
    if spell.get("source"):
        parts.append(f"*Source: {spell['source']}*")
    return "\n\n".join(p for p in parts if p)


def item_details_markdown(detail: dict, extra: str = "") -> str:
    """An item for show_details(), from core/item_details.py item_detail():
    what kind of item it is, its facts a line each, then its description --
    the same page Android's View button opens. `extra` goes before the
    description (an owned manual's "Studied")."""
    kind = detail.get("subtitle", "")
    if detail.get("rarity") and kind == "Magic item":
        kind = f"{detail['rarity']} magic item"
    parts = [f"### {detail.get('name', '')}", f"*{kind}*" if kind else "",
             "  \n".join(detail.get("facts") or []), extra,
             details_markdown(detail.get("desc", ""))]
    return "\n\n".join(p for p in parts if p)


def show_details(parent, title: str, markdown: str):
    """The window a magnifying glass or a Details menu entry opens: the
    whole text, its tables, lists and line breaks as written, scrolling
    when it's long. It belongs to the top-level window rather than the row
    it was opened from, so that row's own style sheet doesn't reach it."""
    from PySide6.QtGui import QTextDocument, QTextCursor
    win = parent.window() if parent is not None else None
    dlg = QDialog(win)
    dlg.setWindowTitle(title)
    lay = QVBoxLayout(dlg)
    view = QTextBrowser()
    view.setOpenLinks(False)   # a few item notes carry links; nothing to open here
    lay.addWidget(view)
    buttons = QDialogButtonBox(QDialogButtonBox.Close)
    buttons.rejected.connect(dlg.reject)
    lay.addWidget(buttons)
    dlg.ensurePolished(); view.ensurePolished()   # the theme's font, before measuring
    doc = view.document()
    doc.setMarkdown(markdown, QTextDocument.MarkdownDialectGitHub | QTextDocument.MarkdownNoHTML)
    # a little space after each paragraph (Markdown's come out run together),
    # less between list items; table cells as they are
    block = doc.begin()
    while block.isValid():
        cur = QTextCursor(block)
        if cur.currentTable() is None:
            fmt = block.blockFormat()
            fmt.setBottomMargin(2 if block.textList() else 8)
            cur.setBlockFormat(fmt)
        block = block.next()
    # as tall as the text needs, up to most of the screen
    width = 580
    doc.setTextWidth(width - 80)
    screen = (win.screen() if win is not None else QApplication.primaryScreen()).availableGeometry()
    height = int(doc.size().height()) + 130
    dlg.resize(width, max(240, min(height, int(screen.height() * 0.8))))
    dlg.exec()


class SpellRow(QFrame):
    """One row in the spell list."""
    remove           = Signal(object)
    cast             = Signal(dict)
    cast_ritual      = Signal(dict)
    toggle_quick     = Signal(str, bool)   # (spell_name, pinned)
    prepared_toggled = Signal(object, bool)  # (row, checked)

    def __init__(self, spell, prepared=False, parent=None, locked=False, display_name=None,
                 preparable=True, removable=True):
        super().__init__(parent)
        self.spell = spell
        # Granted outside normal choice (a domain/oath/patron spell, a racial
        # or feat spell): always prepared, and it can't be removed -- it's
        # part of the class/race/feat, not a pick.
        self._locked = locked
        # False for a spell a class knows as its whole list (a Cleric's,
        # Druid's, Paladin's or Artificer's): no Remove, but it still
        # prepares and unprepares like any other.
        self._removable = removable and not locked
        # False when none of the character's classes prepares spells from
        # this one's list (a Warlock/Sorcerer/Bard/Ranger spell): it's just
        # known, so there's no Prepared box to show.
        self._preparable = preparable
        lvl = spell["level"]
        # Built fresh on every row, not a class attribute: a class-level
        # list literal is evaluated exactly once, at class-definition time
        # (this module's first import), so it would freeze to whatever
        # theme was active at app startup and never track a later switch.
        level_colors = [SURF3,TEAL,IND2,PURPLE,AMBER,GOLD,CRIMSON,"#8b0000","#6b0000","#4b0000"]
        lc = level_colors[min(lvl, 9)]
        self.setStyleSheet(
            f"QFrame{{background:{SURF};border:1px solid {BORDER};border-radius:7px;}}"
            f"QFrame:hover{{background:{SURF2};border-color:{BORDER2};}}"
        )
        lay = QHBoxLayout(self); lay.setContentsMargins(8,6,8,6); lay.setSpacing(8)

        # Level pill
        lvl_txt = "C" if lvl==0 else str(lvl)
        lvl_pill = h(lvl_txt, on_fill(lc), FS_SMALL, bold=True, align=Qt.AlignCenter, wrap=False)
        lvl_pill.setFixedSize(28,28)
        lvl_pill.setStyleSheet(f"background:{lc};color:{on_fill(lc)};border-radius:14px;font-size:{FS_SMALL}px;font-weight:700;")
        lay.addWidget(lvl_pill)

        # Prepared checkbox — cantrips are always available (PHB p.201), and
        # bonus spells granted outside the normal preparation system (a feat
        # like Magic Initiate, a racial trait, etc.) work the same way: the
        # character just knows/can cast them, with no daily prep choice and
        # no competing for room against ordinary prepared spells. Both get
        # locked checked+disabled rather than a meaningful toggle.
        self._prep_cb = QCheckBox()
        self._prep_cb.setChecked(prepared)
        if lvl == 0:
            self._prep_cb.setChecked(True)
            self._prep_cb.setEnabled(False)
            self._prep_cb.setToolTip("Cantrips are always available — no preparation needed")
        elif locked:
            self._prep_cb.setChecked(True)
            self._prep_cb.setEnabled(False)
            self._prep_cb.setToolTip(
                "Granted outside normal preparation (feat/racial/class bonus spell) — "
                "always available and doesn't count against your prepared spell limit.")
        elif preparable:
            self._prep_cb.setToolTip("Prepared")
            self._prep_cb.toggled.connect(lambda checked: self.prepared_toggled.emit(self, checked))
        if not preparable:
            # hidden but still taking its space, so names line up with
            # the rows that do have a box
            keep = self._prep_cb.sizePolicy(); keep.setRetainSizeWhenHidden(True)
            self._prep_cb.setSizePolicy(keep)
            self._prep_cb.setVisible(False)
        lay.addWidget(self._prep_cb)

        # Spell info
        info_col = QVBoxLayout(); info_col.setSpacing(1)
        name_row = QHBoxLayout(); name_row.setSpacing(6)
        self._name_lbl = h(display_name or spell["name"], TEXT, FS_BODY, bold=True, wrap=False)
        name_row.addWidget(self._name_lbl)
        if spell.get("concentration"):
            name_row.addWidget(badge("Conc", PURPLE, FS_TINY))
        if spell.get("ritual"):
            name_row.addWidget(badge("Rit", TEAL, FS_TINY))
        # Class-source badge — only shown for multiclass known-spell casters
        # (Sorcerer/Warlock etc.), set via set_class_tag() since attribution
        # can shift as spells are added/removed. Hidden by default.
        self._class_tag_lbl = badge("", TEXT3, FS_TINY)
        self._class_tag_lbl.setVisible(False)
        name_row.addWidget(self._class_tag_lbl)
        name_row.addStretch()
        info_col.addLayout(name_row)
        details = f"{spell.get('school','?')} · {spell.get('casting_time', spell.get('cast_time','?'))} · {spell.get('range','?')}"
        # One line when it fits, two when it wraps (a long range or casting
        # time in a narrow window): the label asks for the height its text
        # needs at the width it has, rather than always holding two lines.
        detail_lbl = h(details, TEXT2, FS_SMALL, wrap=True)
        self._detail_lbl = detail_lbl
        info_col.addWidget(detail_lbl)
        lay.addLayout(info_col, 1)

        tip = _spell_tooltip(spell)
        self.setToolTip(tip)
        for w in (lvl_pill, self._prep_cb, detail_lbl):
            w.setToolTip(tip)

        # Cast: on the row itself (the right-click menu has it too, and
        # casting as a ritual). Off while a spell that needs preparing isn't.
        self._cast_btn = QPushButton("Cast"); self._cast_btn.setFixedSize(56, 32)
        self._cast_btn.setAccessibleName(f"Cast {spell.get('name', 'spell')}")
        _ink = readable(IND2, SURF, SURF2)
        self._cast_btn.setStyleSheet(
            f"QPushButton{{background:{qa(INDIGO,0x22)};border:1px solid {INDIGO};border-radius:6px;"
            f"color:{_ink};font-size:{FS_SMALL}px;font-weight:700;min-height:0;padding:0;}}"
            f"QPushButton:hover{{background:{INDIGO};color:{on_fill(INDIGO)};}}"
            f"QPushButton:disabled{{background:transparent;border:1px dashed {BORDER2};color:{TEXT3};}}")
        self._cast_btn.clicked.connect(lambda: self.cast.emit(self.spell))
        self._prep_cb.toggled.connect(lambda *_: self._sync_cast_btn())
        lay.addWidget(self._cast_btn)
        self._sync_cast_btn()

        # Magnifying glass: the spell's details (right-click has them too)
        view = QPushButton(); view.setFixedSize(32, 32)
        view.setToolTip("Details"); view.setAccessibleName(f"Details of {spell.get('name', 'spell')}")
        _icons.set_button_icon(view, "search", 17)
        view.setStyleSheet(f"QPushButton{{background:transparent;border:1px solid transparent;border-radius:6px;"
                           f"min-height:0;padding:0;}}"
                           f"QPushButton:hover{{background:{qa(INDIGO,0x33)};border-color:{INDIGO};}}")
        view.clicked.connect(lambda: show_details(self, self.spell["name"], spell_details_markdown(self.spell)))
        lay.addWidget(view)

        # Star: pin to Quick Spells on Combat tab
        # (a drawn star, not the "☆" glyph: at this size the glyph didn't
        # show on the row at all)
        self._pinned = False
        self._star_btn = QPushButton(); self._star_btn.setFixedSize(32, 32)
        self._star_btn.setStyleSheet(
            f"QPushButton{{background:transparent;border:1px solid transparent;border-radius:6px;"
            f"min-height:0;padding:0;}}"
            f"QPushButton:hover{{background:{qa(GOLD,0x33)};border-color:{GOLD};}}")
        self._star_btn.clicked.connect(self._on_star)
        lay.addWidget(self._star_btn)
        self.set_pinned(False)

        # Remove button: a trash can
        rm = QPushButton(); rm.setFixedSize(32, 32)
        rm.setToolTip("Remove from list"); rm.setAccessibleName(f"Remove {spell.get('name', 'spell')}")
        _icons.set_button_icon(rm, "trash", 17)
        rm.setStyleSheet(f"QPushButton{{background:transparent;border:none;border-radius:6px;min-height:0;padding:0;}}"
                         f"QPushButton:hover{{background:{qa(CRIMSON,0x55)};}}")
        rm.clicked.connect(lambda: self.remove.emit(self))
        if not self._removable:
            # nothing to remove -- keep the gap, so the row's buttons still
            # line up with everyone else's
            sp_policy = rm.sizePolicy(); sp_policy.setRetainSizeWhenHidden(True); rm.setSizePolicy(sp_policy)
            rm.setVisible(False)
        lay.addWidget(rm)

    def set_display_name(self, text: str):
        """Update just the title label's text (Immersive Spells optional
        rule) -- leaves self.spell["name"] and everything else about the
        row (tooltip, context menu, cast/prep logic) untouched."""
        self._name_lbl.setText(text)

    def set_pinned(self, pinned: bool):
        self._pinned = pinned
        _icons.set_button_icon(self._star_btn, "star_solid" if pinned else "star", 17,
                               color=readable(GOLD2, SURF, SURF2) if pinned else TEXT2)
        self._star_btn.setToolTip("Pinned to the Combat tab: click to unpin" if pinned
                                  else "Pin to the Combat tab")
        self._star_btn.setAccessibleName(("Unpin " if pinned else "Pin ") + self.spell.get("name", "spell"))

    def set_class_tag(self, class_name):
        """Show/hide the small class-source badge (e.g. 'SORC', 'LOCK').
        Pass None to hide it (single-class casters don't need this)."""
        if not class_name:
            self._class_tag_lbl.setVisible(False)
            return
        abbrev = {"Sorcerer":"SORC", "Warlock":"LOCK", "Bard":"BARD",
                  "Ranger":"RNGR", "Fighter (EK)":"EK", "Rogue (AT)":"AT"}.get(
                      class_name, class_name[:4].upper())
        # the theme's colours now, not the ones at import (a theme switch)
        color = {"Sorcerer": INDIGO, "Warlock": PURPLE, "Bard": TEAL, "Ranger": GREEN,
                 "Fighter (EK)": AMBER, "Rogue (AT)": AMBER}.get(class_name, TEXT3)
        self._class_tag_lbl.setText(abbrev)
        self._class_tag_lbl.setStyleSheet(
            f"background:{color};color:{on_fill(color)};font-size:{FS_TINY}px;font-weight:700;"
            f"border-radius:{FS_TINY}px;padding:2px 8px;")
        self._class_tag_lbl.setToolTip(f"Counts against your {class_name} known-spells pool")
        self._class_tag_lbl.setVisible(True)

    def _on_star(self):
        self._pinned = not self._pinned
        self.set_pinned(self._pinned)
        self.toggle_quick.emit(self.spell["name"], self._pinned)

    def _sync_cast_btn(self):
        """Cast is on when the spell can be cast as it stands: prepared, or
        one that never needs preparing."""
        ready = self.is_ready()
        self._cast_btn.setEnabled(ready)
        self._cast_btn.setToolTip(f"Cast {self.spell.get('name', '')}" if ready
                                  else "Prepare it first (tick its box)")

    def is_prepared(self): return self._prep_cb.isChecked()
    def set_prepared(self, v): self._prep_cb.setChecked(v)
    def is_ready(self):
        """Castable without preparing: prepared, or never needs preparing."""
        return self._prep_cb.isChecked() or not self._preparable
    def set_can_ritual(self, v): self._can_ritual = bool(v)

    def contextMenuEvent(self, event):
        menu = QMenu(self)
        menu.setStyleSheet(f"QMenu{{background:{SURF2};border:2px solid {BORDER2};color:{TEXT};font-size:{FS_BODY}px;padding:4px;}}"
                           f"QMenu::item{{padding:8px 20px;border-radius:4px;}}"
                           f"QMenu::item:selected{{background:{INDIGO};color:{on_fill(INDIGO)};}}")
        detail_act = menu.addAction(_icons.icon("features"), f"Show Details: {self.spell['name']}")
        menu.addSeparator()
        cast_act  = menu.addAction(_icons.icon("spells"), f"Cast {self.spell['name']}")
        if not self.is_ready():
            # a prepared caster's leveled spell has to be prepared first
            cast_act.setText(f"Cast {self.spell['name']} (prepare it first)")
            cast_act.setEnabled(False)
        ritual_act = None
        if self.spell.get("ritual") and getattr(self, "_can_ritual", False):
            ritual_act = menu.addAction(
                _icons.icon("features"), f"Cast {self.spell['name']} as Ritual (no slot, +10 min cast time)")
        # cantrips and granted spells are always prepared -- nothing to toggle
        prep_act = None
        if self.spell.get("level", 0) > 0 and not self._locked and self._preparable:
            prep_act = menu.addAction("✓  Toggle Prepared")
        star_act  = menu.addAction("★  Pin to Quick Spells" if not self._pinned else "☆  Unpin from Quick Spells")
        rm_act = None
        if not self._locked:
            menu.addSeparator()
            rm_act = menu.addAction(_icons.icon("trash"), "Remove from list")
        action = menu.exec(event.globalPos())
        if action is None:   # dismissed (and skipped entries above are None too)
            return
        if action == detail_act:
            show_details(self, self.spell["name"], spell_details_markdown(self.spell))
        elif action == cast_act:  self.cast.emit(self.spell)
        elif ritual_act is not None and action == ritual_act: self.cast_ritual.emit(self.spell)
        elif action == prep_act: self._prep_cb.setChecked(not self._prep_cb.isChecked())
        elif action == star_act: self._on_star()
        elif action == rm_act:  self.remove.emit(self)
