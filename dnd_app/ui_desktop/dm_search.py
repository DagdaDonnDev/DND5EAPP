"""Search across the DM screen (desktop, Ctrl+K): what's in the fight and
the DM's own notes and maps first, then the books (monsters, spells,
items, feats, rules, traps, tables, lore). ↑ ↓ to move, Enter to open."""
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QVBoxLayout, QWidget

from dnd_app.core import dm_browse as B
from dnd_app.core import dm_notes as N
from dnd_app.ui_desktop import icons as _icons
from dnd_app.ui_desktop.shared import h as _h
from dnd_app.ui_desktop.style.theme import *

PER_GROUP = 4
BOOKS = (("monster", "MONSTERS", "skull"), ("spell", "SPELLS", "spells"), ("item", "ITEMS", "potion"),
         ("feat", "FEATS", "star"), ("rule", "RULES", "info"), ("trap", "TRAPS", "flame"),
         ("table", "TABLES", "dice"), ("lore", "LORE", "orb"))


def _words(text):
    return [w for w in (text or "").lower().split() if w]


def _has(words, *texts):
    hay = " ".join(t or "" for t in texts).lower()
    return all(w in hay for w in words)


RECENT_MAX = 6


def do(screen, spec):
    """Open what a result names: ("fight", entry id), ("note", id), ("map", id) or (book kind, name)."""
    kind, key = spec
    if kind == "fight":
        e = next((e for e in screen.state["init"]["order"] if e["id"] == key or e.get("key") == key), None)
        if e is not None:
            screen.show_creature(e)
    elif kind == "note":
        screen.open_note(key)
    elif kind == "map":
        screen.open_map(key)
    else:
        screen.browse(kind, key)


def remember(screen, group, icon, title, sub, spec):
    """A result opened goes first in Recent (what an empty search shows)."""
    rec = screen.state.setdefault("search_recent", [])
    rec[:] = [r for r in rec if tuple(r["spec"]) != tuple(spec)]
    rec.insert(0, {"group": group, "icon": icon, "title": title, "sub": sub, "spec": list(spec)})
    del rec[RECENT_MAX:]


def _still_there(screen, spec):
    kind, key = spec
    st = screen.state
    if kind == "fight":
        return any(e["id"] == key or e.get("key") == key for e in st["init"]["order"])
    if kind == "note":
        return N.note(st, key) is not None
    if kind == "map":
        return any(m["id"] == key for m in st.get("maps", []))
    return True


def starting(screen) -> list:
    """Before anything's typed: what was opened lately, whose turn it is and
    who's next, and the notes changed last."""
    st = screen.state
    out = []
    recent = [(r["title"], f"{r['group'].capitalize()} · {r['sub']}" if r.get("sub") else r["group"].capitalize(),
               tuple(r["spec"]), r["group"], r.get("icon", "search"))
              for r in st.get("search_recent", []) if _still_there(screen, tuple(r["spec"]))]
    if recent:
        out.append(("RECENT", "hourglass", recent))
    order = st["init"]["order"]
    if order:
        start = st["init"]["turn"] if st["init"]["round"] else 0
        fight = []
        for i in range(min(len(order), PER_GROUP + 2)):
            e = order[(start + i) % len(order)]
            rec, mx, name = screen._record(e)
            tag = "Their turn" if st["init"]["round"] and i == 0 else ("Next" if st["init"]["round"] and i == 1 else "")
            sub = " · ".join(x for x in (tag, f"{rec.get('hp', mx)} / {mx}") if x)
            fight.append((name, sub, ("fight", e["id"])))
        out.append(("IN THIS FIGHT", "combat", fight))
    notes = sorted(N.notebook(st)["notes"], key=lambda n: -n.get("changed", 0))[:3]
    if notes:
        out.append(("NOTES CHANGED LAST", "notes",
                     [(n["title"], " ".join((n.get("body") or "").split())[:80], ("note", n["id"])) for n in notes]))
    return out


