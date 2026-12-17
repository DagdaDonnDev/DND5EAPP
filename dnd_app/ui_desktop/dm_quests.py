"""The Notes tab's quest board (desktop): the Quests section's notes as cards
in columns by where they stand (Open, Active, Done, Failed); drag a card
along, double-click it for the whole note, the bin deletes it. A quest is
still a note: its "stage" and "reward" are kept on it (core/dm_notes.py)."""
from PySide6.QtCore import QMimeData, Qt
from PySide6.QtGui import QDrag
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QMenu, QMessageBox, QScrollArea, QVBoxLayout, QWidget

from dnd_app.core import dm_notes as N
from dnd_app.ui_desktop import icons as _icons
from dnd_app.ui_desktop.shared import _btn, h as _h
from dnd_app.ui_desktop.style.theme import *

MIME = "application/x-mimic-quest"
STAGES = (("open", "OPEN", TEXT2), ("active", "ACTIVE", TEAL2), ("done", "DONE", GREEN2), ("failed", "FAILED", CRIM2))


class QuestCard(QFrame):
    def __init__(self, board, n):
        super().__init__()
        self.board, self.n = board, n
        self.setObjectName("questCard"); self.setCursor(Qt.OpenHandCursor)
        self.setStyleSheet(f"QFrame#questCard{{background:{SURF};border:1px solid {BORDER};border-radius:10px;}}"
                           f"QFrame#questCard:hover{{border-color:{BORDER2};}} QLabel{{border:none;background:transparent;}}")
        lay = QVBoxLayout(self); lay.setContentsMargins(12, 10, 10, 10); lay.setSpacing(4)
        top = QHBoxLayout(); top.setSpacing(6)
        t = _h(n.get("title") or "A quest", TEXT, FS_BODY, True); top.addWidget(t, 1)
        rm = _btn("", CRIMSON, variant="ghost", width=26, height=26, min_height0=True, border_alpha=0x55)
        _icons.set_button_icon(rm, "trash", 13, CRIMSON)
        rm.setToolTip("Delete this quest"); rm.setAccessibleName(f"Delete {n.get('title')}")
        rm.clicked.connect(lambda: board.delete(n))
        top.addWidget(rm, 0, Qt.AlignTop)
        lay.addLayout(top)
        body = " ".join((n.get("body") or "").split())
        if body:
            lay.addWidget(_h(body[:110] + ("…" if len(body) > 110 else ""), TEXT2, FS_SMALL))
        tags = QHBoxLayout(); tags.setSpacing(5)
        for l in n.get("links", [])[:3]:
            tags.addWidget(_tag(l["name"].upper(), "#9aa6ff"))
        if n.get("reward"):
            tags.addWidget(_tag(n["reward"].upper(), GOLD2))
        tags.addStretch(1)
        lay.addLayout(tags)
        self._press = None

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._press = e.position()
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._press is not None and (e.position() - self._press).manhattanLength() > 8:
            self._press = None
            md = QMimeData(); md.setData(MIME, self.n["id"].encode())
            drag = QDrag(self); drag.setMimeData(md); drag.setPixmap(self.grab())
            drag.exec(Qt.MoveAction)
        super().mouseMoveEvent(e)

    def mouseDoubleClickEvent(self, e):
        self.board.open(self.n)

    def contextMenuEvent(self, e):
        m = QMenu(self)
        for key, name, _c in STAGES:
            a = m.addAction(f"Move to {name.title()}", lambda k=key: self.board.move(self.n, k))
            a.setEnabled(self.n.get("stage", "open") != key)
        m.addSeparator()
        m.addAction(_icons.icon("notes", 16), "Open the note", lambda: self.board.open(self.n))
        m.addAction(_icons.icon("trash", 16), "Delete…", lambda: self.board.delete(self.n))
        m.exec(e.globalPos())


def _tag(text, colour):
    t = QLabel(text)
    t.setStyleSheet(f"background:{qa(colour, 0x26)};color:{colour};font-size:{FS_TINY}px;font-weight:800;"
                    f"border-radius:6px;padding:2px 7px;")
    return t


