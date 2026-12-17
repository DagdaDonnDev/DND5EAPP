"""The DM screen's Notes tab (desktop): sections down the left (Sessions,
NPCs, Places... and the DM's own), the notes in the one picked, and the
note open on the right, with its links to characters, monsters, maps and
other notes. Saved as you type (core/dm_notes.py keeps the notebook)."""
from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMenu,
                               QMessageBox, QPlainTextEdit, QPushButton, QScrollArea, QVBoxLayout, QWidget)

from dnd_app.core import dm_notes as N
from dnd_app.ui_desktop import icons as _icons
from dnd_app.ui_desktop.shared import _btn, h as _h
from dnd_app.ui_desktop.style.theme import *

LINK_COLOURS = {"pc": ("#9aa6ff", "#7c8cf8"), "monster": ("#ff8787", "#ff6b6b"),
                "map": ("#e0a458", "#e0a458"), "note": ("#38d9a9", "#20c997"), "spell": ("#b197fc", "#b197fc"),
                "item": ("#ffd43b", "#fcc419"), "feat": ("#74c0fc", "#4dabf7"), "rule": ("#ced4da", "#adb5bd"),
                "trap": ("#ff922b", "#fd7e14"), "table": ("#ffd43b", "#fab005"), "lore": ("#e599f7", "#cc5de8")}     # (text, tint)


class SectionRow(QPushButton):
    """A section: its icon, its name, how many notes."""

    def __init__(self, sec, count, on):
        super().__init__()
        self.sec = sec
        self.setCheckable(True); self.setChecked(on)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(36)
        self.setAccessibleName(f"{sec['name']}, {count} note{'s' if count != 1 else ''}")
        lay = QHBoxLayout(self); lay.setContentsMargins(10, 0, 10, 0); lay.setSpacing(10)
        colour = GOLD2 if on else TEXT2
        ic = QLabel(); ic.setPixmap(_icons.pixmap(sec.get("icon") or N.OWN_ICON, 16, colour))
        name = _h(sec["name"], GOLD2 if on else TEXT, FS_BODY, on, wrap=False)
        n = _h(str(count), TEXT2, FS_SMALL, wrap=False)
        for w in (ic, name, n):
            w.setAttribute(Qt.WA_TransparentForMouseEvents)
        lay.addWidget(ic); lay.addWidget(name, 1); lay.addWidget(n)
        self.setStyleSheet(f"QPushButton{{background:{qa(GOLD, 0x22) if on else 'transparent'};border:none;"
                           f"border-radius:8px;min-height:36px;max-height:36px;padding:0;}} QPushButton:hover{{background:{SURF2 if not on else qa(GOLD, 0x2e)};}}"
                           f"QPushButton:focus{{outline:none;border:1px solid {GOLD};}}")


class NoteCard(QFrame):
    """A note in the list: its title, when, the start of it."""

    def __init__(self, n, on, tag=""):
        super().__init__()
        self.setObjectName("noteCard")
        self.setStyleSheet(f"QFrame#noteCard{{background:{SURF};border:{2 if on else 1}px solid "
                           f"{GOLD if on else BORDER};border-radius:10px;}} QLabel{{border:none;background:transparent;}}")
        lay = QVBoxLayout(self); lay.setContentsMargins(12, 9, 12, 10); lay.setSpacing(3)
        top = QHBoxLayout(); top.setSpacing(6)
        if n.get("star"):
            s = QLabel(); s.setPixmap(_icons.pixmap("star_solid", 14, GOLD2)); top.addWidget(s)
        t = _h(n.get("title") or "New note", TEXT, FS_BODY, True, wrap=False)
        t.setMinimumWidth(10)
        top.addWidget(t, 1)
        top.addWidget(_h(N.when(n.get("changed")), TEXT2, FS_SMALL, wrap=False))
        lay.addLayout(top)
        body = " ".join((n.get("body") or "").split())
        snip = _h((body[:84] + "…") if len(body) > 84 else (body or "Empty"), TEXT2, FS_SMALL)
        snip.setFixedHeight(38); snip.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        lay.addWidget(snip)
        if tag:
            lay.addWidget(_h(tag.upper(), TEAL2, FS_TINY, True, wrap=False))
        self.setFixedHeight(84 + (18 if tag else 0))


