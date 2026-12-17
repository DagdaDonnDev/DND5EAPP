"""The DM screen (desktop): one window per campaign folder on the start
screen. The party's cards (from the characters' own files), initiative
with Bestiary monsters, how hard the encounter is, and the campaign's
notes. Hit points, temporary hit points and conditions are the DM's own,
kept in the DM screen's file (core/dm_screen.py), never written into the
players' characters.
"""
import os

from PySide6.QtCore import Qt, QRectF, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QKeySequence, QPainter, QPen, QShortcut
from PySide6.QtWidgets import (QCheckBox, QDialog, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLabel,
                               QMenu, QPlainTextEdit, QPushButton, QScrollArea, QSizePolicy,
                               QVBoxLayout, QWidget)

from dnd_app.core import dm_screen as dm
from dnd_app.ui_desktop.style.theme import *
from dnd_app.ui_desktop import icons as _icons
from dnd_app.ui_desktop.shared import h as _h, _btn

PIECES = (("pawn", "Pawn", "♟"), ("knight", "Knight", "♞"), ("bishop", "Bishop", "♝"),
          ("rook", "Rook", "♜"), ("queen", "Queen", "♛"), ("king", "King", "♚"))
GLYPH = {k: g for k, _n, g in PIECES}


def _signed(n) -> str:
    return f"+{n}" if n >= 0 else f"−{abs(n)}"


def _hp_colour(hp, mx):
    if hp <= 0:
        return CRIMSON
    if hp <= mx // 2:
        return AMBER
    return GREEN


