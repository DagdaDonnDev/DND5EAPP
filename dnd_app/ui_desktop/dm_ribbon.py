"""The map editor's ribbon (desktop), laid out the way Word's is: tabs of
groups, each group big buttons for the main things and small ones stacked
beside them, its name underneath (and ↘ to open its settings). As the
window narrows it squeezes in steps: first the small buttons lose their
names (their tips keep them), then the side groups fold into one button
each, a ▾ menu of what was in them."""
from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QFont, QFontMetricsF, QPainter, QColor
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QMenu, QSizePolicy, QStackedWidget, QToolButton,
                               QVBoxLayout, QWidget)

from dnd_app.ui_desktop import icons as _icons
from dnd_app.ui_desktop.style.theme import *


class Item:
    """One thing on the ribbon: a button, and a line in a folded group's menu.
    tool: the map tool it picks (its button then shows when that's in use);
    check: a function saying whether it's on (a switch)."""

    def __init__(self, text, icon, fn, key="", tip="", tool=None, check=None, menu=None):
        self.text, self.icon, self.fn, self.key = text, icon, fn, key
        self.tip, self.tool, self.check, self.menu = tip, tool, check, menu
        self.buttons = []


def _style(big):
    pad = "padding:2px 0 2px 0;" if big else "padding:0 6px;text-align:left;"
    return (f"QToolButton{{background:transparent;border:1px solid transparent;border-radius:{8 if big else 5}px;"
            f"color:{TEXT2};font-size:{FS_SMALL if not big else FS_SMALL - 1}px;font-weight:{700 if big else 600};{pad}}}"
            f"QToolButton:hover{{background:{SURF3};color:{TEXT};}}"
            f"QToolButton:checked{{background:{qa(TEAL, 0x40)};border-color:{TEAL};color:{TEXT};}}"
            f"QToolButton:disabled{{color:{TEXT3};}}"
            f"QToolButton::menu-indicator{{image:none;width:0;}}")


class BigButton(QToolButton):
    """A main thing: its icon over its name, its key in the corner."""

    def __init__(self, it: Item):
        super().__init__()
        self.it, self.key = it, it.key
        f = QFont(); f.setPixelSize(FS_SMALL - 1); f.setBold(True)
        words = it.text.split(" ")
        # a long name goes onto two lines
        if len(it.text) > 9 and len(words) > 1:
            cut = max(range(1, len(words)), key=lambda i: -abs(len(" ".join(words[:i])) - len(" ".join(words[i:]))))
            text = " ".join(words[:cut]) + "\n" + " ".join(words[cut:])
        else:
            text = it.text
        w = max(QFontMetricsF(f).horizontalAdvance(line) for line in text.split("\n")) + 16
        self.setText(text + (" ▾" if it.menu else ""))
        self.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        _icons.set_button_icon(self, it.icon, 24)
        self.setFixedSize(max(60, round(w)), 70)
        self.setStyleSheet(_style(True))
        self.setCursor(Qt.PointingHandCursor)
        self.setAccessibleName(it.text)
        self.setToolTip((f"{it.text}  ({it.key})" if it.key else it.text) + (f"\n{it.tip}" if it.tip else ""))
        if it.menu is not None:
            self.setPopupMode(QToolButton.InstantPopup)
            self.setMenu(_live_menu(self, it))
        else:
            self.clicked.connect(lambda _c=False: it.fn())
        if it.tool or it.check:
            self.setCheckable(True)
        it.buttons.append(self)

    def paintEvent(self, e):
        super().paintEvent(e)
        if self.key and len(self.key) <= 2:
            p = QPainter(self)
            f = QFont(); f.setPixelSize(FS_TINY - 1); f.setBold(True); p.setFont(f)
            p.setPen(QColor(TEXT3))
            p.drawText(self.rect().adjusted(0, 2, -4, 0), Qt.AlignTop | Qt.AlignRight, self.key)
            p.end()