class NotesPage(QWidget):
    def __init__(self, screen):
        super().__init__()
        self.screen = screen
        self.state = screen.state
        N.notebook(self.state)
        self.sid = "sessions" if N.section(self.state, "sessions") else N.notebook(self.state)["sections"][0]["id"]
        self.nid = None
        self._timer = QTimer(self); self._timer.setSingleShot(True); self._timer.setInterval(600)
        self._timer.timeout.connect(self.save)
        self.setObjectName("dmNotesPage")
        self.setStyleSheet(f"QWidget#dmNotesPage{{background:{BG};}} QLabel{{border:none;background:transparent;}}")
        root = QHBoxLayout(self); root.setContentsMargins(0, 0, 0, 0); root.setSpacing(0)

        # ── sections ──────────────────────────────────────────────────────
        left = QFrame(); left.setObjectName("notesSections"); left.setFixedWidth(240)
        left.setStyleSheet(f"QFrame#notesSections{{background:{SURF};border-right:1px solid {BORDER};}}")
        ll = QVBoxLayout(left); ll.setContentsMargins(12, 14, 12, 14); ll.setSpacing(2)
        cap = _h("SECTIONS", TEXT3, FS_TINY, True, wrap=False); cap.setContentsMargins(10, 0, 0, 6)
        ll.addWidget(cap)
        self._secs = QVBoxLayout(); self._secs.setSpacing(2)
        ll.addLayout(self._secs)
        add = _btn("New section", TEAL, variant="ghost", height=36, min_height0=True, font_size=FS_BODY,
                   border_alpha=0x00, text_color=TEAL2)
        _icons.set_button_icon(add, "plus", 16, TEAL2)
        add.setStyleSheet(add.styleSheet() + "QPushButton{text-align:left;padding-left:10px;}")
        add.clicked.connect(self._add_section)
        ll.addWidget(add)
        ll.addStretch(1)
        ll.addWidget(_h("Right-click a section to rename, move or remove it.", TEXT2, FS_SMALL))
        root.addWidget(left)

        # ── the notes in it ───────────────────────────────────────────────
        mid = QFrame(); mid.setObjectName("notesList"); mid.setFixedWidth(420)
        mid.setStyleSheet(f"QFrame#notesList{{background:{BG};border-right:1px solid {BORDER};}}")
        ml = QVBoxLayout(mid); ml.setContentsMargins(16, 14, 16, 14); ml.setSpacing(10)
        head = QHBoxLayout(); head.setSpacing(8)
        self._sec_icon = QLabel(); head.addWidget(self._sec_icon)
        self._sec_name = _h("", GOLD2, FS_HEAD, True, wrap=False); head.addWidget(self._sec_name, 1)
        # quests: as a list, or as a board by where they stand
        self._view_btns = {}
        for key, text in (("list", "List"), ("board", "Board")):
            b = _btn(text, TEAL, variant="chip", height=32, min_height0=True, font_size=FS_SMALL)
            b.setCheckable(True); b.setObjectName(f"notesView_{key}")
            b.setStyleSheet(b.styleSheet() + f"QPushButton:checked{{background:{TEAL};color:{on_fill(TEAL)};}}")
            b.clicked.connect(lambda _c=False, k=key: self.set_board(k == "board"))
            head.addWidget(b); self._view_btns[key] = b
        self._board_on = True
        new = _btn("New note", GOLD, variant="cta", height=32, min_height0=True, font_size=FS_SMALL,
                   text_color=GOLD2, hover_text=on_fill(GOLD))
        _icons.set_button_icon(new, "plus", 14); new.setObjectName("notesNew")
        new.setToolTip("A new note in this section  (Ctrl+N)")
        new.clicked.connect(self.new_note)
        head.addWidget(new)
        ml.addLayout(head)
        # this session, on the Sessions section
        self._session_row = QWidget()
        sr = QHBoxLayout(self._session_row); sr.setContentsMargins(0, 0, 0, 0); sr.setSpacing(6)
        self.session_lbl = _h("", TEXT2, FS_SMALL, wrap=False); sr.addWidget(self.session_lbl, 1)
        for txt, d, tip in (("−", -1, "Back a session"), ("+", 1, "Next session")):
            sb = _btn(txt, SURF2, variant="neutral", width=32, height=28, min_height0=True)
            sb.setToolTip(tip); sb.setAccessibleName(tip)
            sb.clicked.connect(lambda _c=False, d=d: screen._bump_session(d))
            sr.addWidget(sb)
        ml.addWidget(self._session_row)
        self._find = QLineEdit(); self._find.setObjectName("notesFind"); self._find.setFixedHeight(42)
        self._find.setPlaceholderText("Find in all notes")
        self._find.addAction(_icons.icon("search", 16, TEXT2), QLineEdit.LeadingPosition)
        self._find.setClearButtonEnabled(True)
        self._find.textChanged.connect(lambda _t: self._fill_list())
        ml.addWidget(self._find)
        self._list = QListWidget(); self._list.setObjectName("notesCards")
        self._list.setStyleSheet(f"QListWidget{{background:transparent;border:none;outline:none;}}"
                                 f"QListWidget::item{{border:none;padding:0;margin:0 0 8px 0;}}"
                                 f"QListWidget::item:selected{{background:transparent;}}")
        self._list.setVerticalScrollMode(QListWidget.ScrollPerPixel)
        self._list.setSpacing(0)
        self._list.currentItemChanged.connect(self._picked)
        ml.addWidget(self._list, 1)
        root.addWidget(mid)
        self._mid = mid
        from dnd_app.ui_desktop.dm_quests import QuestBoard
        self.board = QuestBoard(self)
        self.board.hide()

        # ── the note ──────────────────────────────────────────────────────
        right = QWidget(); right.setObjectName("notesEditor")
        rl = QVBoxLayout(right); rl.setContentsMargins(24, 16, 24, 16); rl.setSpacing(8)
        top = QHBoxLayout(); top.setSpacing(6)
        self._title = QLineEdit(); self._title.setObjectName("noteTitle")
        self._title.setAccessibleName("Note title"); self._title.setPlaceholderText("Title")
        self._title.setStyleSheet(f"QLineEdit{{background:transparent;border:1px solid transparent;border-radius:6px;"
                                  f"color:{TEXT};font-size:{FS_TITLE}px;font-weight:800;padding:2px 4px;}}"
                                  f"QLineEdit:hover{{border-color:{BORDER};}} QLineEdit:focus{{border-color:{GOLD};}}")
        self._title.textEdited.connect(lambda _t: self._timer.start())
        top.addWidget(self._title, 1)
        self._star = _btn("", GOLD, variant="ghost", width=32, height=32, min_height0=True, border_alpha=0x66)
        self._star.setCheckable(True); self._star.setToolTip("Star it: it stays at the top of its section")
        self._star.setAccessibleName("Star")
        self._star.clicked.connect(self._toggle_star)
        top.addWidget(self._star)
        rm = _btn("", CRIMSON, variant="ghost", width=32, height=32, min_height0=True, border_alpha=0x66)
        _icons.set_button_icon(rm, "trash", 16); rm.setToolTip("Delete this note"); rm.setAccessibleName("Delete note")
        rm.clicked.connect(self._delete)
        top.addWidget(rm)
        rl.addLayout(top)
        self._meta = _h("", TEXT2, FS_SMALL, wrap=False); rl.addWidget(self._meta)
        # a quest's stage and reward
        from PySide6.QtWidgets import QComboBox
        self._quest_row = QWidget()
        qr = QHBoxLayout(self._quest_row); qr.setContentsMargins(0, 0, 0, 0); qr.setSpacing(8)
        qr.addWidget(_h("Where it stands", TEXT2, FS_SMALL, True, wrap=False))
        self._stage = QComboBox(); self._stage.setAccessibleName("Where the quest stands"); self._stage.setFixedHeight(32)
        for k, name in N.QUEST_STAGES:
            self._stage.addItem(name, k)
        self._stage.activated.connect(lambda _i: self._set_quest("stage", self._stage.currentData()))
        qr.addWidget(self._stage)
        qr.addWidget(_h("Reward", TEXT2, FS_SMALL, True, wrap=False))
        self._reward = QLineEdit(); self._reward.setPlaceholderText("200 gp, a favour…"); self._reward.setFixedHeight(32)
        self._reward.setAccessibleName("Reward")
        self._reward.editingFinished.connect(lambda: self._set_quest("reward", self._reward.text().strip()))
        qr.addWidget(self._reward, 1)
        rl.addWidget(self._quest_row)
        self._links = QHBoxLayout(); self._links.setSpacing(6)
        rl.addLayout(self._links)
        self._body = QPlainTextEdit(); self._body.setObjectName("noteBody")
        self._body.setAccessibleName("Note")
        self._body.setPlaceholderText("What happened, who they met, what's next…")
        self._body.setStyleSheet(f"QPlainTextEdit{{background:{SURF};border:1px solid {BORDER};border-radius:10px;"
                                 f"color:{TEXT};font-size:{FS_BODY}px;padding:12px;}}"
                                 f"QPlainTextEdit:focus{{border-color:{BORDER2};}}")
        self._body.textChanged.connect(self._timer.start)
        rl.addWidget(self._body, 1)
        self._empty = _h("Pick a note, or start a new one with New note.", TEXT2, FS_BODY)
        self._empty.setAlignment(Qt.AlignCenter)
        rl.addWidget(self._empty)
        self._editor = [self._title, self._star, rm, self._meta, self._body]
        self._rm = rm
        root.addWidget(right, 1)
        self._right = right
        root.addWidget(self.board, 1)

        from PySide6.QtGui import QKeySequence, QShortcut
        QShortcut(QKeySequence("Ctrl+N"), self, self.new_note)
        QShortcut(QKeySequence("Ctrl+F"), self, lambda: (self._find.setFocus(), self._find.selectAll()))
        self.refresh()

    # ── filling it ────────────────────────────────────────────────────────
    def refresh(self):
        self._fill_sections()
        self._fill_list()
        self._fill_note()
        self.session_changed()
        self._show_board()

    def set_board(self, on):
        self._board_on = bool(on)
        self._show_board()

    def _show_board(self):
        quests = self.sid == "quests" and not self._find.text().strip()
        on = quests and self._board_on
        for k, b in self._view_btns.items():
            b.setVisible(quests); b.setChecked((k == "board") == on)
        self.board.setVisible(on)
        self._right.setVisible(not on)
        self._mid.setVisible(not on)
        if on:
            self.board.refresh()

    def _set_quest(self, key, value):
        n = N.note(self.state, self.nid) if self.nid else None
        if n is not None and N.edit_note(n, **{key: value}):
            self.screen._save(); self._fill_list()

    def session_changed(self):
        self.session_lbl.setText(f"This is session {self.state.get('session', 1)}: a new note here is named for it.")

    def _clear(self, lay):
        while lay.count():
            it = lay.takeAt(0)
            if it.widget() is not None:
                it.widget().deleteLater()

    def _fill_sections(self):
        self._clear(self._secs)
        nb = N.notebook(self.state)
        for s in nb["sections"]:
            count = sum(1 for n in nb["notes"] if n["section"] == s["id"])
            row = SectionRow(s, count, s["id"] == self.sid and not self._find.text().strip())
            row.clicked.connect(lambda _c=False, sid=s["id"]: self.pick_section(sid))
            row.setContextMenuPolicy(Qt.CustomContextMenu)
            row.customContextMenuRequested.connect(lambda pos, sid=s["id"], w=row: self._section_menu(sid, w.mapToGlobal(pos)))
            self._secs.addWidget(row)
        sec = N.section(self.state, self.sid) or nb["sections"][0]
        self._sec_icon.setPixmap(_icons.pixmap(sec.get("icon") or N.OWN_ICON, 20, GOLD2))
        self._sec_name.setText(sec["name"])
        self._session_row.setVisible(self.sid == "sessions")

    def _fill_list(self):
        text = self._find.text().strip()
        self._list.blockSignals(True)
        self._list.clear()
        if text:
            notes = N.search(self.state, text)
            self._sec_name.setText(f"Found {len(notes)}")
            self._sec_icon.setPixmap(_icons.pixmap("search", 20, GOLD2))
        else:
            notes = N.notes_in(self.state, self.sid)
            sec = N.section(self.state, self.sid)
            if sec is not None:
                self._sec_name.setText(sec["name"])
                self._sec_icon.setPixmap(_icons.pixmap(sec.get("icon") or N.OWN_ICON, 20, GOLD2))
        width = self._list.viewport().width() or 380
        for n in notes:
            tag = (N.section(self.state, n["section"]) or {}).get("name", "") if text else ""
            card = NoteCard(n, n["id"] == self.nid, tag)
            it = QListWidgetItem(); it.setData(Qt.UserRole, n["id"])
            it.setSizeHint(QSize(width, card.sizeHint().height()))
            self._list.addItem(it); self._list.setItemWidget(it, card)
            if n["id"] == self.nid:
                self._list.setCurrentItem(it)
        if not notes:
            it = QListWidgetItem(); it.setFlags(Qt.NoItemFlags)
            msg = _h("Nothing found." if text else "No notes here yet: New note starts one.", TEXT2, FS_SMALL)
            msg.setContentsMargins(4, 8, 4, 8)
            it.setSizeHint(QSize(width, 40)); self._list.addItem(it); self._list.setItemWidget(it, msg)
        self._list.blockSignals(False)

    def _fill_note(self):
        n = N.note(self.state, self.nid) if self.nid else None
        for w in self._editor:
            w.setVisible(n is not None)
        self._quest_row.setVisible(False)
        self._empty.setVisible(n is None)
        self._clear(self._links)
        if n is None:
            return
        for w, v in ((self._title, n.get("title", "")),):
            if w.text() != v:
                w.setText(v)
        if self._body.toPlainText() != n.get("body", ""):
            self._body.blockSignals(True); self._body.setPlainText(n.get("body", "")); self._body.blockSignals(False)
        self._star.setChecked(bool(n.get("star")))
        quest = n.get("section") == "quests"
        self._quest_row.setVisible(quest)
        if quest:
            self._stage.setCurrentIndex(max(0, self._stage.findData(n.get("stage", "open"))))
            self._reward.setText(n.get("reward", ""))
        _icons.set_button_icon(self._star, "star_solid" if n.get("star") else "star", 16)
        sec = (N.section(self.state, n["section"]) or {}).get("name", "")
        self._meta.setText(f"{sec} · made {N.when(n.get('made'))} · session {n.get('session', 1)} · saved as you type")
        self._links.addWidget(_h("Links", TEXT2, FS_SMALL, True, wrap=False))
        for l in n["links"]:
            fg, tint = LINK_COLOURS.get(l["kind"], (TEXT2, TEXT2))
            bg = qa(tint, 0x26)
            b = QPushButton(l["name"]); b.setCursor(Qt.PointingHandCursor)
            b.setFixedHeight(26)
            b.setToolTip("Open it · right-click to take the link off")
            b.setStyleSheet(f"QPushButton{{background:{bg};color:{fg};border:none;border-radius:6px;padding:0 9px;"
                            f"font-size:{FS_SMALL}px;font-weight:800;}} QPushButton:hover{{border:1px solid {fg};}}")
            b.clicked.connect(lambda _c=False, l=l: self.open_link(l))
            b.setContextMenuPolicy(Qt.CustomContextMenu)
            b.customContextMenuRequested.connect(lambda _p, n=n, l=l: self._unlink(n, l))
            self._links.addWidget(b)
        add = _btn("+ Link", TEAL, variant="chip", height=26, min_height0=True, font_size=FS_SMALL)
        add.setObjectName("noteAddLink")
        add.setToolTip("Link a character, a monster, a map or another note")
        add.clicked.connect(lambda: self._link_menu(add))
        self._links.addWidget(add)
        self._links.addStretch(1)

    # ── doing things ──────────────────────────────────────────────────────
    def pick_section(self, sid):
        self.save()
        self._find.blockSignals(True); self._find.clear(); self._find.blockSignals(False)
        self.sid = sid
        notes = N.notes_in(self.state, sid)
        self.nid = notes[0]["id"] if notes else None
        self.refresh()

    def _picked(self, cur, _prev):
        nid = cur.data(Qt.UserRole) if cur is not None else None
        if not nid or nid == self.nid:
            return
        self.save()
        self.nid = nid
        self._fill_list(); self._fill_note()

    def open_note(self, nid):
        n = N.note(self.state, nid)
        if n is None:
            return
        self.save()
        self._find.blockSignals(True); self._find.clear(); self._find.blockSignals(False)
        self.sid, self.nid = n["section"], nid
        self.refresh()

    def new_note(self):
        self.save()
        if self._find.text().strip():
            self._find.blockSignals(True); self._find.clear(); self._find.blockSignals(False)
        n = N.new_note(self.state, self.sid)
        self.nid = n["id"]
        self.screen._save()
        self.refresh()
        self._title.setFocus(); self._title.selectAll()
        return n

    def save(self):
        """What's typed, into the note (and the campaign's file)."""
        self._timer.stop()
        n = N.note(self.state, self.nid) if self.nid else None
        if n is None:
            return
        if N.edit_note(n, title=self._title.text().strip() or "New note", body=self._body.toPlainText()):
            self.screen._save()
            cur = self._list.currentItem()
            if cur is not None and cur.data(Qt.UserRole) == n["id"]:
                card = NoteCard(n, True)
                self._list.setItemWidget(cur, card)

    def _toggle_star(self):
        n = N.note(self.state, self.nid)
        if n is not None:
            self.save()
            N.edit_note(n, star=not n.get("star"))
            self.screen._save(); self.refresh()

    def _delete(self):
        from dnd_app.ui_desktop.popups import Tell
        n = N.note(self.state, self.nid)
        if n is None:
            return
        if Tell.question(self, "Delete this note?", f"“{n['title']}” goes for good.") != QMessageBox.Yes:
            return
        self._timer.stop()
        N.delete_note(self.state, n["id"])
        rest = N.notes_in(self.state, self.sid)
        self.nid = rest[0]["id"] if rest else None
        self.screen._save(); self.refresh()

    # sections
    def _add_section(self):
        from dnd_app.ui_desktop.popups import Ask
        name, ok = Ask.getText(self, "New section", "Its name (Factions, Gods, Rumours…)")
        if ok and name.strip():
            s = N.add_section(self.state, name)
            self.screen._save()
            self.pick_section(s["id"])

    def _section_menu(self, sid, gpos):
        from dnd_app.ui_desktop.popups import Ask, Tell
        s = N.section(self.state, sid)
        m = QMenu(self)

        def rename():
            name, ok = Ask.getText(self, "Rename section", "Its name", text=s["name"])
            if ok and name.strip():
                N.rename_section(self.state, sid, name); self.screen._save(); self.refresh()

        def move(step):
            N.move_section(self.state, sid, step); self.screen._save(); self.refresh()

        def remove():
            count = len(N.notes_in(self.state, sid))
            secs = N.notebook(self.state)["sections"]
            i = next(k for k, x in enumerate(secs) if x["id"] == sid)
            into = secs[i - 1 if i else 1]["name"]
            msg = f"Its {count} note{'s' if count != 1 else ''} move to {into}." if count else "It has no notes."
            if Tell.question(self, f"Remove {s['name']}?", msg) == QMessageBox.Yes:
                to = N.remove_section(self.state, sid)
                self.screen._save()
                self.pick_section(to)
        m.addAction(_icons.icon("pencil", 16), "Rename…", rename)
        m.addAction(_icons.icon("arrow_up", 16), "Move up", lambda: move(-1))
        m.addAction(_icons.icon("arrow_down", 16), "Move down", lambda: move(1))
        m.addSeparator()
        a = m.addAction(_icons.icon("trash", 16), "Remove…", remove)
        a.setEnabled(len(N.notebook(self.state)["sections"]) > 1)
        m.exec(gpos)

    # links
    def _link_menu(self, anchor):
        n = N.note(self.state, self.nid)
        if n is None:
            return
        m = QMenu(self)
        party = m.addMenu(_icons.icon("pawn", 16), "A character")
        for key, _p, _c, st in self.screen._party:
            party.addAction(st["name"], lambda k=key, nm=st["name"]: self._link(n, "pc", k, nm))
        party.setEnabled(bool(self.screen._party))
        m.addAction(_icons.icon("skull", 16), "A monster…", lambda: self._link_monster(n))
        maps = m.addMenu(_icons.icon("map", 16), "A map")
        for mp in self.state.get("maps", []):
            maps.addAction(mp["name"], lambda i=mp["id"], nm=mp["name"]: self._link(n, "map", i, nm))
        maps.setEnabled(bool(self.state.get("maps")))
        notes = m.addMenu(_icons.icon("notes", 16), "Another note")
        nb = N.notebook(self.state)
        for s in nb["sections"]:
            these = [x for x in N.notes_in(self.state, s["id"]) if x["id"] != n["id"]]
            if these:
                sub = notes.addMenu(s["name"])
                for x in these:
                    sub.addAction(x["title"], lambda i=x["id"], nm=x["title"]: self._link(n, "note", i, nm))
        notes.setEnabled(len(nb["notes"]) > 1)
        m.exec(anchor.mapToGlobal(anchor.rect().bottomLeft()))

    def _link_monster(self, n):
        from dnd_app.data.bestiary import bestiary
        from dnd_app.ui_desktop.popups import Ask
        names = sorted(bestiary())
        name, ok = Ask.getItem(self, "Link a monster", "Which creature (type to find it)", names, 0, True)
        if ok and name in bestiary():
            self._link(n, "monster", name, name)

    def _link(self, n, kind, key, name):
        if N.add_link(n, kind, key, name):
            self.screen._save(); self._fill_note()

    def _unlink(self, n, l):
        m = QMenu(self)
        m.addAction(_icons.icon("trash", 16), f"Take off the link to {l['name']}",
                    lambda: (N.remove_link(n, l["kind"], l["key"]), self.screen._save(), self._fill_note()))
        from PySide6.QtGui import QCursor
        m.exec(QCursor.pos())

    def open_link(self, l):
        """A link, opened: the note, the map, the creature's stat block, the character's card."""
        kind, key = l["kind"], l["key"]
        if kind == "note":
            self.open_note(key)
        elif kind == "map":
            self.screen.open_map(key)
        elif kind == "monster":
            self.screen.browse("monster", key)
        elif kind in ("spell", "item", "feat", "rule", "trap", "table", "lore"):
            self.screen.browse(kind, key)
        elif kind == "pc":
            self.screen._show_page(0)
