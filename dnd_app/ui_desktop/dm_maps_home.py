"""The Map tab's start (desktop): every map of the campaign as a card with a
picture of it, filed in the DM's own categories (like folders) down the
left. New map, a map from a picture; a card's buttons open it, make a copy,
rename it or file it, and its ⋯ saves it to a file or deletes it."""
import json
import time

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPixmap
from PySide6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QMenu, QMessageBox,
                               QPushButton, QScrollArea, QSizePolicy, QVBoxLayout, QWidget)

from dnd_app.core import dm_map as M
from dnd_app.core import dm_notes as N
from dnd_app.ui_desktop import icons as _icons
from dnd_app.ui_desktop.shared import _btn, h as _h
from dnd_app.ui_desktop.style.theme import *

DEFAULT_CATS = ("Dungeons", "Wilderness", "Towns")
CAT_COLOURS = ("#e0a458", "#b197fc", "#38d9a9", "#74c0fc", "#ff8787", "#ffd43b", "#ced4da")
THUMB = QSize(640, 400)
RECENT = 5


def cats(state):
    return state.setdefault("map_cats", list(DEFAULT_CATS))


def cat_colour(state, name):
    c = cats(state)
    return CAT_COLOURS[c.index(name) % len(CAT_COLOURS)] if name in c else TEXT2


class CatRow(QPushButton):
    def __init__(self, icon, name, count, on, colour=None):
        super().__init__()
        self.setCheckable(True); self.setChecked(on); self.setCursor(Qt.PointingHandCursor)
        self.setAccessibleName(f"{name}, {count} map{'s' if count != 1 else ''}")
        lay = QHBoxLayout(self); lay.setContentsMargins(10, 0, 10, 0); lay.setSpacing(10)
        ic = QLabel(); ic.setPixmap(_icons.pixmap(icon, 16, GOLD2 if on else (colour or TEXT2)))
        nm = _h(name, GOLD2 if on else TEXT, FS_BODY, on, wrap=False)
        n = _h(str(count), TEXT2, FS_SMALL, wrap=False)
        for w in (ic, nm, n):
            w.setAttribute(Qt.WA_TransparentForMouseEvents)
        lay.addWidget(ic); lay.addWidget(nm, 1); lay.addWidget(n)
        self.setStyleSheet(f"QPushButton{{background:{qa(GOLD, 0x22) if on else 'transparent'};border:none;"
                           f"border-radius:8px;min-height:36px;max-height:36px;padding:0;}}"
                           f"QPushButton:hover{{background:{SURF2 if not on else qa(GOLD, 0x2e)};}}"
                           f"QPushButton:focus{{border:1px solid {GOLD};}}")