class HpBar(QWidget):
    """Hit points as a bar: green, amber once bloodied, crimson at 0;
    temporary hit points as a teal stretch after them. Clicking it opens
    the damage and healing popup."""
    clicked = Signal()

    def __init__(self, height=22, parent=None):
        super().__init__(parent)
        self._hp, self._max, self._temp = 0, 1, 0
        self.setFixedHeight(height)
        self.setMinimumWidth(60)
        self.setCursor(Qt.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def set(self, hp, mx, temp=0):
        self._hp, self._max, self._temp = hp, max(1, mx), temp
        self.setToolTip(f"{hp} / {mx} hit points" + (f", {temp} temporary" if temp else "")
                        + "\nClick for damage, healing or temporary hit points")
        self.setAccessibleName(f"{hp} of {mx} hit points" + (f", {temp} temporary" if temp else ""))
        self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.clicked.emit()

    def paintEvent(self, _e):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        rad = 5
        p.setPen(QPen(QColor(BORDER2), 1)); p.setBrush(QColor(SURF2))
        p.drawRoundedRect(r, rad, rad)
        total = max(self._max, self._hp + self._temp)
        w = r.width() - 2
        fill = w * max(0, self._hp) / total
        inner = r.adjusted(1, 1, -1, -1)
        p.setPen(Qt.NoPen)
        if fill > 0:
            p.setBrush(QColor(_hp_colour(self._hp, self._max)))
            p.drawRoundedRect(QRectF(inner.left(), inner.top(), fill, inner.height()), rad - 1, rad - 1)
        if self._temp:
            p.setBrush(QColor(TEAL))
            p.drawRoundedRect(QRectF(inner.left() + fill, inner.top(), w * self._temp / total, inner.height()),
                              rad - 1, rad - 1)
        f = QFont(self.font()); f.setPixelSize(max(10, int(self.height() * 0.55))); f.setBold(True)
        p.setFont(f)
        txt = f"{self._hp} / {self._max}" + (f"  +{self._temp}" if self._temp else "")
        # the number with a dark outline, so it reads on every fill
        p.setPen(QColor(0, 0, 0, 170))
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            p.drawText(r.translated(dx, dy), Qt.AlignCenter, txt)
        p.setPen(QColor("#ffffff"))
        p.drawText(r, Qt.AlignCenter, txt)


class PieceIcon(QWidget):
    """A monster's chess piece in a round badge: crimson for an enemy,
    green for an ally or a summon."""

    def __init__(self, piece="pawn", ally=False, size=30, parent=None):
        super().__init__(parent)
        self._piece, self._ally = piece, ally
        self.setFixedSize(size, size)

    def paintEvent(self, _e):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        col = QColor(GREEN if self._ally else CRIMSON)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        p.setPen(QPen(col, 1.5)); p.setBrush(QColor(tint(SURF, col.name(), 0x40)))
        p.drawEllipse(r)
        f = QFont(); f.setPixelSize(int(self.height() * 0.62))
        p.setFont(f); p.setPen(QColor(GREEN2 if self._ally else CRIM2))
        p.drawText(r.adjusted(0, -1, 0, 0), Qt.AlignCenter, GLYPH.get(self._piece, GLYPH["pawn"]))


def _chip(text, colour, icon=None, tooltip=""):
    b = QPushButton(text)
    b.setCursor(Qt.PointingHandCursor)
    b.setStyleSheet(f"QPushButton{{background:{qa(colour, 0x2a)};border:1px solid {qa(colour, 0x99)};"
                    f"border-radius:14px;color:{TEXT};font-size:{FS_SMALL}px;font-weight:700;padding:0 10px;"
                    f"min-height:26px;max-height:26px;}}"
                    f"QPushButton:hover{{background:{qa(colour, 0x55)};}}")
    if icon:
        _icons.set_button_icon(b, icon, 14, color=readable(colour, SURF))
    if tooltip:
        b.setToolTip(tooltip)
    return b


def _stat(label, value, tip=""):
    f = QFrame(); f.setObjectName("dmStat")
    f.setStyleSheet(f"QFrame#dmStat{{background:{BG};border:1px solid {BORDER};border-radius:7px;}}"
                    f"QLabel{{border:none;background:transparent;}}")
    lay = QHBoxLayout(f); lay.setContentsMargins(9, 4, 9, 4); lay.setSpacing(6)
    lay.addWidget(_h(label, TEXT2, FS_SMALL, wrap=False))
    lay.addStretch(1)
    lay.addWidget(_h(str(value), TEXT, FS_LABEL, True, wrap=False))
    if tip:
        f.setToolTip(tip)
    return f


class DmScreen(QWidget):
    """One campaign's DM screen."""

    def __init__(self, campaign: str, parent=None):
        super().__init__(parent, Qt.Window)
        from dnd_app.ui_desktop.style.theme import sync_globals as _sg; _sg(globals())
        self.campaign = campaign
        self.state = dm.load_state(campaign)
        dm.remember_last(campaign)
        self._party = []            # [(key, filepath, char, stats)]
        self.setObjectName("dmScreen")
        self.setWindowTitle(f"DM screen: {campaign}")
        self.resize(1440, 900)
        self.setStyleSheet(
            f"QWidget#dmScreen{{background:{BG};}}"
            f"QScrollArea{{background:transparent;border:none;}}"
            f"QScrollArea > QWidget > QWidget{{background:transparent;}}")
        root = QVBoxLayout(self); root.setContentsMargins(0, 0, 0, 0); root.setSpacing(0)

        # ── the bar along the top: the campaign, then what you do to it ───
        bar = QFrame(); bar.setObjectName("dmBar")
        bar.setStyleSheet(f"QFrame#dmBar{{background:{SURF};border-bottom:1px solid {BORDER};}}"
                          f"QLabel{{border:none;background:transparent;}}")
        bl = QHBoxLayout(bar); bl.setContentsMargins(18, 10, 18, 10); bl.setSpacing(10)
        title = _h(campaign, GOLD2, FS_TITLE, True, wrap=False)
        title.setObjectName("dmTitle")
        bl.addWidget(title)
        self._sub = _h("", TEXT2, FS_SMALL, wrap=False)
        bl.addWidget(self._sub, 0, Qt.AlignBottom)
        bl.addStretch(1)
        find = _btn("Search…   Ctrl+K", TEXT2, variant="chip", height=40, min_height0=True, font_size=FS_BODY)
        find.setObjectName("dmFind")
        _icons.set_button_icon(find, "search", 18)
        find.setToolTip("Find anything: who's in the fight, your notes and maps, monsters, spells, items, "
                        "feats, rules, traps, tables and lore  (Ctrl+K)")
        find.clicked.connect(self.search)
        bl.addWidget(find)
        reload_btn = _btn("Reload party", TEAL, variant="chip", height=40, min_height0=True, font_size=FS_BODY)
        reload_btn.setObjectName("dmReload")
        _icons.set_button_icon(reload_btn, "refresh", 18)
        reload_btn.setToolTip("Read the party's character files again (after a level-up you've saved here)")
        reload_btn.clicked.connect(self.reload_party)
        bl.addWidget(reload_btn)
        imp = _btn("Import  ▾", GOLD, variant="cta", height=40, min_height0=True, font_size=FS_BODY,
                   text_color=GOLD2, hover_text=on_fill(GOLD))
        imp.setObjectName("dmImport")
        _icons.set_button_icon(imp, "file", 18)
        imp.setToolTip("Bring in a map or a player's character")
        imp.setAccessibleName("Import, a menu")

        def import_menu():
            from PySide6.QtWidgets import QMenu
            menu = QMenu(self)
            for icon, text, tip, fn in (
                    ("map", "Map (full)…", "A map saved from a DM screen: floors, walls, scenery, lights",
                     lambda: self._import_map(False)),
                    ("picture", "Map (2D)…", "A battle map picture: a new map with it underneath, to line "
                                            "up and trace", lambda: self._import_map(True)),
                    ("pawn", "Character…  (Ctrl+I)", "A player's exported character. A newer file of one "
                                                    "already here (a level-up) replaces it; damage and "
                                                    "conditions are kept", self._import)):
                a = menu.addAction(_icons.icon(icon, 16), text); a.setToolTip(tip); a.triggered.connect(fn)
            menu.setToolTipsVisible(True)
            menu.exec(imp.mapToGlobal(imp.rect().bottomLeft()))
        imp.clicked.connect(import_menu)
        bl.addWidget(imp)
        root.addWidget(bar)
        # the pages as tabs, the way the character sheet has them
        from PySide6.QtWidgets import QTabWidget
        self._pages = QTabWidget(); self._pages.setObjectName("dmTabs")
        root.addWidget(self._pages, 1)

        # ── Party: the cards on the left, initiative on the right ─────────
        party_page = QWidget()
        pl = QHBoxLayout(party_page); pl.setContentsMargins(16, 16, 16, 16); pl.setSpacing(16)
        left = QVBoxLayout(); left.setSpacing(10)
        tabs = QHBoxLayout(); tabs.setSpacing(6)
        self._party_tab = "players"
        self._side_btns = {}
        for key, text, icon, colour in (("players", "Players", "pawn", TEAL), ("monster", "Enemies", "skull", CRIMSON),
                                        ("ally", "Allies", "paw", GREEN)):
            b = _btn(text, SURF2, variant="neutral", height=34, min_height0=True, font_size=FS_BODY)
            _icons.set_button_icon(b, icon, 16, colour)
            b.setCheckable(True); b.setObjectName(f"dmSide_{key}")
            b.setStyleSheet(b.styleSheet() + f"QPushButton:checked{{background:{qa(colour, 0x40)};border-color:{colour};"
                                             f"color:{TEXT};}}")
            b.clicked.connect(lambda _c=False, k=key: self.show_side(k))
            tabs.addWidget(b); self._side_btns[key] = b
        tabs.addStretch(1)
        self._open_all = _btn("Open all", SURF2, variant="neutral", height=34, min_height0=True, font_size=FS_SMALL)
        self._open_all.clicked.connect(lambda: self._open_cards(True))
        self._fold_all = _btn("Fold all", SURF2, variant="neutral", height=34, min_height0=True, font_size=FS_SMALL)
        self._fold_all.clicked.connect(lambda: self._open_cards(False))
        tabs.addWidget(self._open_all); tabs.addWidget(self._fold_all)
        left.addLayout(tabs)
        scroll = QScrollArea(); scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._cards_scroll = scroll
        self._cols = 2
        scroll.viewport().installEventFilter(self)      # (narrow: the cards in one column)
        self._cards_host = QWidget()
        self._cards = QGridLayout(self._cards_host)
        self._cards.setContentsMargins(0, 0, 4, 0); self._cards.setSpacing(12)
        self._cards.setColumnStretch(0, 1); self._cards.setColumnStretch(1, 1)
        scroll.setWidget(self._cards_host)
        left.addWidget(scroll, 1)
        pl.addLayout(left, 1)
        self._opened, self._folded = set(), set()    # cards opened or folded against their piece's default
        self._focus_id = None
        side = QVBoxLayout(); side.setSpacing(12)
        side.addWidget(self._build_initiative(), 1)
        side.addWidget(self._build_encounter())
        sw = QWidget(); sw.setLayout(side); sw.setFixedWidth(440)
        pl.addWidget(sw)
        self._pages.addTab(party_page, "Party")
        _icons.set_tab_icon(self._pages, party_page, "combat")

        # ── Map (built the first time it's looked at) ─────────────────────
        self._map_page = None
        self._map_holder = QWidget()
        QVBoxLayout(self._map_holder).setContentsMargins(0, 0, 0, 0)
        self._pages.addTab(self._map_holder, "Map")
        _icons.set_tab_icon(self._pages, self._map_holder, "home")

        # ── Notes: sections, the notes in one, the note open ─────────────
        from dnd_app.ui_desktop.dm_notes import NotesPage
        notes_page = self.notes = NotesPage(self)
        self._pages.addTab(notes_page, "Notes")
        _icons.set_tab_icon(self._pages, notes_page, "notes")
        # ── Tools: things to roll up, and to work out (built when first looked at)
        self._tools_holder = QWidget(); QVBoxLayout(self._tools_holder).setContentsMargins(0, 0, 0, 0)
        self._pages.addTab(self._tools_holder, "Tools")
        _icons.set_tab_icon(self._pages, self._tools_holder, "toolkit")
        self.tools = None
        # ── the browsers: a tab each, built the first time they're looked at
        from dnd_app.ui_desktop.dm_browse import CONFIG
        self._browsers = {}
        self._browse_tabs = {}
        for kind, cfg in CONFIG.items():
            holder = QWidget(); QVBoxLayout(holder).setContentsMargins(0, 0, 0, 0)
            self._pages.addTab(holder, cfg["title"])
            _icons.set_tab_icon(self._pages, holder, cfg["icon"])
            self._browse_tabs[self._pages.indexOf(holder)] = (kind, holder)
        self._pages.currentChanged.connect(self._page_changed)
        self._build_page_bar(root)

        for keys, fn in (("Ctrl+Right", self._next), ("Ctrl+Left", self._prev),
                         ("Ctrl+M", self._add_monster), ("Ctrl+I", self._import), ("Ctrl+K", self.search)):
            sc = QShortcut(QKeySequence(keys), self); sc.activated.connect(fn)
        # the party first: the map drops pieces whose character isn't in it
        self.reload_party()
        self._show_page(1)                         # (the map first: it's what the table looks at)

    # ── the pages ─────────────────────────────────────────────────────────
    def _build_page_bar(self, root):
        """The pages' tabs: the game's on the left, Map first and biggest, then
        Party, Notes and Tools; the books along the right end, smaller, under
        BOOKS. (The tab widget's own bar is hidden; the pages keep their order.)"""
        from PySide6.QtWidgets import QButtonGroup
        self._pages.tabBar().hide()
        bar = QFrame(); bar.setObjectName("dmPageBar")
        bar.setStyleSheet(f"QFrame#dmPageBar{{background:{BG};border-bottom:1px solid {BORDER};}}"
                          f"QLabel{{border:none;background:transparent;}}")
        bl = QHBoxLayout(bar); bl.setContentsMargins(0, 0, 8, 0); bl.setSpacing(0)
        group = QButtonGroup(bar); group.setExclusive(True)
        self._page_btns = {}

        def tab(i, big=False, book=False):
            w = self._pages.widget(i)
            b = QPushButton("  " + self._pages.tabText(i)); b.setCheckable(True); b.setCursor(Qt.PointingHandCursor)
            b.setObjectName(f"dmPage_{self._pages.tabText(i)}")
            b.setAccessibleName(self._pages.tabText(i) + (" (a book)" if book else ""))
            size = FS_LABEL if big else (FS_SMALL if book else FS_BODY)
            pad = "0 24px" if big else ("0 11px" if book else "0 18px")
            b.setStyleSheet(
                f"QPushButton{{background:transparent;border:none;border-top:2px solid transparent;"
                f"{'border-left' if book else 'border-right'}:1px solid {BORDER};border-radius:0;"
                f"color:{TEXT3 if book else TEXT2};font-size:{size}px;font-weight:{800 if big else 700};"
                f"padding:{pad};min-height:42px;max-height:42px;}}"
                f"QPushButton:hover{{color:{TEXT};background:{SURF};}}"
                f"QPushButton:checked{{color:{GOLD2};background:{SURF};border-top:2px solid {GOLD};}}")
            icon = {"Party": "combat", "Map": "map", "Notes": "notes", "Tools": "toolkit"}.get(self._pages.tabText(i))
            if icon is None:
                from dnd_app.ui_desktop.dm_browse import CONFIG
                icon = CONFIG[self._browse_tabs[i][0]]["icon"]
            _icons.set_button_icon(b, icon, 18 if big else (14 if book else 16))
            b.clicked.connect(lambda _c=False, i=i: self._show_page(i))
            group.addButton(b); self._page_btns[i] = b
            return b
        for i, big in ((1, True), (0, False), (2, False), (3, False)):     # Map, Party, Notes, Tools
            bl.addWidget(tab(i, big))
        bl.addStretch(1)
        cap = _h("BOOKS", TEXT3, FS_TINY, True, wrap=False); cap.setContentsMargins(0, 0, 10, 0)
        bl.addWidget(cap)
        for i in sorted(self._browse_tabs):
            bl.addWidget(tab(i, book=True))
        root.insertWidget(root.indexOf(self._pages), bar)
        self._pages.currentChanged.connect(lambda i: self._page_btns.get(i) and self._page_btns[i].setChecked(True))

    def _show_page(self, i):
        self._pages.setCurrentIndex(i)
        self._page_changed(i)

    def _page_changed(self, i):
        if i == 1 and self._map_page is None:
            # the map is built the first time it's looked at
            from dnd_app.ui_desktop.dm_map import MapPage
            self._map_page = MapPage(self)
            self._map_holder.layout().addWidget(self._map_page)
        if i in self._browse_tabs:
            self.browser(self._browse_tabs[i][0])
        if self._pages.widget(i) is self._tools_holder and self.tools is None:
            from dnd_app.ui_desktop.dm_tools import ToolsPage
            self.tools = ToolsPage(self)
            self._tools_holder.layout().addWidget(self.tools)

    # ── the browsers, and what they do ─────────────────────────────────────
    def browser(self, kind):
        """A browser's page, made the first time it's wanted."""
        if kind not in self._browsers:
            from dnd_app.ui_desktop.dm_browse import BrowserPage
            holder = next(h for k, h in self._browse_tabs.values() if k == kind)
            self._browsers[kind] = BrowserPage(self, kind)
            holder.layout().addWidget(self._browsers[kind])
        return self._browsers[kind]

    def search(self):
        """Ctrl+K: find anything on the DM screen."""
        from dnd_app.ui_desktop.dm_search import open_search
        open_search(self)

    def browse(self, kind, name):
        """A browser's tab, open on one (a note's link to it)."""
        i = next(i for i, (k, _h) in self._browse_tabs.items() if k == kind)
        self._show_page(i)
        self.browser(kind).show_named(name)

    def area_for(self, spell):
        """(preset name or None, shape, size ft) to put a spell on the map, or None."""
        from dnd_app.core import dm_browse as B
        from dnd_app.core import dm_map as M
        pre = next((p for p in M.AREA_PRESETS if p[0] == spell["name"]), None)
        if pre:
            return pre[0], pre[1], pre[2]
        got = B.spell_area(spell)
        return (None, *got) if got and got[0] in M.SHAPES else None

    def cast_on_map(self, spell):
        """The Map tab, its Spell area tool ready with the spell."""
        area = self.area_for(spell)
        if not area:
            return
        from dnd_app.core import dm_map as M
        self._show_page(1)
        pg = self._map_page
        pg.pick_tool("area")
        name, shape, size = area
        pg._preset.setCurrentIndex(max(0, pg._preset.findData(name if name else "")))
        pg._shape.setCurrentIndex(M.SHAPES.index(shape)); pg._size.setValue(size)
        pg._area_name = None if name else spell["name"]

    def add_to_fight(self, name):
        """Monsters into the turn order (Monsters' Add to the fight)."""
        from dnd_app.ui_desktop.popups import Ask
        n, ok = Ask.getInt(self, f"Add {name}", "How many?", 1, 1, 30)
        if not ok:
            return None
        new = dm.add_monsters(self.state, name, n)
        self._save(); self.refresh()
        return new

    def open_note(self, nid):
        self._show_page(2)
        self.notes.open_note(nid)

    def link_in_note(self, nid, sid, kind, name):
        """A link to a spell, monster, item, feat or rule, in a note (a new one in a section)."""
        from dnd_app.core import dm_notes as N
        self.notes.save()
        n = N.note(self.state, nid) if nid else N.new_note(self.state, sid, name)
        N.add_link(n, kind, name, name)
        self._save()
        self.open_note(n["id"])

    def _save(self):
        try:
            dm.save_state(self.state)
        except OSError as e:
            from dnd_app.ui_desktop.popups import Tell
            Tell.warning(self, "Couldn't save the DM screen", str(e))

    def open_map(self, map_id):
        """The Map tab, showing a map (a note's link to it)."""
        self._show_page(1)
        i = next((k for k, m in enumerate(self.state.get("maps", [])) if m["id"] == map_id), None)
        if i is not None and self._map_page is not None:
            self._map_page._pick_map(i)

    def closeEvent(self, e):
        self.notes.save()
        if self._map_page is not None:
            self._map_page.players.close()      # the players' window goes too
        super().closeEvent(e)

    def _bump_session(self, d):
        self.state["session"] = max(1, int(self.state.get("session", 1)) + d)
        self._save(); self._update_sub()

    def _update_sub(self):
        n = len(self._party)
        self._sub.setText(f"{n} player{'s' if n != 1 else ''} · Session {self.state.get('session', 1)}")
        self.notes.session_changed()

    # ── the party ─────────────────────────────────────────────────────────
    def reload_party(self):
        self._party = []
        for row in dm.party_entries(self.campaign):
            try:
                char = dm.read_character(row["filepath"])
            except Exception:
                continue
            stats = dm.card_stats(char)
            key = dm.key_of(row["filepath"])
            dm.party_record(self.state, key, stats["max_hp"])
            self._party.append((key, row["filepath"], char, stats))
        # a character no longer in the campaign leaves initiative too
        keys = {k for k, *_ in self._party}
        self.state["init"]["order"] = [e for e in self.state["init"]["order"]
                                       if e.get("kind") != "pc" or e.get("key") in keys]
        for e in self.state["init"]["order"]:
            if e.get("kind") == "pc":
                st = self._stats(e["key"])
                if st:
                    e["name"], e["bonus"] = st["name"], st["init"]
        self._save()
        self._update_sub()
        self.refresh()

    def _stats(self, key):
        return next((s for k, _p, _c, s in self._party if k == key), None)

    def _char(self, key):
        return next((c for k, _p, c, _s in self._party if k == key), None)

    def _record(self, entry_or_key):
        """(the hit point record, its maximum, its name) for a party key or
        an initiative entry."""
        if isinstance(entry_or_key, str) or entry_or_key.get("kind") == "pc":
            key = entry_or_key if isinstance(entry_or_key, str) else entry_or_key["key"]
            st = self._stats(key) or {"max_hp": 1, "name": key}
            return dm.party_record(self.state, key, st["max_hp"]), st["max_hp"], st["name"]
        return entry_or_key, entry_or_key.get("max", 1), entry_or_key.get("name", "")

    def _current_entry(self):
        init = self.state["init"]
        if init["round"] and init["order"] and 0 <= init["turn"] < len(init["order"]):
            return init["order"][init["turn"]]
        return None

    def refresh(self):
        self._fill_cards()
        self._fill_initiative()
        self._fill_encounter()
        if getattr(self, "_map_page", None) is not None:
            self._map_page.refresh()

    def _fill_cards(self):
        while self._cards.count():
            it = self._cards.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        for r in range(self._cards.rowCount()):
            self._cards.setRowStretch(r, 0)
        order = self.state["init"]["order"]
        n_m = sum(1 for e in order if e.get("kind") == "monster")
        n_a = sum(1 for e in order if e.get("kind") == "ally")
        for key, text, n in (("players", "Players", len(self._party)), ("monster", "Enemies", n_m), ("ally", "Allies", n_a)):
            b = self._side_btns[key]
            b.setText(f"{text} · {n}"); b.setChecked(key == self._party_tab)
        side = self._party_tab != "players"
        self._open_all.setVisible(side); self._fold_all.setVisible(side)
        if side:
            self._fill_side()
            return
        if not self._party:
            empty = QFrame(); empty.setObjectName("dmEmpty")
            empty.setStyleSheet(f"QFrame#dmEmpty{{background:{SURF};border:1px dashed {BORDER2};border-radius:12px;}}"
                                f"QLabel{{border:none;background:transparent;}}")
            el = QVBoxLayout(empty); el.setContentsMargins(24, 30, 24, 30); el.setSpacing(8)
            el.addWidget(_h("No characters in this campaign yet", TEXT, FS_LABEL, True, Qt.AlignCenter))
            el.addWidget(_h("Ask each player to export their character (File, Export) and send you the "
                            ".json file, then Import, Character…", TEXT2, FS_SMALL, align=Qt.AlignCenter))
            self._cards.addWidget(empty, 0, 0, 1, 2)
            self._cards.setRowStretch(1, 1)
            return
        cur = self._current_entry()
        turn_key = cur.get("key") if cur and cur.get("kind") == "pc" else None
        for i, (key, _path, char, st) in enumerate(self._party):
            self._cards.addWidget(self._card(key, char, st, key == turn_key), i // 2, i % 2)
        self._cards.setRowStretch((len(self._party) + 1) // 2, 1)

    def show_side(self, key):
        self._party_tab = key
        self._fill_cards()

    def card_open(self, creature, entries):
        return creature in self._opened and creature not in self._folded

    def toggle_card(self, creature):
        entries = [e for e in self.state["init"]["order"] if (e.get("creature") or e.get("name")) == creature]
        if self.card_open(creature, entries):
            self._opened.discard(creature); self._folded.add(creature)
        else:
            self._folded.discard(creature); self._opened.add(creature)
        self._fill_cards()

    def _open_cards(self, on):
        from dnd_app.core import dm_combat as C
        names = [c for c, _es in C.groups(self.state["init"]["order"], self._party_tab)]
        if on:
            self._opened |= set(names); self._folded -= set(names)
        else:
            self._folded |= set(names); self._opened -= set(names)
        self._fill_cards()

    def _fill_side(self):
        """The enemies' (or allies') cards: by chess piece, the same creatures together."""
        from dnd_app.core import dm_combat as C
        from dnd_app.ui_desktop.dm_cards import creature_card
        gs = C.groups(self.state["init"]["order"], self._party_tab)
        if not gs:
            self._cards.addWidget(_h("None in the fight. Add some from the Bestiary (Add monster).", TEXT2, FS_BODY),
                                  0, 0, 1, 2)
            self._cards.setRowStretch(1, 1)
            return
        cur = self._current_entry()
        current = {cur["id"]} if cur else set()
        cols = self._cols = self._card_cols()
        self._cards.setColumnStretch(1, 1 if cols == 2 else 0)
        row, col, focus_w = 0, 0, None
        for creature, entries in gs:
            size = C.size_for(C.piece_rank(entries))
            w = creature_card(self, creature, entries, self.card_open(creature, entries), current, self._focus_id)
            if size == "full":
                if col:
                    row, col = row + 1, 0
                self._cards.addWidget(w, row, 0, 1, cols, Qt.AlignTop)
                row += 1
            else:
                self._cards.addWidget(w, row, col, Qt.AlignTop)
                col += 1
                if col == cols:
                    row, col = row + 1, 0
            if self._focus_id and any(e["id"] == self._focus_id for e in entries):
                focus_w = w
        self._cards.setRowStretch(row + 1, 1)
        if focus_w is not None:
            QTimer.singleShot(50, lambda w=focus_w: self._cards_scroll.verticalScrollBar().setValue(max(0, w.y() - 8)))

    def _card_cols(self):
        """Two columns of enemy cards when there's room for two side by side, else one."""
        return 2 if self._cards_scroll.viewport().width() >= 880 else 1

    def eventFilter(self, obj, ev):
        from PySide6.QtCore import QEvent
        if (ev.type() == QEvent.Resize and obj is self._cards_scroll.viewport()
                and self._party_tab != "players" and self._card_cols() != self._cols):
            self._cols = self._card_cols()
            QTimer.singleShot(0, self._fill_cards)
        return super().eventFilter(obj, ev)

    def show_creature(self, e):
        """An enemy or ally clicked (in the order, on the map): its side's tab, its card open and lit."""
        if e.get("kind") not in ("monster", "ally"):
            self._party_tab = "players"; self._show_page(0); self._fill_cards()
            return
        creature = e.get("creature") or e.get("name")
        self._party_tab = e["kind"]
        self._focus_id = e["id"]
        self._folded.discard(creature)
        self._show_page(0)
        self._fill_cards()

    # ── abilities that recharge, and timers ───────────────────────────────
    def recharge_use(self, e, action):
        from dnd_app.core import dm_combat as C
        C.use(e, action); self._save(); self.refresh()

    def recharge_ready(self, e, action):
        from dnd_app.core import dm_combat as C
        C.ready(e, action); self._save(); self.refresh()

    def roll_recharge(self, e, action, low):
        from dnd_app.core import dm_combat as C
        n, back = C.roll_recharge(e, action, low)
        self.state["init"]["notices"] = [f"{e['name']}: {C.short_name(action)} rolled {n}, "
                                         + ("ready again" if back else "still spent")]
        self._save(); self.refresh()

    def _timer_popup(self, who, timer=None):
        """A timer: its name, how many rounds, on whom, who holds it, what's due on its turn."""
        from PySide6.QtWidgets import QComboBox, QLineEdit, QSpinBox
        from dnd_app.core import dm_combat as C
        from dnd_app.ui_desktop.popups import Popup
        on = C.ident(who) if isinstance(who, dict) else who
        _r, _m, name = self._record(who if isinstance(who, dict) else who)
        d = Popup(self, "A timer" if timer is None else "This timer",
                  f"On {name}. It counts down at the start of the turn of whoever holds it (else {name}'s), "
                  "and ends at 0. 1 minute is 10 rounds.")
        what = QLineEdit(timer["name"] if timer else ""); what.setPlaceholderText("Bless, Hold Person, a lit fuse…")
        what.setStyleSheet(f"QLineEdit{{{d.field_style()}}}"); what.setAccessibleName("What it is")
        d.extra.addWidget(what)
        row = QHBoxLayout(); row.setSpacing(8)
        rounds = QSpinBox(); rounds.setRange(1, 1000); rounds.setValue(timer["rounds"] if timer else 10)
        rounds.setSuffix(" rounds"); rounds.setAccessibleName("Rounds")
        holder = QComboBox(); holder.setAccessibleName("Who holds it")
        holder.addItem("Nobody holds it", "")
        for e in self.state["init"]["order"]:
            holder.addItem(f"{self._record(e)[2]} (concentration)", C.ident(e))
        for key, _p, _c, st in self._party:
            if holder.findData(key) < 0:
                holder.addItem(f"{st['name']} (concentration)", key)
        if timer and timer.get("by"):
            holder.setCurrentIndex(max(0, holder.findData(timer["by"])))
        row.addWidget(rounds); row.addWidget(holder, 1)
        d.extra.addLayout(row)
        note = QLineEdit(timer["note"] if timer else ""); note.setPlaceholderText("What's due on its turn (a Wisdom save to end it…)")
        note.setStyleSheet(f"QLineEdit{{{d.field_style()}}}"); note.setAccessibleName("What's due")
        d.extra.addWidget(note)
        d.add_button("Cancel", "back", d.reject)
        if timer is not None:
            d.add_button("End it", "danger", lambda: (C.end_timer(self.state, timer["id"]), d.reject()))
        d.add_button("Save" if timer else "Start it", "ok", d.accept).setDefault(True)
        what.setFocus()
        if d.run() == QDialog.Accepted and what.text().strip():
            if timer is not None:
                timer.update(name=what.text().strip(), rounds=rounds.value(), by=holder.currentData() or "",
                             note=note.text().strip())
            else:
                C.add_timer(self.state, what.text(), rounds.value(), on, holder.currentData() or "", note.text())
        self._save(); self.refresh()

    def _card(self, key, char, st, their_turn):
        from dnd_app.data.class_colors import class_color
        from dnd_app.ui_desktop.portrait import PortraitView
        rec = dm.party_record(self.state, key, st["max_hp"])
        accent = class_color(st["first_class"]) or GOLD
        stripe = accent if contrast(accent, BG) >= 1.6 else BORDER2
        card = QFrame(); card.setObjectName("dmCard")
        border = GOLD if their_turn else BORDER
        card.setStyleSheet(f"QFrame#dmCard{{background:{SURF};border:1px solid {border};"
                           f"border-left:4px solid {stripe};border-radius:10px;}}"
                           f"QLabel{{border:none;background:transparent;}}")
        card.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Maximum)
        lay = QVBoxLayout(card); lay.setContentsMargins(14, 12, 14, 12); lay.setSpacing(8)
        head = QHBoxLayout(); head.setSpacing(10)
        head.addWidget(PortraitView(char, 44))
        names = QVBoxLayout(); names.setSpacing(1)
        names.addWidget(_h(st["name"], TEXT, FS_HEAD, True, wrap=False))
        names.addWidget(_h(" · ".join(x for x in (st["classes"], st["race"]) if x), TEXT2, FS_SMALL, wrap=False))
        head.addLayout(names, 1)
        if their_turn:
            head.addWidget(_chip("Their turn", GOLD), 0, Qt.AlignTop)
        state = dm.hp_state(rec["hp"], st["max_hp"])
        if state:
            head.addWidget(_chip(state, CRIMSON if state == "Down" else AMBER), 0, Qt.AlignTop)
        lay.addLayout(head)
        bar = HpBar(24); bar.set(rec["hp"], st["max_hp"], rec.get("temp", 0))
        bar.clicked.connect(lambda k=key: self._hp_popup(k))
        lay.addWidget(bar)
        grid = QGridLayout(); grid.setSpacing(6)
        speed = st["speed"]
        sp = f"{speed.get('walk', 30)} ft" + "".join(f", {k} {v}" for k, v in speed.items() if k != "walk")
        tiles = (("AC", st["ac"], "Armor Class"), ("Speed", sp, "Movement"),
                 ("Spell DC", st["spell_dc"] if st["spell_dc"] else "—", "Spell save DC"),
                 ("Perception", st["pp"], "Passive Perception"), ("Insight", st["pins"], "Passive Insight"),
                 ("Investig.", st["pinv"], "Passive Investigation"))
        for i, (lbl, val, tip) in enumerate(tiles):
            grid.addWidget(_stat(lbl, val, tip), i // 3, i % 3)
        lay.addLayout(grid)
        # saving throws, the ability over its bonus: proficient ones in gold
        saves = QGridLayout(); saves.setSpacing(4)
        for i, ab in enumerate(dm.ABILITIES):
            prof = ab in st["save_profs"]
            cell = QLabel(f"<span style='color:{TEXT2};font-size:{FS_SMALL}px'>{ab}</span><br>"
                          f"<b style='color:{GOLD2 if prof else TEXT};font-size:{FS_BODY}px'>"
                          f"{_signed(st['saves'][ab])}</b>")
            cell.setTextFormat(Qt.RichText); cell.setAlignment(Qt.AlignCenter)
            cell.setToolTip(f"{ab} saving throw" + (" (proficient)" if prof else ""))
            cell.setStyleSheet(f"QLabel{{padding:2px 2px;background:{BG};border:1px solid "
                               f"{qa(GOLD, 0x99) if prof else BORDER};border-radius:6px;}}")
            cell.setMinimumWidth(40)
            saves.addWidget(cell, 0, i)
        lay.addLayout(saves)
        senses = ", ".join(f"{k} {v} ft" for k, v in st["senses"].items())
        langs = ", ".join(st["languages"]) or "None"
        info = _h(f"<span style='color:{TEXT2}'>Languages</span> {langs}"
                  + (f" &nbsp;·&nbsp; <span style='color:{TEXT2}'>Senses</span> {senses.capitalize()}" if senses else ""),
                  TEXT, FS_SMALL)
        info.setTextFormat(Qt.RichText)
        lay.addWidget(info)
        lay.addLayout(self._conditions_row(rec, lambda k=key: self._conds_popup(k), key))
        return card

    def _conditions_row(self, rec, add_fn, who=None):
        from dnd_app.core import dm_combat as C
        row = QHBoxLayout(); row.setSpacing(5)
        for c in rec.get("conds", []):
            base = c.split(" ")[0]
            chip = _chip(c, PURPLE, "cond_" + base.lower(), f"{c}: click to remove")
            chip.clicked.connect(lambda _c=False, r=rec, c=c: self._remove_condition(r, c))
            row.addWidget(chip)
        for t in C.timers_on(self.state, who) if who else []:
            holder = self._record(self._entry_for(t["by"]))[2] if t.get("by") else ""
            chip = _chip(f"{t['name']} · {t['rounds']}" + (f" · {holder}" if holder else ""), PURP2, "hourglass",
                         f"{t['name']}: {t['rounds']} round{'s' if t['rounds'] != 1 else ''} left"
                         + (f", held by {holder}" if holder else "") + (f"\n{t['note']}" if t["note"] else "")
                         + "\nClick to change or end it")
            chip.clicked.connect(lambda _c=False, t=t, w=who: self._timer_popup(w, t))
            row.addWidget(chip)
        add = _chip("Add condition", TEAL, "effects", tooltip="Add a condition")
        add.setObjectName("dmAddCondition")
        add.clicked.connect(add_fn)
        row.addWidget(add)
        if who:
            tm = _chip("+ Timer", TEAL, "hourglass", tooltip="A spell or effect that lasts some rounds")
            tm.clicked.connect(lambda _c=False, w=who: self._timer_popup(w))
            row.addWidget(tm)
        row.addStretch(1)
        return row

    def _entry_for(self, ident):
        """The initiative entry (or party key) a timer's id means."""
        e = next((e for e in self.state["init"]["order"] if e.get("id") == ident), None)
        return e if e is not None else ident

    def _remove_condition(self, rec, cond):
        if cond in rec.get("conds", []):
            rec["conds"].remove(cond)
        self._save(); self.refresh()

    # ── hit points ────────────────────────────────────────────────────────
    def _hp_popup(self, who):
        """who: a party key or an initiative entry."""
        from PySide6.QtGui import QIntValidator
        from PySide6.QtWidgets import QLineEdit
        from dnd_app.ui_desktop.popups import Popup
        rec, mx, name = self._record(who)
        d = Popup(self, name, f"{rec['hp']} / {mx} hit points" + (f", {rec.get('temp', 0)} temporary"
                                                                  if rec.get("temp") else ""))
        edit = QLineEdit(); edit.setObjectName("dmHpAmount")
        edit.setValidator(QIntValidator(0, 9999, edit)); edit.setAlignment(Qt.AlignCenter)
        edit.setPlaceholderText("How much?")
        edit.setStyleSheet(f"QLineEdit{{{d.field_style()}font-size:{FS_HEAD}px;font-weight:800;}}")
        d.extra.addWidget(edit)
        picked = {"how": None}
        sets = None
        if isinstance(who, dict) and who.get("kind") != "pc":
            # a monster: its hit points now and at most can be set outright
            from PySide6.QtWidgets import QSpinBox
            row = QHBoxLayout(); row.setSpacing(8)
            sets = {}
            for key, label, lo, val in (("now", "Now", 0, rec["hp"]), ("most", "Most", 1, mx)):
                sb = QSpinBox(); sb.setRange(lo, 9999); sb.setValue(int(val)); sb.setObjectName(f"dmHp_{key}")
                sb.setAccessibleName(f"Hit points {label.lower()}")
                sb.setStyleSheet(f"QSpinBox{{min-height:32px;max-height:32px;font-size:{FS_BODY}px;}}")
                col = QVBoxLayout(); col.setSpacing(2)
                col.addWidget(_h(label, TEXT2, FS_SMALL, wrap=False)); col.addWidget(sb)
                row.addLayout(col, 1)
                sets[key] = sb
            put = _btn("Set", TEAL, variant="chip", height=32, min_height0=True, font_size=FS_SMALL)
            put.setToolTip("Set its hit points to Now, and its maximum to Most")
            put.clicked.connect(lambda: go("set"))
            col = QVBoxLayout(); col.setSpacing(2); col.addStretch(1); col.addWidget(put)
            row.addLayout(col)
            d.extra.addLayout(row)
            d.extra.addWidget(_h("Change Now or Most and press Set; or type an amount above to damage or heal.",
                                 TEXT2, FS_SMALL))

        def go(how):
            picked["how"] = how; d.accept()
        d.add_button("Cancel", "back", d.reject)
        d.add_button("Temp HP", "warn", lambda: go("temp"))
        d.add_button("Heal", "ok", lambda: go("heal"))
        dmg = d.add_button("Damage", "danger", lambda: go("damage"))
        dmg.setDefault(True)
        edit.returnPressed.connect(lambda: go("damage"))
        edit.setFocus()
        if d.run() != QDialog.Accepted:
            return
        if picked["how"] == "set" and sets:
            dm.set_hp(rec, sets["now"].value(), sets["most"].value())
            self._save(); self.refresh()
            return
        if not edit.text().strip():
            return
        n = int(edit.text())
        if picked["how"] == "damage":
            self.hurt(rec, n)
        elif picked["how"] == "heal":
            dm.heal(rec, n, mx)
        else:
            dm.set_temp(rec, n)
        self._save(); self.refresh()

    def hurt(self, rec, amount):
        """Damage dealt (temporary hit points first), and a reminder of the
        Constitution save if it was concentrating on something."""
        from dnd_app.core import dm_combat as C
        before = rec.get("hp", 0) + rec.get("temp", 0)
        dm.damage(rec, amount)
        taken = before - rec.get("hp", 0) - rec.get("temp", 0)
        if rec in self.state["init"]["order"]:
            who, name = C.ident(rec), rec.get("name", "")
        else:
            who = next((k for k, r in self.state["party"].items() if r is rec), "")
            name = self._record(who)[2] if who else ""
        note = C.concentration_on_damage(self.state, who, name, taken, rec.get("hp", 0))
        if note:
            self.state["init"].setdefault("notices", [])
            self.state["init"]["notices"] = (self.state["init"]["notices"] or []) + [note]

    # ── conditions ────────────────────────────────────────────────────────
    def _conds_popup(self, who):
        from dnd_app.data.conditions import CONDITIONS
        from dnd_app.ui_desktop.popups import Popup
        rec, _mx, name = self._record(who)
        d = Popup(self, f"Conditions: {name}", "Click to turn one on or off.")
        grid = QGridLayout(); grid.setSpacing(6)
        names = [c for c in CONDITIONS if c != "Exhaustion"]
        buttons = {}
        for i, c in enumerate(names):
            b = QPushButton(c); b.setCheckable(True); b.setChecked(c in rec.get("conds", []))
            b.setCursor(Qt.PointingHandCursor)
            _icons.set_button_icon(b, "cond_" + c.lower(), 15)
            b.setStyleSheet(f"QPushButton{{background:{SURF2};border:1px solid {BORDER2};border-radius:7px;"
                            f"color:{TEXT};font-size:{FS_SMALL}px;font-weight:700;padding:5px 8px;text-align:left;"
                            f"min-height:22px;}}"
                            f"QPushButton:checked{{background:{qa(PURPLE, 0x55)};border-color:{PURP2};}}")
            grid.addWidget(b, i // 3, i % 3)
            buttons[c] = b
        d.extra.addLayout(grid)
        ex_row = QHBoxLayout(); ex_row.setSpacing(4)
        ex_row.addWidget(_h("Exhaustion", TEXT2, FS_SMALL, wrap=False))
        cur_ex = next((int(c.split(" ")[1]) for c in rec.get("conds", []) if c.startswith("Exhaustion ")), 0)
        ex = {"lv": cur_ex}
        ex_btns = []
        for lv in range(7):
            b = QPushButton(str(lv)); b.setCheckable(True); b.setChecked(lv == cur_ex); b.setFixedWidth(34)
            b.setStyleSheet(f"QPushButton{{background:{SURF2};border:1px solid {BORDER2};border-radius:6px;"
                            f"color:{TEXT};font-weight:700;padding:4px;min-height:22px;}}"
                            f"QPushButton:checked{{background:{qa(AMBER, 0x66)};border-color:{AMBER};}}")
            b.clicked.connect(lambda _c=False, lv=lv: (ex.__setitem__("lv", lv),
                                                        [x.setChecked(i == lv) for i, x in enumerate(ex_btns)]))
            ex_btns.append(b); ex_row.addWidget(b)
        ex_row.addStretch(1)
        d.extra.addLayout(ex_row)
        d.add_button("Cancel", "back", d.reject)
        d.add_button("Done", "ok", d.accept).setDefault(True)
        d.card.setMaximumWidth(560)
        if d.run() != QDialog.Accepted:
            return
        keep = [c for c in rec.get("conds", []) if c not in buttons and not c.startswith("Exhaustion")]
        rec["conds"] = keep + [c for c, b in buttons.items() if b.isChecked()] + \
            ([f"Exhaustion {ex['lv']}"] if ex["lv"] else [])
        self._save(); self.refresh()

    # ── importing ─────────────────────────────────────────────────────────
    def _import_map(self, picture):
        """Import, Map: onto the Map tab, as a new map."""
        self._show_page(1)
        page = self._map_page
        (page.import_picture_map if picture else page.import_map)()

    def _import(self):
        from dnd_app.ui_desktop.popups import Tell
        paths, _f = QFileDialog.getOpenFileNames(self, "Import characters", os.path.expanduser("~"),
                                                 "Characters (*.json)")
        if not paths:
            return
        done, problems = [], []
        for p in paths:
            try:
                name, replaced = dm.import_character(p, self.campaign)
                done.append(f"{name} (updated)" if replaced else name)
            except Exception as e:
                problems.append(f"{os.path.basename(p)}: {e}")
        self.reload_party()
        msg = ("Added: " + ", ".join(done)) if done else ""
        if problems:
            msg += ("\n\n" if msg else "") + "Couldn't import:\n" + "\n".join(problems)
        Tell.information(self, "Import characters", msg)
        win = self.parent()
        if win is not None and getattr(win, "_start", None) is not None:
            try:
                win._start._rebuild_saved_list()
            except Exception:
                pass

    # ── initiative ────────────────────────────────────────────────────────
    def _panel(self, name):
        f = QFrame(); f.setObjectName(name)
        f.setStyleSheet(f"QFrame#{name}{{background:{SURF};border:1px solid {BORDER};border-radius:10px;}}"
                        f"QLabel{{border:none;background:transparent;}}")
        return f

    def _build_initiative(self):
        f = self._panel("dmInitiative")
        lay = QVBoxLayout(f); lay.setContentsMargins(12, 12, 12, 12); lay.setSpacing(8)
        top = QHBoxLayout()
        top.addWidget(_icons.icon_header("hourglass", _h("INITIATIVE", GOLD2, FS_SMALL, True, wrap=False)))
        top.addStretch(1)
        self._round = _h("", GOLD2, FS_LABEL, True, wrap=False)
        self._round.setObjectName("dmRound")
        top.addWidget(self._round)
        lay.addLayout(top)
        self._notice = _h("", TEXT, FS_SMALL); self._notice.setObjectName("dmTurnNotice")
        self._notice.setTextFormat(Qt.RichText)
        self._notice.setStyleSheet(f"QLabel{{background:{qa(GOLD, 0x1a)};border:1px solid {GOLD};border-radius:8px;"
                                   f"padding:6px 8px;color:{TEXT};}}")
        self._notice.hide()
        lay.addWidget(self._notice)
        scroll = QScrollArea(); scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        host = QWidget()
        self._init_rows = QVBoxLayout(host); self._init_rows.setContentsMargins(0, 0, 0, 0)
        self._init_rows.setSpacing(4)
        scroll.setWidget(host)
        lay.addWidget(scroll, 1)
        row1 = QHBoxLayout(); row1.setSpacing(6)
        for text, fn, tip, name in (
                ("Add party", self._add_party, "Put the whole party in the order", "dmAddParty"),
                ("Add monster", self._add_monster, "From the Bestiary  (Ctrl+M)", "dmAddMonster"),
                ("Roll for monsters", self._roll_monsters, "Roll initiative for every monster and ally", "dmRoll")):
            b = _btn(text, TEAL, variant="chip", height=32, min_height0=True, font_size=FS_SMALL)
            b.setObjectName(name); b.setToolTip(tip); b.clicked.connect(fn)
            row1.addWidget(b)
        row1.addStretch(1)
        lay.addLayout(row1)
        row2 = QHBoxLayout(); row2.setSpacing(6)
        end = _btn("End combat", CRIMSON, variant="danger", height=40, min_height0=True, font_size=FS_BODY,
                   text_color=CRIM2, hover_text="white", bg_alpha=0x22)
        end.setObjectName("dmEndCombat")
        end.setToolTip("Clear the round and take the monsters out")
        end.clicked.connect(self._end_combat)
        row2.addWidget(end)
        row2.addStretch(1)
        prev = _btn("Back a turn", SURF2, variant="neutral", height=40, min_height0=True, font_size=FS_BODY)
        prev.setToolTip("Previous turn  (Ctrl+Left)")
        prev.clicked.connect(self._prev)
        row2.addWidget(prev)
        self._next_btn = _btn("Next turn", GOLD, variant="cta", height=40, min_height0=True, font_size=FS_BODY,
                              text_color=GOLD2, hover_text=on_fill(GOLD))
        self._next_btn.setObjectName("dmNextTurn")
        self._next_btn.setToolTip("Next turn  (Ctrl+Right)")
        self._next_btn.clicked.connect(self._next)
        row2.addWidget(self._next_btn)
        lay.addLayout(row2)
        return f

    def _fill_initiative(self):
        while self._init_rows.count():
            it = self._init_rows.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        init = self.state["init"]
        self._round.setText(f"Round {init['round']}" if init["round"] else "Not started")
        self._next_btn.setText("Next turn" if init["round"] else "Start combat")
        cur = self._current_entry()
        notes = init.get("notices") or []
        if notes:
            head = f"<b style='color:{GOLD2}'>{self._record(cur)[2]}'s turn:</b> " if cur is not None else ""
            self._notice.setText(head + " · ".join(notes))
            self._notice.show()
        else:
            self._notice.hide()
        if not init["order"]:
            self._init_rows.addWidget(_h("Add the party and some monsters, set everyone's initiative "
                                         "(click the number), then Start combat.", TEXT2, FS_SMALL))
        for e in init["order"]:
            self._init_rows.addWidget(self._init_row(e, cur is e))
        self._init_rows.addStretch(1)

    def _init_row(self, e, current):
        from dnd_app.ui_desktop.portrait import PortraitView
        rec, mx, name = self._record(e)
        row = QFrame(); row.setObjectName("dmInitRow")
        down = rec.get("hp", 1) <= 0
        row.setStyleSheet(f"QFrame#dmInitRow{{background:{qa(GOLD, 0x22) if current else 'transparent'};"
                          f"border:1px solid {GOLD if current else 'transparent'};border-radius:8px;}}"
                          f"QFrame#dmInitRow:hover{{background:{SURF2 if not current else qa(GOLD, 0x30)};}}"
                          f"QLabel{{border:none;background:transparent;}}")
        rl = QHBoxLayout(row); rl.setContentsMargins(6, 4, 6, 4); rl.setSpacing(8)
        num = QPushButton("–" if e.get("init") is None else str(e["init"]))
        num.setObjectName("dmInitValue")
        num.setFixedSize(36, 28); num.setCursor(Qt.PointingHandCursor)
        num.setToolTip("Set initiative")
        num.setStyleSheet(f"QPushButton{{background:transparent;border:1px solid {BORDER};border-radius:6px;"
                          f"padding:0;min-height:0;"
                          f"color:{TEXT2 if e.get('init') is not None else TEXT3};font-size:{FS_LABEL}px;"
                          f"font-weight:800;}}QPushButton:hover{{border-color:{IND2};color:{TEXT};}}")
        num.clicked.connect(lambda _c=False, e=e: self._set_init(e))
        rl.addWidget(num)
        if e.get("kind") == "pc":
            char = self._char(e["key"]) or {"name": name}
            rl.addWidget(PortraitView(char, 28))
        else:
            rl.addWidget(PieceIcon(e.get("piece", "pawn"), e.get("kind") == "ally", 28))
        nm = _h(name, TEXT3 if down else TEXT, FS_BODY, True, wrap=False)
        if down:
            f = nm.font(); f.setStrikeOut(True); nm.setFont(f)
        tip = name
        if e.get("kind") != "pc":
            tip += f"\nAC {e.get('ac')} · CR {e.get('cr')} · {e.get('xp', 0):,} XP" + \
                   ("\nAlly: not counted in the encounter's difficulty" if e.get("kind") == "ally" else "")
        conds = rec.get("conds", [])
        if conds:
            tip += "\n" + ", ".join(conds)
        nm.setToolTip(tip + "\nRight-click for more")
        nm.setMinimumWidth(30)
        nm.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)   # a long name is cut, not the bar
        rl.addWidget(nm, 1)
        if conds:
            c = _h(f"{len(conds)}", PURP2, FS_SMALL, True, wrap=False)
            c.setToolTip(", ".join(conds))
            _ic = _icons.icon_label("effects", 14, PURP2); _ic.setToolTip(", ".join(conds))
            rl.addWidget(_ic); rl.addWidget(c)
        bar = HpBar(20); bar.set(rec.get("hp", 0), mx, rec.get("temp", 0)); bar.setFixedWidth(128)
        bar.clicked.connect(lambda e=e: self._hp_popup(e))
        rl.addWidget(bar)
        row.setContextMenuPolicy(Qt.CustomContextMenu)
        row.customContextMenuRequested.connect(lambda pos, e=e, w=row: self._row_menu(e, w.mapToGlobal(pos)))
        from dnd_app.core import dm_combat as C
        if e.get("spent"):
            sp = _icons.icon_label("flame", 14, AMBER)
            sp.setToolTip(", ".join(C.short_name(a) for a in e["spent"]) + ": spent")
            rl.insertWidget(rl.count() - 1, sp)
        tms = C.timers_on(self.state, C.ident(e))
        if tms:
            ic = _icons.icon_label("hourglass", 14, PURP2)
            ic.setToolTip("\n".join(f"{t['name']}: {t['rounds']} rounds" for t in tms))
            rl.insertWidget(rl.count() - 1, ic)
        row.setCursor(Qt.PointingHandCursor)
        row.mousePressEvent = (lambda ev, e=e: self.show_creature(e) if ev.button() == Qt.LeftButton else None)
        if e.get("creature"):
            row.mouseDoubleClickEvent = lambda _ev, n=e["creature"]: self._statblock(n)
        return row

    def _statblock(self, name):
        from dnd_app.ui_desktop.dialogs.bestiary import show_creature_details
        show_creature_details(self, name)

    def _row_menu(self, e, gpos):
        m = QMenu(self)
        m.addAction("Set initiative…", lambda: self._set_init(e))
        m.addAction("Damage or heal…", lambda: self._hp_popup(e))
        m.addAction("Conditions…", lambda: self._conds_popup(e if e.get("kind") != "pc" else e["key"]))
        if e.get("kind") != "pc":
            m.addAction("Rename…", lambda: self._rename(e))
            pm = m.addMenu("Chess piece")
            for k, label, g in PIECES:
                a = pm.addAction(f"{g}  {label}", lambda k=k: self._set_piece(e, k))
                a.setCheckable(True); a.setChecked(e.get("piece", "pawn") == k)
            m.addAction("Make an enemy" if e.get("kind") == "ally" else "Make an ally (green)",
                        lambda: self._toggle_ally(e))
            if e.get("creature"):
                m.addAction("Stat block", lambda: self._statblock(e["creature"]))
        m.addSeparator()
        m.addAction("Remove from initiative", lambda: self._remove(e))
        m.exec(gpos)

    def _set_init(self, e):
        from dnd_app.ui_desktop.popups import Ask
        start = e.get("init") if e.get("init") is not None else 10 + int(e.get("bonus") or 0)
        v, ok = Ask.getInt(self, f"Initiative: {self._record(e)[2]}",
                           f"Their roll, with {_signed(int(e.get('bonus') or 0))} already added.", start, -10, 60)
        if ok:
            e["init"] = v
            dm.sort_order(self.state)
            self._save(); self.refresh()

    def _rename(self, e):
        from dnd_app.ui_desktop.popups import Ask
        t, ok = Ask.getText(self, "Rename", "Name", text=e.get("name", ""))
        if ok and t.strip():
            e["name"] = t.strip(); self._save(); self.refresh()

    def _set_piece(self, e, piece):
        e["piece"] = piece; self._save(); self.refresh()

    def _toggle_ally(self, e):
        e["kind"] = "monster" if e.get("kind") == "ally" else "ally"
        self._save(); self.refresh()

    def _remove(self, e):
        dm.remove_entry(self.state, e["id"]); self._save(); self.refresh()

    def _add_party(self):
        for key, _p, _c, st in self._party:
            dm.add_pc(self.state, key, st["name"], st["init"])
        dm.sort_order(self.state)
        self._save(); self.refresh()

    def _add_monster(self, ally=False):
        """The Bestiary beside a count: Add puts that many in (on the map
        too, when it's the map you're looking at). Allies and summons are
        on the party's side, and green."""
        from dnd_app.ui_desktop.dialogs.bestiary import CreatureBrowser
        from dnd_app.ui_desktop.popups import Ask
        dlg = QDialog(self); dlg.setObjectName("dmMonsterPicker")
        dlg.setWindowTitle("Add a summon or ally" if ally else "Add monsters")
        dlg.setStyleSheet(f"QDialog#dmMonsterPicker{{background:{BG};}}")
        dlg.resize(560, 680)
        lay = QVBoxLayout(dlg); lay.setContentsMargins(10, 10, 10, 10)
        lay.addWidget(_h("Pick a creature, then how many. Right-click one in the order later to change its "
                         "chess piece or which side it's on.", TEXT2, FS_SMALL))
        side = QCheckBox("On the party's side: a summon or an ally (green)")
        side.setChecked(ally)
        lay.addWidget(side)

        def add(name):
            n, ok = Ask.getInt(dlg, f"Add {name}", "How many?", 1, 1, 30)
            if ok:
                on_map = self._map_page is not None and self._pages.currentIndex() == 1
                if on_map:
                    self._map_page.push_undo()
                new = dm.add_monsters(self.state, name, n, ally=side.isChecked())
                self._save()
                if on_map:
                    self._map_page.place_new_entries(new)
                self.refresh()
                added.setText(f"Added {n} × {name}")
        browser = CreatureBrowser(add, parent=dlg)
        btn = browser.findChild(QPushButton, "creatureAddSelected")
        if btn is not None:
            btn.setText("Add to initiative")
        lay.addWidget(browser, 1)
        bottom = QHBoxLayout()
        added = _h("", GREEN2, FS_SMALL, wrap=False)
        bottom.addWidget(added, 1)
        done = _btn("Done", TEAL, variant="cta", height=40, min_height0=True, font_size=FS_BODY)
        done.clicked.connect(dlg.accept)
        bottom.addWidget(done)
        lay.addLayout(bottom)
        dlg.exec()

    def _roll_monsters(self):
        dm.roll_initiative(self.state)
        self._save(); self.refresh()

    def _next(self):
        if not self.state["init"]["order"]:
            return
        from dnd_app.core import dm_combat as C
        ending = self._current_entry()
        burns = C.burns_at_end(self.state, ending, self._record(ending)[2]) if ending is not None else []
        if self.state["init"]["round"] == 0:
            dm.sort_order(self.state)
        dm.next_turn(self.state)
        cur = self._current_entry()
        if cur is not None:
            C.start_of_turn(self.state, cur)
            # (the one whose turn just ended, if it stood in a wall of fire's heat)
            self.state["init"]["notices"] = burns + (self.state["init"].get("notices") or [])
            if cur.get("kind") != "pc":
                self._focus_id = cur["id"]
        self._save(); self.refresh()

    def _prev(self):
        dm.previous_turn(self.state)
        self.state["init"]["notices"] = []
        self._save(); self.refresh()

    def _end_combat(self):
        from dnd_app.ui_desktop.popups import Tell
        if any(e.get("kind") != "pc" for e in self.state["init"]["order"]) and not Tell.choose(
                self, "End combat?", "The monsters are taken out of the order and the round count resets. "
                "The party's hit points and conditions stay as they are.", "End combat"):
            return
        dm.end_combat(self.state); self._save(); self.refresh()

    # ── the encounter ─────────────────────────────────────────────────────
    def _build_encounter(self):
        f = self._panel("dmEncounter")
        lay = QVBoxLayout(f); lay.setContentsMargins(12, 12, 12, 12); lay.setSpacing(8)
        lay.addWidget(_icons.icon_header("skull", _h("THIS ENCOUNTER", CRIM2, FS_SMALL, True, wrap=False)))
        row = QHBoxLayout(); row.setSpacing(4)
        self._diff_boxes = {}
        for name in dm.DIFFICULTIES:
            b = QLabel(name); b.setAlignment(Qt.AlignCenter); b.setMinimumHeight(28)
            self._diff_boxes[name] = b
            row.addWidget(b)
        lay.addLayout(row)
        self._diff_text = _h("", TEXT2, FS_SMALL)
        self._diff_text.setObjectName("dmDifficulty")
        lay.addWidget(self._diff_text)
        return f

    def _fill_encounter(self):
        levels = [st["level"] for *_x, st in self._party]
        hostile = [e for e in self.state["init"]["order"] if e.get("kind") == "monster"]
        r = dm.difficulty(levels, [int(e.get("xp") or 0) for e in hostile])
        colours = {"Easy": GREEN, "Medium": AMBER, "Hard": CRIMSON, "Deadly": PURPLE}
        for name, b in self._diff_boxes.items():
            on = hostile and r["rating"] == name
            c = colours[name]
            b.setStyleSheet(f"QLabel{{background:{qa(c, 0x55) if on else BG};"
                            f"border:1px solid {c if on else BORDER};border-radius:6px;"
                            f"color:{TEXT if on else TEXT3};font-size:{FS_SMALL}px;font-weight:{800 if on else 600};}}")
        if not levels:
            self._diff_text.setText("Import the party to rate encounters.")
            return
        if not hostile:
            t = r["thresholds"]
            self._diff_text.setText(
                "Add monsters to rate the fight.\n"
                f"Party thresholds: Easy {t['Easy']:,} · Medium {t['Medium']:,} · "
                f"Hard {t['Hard']:,} · Deadly {t['Deadly']:,} XP")
            return
        counts = {}
        for e in hostile:
            counts[e.get("creature") or e.get("name")] = counts.get(e.get("creature") or e.get("name"), 0) + 1
        what = ", ".join(f"{n} {c}" for c, n in counts.items())
        mult = r["multiplier"]
        mult_s = f"{mult:g}"
        t = r["thresholds"]
        rating = r["rating"]
        self._diff_text.setText(
            f"{what}: {r['base']:,} XP, ×{mult_s} for {len(hostile)} = {r['adjusted']:,} XP"
            + (" (Trivial: under Easy)" if rating == "Trivial" else "") + "\n"
            f"Party of {len(levels)}: Easy {t['Easy']:,} · Medium {t['Medium']:,} · "
            f"Hard {t['Hard']:,} · Deadly {t['Deadly']:,}\n"
            f"Each character earns {r['per_character']:,} XP.")
