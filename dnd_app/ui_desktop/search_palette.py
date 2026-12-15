"""Search everywhere on the desktop (Ctrl+K on the sheet): one box over the
sheet that finds anything (core/search.py) and takes you there.

Enter (or a click) goes to where it lives: the tab, the part of the tab,
its search box filled in with the name and the row picked out. The
magnifying glass on a row (or Tab) opens its details instead. Ctrl+F still
searches just the tab you're on."""
from PySide6.QtCore import QEvent, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (QAbstractItemView, QAbstractScrollArea, QDialog, QFrame, QGraphicsDropShadowEffect, QHBoxLayout,
                               QLabel, QLineEdit, QListWidget, QListWidgetItem, QPushButton, QTabWidget,
                               QStackedWidget, QTreeWidget, QVBoxLayout, QWidget, QListView)

import dnd_app.ui_desktop.style.theme as T
from dnd_app.core import search as S
from dnd_app.ui_desktop import icons as _icons

KIND_COLOURS = {"page": "IND2", "spell": "INDIGO", "action": "AMBER", "item": "TEAL", "feature": "GOLD",
                "feat": "GOLD", "condition": "CRIMSON", "creature": "PURPLE"}

# where each kind's search box is, by the start of its placeholder text
_BOXES = {"spell:mine": ("Spells", "filter my spells"), "spell:browser": ("Spells", "search spells"),
          "item:mine": ("Inventory", "find in your inventory"), "item:equipment": ("Inventory", "search equipment"),
          "item:magic": ("Inventory", "search magic items"), "feature": ("Features", "find a feature"),
          "feat": ("Features", "search feats"), "creature:bestiary": ("Creatures", "search creatures")}


def _colour(kind):
    return getattr(T, KIND_COLOURS.get(kind, "IND2"))


class _Row(QWidget):
    """One result: its icon, name, the line about it, where it lives and
    the magnifying glass for its details."""

    def __init__(self, entry, on_details):
        super().__init__()
        self.entry = entry
        self.setAttribute(Qt.WA_StyledBackground, False)
        lay = QHBoxLayout(self); lay.setContentsMargins(10, 6, 8, 6); lay.setSpacing(12)
        col = _colour(entry["kind"])
        ic = QLabel(); ic.setFixedSize(32, 32); ic.setAlignment(Qt.AlignCenter)
        ic.setPixmap(_icons.pixmap(S.ICONS[entry["kind"]], 18, col))
        ic.setStyleSheet(f"background:{T.qa(col, 0x2e)};border-radius:8px;")
        lay.addWidget(ic)
        text = QVBoxLayout(); text.setSpacing(0)
        name = QLabel(entry["name"])
        name.setStyleSheet(f"color:{T.TEXT if entry['owned'] else T.TEXT2};font-size:{T.FS_BODY}px;"
                           f"font-weight:700;background:transparent;")
        text.addWidget(name)
        if entry["sub"]:
            sub = QLabel(entry["sub"])
            sub.setStyleSheet(f"color:{T.TEXT2 if entry['owned'] else T.TEXT3};font-size:{T.FS_SMALL}px;"
                              f"background:transparent;")
            text.addWidget(sub)
        lay.addLayout(text, 1)
        self.where = QLabel(entry["where"])
        self.where.setStyleSheet(f"color:{T.TEXT3};font-size:{T.FS_SMALL - 1}px;background:transparent;")
        lay.addWidget(self.where)
        if entry["kind"] != "page":
            det = QPushButton()
            det.setObjectName("searchDetails")
            det.setToolTip("Details (Tab)")
            det.setAccessibleName(f"Details of {entry['name']}")
            _icons.set_button_icon(det, "search", 15)
            det.setFixedSize(30, 30)
            det.setStyleSheet(f"QPushButton{{background:transparent;border:1px solid transparent;border-radius:7px;"
                              f"min-height:0px;max-height:28px;padding:0;}}"
                              f"QPushButton:hover{{background:{T.SURF2};border-color:{T.BORDER2};}}")
            det.clicked.connect(lambda: on_details(entry))
            lay.addWidget(det)

    def set_selected(self, on):
        self.where.setStyleSheet(f"color:{T.IND2 if on else T.TEXT3};font-size:{T.FS_SMALL - 1}px;"
                                 f"background:transparent;")