class SmallButton(QToolButton):
    """A smaller thing: its icon beside its name (just the icon when squeezed)."""

    def __init__(self, it: Item):
        super().__init__()
        self.it = it
        self.setText(it.text)
        self.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        _icons.set_button_icon(self, it.icon, 16)
        self.setFixedHeight(24)
        self.setStyleSheet(_style(False))
        self.setCursor(Qt.PointingHandCursor)
        self.setAccessibleName(it.text)
        self.setToolTip((f"{it.text}  ({it.key})" if it.key else it.text) + (f"\n{it.tip}" if it.tip else ""))
        if it.menu is not None:
            self.setPopupMode(QToolButton.InstantPopup)
            self.setMenu(_live_menu(self, it))
        else:
            self.clicked.connect(lambda _c=False: it.fn())
        if it.tool or it.check:
            self.setCheckable(True)
        it.buttons.append(self)

    def set_names(self, on):
        self.setToolButtonStyle(Qt.ToolButtonTextBesideIcon if on else Qt.ToolButtonIconOnly)
        self.setFixedWidth(QWIDGETSIZE if on else 28)


QWIDGETSIZE = 16777215


def _live_menu(parent, it):
    """A button's menu, made afresh each time it opens (what's on the map now)."""
    m = QMenu(parent)

    def fill():
        m.clear()
        fresh = it.menu()
        m._fresh = fresh                     # (its actions live in it)
        for a in fresh.actions():
            m.addAction(a)
    m.aboutToShow.connect(fill)
    return m


class Group(QWidget):
    """A group: big buttons, small ones stacked three high beside them (and
    any other widgets, a box to pick from), its name underneath."""

    def __init__(self, caption, big=(), small=(), extra=(), fold=False, fold_icon=None, launch=None):
        super().__init__()
        self.caption, self.fold = caption, fold
        self.items = list(big) + list(small)
        self.small_btns = []
        lay = QHBoxLayout(self); lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(0)
        # the whole of it
        self.full = QWidget()
        fl = QVBoxLayout(self.full); fl.setContentsMargins(6, 4, 6, 0); fl.setSpacing(0)
        row = QHBoxLayout(); row.setSpacing(2); row.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        for it in big:
            row.addWidget(BigButton(it), 0, Qt.AlignTop)
        for i in range(0, len(small), 3):
            col = QVBoxLayout(); col.setSpacing(0); col.setAlignment(Qt.AlignTop)
            for it in small[i:i + 3]:
                b = SmallButton(it); self.small_btns.append(b)
                col.addWidget(b)
            col.addStretch(1)
            row.addLayout(col)
        for w in extra:
            row.addWidget(w, 0, Qt.AlignTop)
        fl.addLayout(row, 1)
        fl.addWidget(self._caption(launch))
        lay.addWidget(self.full)
        # folded: one button, its menu everything that was in it
        self.folded = QWidget()
        dl = QVBoxLayout(self.folded); dl.setContentsMargins(6, 4, 6, 0); dl.setSpacing(0)
        self._fold_btn = None
        if fold:
            it = Item(caption, fold_icon or (big[0].icon if big else "sliders"), lambda: None, menu=self._menu)
            self._fold_btn = BigButton(it)
            dl.addWidget(self._fold_btn, 0, Qt.AlignTop | Qt.AlignHCenter)
        dl.addStretch(1)
        dl.addWidget(self._caption(None))
        lay.addWidget(self.folded)
        self.folded.hide()
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Preferred)

    def _caption(self, launch):
        w = QWidget(); w.setFixedHeight(20)
        r = QHBoxLayout(w); r.setContentsMargins(0, 0, 0, 2); r.setSpacing(2)
        cap = QLabel(self.caption); cap.setAlignment(Qt.AlignCenter)
        cap.setStyleSheet(f"color:{TEXT3};font-size:{FS_TINY}px;background:transparent;border:none;")
        r.addStretch(1); r.addWidget(cap); r.addStretch(1)
        if launch is not None:
            b = QToolButton(); b.setText("↘"); b.setFixedSize(16, 16); b.setCursor(Qt.PointingHandCursor)
            b.setToolTip(f"{self.caption}: its settings, in the side bar")
            b.setAccessibleName(f"{self.caption} settings")
            b.setStyleSheet(f"QToolButton{{background:transparent;border:none;color:{TEXT3};font-size:{FS_TINY}px;}}"
                            f"QToolButton:hover{{color:{TEXT};}}")
            b.clicked.connect(launch)
            r.addWidget(b)
        return w

    def _menu(self):
        m = QMenu(self)
        m.aboutToShow.connect(lambda: self._fill_menu(m))
        return m

    def _fill_menu(self, m):
        m.clear()
        for it in self.items:
            if it.menu is not None:
                sub = it.menu(); sub.setTitle(it.text); sub.setIcon(_icons.icon(it.icon, 16))
                m.addMenu(sub)
                continue
            a = m.addAction(_icons.icon(it.icon, 16), it.text + (f"\t{it.key}" if it.key else ""))
            on = it.buttons[0].isChecked() if it.buttons and it.buttons[0].isCheckable() else None
            if on is not None:
                a.setCheckable(True); a.setChecked(on)
            a.setEnabled(not it.buttons or it.buttons[0].isEnabled())
            a.triggered.connect(lambda _c=False, it=it: it.fn())

    def set_tier(self, tier):
        for b in self.small_btns:
            b.set_names(tier == 0)
        folded = tier >= 2 and self.fold
        self.full.setVisible(not folded)
        self.folded.setVisible(folded)