def results(screen, text) -> list:
    """[(group, icon, [(title, sub, spec)])] for some words (spec: see do())."""
    words = _words(text)
    if not words:
        return starting(screen)
    out = []
    st = screen.state
    fight = []
    for e in st["init"]["order"]:
        rec, mx, name = screen._record(e)
        if _has(words, name, e.get("creature")):
            sub = f"{rec.get('hp', mx)} / {mx}" + (f" · initiative {e['init']}" if e.get("init") is not None else "")
            fight.append((name, sub, ("fight", e["id"])))
    if fight:
        out.append(("IN THIS FIGHT", "combat", fight[:PER_GROUP]))
    notes = [(n["title"], " ".join((n.get("body") or "").split())[:80], ("note", n["id"]))
             for n in sorted(N.search(st, text), key=lambda n: not _has(words, n["title"]))]   # (a name first)
    if notes:
        out.append(("NOTES", "notes", notes[:PER_GROUP]))
    maps = []
    for m in st.get("maps", []):
        on = [p for p in m.get("pieces", []) if _has(words, screen._record(_entry(screen, p))[2])] if m.get("pieces") else []
        if _has(words, m["name"], m.get("category")) or on:
            sub = f"{len(on)} of them on it" if on and not _has(words, m["name"]) else f"{m['w'] * 5} × {m['h'] * 5} ft"
            maps.append((m["name"], sub, ("map", m["id"])))
    if maps:
        out.append(("MAPS", "map", maps[:PER_GROUP]))
    books = []
    for kind, group, icon in BOOKS:
        hits = sorted((r for r in B.rows(kind, st) if _has(words, r["name"])), key=lambda r: _rank(r["name"], words[0]))
        if hits:
            books.append((_rank(hits[0]["name"], words[0])[:3], group, icon,
                          [(r["name"], _sub(kind, r), (kind, r["name"])) for r in hits[:PER_GROUP]]))
    # the book with the closest name first: "fireball" opens on Spells
    books.sort(key=lambda b: b[0])
    return out + [b[1:] for b in books]


def _rank(name, word):
    """Best first: the name itself, then a whole first word ("Fire Giant"
    before "Firefist"), then a start, then the shortest."""
    n = name.lower()
    return (n != word, not (n + " ").startswith(word + " "), not n.startswith(word), len(n))


def _entry(screen, piece):
    """What a map piece stands for: its initiative entry, or its party key."""
    if piece.get("pc"):
        return piece["pc"]
    return next((e for e in screen.state["init"]["order"] if e["id"] == piece.get("entry")), {"name": "?"})


def _sub(kind, r):
    return {"monster": lambda: f"CR {r.get('cr')} · {r.get('size', '')} {r.get('type', '')}",
            "spell": lambda: f"{r.get('level_name')} · {r.get('school')}",
            "item": lambda: " · ".join(x for x in (r.get("group"), r.get("rarity")) if x),
            "feat": lambda: r.get("prereq") or "No prerequisite",
            "rule": lambda: r.get("group", ""), "trap": lambda: r.get("line", ""),
            "table": lambda: r.get("line", ""), "lore": lambda: r.get("line", "")}.get(kind, lambda: "")()