class Column(QFrame):
    def __init__(self, board, key, name, colour):
        super().__init__()
        self.board, self.key = board, key
        self.setObjectName("questColumn"); self.setAcceptDrops(True)
        self._style(False)
        lay = QVBoxLayout(self); lay.setContentsMargins(10, 10, 10, 10); lay.setSpacing(8)
        head = QHBoxLayout()
        head.addWidget(_h(name, colour, FS_SMALL, True, wrap=False))
        self.count = _h("", TEXT2, FS_SMALL, wrap=False); head.addWidget(self.count); head.addStretch(1)
        lay.addLayout(head)
        self.cards = QVBoxLayout(); self.cards.setSpacing(8)
        lay.addLayout(self.cards)
        lay.addStretch(1)

    def _style(self, hot):
        self.setStyleSheet(f"QFrame#questColumn{{background:{BG};border:1px solid {GOLD if hot else BORDER};"
                           f"border-radius:12px;}} QLabel{{border:none;background:transparent;}}")

    def dragEnterEvent(self, e):
        if e.mimeData().hasFormat(MIME):
            self._style(True); e.acceptProposedAction()

    def dragLeaveEvent(self, e):
        self._style(False)

    def dropEvent(self, e):
        self._style(False)
        nid = bytes(e.mimeData().data(MIME)).decode()
        n = N.note(self.board.page.state, nid)
        if n is not None:
            self.board.move(n, self.key)
        e.acceptProposedAction()


class QuestBoard(QWidget):
    def __init__(self, page):
        super().__init__()
        self.page = page
        self.setObjectName("questBoard")
        self.setStyleSheet(f"QWidget#questBoard{{background:{BG};}}")
        outer = QVBoxLayout(self); outer.setContentsMargins(16, 14, 16, 16); outer.setSpacing(12)
        head = QHBoxLayout(); head.setSpacing(8)
        ic = QLabel(); ic.setPixmap(_icons.pixmap("star", 20, GOLD2)); head.addWidget(ic)
        head.addWidget(_h("Quests", GOLD2, FS_HEAD, True, wrap=False))
        self.sub = _h("", TEXT2, FS_SMALL, wrap=False); head.addWidget(self.sub)
        head.addStretch(1)
        for key, text in (("list", "List"), ("board", "Board")):
            b = _btn(text, TEAL, variant="chip", height=32, min_height0=True, font_size=FS_SMALL)
            if key == "board":
                b.setStyleSheet(b.styleSheet() + f"QPushButton{{background:{TEAL};color:{on_fill(TEAL)};}}")
            b.clicked.connect(lambda _c=False, k=key: page.set_board(k == "board"))
            head.addWidget(b)
        new = _btn("New quest", GOLD, variant="cta", height=32, min_height0=True, font_size=FS_SMALL,
                   text_color=GOLD2, hover_text=on_fill(GOLD))
        _icons.set_button_icon(new, "plus", 14); new.setObjectName("questNew")
        new.clicked.connect(self.new_quest)
        head.addWidget(new)
        outer.addLayout(head)
        lay = QHBoxLayout(); lay.setSpacing(12)
        outer.addLayout(lay, 1)
        self.columns = {}
        for key, name, colour in STAGES:
            col = Column(self, key, name, colour)
            scroll = QScrollArea(); scroll.setWidgetResizable(True); scroll.setFrameShape(QFrame.NoFrame)
            scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff); scroll.setWidget(col)
            lay.addWidget(scroll, 1)
            self.columns[key] = col

    def refresh(self):
        for key, col in self.columns.items():
            while col.cards.count():
                it = col.cards.takeAt(0)
                if it.widget():
                    it.widget().deleteLater()
            notes = [n for n in N.notes_in(self.page.state, "quests") if n.get("stage", "open") == key]
            self.sub.setText(f"{len(N.notes_in(self.page.state, 'quests'))} · drag a card to move it along; "
                             "double-click it for the whole note")
            col.count.setText(str(len(notes)))
            for n in notes:
                col.cards.addWidget(QuestCard(self, n))
            if not notes:
                col.cards.addWidget(_h("Drag a quest here", TEXT3, FS_SMALL))

    def new_quest(self):
        self.page.set_board(False)
        self.page.new_note()

    def move(self, n, stage):
        N.edit_note(n, stage=stage)
        self.page.screen._save()
        self.refresh()

    def open(self, n):
        self.page.set_board(False)
        self.page.open_note(n["id"])

    def delete(self, n):
        from dnd_app.ui_desktop.popups import Tell
        if Tell.question(self, "Delete this quest?", f"“{n['title']}” goes for good.") != QMessageBox.Yes:
            return
        N.delete_note(self.page.state, n["id"])
        self.page.screen._save()
        self.page.refresh()