class Ribbon(QFrame):
    """The tabs' groups, one tab showing; folds away (⌃) to give the map room."""
    collapsed_changed = Signal(bool)

    def __init__(self):
        super().__init__()
        self.setObjectName("dmRibbon")
        self.setStyleSheet(f"QFrame#dmRibbon{{background:{SURF2};border:1px solid {BORDER};border-radius:10px;}}"
                           f"QLabel{{border:none;background:transparent;}}")
        self.setFixedHeight(104)
        lay = QHBoxLayout(self); lay.setContentsMargins(4, 4, 4, 4); lay.setSpacing(0)
        self.stack = QStackedWidget()
        lay.addWidget(self.stack, 1)
        fold = QToolButton(); fold.setText("⌃"); fold.setFixedSize(22, 22)
        fold.setToolTip("Fold the ribbon away (a tab opens it again)"); fold.setAccessibleName("Fold the ribbon")
        fold.setStyleSheet(f"QToolButton{{background:transparent;border:none;color:{TEXT2};font-size:{FS_BODY}px;}}"
                           f"QToolButton:hover{{color:{TEXT};}}")
        fold.clicked.connect(lambda: self.set_collapsed(True))
        lay.addWidget(fold, 0, Qt.AlignBottom)
        self.tabs = {}               # name -> (page, [groups])
        self.tier = 0

    def add_tab(self, name, groups):
        page = QWidget()
        # no minimum width of its own: fit() folds the groups to the room there is,
        # so the window can still be made narrower than the tab at its fullest
        page.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        pl = QHBoxLayout(page); pl.setContentsMargins(0, 0, 0, 0); pl.setSpacing(0)
        for i, g in enumerate(groups):
            if i:
                sep = QFrame(); sep.setFixedWidth(1)
                sep.setStyleSheet(f"background:{BORDER};border:none;")
                pl.addWidget(sep)
            pl.addWidget(g)
        pl.addStretch(1)
        self.stack.addWidget(page)
        self.tabs[name] = (page, groups)

    def show_tab(self, name):
        self.stack.setCurrentWidget(self.tabs[name][0])
        if self.isHidden():
            self.set_collapsed(False)

    def set_collapsed(self, on):
        self.setVisible(not on)
        self.collapsed_changed.emit(on)

    def fit(self, width):
        """The least squeezing that fits the tab showing in width."""
        cur = self.stack.currentWidget()
        groups = next(g for p, g in self.tabs.values() if p is cur)
        for tier in (0, 1, 2):
            for p, gs in self.tabs.values():
                for g in gs:
                    g.set_tier(tier)
            need = sum(g.sizeHint().width() for g in groups) + len(groups) + 40
            if need <= width:
                break
        self.tier = tier
        return tier