class MapCard(QFrame):
    """A map: its picture, its name, its size and floors, when; the picked
    one shows what you can do with it."""

    def __init__(self, home, i, m, on):
        super().__init__()
        self.home, self.i, self.m = home, i, m
        self.setObjectName("mapCard"); self.setCursor(Qt.PointingHandCursor)
        self.setFixedWidth(home.card_w)
        self.setStyleSheet(f"QFrame#mapCard{{background:{SURF};border:{2 if on else 1}px solid "
                           f"{GOLD if on else BORDER};border-radius:12px;}} QLabel{{border:none;background:transparent;}}")
        lay = QVBoxLayout(self); lay.setContentsMargins(0, 0, 0, 10); lay.setSpacing(4)
        ph = round(home.card_w * 0.6)
        self.setFixedHeight(ph + 150)          # (all alike, room kept for the picked one's buttons)
        pic = QLabel(); pic.setFixedHeight(ph); pic.setAlignment(Qt.AlignCenter)
        pix = home.page.map_thumb(i)
        if pix is not None:
            big = pix.scaled(home.card_w - 4, ph, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
            pic.setPixmap(big.copy((big.width() - (home.card_w - 4)) // 2, (big.height() - ph) // 2,
                                   home.card_w - 4, ph))
        pic.setStyleSheet(f"background:#07090c;border-top-left-radius:11px;border-top-right-radius:11px;"
                          f"border-bottom:1px solid {BORDER};")
        lay.addWidget(pic)
        body = QVBoxLayout(); body.setContentsMargins(12, 4, 12, 0); body.setSpacing(2)
        body.addWidget(_h(m["name"], TEXT, FS_LABEL, True, wrap=False))
        nf = len(m["floors"])
        when = N.when(m.get("opened")) if m.get("opened") else "not opened yet"
        body.addWidget(_h(f"{m['w'] * 5} × {m['h'] * 5} ft · {nf} floor{'s' if nf != 1 else ''} · {when}",
                          TEXT2, FS_SMALL, wrap=False))
        if m.get("category"):
            col = cat_colour(home.state, m["category"])
            tag = QLabel(m["category"].upper())
            tag.setStyleSheet(f"background:{qa(col, 0x22)};color:{col};font-size:{FS_TINY}px;font-weight:800;"
                              f"border-radius:6px;padding:2px 7px;")
            r = QHBoxLayout(); r.setContentsMargins(0, 6, 0, 0); r.addWidget(tag); r.addStretch(1)
            body.addLayout(r)
        if on:
            r = QHBoxLayout(); r.setContentsMargins(0, 8, 0, 0); r.setSpacing(6)
            op = _btn("Open", TEAL, variant="cta", height=32, min_height0=True, font_size=FS_SMALL,
                      text_color=on_fill(TEAL), bg_alpha=0xff)
            op.setObjectName("mapOpen"); op.setToolTip("Open it (or double-click the card)")
            op.clicked.connect(lambda: home.page.open_map(i))
            r.addWidget(op)
            for icon, tip, fn in (("package", "Make a copy of it", lambda: home.duplicate(i)),
                                  ("pencil", "Rename or resize it", lambda: home.rename(i)),
                                  ("folder", "File it in a category", None)):
                b = _btn("", TEAL, variant="ghost", width=32, height=32, min_height0=True, border_alpha=0x55)
                _icons.set_button_icon(b, icon, 16); b.setToolTip(tip); b.setAccessibleName(tip)
                if fn is None:
                    b.clicked.connect(lambda _c=False, b=b: home.category_menu(i, b))
                else:
                    b.clicked.connect(lambda _c=False, fn=fn: fn())
                r.addWidget(b)
            r.addStretch(1)
            more = _btn("⋯", SURF2, variant="neutral", width=32, height=32, min_height0=True)
            more.setToolTip("Save it to a file, or delete it"); more.setAccessibleName("More")
            more.clicked.connect(lambda: home.more_menu(i, more))
            r.addWidget(more)
            body.addLayout(r)
        body.addStretch(1)
        lay.addLayout(body, 1)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.home.pick(self.i)
        super().mousePressEvent(e)

    def mouseDoubleClickEvent(self, e):
        self.home.page.open_map(self.i)


class MapsHome(QWidget):
    def __init__(self, page):
        super().__init__()
        self.page = page
        self.state = page.screen.state
        cats(self.state)
        self.cat = None              # None: all maps; "~recent"; or a category's name
        self.picked = self.state.get("map_index", 0)
        self.card_w = 300
        self.setObjectName("dmMapsHome")
        self.setStyleSheet(f"QWidget#dmMapsHome{{background:{BG};}} QLabel{{border:none;background:transparent;}}")
        root = QHBoxLayout(self); root.setContentsMargins(0, 0, 0, 0); root.setSpacing(0)
        left = QFrame(); left.setObjectName("mapsCats"); left.setFixedWidth(250)
        left.setStyleSheet(f"QFrame#mapsCats{{background:{SURF};border-right:1px solid {BORDER};}}")
        ll = QVBoxLayout(left); ll.setContentsMargins(12, 16, 12, 16); ll.setSpacing(2)
        cap = _h("CATEGORIES", TEXT3, FS_TINY, True, wrap=False); cap.setContentsMargins(10, 0, 0, 8)
        ll.addWidget(cap)
        self._cats = QVBoxLayout(); self._cats.setSpacing(2)
        ll.addLayout(self._cats)
        add = _btn("New category", TEAL, variant="ghost", height=36, min_height0=True, font_size=FS_BODY,
                   border_alpha=0x00, text_color=TEAL2)
        _icons.set_button_icon(add, "plus", 16, TEAL2)
        add.setStyleSheet(add.styleSheet() + "QPushButton{text-align:left;padding-left:10px;}")
        add.clicked.connect(self.add_category)
        ll.addWidget(add)
        ll.addStretch(1)
        ll.addWidget(_h("File a map with its folder button. Right-click a category to rename or remove it.",
                        TEXT2, FS_SMALL))
        root.addWidget(left)
        main = QWidget(); ml = QVBoxLayout(main); ml.setContentsMargins(24, 18, 24, 0); ml.setSpacing(14)
        head = QHBoxLayout(); head.setSpacing(10)
        ic = QLabel(); ic.setPixmap(_icons.pixmap("map", 22, GOLD2)); head.addWidget(ic)
        head.addWidget(_h("Maps", GOLD2, FS_TITLE, True, wrap=False))
        self._sub = _h("", TEXT2, FS_SMALL, wrap=False); head.addWidget(self._sub)
        head.addStretch(1)
        self._find = QLineEdit(); self._find.setFixedSize(300, 42); self._find.setObjectName("mapsFind")
        self._find.setPlaceholderText("Find a map"); self._find.setClearButtonEnabled(True)
        self._find.addAction(_icons.icon("search", 16, TEXT2), QLineEdit.LeadingPosition)
        self._find.textChanged.connect(lambda _t: self.fill_cards())
        head.addWidget(self._find)
        pic = _btn("From a picture…", PURPLE, variant="chip", height=40, min_height0=True, font_size=FS_BODY)
        _icons.set_button_icon(pic, "picture", 18)
        pic.setToolTip("A battle map picture: a new map with it underneath, to line up and trace")
        pic.clicked.connect(lambda: self.page.import_picture_map())
        head.addWidget(pic)
        new = _btn("New map", GOLD, variant="cta", height=40, min_height0=True, font_size=FS_BODY,
                   text_color=GOLD2, hover_text=on_fill(GOLD))
        _icons.set_button_icon(new, "plus", 18); new.setObjectName("mapsNew")
        new.clicked.connect(self.new_map)
        head.addWidget(new)
        ml.addLayout(head)
        self._scroll = QScrollArea(); self._scroll.setWidgetResizable(True); self._scroll.setFrameShape(QFrame.NoFrame)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._grid_host = QWidget(); self._grid_host.setObjectName("mapsGrid")
        self._grid_host.setStyleSheet(f"QWidget#mapsGrid{{background:{BG};}}")
        self._grid = QGridLayout(self._grid_host); self._grid.setContentsMargins(0, 0, 0, 18)
        self._grid.setSpacing(18); self._grid.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self._scroll.setWidget(self._grid_host)
        ml.addWidget(self._scroll, 1)
        root.addWidget(main, 1)

    # ── filling it ────────────────────────────────────────────────────────
    def refresh(self):
        self.fill_cats(); self.fill_cards()

    def _clear(self, lay):
        while lay.count():
            it = lay.takeAt(0)
            if it.widget() is not None:
                it.widget().hide(); it.widget().deleteLater()

    def fill_cats(self):
        self._clear(self._cats)
        maps = self.state["maps"]
        rows = [("map", "All maps", None, len(maps)),
                ("star", "Recent", "~recent", min(RECENT, sum(1 for m in maps if m.get("opened"))))]
        for icon, name, key, n in rows:
            r = CatRow(icon, name, n, self.cat == key)
            r.clicked.connect(lambda _c=False, k=key: self.pick_cat(k))
            self._cats.addWidget(r)
        line = QFrame(); line.setFixedHeight(1); line.setStyleSheet(f"background:{BORDER};margin:6px 4px;")
        self._cats.addWidget(line)
        for c in cats(self.state):
            n = sum(1 for m in maps if m.get("category") == c)
            r = CatRow("folder", c, n, self.cat == c, cat_colour(self.state, c))
            r.clicked.connect(lambda _c=False, k=c: self.pick_cat(k))
            r.setContextMenuPolicy(Qt.CustomContextMenu)
            r.customContextMenuRequested.connect(lambda pos, c=c, w=r: self.cat_menu(c, w.mapToGlobal(pos)))
            self._cats.addWidget(r)

    def shown(self):
        maps = list(enumerate(self.state["maps"]))
        if self.cat == "~recent":
            maps = sorted((x for x in maps if x[1].get("opened")), key=lambda x: -x[1]["opened"])[:RECENT]
        elif self.cat:
            maps = [x for x in maps if x[1].get("category") == self.cat]
        words = self._find.text().lower().split()
        return [(i, m) for i, m in maps if all(w in m["name"].lower() for w in words)]

    def fill_cards(self):
        self._clear(self._grid)
        shown = self.shown()
        title = {None: "All maps", "~recent": "Recent"}.get(self.cat, self.cat)
        self._sub.setText(f"{title} · {len(shown)}")
        width = max(600, self._scroll.viewport().width() or self.width() - 300)
        cols = max(1, min(5, (width + 18) // (280 + 18)))
        self.card_w = (width - 18 * (cols - 1)) // cols
        n = 0
        for i, m in shown:
            self._grid.addWidget(MapCard(self, i, m, i == self.picked), n // cols, n % cols)
            n += 1
        new = QPushButton(); new.setObjectName("mapsNewCard"); new.setCursor(Qt.PointingHandCursor)
        new.setFixedSize(self.card_w, round(self.card_w * 0.6) + 150)
        new.setAccessibleName("New map")
        nl = QVBoxLayout(new); nl.setAlignment(Qt.AlignCenter); nl.setSpacing(8)
        ic = QLabel(); ic.setPixmap(_icons.pixmap("plus", 30, TEXT2)); ic.setAlignment(Qt.AlignCenter)
        for w in (ic, _h("New map", TEXT2, FS_BODY, True, Qt.AlignCenter),
                  _h("a blank one, 30 × 20 squares", TEXT2, FS_SMALL, align=Qt.AlignCenter)):
            w.setAttribute(Qt.WA_TransparentForMouseEvents); nl.addWidget(w)
        new.setStyleSheet(f"QPushButton#mapsNewCard{{background:transparent;border:2px dashed {BORDER2};"
                          f"border-radius:12px;}} QPushButton#mapsNewCard:hover{{border-color:{GOLD};}}")
        new.clicked.connect(self.new_map)
        self._grid.addWidget(new, n // cols, n % cols)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self.isVisible():
            QTimer.singleShot(0, self.fill_cards)

    def pick_cat(self, key):
        self.cat = key
        self.refresh()

    def pick(self, i):
        if i != self.picked:
            self.picked = i
            self.fill_cards()

    # ── doing things ──────────────────────────────────────────────────────
    def new_map(self):
        from dnd_app.ui_desktop.popups import Ask
        name, ok = Ask.getText(self, "New map", "Its name", text=f"Map {len(self.state['maps']) + 1}")
        if not ok or not name.strip():
            return
        m = M.blank_map(name.strip())
        if self.cat and self.cat != "~recent":
            m["category"] = self.cat
        self.page.push_undo()
        self.state["maps"].append(m)
        self.page.open_map(len(self.state["maps"]) - 1)

    def duplicate(self, i):
        m = M.clone(self.state["maps"][i])
        m["id"] = M.new_id(); m["name"] = f"{m['name']} (copy)"; m.pop("opened", None)
        m["pieces"], m["areas"] = [], []
        m.pop("fog", None)
        self.page.push_undo()
        self.state["maps"].insert(i + 1, m)
        self.picked = i + 1
        self.page.screen._save(); self.refresh()

    def rename(self, i):
        self.page.state_index(i)
        self.page._edit_map()
        self.refresh()

    def category_menu(self, i, anchor):
        m = self.state["maps"][i]
        menu = QMenu(self)
        for c in cats(self.state):
            a = menu.addAction(_icons.icon("folder", 16), c)
            a.setCheckable(True); a.setChecked(m.get("category") == c)
            a.triggered.connect(lambda _c=False, c=c: self.file(i, c))
        menu.addSeparator()
        menu.addAction("In no category", lambda: self.file(i, None)).setEnabled(bool(m.get("category")))
        menu.addAction(_icons.icon("plus", 16), "A new category…", lambda: self.add_category(i))
        menu.exec(anchor.mapToGlobal(anchor.rect().bottomLeft()))

    def file(self, i, cat):
        m = self.state["maps"][i]
        if cat:
            m["category"] = cat
        else:
            m.pop("category", None)
        self.page.screen._save(); self.refresh()

    def more_menu(self, i, anchor):
        menu = QMenu(self)
        menu.addAction(_icons.icon("save", 16), "Save it to a file…",
                       lambda: (self.page.state_index(i), self.page.export_map()))
        menu.addSeparator()
        menu.addAction(_icons.icon("trash", 16), "Delete it…", lambda: self.delete(i))
        menu.exec(anchor.mapToGlobal(anchor.rect().bottomLeft()))

    def delete(self, i):
        self.page.state_index(i)
        self.page._delete_map()
        self.picked = self.state["map_index"]
        self.refresh()

    def add_category(self, i=None):
        from dnd_app.ui_desktop.popups import Ask
        name, ok = Ask.getText(self, "New category", "Its name (Castles, The Underdark…)")
        name = name.strip() if ok else ""
        if not name:
            return
        if name not in cats(self.state):
            cats(self.state).append(name)
        if isinstance(i, int):
            self.state["maps"][i]["category"] = name
        self.page.screen._save(); self.refresh()

    def cat_menu(self, c, gpos):
        from dnd_app.ui_desktop.popups import Ask, Tell
        menu = QMenu(self)

        def rename():
            name, ok = Ask.getText(self, "Rename category", "Its name", text=c)
            name = name.strip() if ok else ""
            if name and name != c and name not in cats(self.state):
                cs = cats(self.state); cs[cs.index(c)] = name
                for m in self.state["maps"]:
                    if m.get("category") == c:
                        m["category"] = name
                if self.cat == c:
                    self.cat = name
                self.page.screen._save(); self.refresh()

        def remove():
            n = sum(1 for m in self.state["maps"] if m.get("category") == c)
            if Tell.question(self, f"Remove {c}?", (f"Its {n} map{'s' if n != 1 else ''} stay, in no category."
                                                    if n else "It has no maps.")) != QMessageBox.Yes:
                return
            cats(self.state).remove(c)
            for m in self.state["maps"]:
                if m.get("category") == c:
                    m.pop("category", None)
            if self.cat == c:
                self.cat = None
            self.page.screen._save(); self.refresh()
        menu.addAction(_icons.icon("pencil", 16), "Rename…", rename)
        menu.addAction(_icons.icon("trash", 16), "Remove…", remove)
        menu.exec(gpos)