class SearchPalette(QDialog):
    def __init__(self, sheet):
        win = sheet.window()
        super().__init__(win)
        self.sheet = sheet
        self.setObjectName("searchPalette")
        self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setModal(True)
        self.index = S.build_index(sheet.char)

        outer = QVBoxLayout(self); outer.setContentsMargins(16, 16, 16, 16)
        card = QFrame(); card.setObjectName("searchCard")
        card.setStyleSheet(f"QFrame#searchCard{{background:{T.SURF};border:1px solid {T.BORDER2};border-radius:12px;}}")
        sh = QGraphicsDropShadowEffect(card); sh.setBlurRadius(36); sh.setOffset(0, 10); sh.setColor(QColor(0, 0, 0, 170))
        card.setGraphicsEffect(sh)
        outer.addWidget(card)
        v = QVBoxLayout(card); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(0)

        top = QFrame(); top.setObjectName("searchTop")
        top.setStyleSheet(f"QFrame#searchTop{{border:none;border-bottom:1px solid {T.BORDER};background:transparent;}}")
        tl = QHBoxLayout(top); tl.setContentsMargins(16, 8, 12, 8); tl.setSpacing(10)
        icon = QLabel(); icon.setPixmap(_icons.pixmap("search", 20, T.GOLD2)); icon.setStyleSheet("background:transparent;")
        tl.addWidget(icon)
        self.box = QLineEdit()
        self.box.setObjectName("searchEverywhereBox")
        self.box.setAccessibleName("Search everywhere")
        self.box.setPlaceholderText("Search spells, actions, items, features, creatures…")
        self.box.setStyleSheet(f"QLineEdit{{background:transparent;border:none;color:{T.TEXT};"
                               f"font-size:{T.FS_HEAD}px;padding:4px 0;min-height:30px;}}")
        self.box.textChanged.connect(self._refill)
        self.box.installEventFilter(self)
        tl.addWidget(self.box, 1)
        esc = QLabel("Esc"); esc.setStyleSheet(self._kbd())
        tl.addWidget(esc)
        v.addWidget(top)

        self.list = QListWidget()
        self.list.setObjectName("searchResults")
        self.list.setFrameShape(QFrame.NoFrame)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setSelectionMode(QAbstractItemView.SingleSelection)
        self.list.setFocusPolicy(Qt.NoFocus)
        self.list.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.list.setStyleSheet(
            f"QListWidget{{background:transparent;border:none;padding:6px 8px;outline:0;}}"
            f"QListWidget::item{{border:1px solid transparent;border-radius:8px;margin:0;padding:0;}}"
            f"QListWidget::item:selected{{background:{T.SURF3};border-color:{T.BORDER2};}}"
            f"QListWidget::item:hover:!selected{{background:{T.SURF2};}}")
        self.list.itemClicked.connect(lambda it: self._go(it.data(Qt.UserRole)) if it.data(Qt.UserRole) else None)
        self.list.currentItemChanged.connect(self._on_current)
        v.addWidget(self.list, 1)

        self.hint = QLabel()
        self.hint.setStyleSheet(f"color:{T.TEXT3};font-size:{T.FS_SMALL}px;background:transparent;padding:18px 18px;")
        self.hint.setWordWrap(True)
        v.addWidget(self.hint)

        foot = QFrame(); foot.setObjectName("searchFoot")
        foot.setStyleSheet(f"QFrame#searchFoot{{background:{T.SURF2};border:none;border-top:1px solid {T.BORDER};"
                           f"border-bottom-left-radius:12px;border-bottom-right-radius:12px;}}"
                           f"QLabel{{background:transparent;color:{T.TEXT3};font-size:{T.FS_SMALL - 1}px;}}")
        fl = QHBoxLayout(foot); fl.setContentsMargins(16, 8, 16, 8); fl.setSpacing(16)
        fl.addWidget(QLabel("↑ ↓  choose"))
        fl.addWidget(QLabel("Enter  go there"))
        fl.addWidget(QLabel("Tab or the magnifying glass  details"))
        fl.addStretch(1)
        self.found = QLabel("")
        fl.addWidget(self.found)
        v.addWidget(foot)
        self._refill("")

    @staticmethod
    def _kbd():
        return (f"color:{T.TEXT2};font-size:{T.FS_SMALL - 1}px;border:1px solid {T.BORDER};border-bottom-width:2px;"
                f"border-radius:5px;padding:1px 6px;background:{T.SURF2};")

    # ── where it sits: over the top of the window, centred ──
    def place(self):
        win = self.parentWidget()
        w = min(700, max(480, win.width() - 120))
        h = min(620, max(320, win.height() - 140))
        self.resize(w + 32, h + 32)
        g = win.geometry()
        self.move(g.x() + (g.width() - self.width()) // 2, g.y() + 54)

    def run(self):
        self.place()
        self.box.setFocus()
        return self.exec()

    # ── the results ──
    def _refill(self, text):
        self.list.clear()
        results = S.search(self.index, text)
        first = None
        for kind, rows in results:
            head = QListWidgetItem(S.HEADINGS[kind])
            head.setFlags(Qt.NoItemFlags)
            head.setForeground(QColor(T.GOLD))
            f = head.font(); f.setBold(True); f.setPixelSize(T.FS_SMALL - 1); f.setLetterSpacing(QFont.AbsoluteSpacing, 0.8)
            head.setFont(f)
            self.list.addItem(head)
            for e in rows:
                it = QListWidgetItem()
                it.setData(Qt.UserRole, e)
                row = _Row(e, self._details)
                it.setSizeHint(row.sizeHint())
                self.list.addItem(it)
                self.list.setItemWidget(it, row)
                first = first or it
        n = S.count(results)
        self.list.setVisible(n > 0)
        if len(" ".join(text.split())) < 2:
            self.hint.setText("Type a spell, an action, an item, a feature, a condition, a creature or a page.")
        else:
            self.hint.setText(f"Nothing found for “{text.strip()}”.")
        self.hint.setVisible(n == 0)
        self.found.setText(f"{n} found" if n else "")
        if first is not None:
            self.list.setCurrentItem(first)

    def _on_current(self, cur, prev):
        for it, on in ((prev, False), (cur, True)):
            w = self.list.itemWidget(it) if it is not None else None
            if isinstance(w, _Row):
                w.set_selected(on)

    def _step(self, d):
        n = self.list.count()
        i = self.list.currentRow()
        for _ in range(n):
            i = (i + d) % n if n else 0
            it = self.list.item(i)
            if it is not None and it.data(Qt.UserRole):
                self.list.setCurrentItem(it)
                self.list.scrollToItem(it)
                return

    def eventFilter(self, obj, ev):
        if obj is self.box and ev.type() == QEvent.KeyPress:
            k = ev.key()
            if k in (Qt.Key_Down, Qt.Key_Up):
                self._step(1 if k == Qt.Key_Down else -1); return True
            if k in (Qt.Key_Return, Qt.Key_Enter):
                it = self.list.currentItem()
                if it is not None and it.data(Qt.UserRole):
                    self._go(it.data(Qt.UserRole))
                return True
            if k == Qt.Key_Tab:
                it = self.list.currentItem()
                if it is not None and it.data(Qt.UserRole):
                    self._details(it.data(Qt.UserRole))
                return True
            if k == Qt.Key_Escape:
                self.reject(); return True
        return super().eventFilter(obj, ev)

    def _go(self, entry):
        self.accept()
        QTimer.singleShot(0, lambda: go_to(self.sheet, entry))

    def _details(self, entry):
        self.accept()
        QTimer.singleShot(0, lambda: show_details(self.sheet, entry))


def open_search(sheet):
    SearchPalette(sheet).run()


# ── Going there ──────────────────────────────────────────────────────────
def _tab(sheet, label):
    for i in range(sheet._tabs.count()):
        if sheet._tabs.tabText(i).replace("&&", "&") == label:
            sheet._tabs.setCurrentIndex(i)
            return sheet._tabs.widget(i)
    return None


def _reveal(w):
    """Make every tab and stacked page around w the one showing."""
    child, p = w, w.parentWidget()
    while p is not None:
        if isinstance(p, QStackedWidget):
            if p.indexOf(child) >= 0:
                p.setCurrentWidget(child)
                tabs = p.parentWidget()
                if isinstance(tabs, QTabWidget):
                    tabs.setCurrentWidget(child)
        child, p = p, p.parentWidget()


def _find_box(page, start):
    for box in page.findChildren(QLineEdit):
        if (box.placeholderText() or "").lower().startswith(start):
            return box
    return None


def flash(w, ms=1600):
    """A gold outline round w for a moment: here it is."""
    ring = QFrame(w)
    ring.setAttribute(Qt.WA_TransparentForMouseEvents)
    ring.setStyleSheet(f"background:transparent;border:2px solid {T.GOLD2};border-radius:9px;")
    ring.setGeometry(w.rect())
    ring.show(); ring.raise_()
    QTimer.singleShot(ms, ring.deleteLater)


def _pick_out(page, name) -> bool:
    """Select or outline what's called `name` on page (a list row, a card's
    title). False when it isn't showing."""
    for tree in page.findChildren(QTreeWidget):
        if not tree.isVisible():
            continue
        hits = tree.findItems(name, Qt.MatchExactly | Qt.MatchRecursive, 0)
        if hits:
            tree.setCurrentItem(hits[0]); tree.scrollToItem(hits[0])
            return True
    for lst in page.findChildren(QListWidget):
        if not lst.isVisible():
            continue
        hits = lst.findItems(name, Qt.MatchExactly)
        if hits:
            lst.setCurrentItem(hits[0]); lst.scrollToItem(hits[0])
            return True
    want = name.casefold()
    for lab in page.findChildren(QLabel):
        if lab.isVisible() and lab.text().strip().casefold() in (want, want + " (passive)"):
            # its card: the nearest frame round it that's card-sized
            card, p = lab, lab.parentWidget()
            while p is not None and p is not page:
                if isinstance(p, QFrame) and not isinstance(p, (QLabel, QAbstractScrollArea)) and p.width() >= 200:
                    card = p
                    break
                p = p.parentWidget()
            from PySide6.QtWidgets import QScrollArea
            p = card.parentWidget()
            while p is not None and not isinstance(p, QScrollArea):
                p = p.parentWidget()
            if p is not None:
                p.ensureWidgetVisible(card, 0, 40)
            QTimer.singleShot(60, lambda c=card: flash(c))
            return True
    return False


def go_to(sheet, entry):
    to, name = entry["to"], entry["name"]
    if to.startswith("tab:"):
        _tab(sheet, to[4:]); return
    if to.startswith("do:"):
        what = to[3:]
        win = sheet.window()
        if what == "rest":
            sheet._rest()
        elif what == "dice":
            getattr(win, "_open_dice_roller", lambda: None)()
        elif what == "settings":
            getattr(win, "_open_settings", lambda: None)()
        elif what == "export":
            sheet._export_dialog()
        elif what == "levelup":
            _tab(sheet, "Choices")
            if hasattr(sheet, "_open_level_up_or_multiclass"):
                sheet._open_level_up_or_multiclass()
        return
    if to.startswith("action:"):
        page = _tab(sheet, "Combat")
        tabs = getattr(sheet, "_action_tabs", None)
        if tabs is not None:
            for i in range(tabs.count()):
                if tabs.tabText(i) == to[7:]:
                    tabs.setCurrentIndex(i)
        QTimer.singleShot(80, lambda: _pick_out(page, name) or show_details(sheet, entry))
        return
    if to == "condition":
        show_details(sheet, entry); return
    if to == "creature:mine":
        page = _tab(sheet, "Creatures")
        QTimer.singleShot(80, lambda: _pick_out(page, name))
        return
    tab, start = _BOXES.get(to, (None, None))
    if tab is None:
        show_details(sheet, entry); return
    page = _tab(sheet, tab)
    box = _find_box(page, start) if page is not None else None
    if box is None:
        show_details(sheet, entry); return
    _reveal(box)
    before = box.text()
    box.setText(name)

    # (a list that filters as you type has redrawn by now; one that's
    # hidden by another filter -- a class's spell list -- goes back as it
    # was, and its details show instead)
    # look in the panel round this box, not its neighbour's browser
    near = box.parentWidget()
    while near is not None and near is not page and not any(
            v.isVisible() for v in near.findChildren(QAbstractScrollArea)):
        near = near.parentWidget()

    def then():
        if not _pick_out(near or page, name):
            box.setText(before)
            show_details(sheet, entry)
    QTimer.singleShot(120, then)


# ── Details ──────────────────────────────────────────────────────────────
def show_details(sheet, entry):
    kind, name = entry["kind"], entry["name"]
    from dnd_app.ui_desktop.shared import show_details as _md
    if kind == "page":
        go_to(sheet, entry)
    elif kind == "spell":
        from dnd_app.data.spells import get_spell
        sp = get_spell(name)
        if sp:
            sheet._show_spell_details(sp)
    elif kind == "item":
        sheet._show_item_details_for(name)
    elif kind == "condition":
        sheet._show_condition_details(name)
    elif kind == "creature":
        from dnd_app.data.bestiary_data import BESTIARY
        if name in BESTIARY:
            from dnd_app.ui_desktop.dialogs.bestiary import show_creature_details
            show_creature_details(sheet, name)
        else:
            go_to(sheet, entry)
    elif kind == "feat":
        from dnd_app.data.feats import get_feat
        f = get_feat(name) or {}
        bits = []
        if f.get("prereq"):
            bits.append(f"**Prerequisite:** {f['prereq']}")
        if f.get("special"):
            bits.append(f["special"])
        if f.get("source"):
            bits.append(f"*{f['source']}*")
        _md(sheet, name, "\n\n".join(bits) or name)
    else:      # an action or a feature: its own words
        _md(sheet, name, entry.get("text") or entry.get("sub") or name)