class SearchPalette(QDialog):
    def __init__(self, screen):
        super().__init__(screen, Qt.FramelessWindowHint | Qt.Dialog)
        self.screen = screen
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setModal(True)
        outer = QVBoxLayout(self); outer.setContentsMargins(0, 0, 0, 0)
        card = QFrame(); card.setObjectName("dmSearch")
        card.setStyleSheet(f"QFrame#dmSearch{{background:{SURF};border:1px solid {BORDER2};border-radius:12px;}}"
                           f"QLabel{{border:none;background:transparent;}}")
        outer.addWidget(card)
        lay = QVBoxLayout(card); lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(0)
        self.find = QLineEdit(); self.find.setObjectName("dmSearchText")
        self.find.setPlaceholderText("Search the fight, your notes and maps, and the books")
        # (empty, it shows what you opened lately and whose turn it is)
        self.find.addAction(_icons.icon("search", 18, GOLD2), QLineEdit.LeadingPosition)
        self.find.setStyleSheet(f"QLineEdit{{background:transparent;border:none;border-bottom:1px solid {BORDER};"
                                f"border-radius:0;color:{TEXT};font-size:{FS_HEAD}px;padding:14px 10px;min-height:30px;}}")
        lay.addWidget(self.find)
        self.list = QListWidget(); self.list.setObjectName("dmSearchList")
        self.list.setStyleSheet(f"QListWidget{{background:transparent;border:none;outline:none;color:{TEXT};}}"
                                f"QListWidget::item{{padding:0;border:none;}}"
                                f"QListWidget::item:selected{{background:{qa(GOLD, 0x22)};}}")
        lay.addWidget(self.list, 1)
        foot = _h("↑ ↓ to move · Enter to open · Esc to close", TEXT2, FS_SMALL, wrap=False)
        foot.setStyleSheet(f"QLabel{{background:{SURF2};border-top:1px solid {BORDER};padding:8px 14px;"
                           f"border-bottom-left-radius:12px;border-bottom-right-radius:12px;}}")
        lay.addWidget(foot)
        self._timer = QTimer(self); self._timer.setSingleShot(True); self._timer.setInterval(120)
        self._timer.timeout.connect(self.fill)
        self.find.textChanged.connect(lambda _t: self._timer.start())
        self.find.returnPressed.connect(self.go)
        self.list.itemClicked.connect(lambda _it: self.go())
        self.list.itemActivated.connect(lambda _it: self.go())
        self.find.installEventFilter(self)
        w = min(820, screen.width() - 80)
        self.resize(w, 600)
        g = screen.geometry()
        self.move(screen.mapToGlobal(screen.rect().topLeft()).x() + (g.width() - w) // 2,
                  screen.mapToGlobal(screen.rect().topLeft()).y() + 90)
        self.fill()

    def eventFilter(self, obj, e):
        from PySide6.QtCore import QEvent
        if obj is self.find and e.type() == QEvent.KeyPress and e.key() in (Qt.Key_Down, Qt.Key_Up):
            self.step(1 if e.key() == Qt.Key_Down else -1)
            return True
        return super().eventFilter(obj, e)

    def step(self, d):
        rows = [i for i in range(self.list.count()) if self.list.item(i).data(Qt.UserRole)]
        if not rows:
            return
        cur = self.list.currentRow()
        pos = rows.index(cur) if cur in rows else -1
        self.list.setCurrentRow(rows[max(0, min(len(rows) - 1, pos + d))])

    def fill(self):
        self.list.clear()
        self._actions = {}
        res = results(self.screen, self.find.text())
        if self.find.text().strip() and not res:
            it = QListWidgetItem("  Nothing found."); it.setFlags(Qt.NoItemFlags); self.list.addItem(it)
        first = None
        for group, icon, rows in res:
            head = QListWidgetItem(); head.setFlags(Qt.NoItemFlags)
            lab = QWidget(); hl = QHBoxLayout(lab); hl.setContentsMargins(16, 10, 16, 2); hl.setSpacing(6)
            pic = QLabel(); pic.setPixmap(_icons.pixmap(icon, 13, TEXT2)); hl.addWidget(pic)
            txt = QLabel(group); txt.setStyleSheet(f"color:{TEXT2};font-size:{FS_TINY}px;font-weight:800;")
            hl.addWidget(txt); hl.addStretch(1)
            head.setSizeHint(lab.sizeHint()); self.list.addItem(head); self.list.setItemWidget(head, lab)
            for row in rows:
                title, sub, spec = row[:3]
                # (a Recent row keeps the group it came from)
                g, ic = (row[3], row[4]) if len(row) > 3 else (group, icon)
                it = QListWidgetItem(); key = f"{group}:{title}:{self.list.count()}"
                it.setData(Qt.UserRole, key)
                self._actions[key] = (spec, g, ic, title, row[1] if len(row) <= 3 else
                                      (sub.split(" · ", 1)[1] if " · " in sub else ""))
                lab = QLabel(f"<b style='font-size:{FS_BODY}px'>{title}</b>&nbsp;&nbsp;"
                             f"<span style='color:{TEXT2};font-size:{FS_SMALL}px'>{sub}</span>")
                lab.setTextFormat(Qt.RichText); lab.setStyleSheet("padding:8px 16px;")
                it.setSizeHint(lab.sizeHint()); self.list.addItem(it); self.list.setItemWidget(it, lab)
                if first is None:
                    first = self.list.count() - 1
        if first is not None:
            self.list.setCurrentRow(first)

    def go(self):
        it = self.list.currentItem()
        key = it.data(Qt.UserRole) if it is not None else None
        act = self._actions.get(key) if key else None
        if act is not None:
            spec, g, ic, title, sub = act
            remember(self.screen, g, ic, title, sub, spec)
            self.accept()
            QTimer.singleShot(0, lambda: do(self.screen, spec))


def open_search(screen):
    SearchPalette(screen).exec()
