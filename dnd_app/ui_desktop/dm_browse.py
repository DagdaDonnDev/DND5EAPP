"""The DM screen's browsers (desktop): Spells, Monsters, Items, Feats and
Rules, a tab each and all alike: a search and filters down the left (their
chips filling each row), the list in the middle, the one picked on the
right with what you can do with it (put a spell on the map, a monster in
the fight, any of them in a note). The rows: core/dm_browse.py."""
import html

from PySide6.QtCore import QPoint, QRect, QSize, Qt, QTimer
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QHeaderView, QLabel, QLayout, QLineEdit, QMenu, QPushButton,
                               QScrollArea, QSizePolicy, QTextBrowser, QTreeWidget, QTreeWidgetItem, QVBoxLayout,
                               QWidget)

from dnd_app.core import dm_browse as B
from dnd_app.core import dm_notes as N
from dnd_app.ui_desktop import icons as _icons
from dnd_app.ui_desktop.shared import _btn, h as _h
from dnd_app.ui_desktop.style.theme import *

E = html.escape


class Justified(QLayout):
    """Chips in rows that each fill the width: as many as fit on a row, the
    room left over shared out among them."""

    def __init__(self, gap=4):
        super().__init__()
        self._items = []
        self._gap = gap
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item):
        self._items.append(item)

    def count(self):
        return len(self._items)

    def itemAt(self, i):
        return self._items[i] if 0 <= i < len(self._items) else None

    def takeAt(self, i):
        return self._items.pop(i) if 0 <= i < len(self._items) else None

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, w):
        return self._place(QRect(0, 0, w, 0), False)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._place(rect, True)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        w = max((i.sizeHint().width() for i in self._items), default=0)
        return QSize(w, self.heightForWidth(max(w, 200)))

    def expandingDirections(self):
        return Qt.Orientations(0)

    def _place(self, rect, move):
        rows, row, used = [], [], 0
        for it in self._items:
            w = it.sizeHint().width()
            if row and used + self._gap + w > rect.width():
                rows.append(row); row, used = [], 0
            used += (self._gap if row else 0) + w
            row.append(it)
        if row:
            rows.append(row)
        y = rect.y()
        for r in rows:
            h = max(it.sizeHint().height() for it in r)
            if move:
                natural = sum(it.sizeHint().width() for it in r) + self._gap * (len(r) - 1)
                extra = (rect.width() - natural) / len(r)
                x = rect.x()
                for it in r:
                    w = round(it.sizeHint().width() + extra)
                    it.setGeometry(QRect(x, y, w, h))
                    x += w + self._gap
            y += h + self._gap
        return y - rect.y() - (self._gap if rows else 0)


def _pill(text, on=False):
    b = QPushButton(text); b.setCheckable(True); b.setChecked(on)
    b.setCursor(Qt.PointingHandCursor); b.setFixedHeight(28)
    b.setStyleSheet(f"QPushButton{{background:transparent;border:1px solid {BORDER2};border-radius:14px;"
                    f"color:{TEXT2};font-size:{FS_SMALL}px;padding:0 10px;min-height:28px;max-height:28px;}}"
                    f"QPushButton:hover{{border-color:{TEAL};color:{TEXT};}}"
                    f"QPushButton:checked{{background:{qa(TEAL, 0x26)};border-color:{TEAL};color:{TEAL2};"
                    f"font-weight:700;}}")
    return b


# ── the reference files' words (their markdown) as the panel shows them ─────
import re as _re


def _inline(s):
    s = E(s)
    s = _re.sub(r"\*\*\*(.+?)\*\*\*", r"<b><i>\1</i></b>", s)
    s = _re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    s = _re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<i>\1</i>", s)
    s = _re.sub(r"(?<!\w)_(.+?)_(?!\w)", r"<i>\1</i>", s)
    return s


def md_html(text, mark=None):
    """Markdown (headings, bold and italics, lists, tables, quotes) as HTML.
    mark: a table row's first cell to pick out (a roll's result)."""
    out, para, lst, tbl = [], [], [], []

    def flush():
        if para:
            out.append(f"<p style='line-height:150%;margin:0 0 8px 0'>{_inline(' '.join(para))}</p>"); para.clear()
        if lst:
            out.append("<ul style='margin:0 0 8px 0'>" + "".join(f"<li style='margin-bottom:3px'>{_inline(x)}</li>"
                                                                  for x in lst) + "</ul>"); lst.clear()
        if tbl:
            rows = [r for r in tbl if not all(_re.fullmatch(r":?-{2,}:?", c.strip()) for c in r if c.strip())]
            html_rows = []
            for i, r in enumerate(rows):
                tag = "th" if i == 0 else "td"
                hit = mark is not None and i > 0 and r and _row_has(r[0], mark)
                style = (f" style='background:{qa(GOLD, 0x40)}'" if hit else "")
                cells = "".join(f"<{tag} style='padding:4px 8px;border-bottom:1px solid {BORDER};"
                                f"{'color:' + TEXT2 + ';text-align:left;' if tag == 'th' else ''}'>{_inline(c.strip())}"
                                f"</{tag}>" for c in r)
                html_rows.append(f"<tr{style}>{cells}</tr>")
            out.append(f"<table cellspacing='0' style='margin:4px 0 10px 0'>{''.join(html_rows)}</table>")
            tbl.clear()
    for raw in (text or "").split("\n"):
        line = raw.rstrip()
        s = line.strip()
        if s.startswith("|"):
            if para or lst:
                flush()
            tbl.append(s.strip("|").split("|"))
            continue
        if tbl:
            flush()
        if not s:
            flush(); continue
        m = _re.match(r"^(#{1,6})\s+(.*)$", s)
        if m:
            flush()
            size = {1: FS_HEAD, 2: FS_HEAD, 3: FS_LABEL, 4: FS_LABEL}.get(len(m.group(1)), FS_BODY)
            out.append(f"<p style='color:{GOLD2};font-size:{size}px;font-weight:800;margin:10px 0 4px 0'>"
                       f"{_inline(m.group(2))}</p>")
            continue
        m = _re.match(r"^(?:[-*•]|\d+\.)\s+(.*)$", s)
        if m:
            if para:
                flush()
            lst.append(m.group(1)); continue
        if s.startswith(">"):
            flush()
            out.append(f"<p style='color:{TEXT2};margin:0 0 8px 12px'><i>{_inline(s.lstrip('> '))}</i></p>")
            continue
        if lst:
            flush()
        para.append(s)
    flush()
    return "".join(out)


def _row_has(cell, n):
    m = _re.match(r"^\s*(\d+)\s*(?:[–\-—]\s*(\d+))?\s*$", _re.sub(r"[*_]", "", cell))
    if not m:
        return False
    lo, hi = int(m.group(1)), int(m.group(2) or m.group(1))
    lo, hi = lo or 100, hi or 100
    return lo <= n <= hi


def _md_detail(r, mark=None):
    line = r.get("line") or ""
    head = f"<div style='color:{TEXT2};margin-bottom:8px'>{E(line)}</div>" if line else ""
    return head + md_html(r.get("md", ""), mark)


def _lore_detail(r):
    facts = [(k, r.get(k.lower())) for k in ("Pantheon", "Alignment", "Symbol", "Category")]
    if r.get("domains"):
        facts.insert(2, ("Domains", ", ".join(r["domains"])))
    grid = "".join(f"<tr><td style='color:{TEXT2};font-weight:700;padding:2px 14px 2px 0'>{k}</td><td>{E(v)}</td></tr>"
                   for k, v in facts if v and v != "None")
    return (f"<div style='color:{TEXT2}'>{E(r['group'])}</div>"
            + (f"<table style='margin:8px 0'>{grid}</table>" if grid else "")
            + md_html(r.get("md", "")))


# ── what each browser shows ─────────────────────────────────────────────────
def _tags(r, key="tags"):
    return r.get(key) or []


def _spell_detail(r):
    grid = "".join(f"<tr><td style='color:{TEXT2};font-weight:700;padding:2px 14px 2px 0'>{k}</td>"
                   f"<td>{E(str(v))}</td></tr>" for k, v in (("Casting time", r.get("cast_time", "")),
                                                              ("Range", r.get("range", "")),
                                                              ("Components", r.get("components", "")),
                                                              ("Duration", r.get("duration", ""))) if v)
    tags = " · ".join(t for t in r["tags"] if t in ("Concentration", "Ritual"))
    return (f"<div style='color:{TEXT2}'>{E(B.spell_line(r))}</div>"
            f"<table style='margin-top:10px'>{grid}</table>"
            + (f"<p style='color:{PURP2};font-weight:700'>{tags}</p>" if tags else "")
            + f"<p style='line-height:150%'>{E(r.get('desc', ''))}</p>")


def _item_detail(r):
    bits = [r["group"] if r["group"] != "Magic" else "Magic item", r.get("type", "")]
    if r.get("rarity"):
        bits.append(r["rarity"].lower())
    line = " · ".join(b for b in bits if b)
    att = ""
    if r.get("attune"):
        att = "Needs attunement" + (f" by {E(r['attune_req'])}" if r.get("attune_req") else "")
    cost = f"Costs {E(r['cost'])}" if r.get("cost") else ""
    desc = "".join(f"<p style='line-height:150%'>{E(p)}</p>" for p in (r.get("desc") or "").split("\n\n") if p.strip())
    return (f"<div style='color:{TEXT2}'>{E(line)}{' · ' + E(r['source']) if r.get('source') else ''}</div>"
            + (f"<p style='color:{PURP2};font-weight:700'>{att}</p>" if att else "")
            + (f"<p style='color:{GOLD2}'>{cost}</p>" if cost else "") + desc)


def _feat_detail(r):
    return (f"<div style='color:{TEXT2}'>Feat · {E(r.get('source', ''))}</div>"
            + (f"<p><b>Needs:</b> {E(r['prereq'])}</p>" if r.get("prereq") else "<p>No prerequisite.</p>")
            + (f"<p style='color:{GOLD2}'><b>Increase:</b> {E(r['increase'])}</p>" if r.get("increase") else "")
            + f"<p style='line-height:150%'>{E(r.get('desc', ''))}</p>")


def _rule_detail(r):
    if r.get("md") is not None:
        return f"<div style='color:{TEXT2};margin-bottom:8px'>{E(r['group'])}</div>" + md_html(r["md"])
    pts = "".join(f"<li style='margin-bottom:4px'>{E(p)}</li>" for p in r.get("points", []))
    body = "".join(f"<p style='line-height:150%'>{E(p)}</p>" for p in (r.get("desc") or "").split("\n\n") if p.strip())
    return (f"<div style='color:{TEXT2}'>{E(r['group'])}{' · ' + E(r['source']) if r.get('source') else ''}</div>"
            + body + (f"<ul>{pts}</ul>" if pts else ""))


def _monster_detail(r):
    from dnd_app.core import bestiary as _b
    from dnd_app.data.bestiary import get_creature
    c = get_creature(r["name"])
    return _b.statblock_html(c, GOLD2) if c else ""


CONFIG = {
    "spell": {"title": "Spells", "icon": "spells", "find": "Find a spell", "search": ("name", "desc", "school"),
              "columns": (("NAME", "name", 0), ("LVL", "level_name", 54), ("SCHOOL", "school", 120),
                          ("CASTING", "cast_time", 110), ("RANGE", "range", 160)),
              "filters": (("LEVEL", B.SPELL_LEVELS, lambda r, v: r["level_name"] == v),
                          ("CLASS", B.SPELL_CLASSES, lambda r, v: v in r.get("classes", [])),
                          ("SCHOOL", B.SCHOOLS, lambda r, v: r.get("school") == v),
                          ("OTHER", ("Concentration", "Ritual", "Reaction", "Bonus action", "An area"),
                           lambda r, v: v in r["tags"])),
              "detail": _spell_detail},
    "monster": {"title": "Monsters", "icon": "skull", "find": "Find a creature", "search": ("name", "type"),
                "columns": (("NAME", "name", 0), ("CR", "cr", 54), ("TYPE", "type", 120), ("SIZE", "size", 96),
                            ("AC", "ac", 48), ("HP", "hp", 56)),
                "filters": (("CHALLENGE", tuple(b for b, _l, _h in B.CR_BANDS), lambda r, v: r["band"] == v),
                            ("TYPE", None, lambda r, v: r["type"] == v),
                            ("SIZE", B.SIZES, lambda r, v: r["size"] == v)),
                "detail": _monster_detail, "html": True},
    "item": {"title": "Items", "icon": "potion", "find": "Find an item", "search": ("name", "type", "desc"),
             "columns": (("NAME", "name", 0), ("KIND", "group", 76), ("TYPE", "type", 150),
                         ("RARITY", "rarity", 100), ("COST", "cost", 70)),
             "filters": (("KIND", B.ITEM_KINDS, lambda r, v: r["group"] == v),
                         ("RARITY", B.RARITY_ORDER[:6], lambda r, v: r.get("rarity") == v),
                         ("ATTUNEMENT", ("Needs it", "Doesn't"), lambda r, v: r.get("attune") == (v == "Needs it"))),
             "detail": _item_detail},
    "feat": {"title": "Feats", "icon": "star", "find": "Find a feat", "search": ("name", "desc", "prereq"),
             "columns": (("NAME", "name", 0), ("NEEDS", "prereq", 200), ("INCREASE", "increase", 150),
                         ("SOURCE", "source", 70)),
             "filters": (("WHAT", ("Raises an ability", "No prerequisite", "Has a prerequisite"),
                          lambda r, v: v in r["tags"]),
                         ("SOURCE", None, lambda r, v: r.get("source") == v)),
             "detail": _feat_detail},
    "rule": {"title": "Rules", "icon": "info", "find": "Find a rule", "search": ("name", "desc", "group"),
             "columns": (("NAME", "name", 0), ("GROUP", "group", 170)),
             "filters": (("GROUP", B.RULE_GROUPS, lambda r, v: r["group"] == v),),
             "detail": _rule_detail},
    "trap": {"title": "Traps", "icon": "flame", "find": "Find a trap, hazard or object", "search": ("name", "line", "md"),
             "columns": (("NAME", "name", 0), ("WHAT", "line", 260)),
             "filters": (("GROUP", B.TRAP_GROUPS, lambda r, v: r["group"] == v),
                         ("KIND", ("Trap", "Hazard", "Weather", "Object"), lambda r, v: r["type"] == v)),
             "detail": _md_detail},
    "table": {"title": "Tables", "icon": "dice", "find": "Find a table", "search": ("name",),
              "columns": (("NAME", "name", 0), ("ROLL", "die", 70)),
              "filters": (("DIE", B.TABLE_DICE, lambda r, v: r["dice"] == v),),
              "detail": _md_detail},
    "lore": {"title": "Lore", "icon": "orb", "find": "Find a god, a cult or a boon", "search": ("name", "line", "md"),
             "columns": (("NAME", "name", 0), ("WHAT", "line", 240)),
             "filters": (("GROUP", B.LORE_GROUPS, lambda r, v: r["group"] == v),
                         ("PANTHEON", None, lambda r, v: r.get("pantheon") == v),
                         ("DOMAIN", B.DOMAINS, lambda r, v: v in r.get("domains", []))),
             "detail": _lore_detail},
}


class BrowserPage(QWidget):
    def __init__(self, screen, kind):
        super().__init__()
        self.screen, self.kind = screen, kind
        self.cfg = CONFIG[kind]
        self.picked = None
        self._rolled = None                   # (number, result) on the table showing
        self.on = {}                          # filter caption -> {values}
        self.setObjectName(f"dmBrowse_{kind}")
        self.setStyleSheet(f"QWidget#dmBrowse_{kind}{{background:{BG};}} QLabel{{border:none;background:transparent;}}")
        root = QHBoxLayout(self); root.setContentsMargins(0, 0, 0, 0); root.setSpacing(0)

        # ── search and filters ────────────────────────────────────────────
        left = QFrame(); left.setObjectName("browseFilters"); left.setFixedWidth(280)
        left.setStyleSheet(f"QFrame#browseFilters{{background:{SURF};border-right:1px solid {BORDER};}}")
        outer = QVBoxLayout(left); outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea(); scroll.setWidgetResizable(True); scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        body = QWidget(); body.setObjectName("browseFiltersBody")
        body.setStyleSheet(f"QWidget#browseFiltersBody{{background:{SURF};}}")
        fl = QVBoxLayout(body); fl.setContentsMargins(14, 14, 14, 14); fl.setSpacing(6)
        self._find = QLineEdit(); self._find.setFixedHeight(42); self._find.setObjectName("browseFind")
        self._find.setPlaceholderText(self.cfg["find"]); self._find.setClearButtonEnabled(True)
        self._find.addAction(_icons.icon("search", 16, TEXT2), QLineEdit.LeadingPosition)
        self._timer = QTimer(self); self._timer.setSingleShot(True); self._timer.setInterval(150)
        self._timer.timeout.connect(self.fill)
        self._find.textChanged.connect(lambda _t: self._timer.start())
        fl.addWidget(self._find)
        fl.addSpacing(8)
        self._pills = {}
        for cap, values, _test in self.cfg["filters"]:
            values = values or self._values(cap)
            fl.addWidget(_h(cap, TEXT3, FS_TINY, True, wrap=False))
            holder = QWidget(); jl = Justified(4); holder.setLayout(jl)
            holder.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)
            for v in values:
                p = _pill(v); p.setAccessibleName(f"{cap.title()}: {v}")
                p.toggled.connect(lambda on, c=cap, v=v: self._toggle(c, v, on))
                jl.addWidget(p); self._pills[(cap, v)] = p
            fl.addWidget(holder)
            fl.addSpacing(8)
        clear = _btn("Clear filters", SURF2, variant="neutral", height=32, min_height0=True, font_size=FS_SMALL)
        clear.clicked.connect(self.clear)
        fl.addWidget(clear)
        fl.addStretch(1)
        scroll.setWidget(body)
        outer.addWidget(scroll)
        root.addWidget(left)

        # ── the list ──────────────────────────────────────────────────────
        mid = QWidget(); ml = QVBoxLayout(mid); ml.setContentsMargins(0, 0, 0, 0); ml.setSpacing(0)
        head = QHBoxLayout(); head.setContentsMargins(16, 12, 16, 10); head.setSpacing(8)
        ic = QLabel(); ic.setPixmap(_icons.pixmap(self.cfg["icon"], 20, GOLD2)); head.addWidget(ic)
        head.addWidget(_h(self.cfg["title"], GOLD2, FS_HEAD, True, wrap=False))
        self._count = _h("", TEXT2, FS_SMALL, wrap=False); head.addWidget(self._count, 1)
        ml.addLayout(head)
        self._list = QTreeWidget(); self._list.setObjectName("browseList")
        self._list.setRootIsDecorated(False); self._list.setUniformRowHeights(True)
        self._list.setColumnCount(len(self.cfg["columns"]))
        self._list.setHeaderLabels([c for c, _k, _w in self.cfg["columns"]])
        hdr = self._list.header(); hdr.setStretchLastSection(False)
        for i, (_c, _k, w) in enumerate(self.cfg["columns"]):
            if w:
                hdr.setSectionResizeMode(i, QHeaderView.Fixed); self._list.setColumnWidth(i, w)
            else:
                hdr.setSectionResizeMode(i, QHeaderView.Stretch)
        self._list.setStyleSheet(
            f"QTreeWidget{{background:{BG};border:none;border-top:1px solid {BORDER};color:{TEXT};"
            f"font-size:{FS_BODY - 1}px;outline:none;}}"
            f"QTreeWidget::item{{height:34px;border-bottom:1px solid {SURF2};padding-left:4px;}}"
            f"QTreeWidget::item:selected{{background:{qa(GOLD, 0x1a)};color:{TEXT};}}"
            f"QTreeWidget::item:hover{{background:{SURF};}}"
            f"QHeaderView::section{{background:{BG};color:{TEXT3};border:none;border-bottom:1px solid {BORDER};"
            f"font-size:{FS_TINY}px;font-weight:800;padding:6px 8px;}}")
        self._list.currentItemChanged.connect(lambda cur, _p: self._show(cur))
        ml.addWidget(self._list, 1)
        root.addWidget(mid, 1)

        # ── the one picked ────────────────────────────────────────────────
        right = QFrame(); right.setObjectName("browseDetail"); right.setFixedWidth(560)
        right.setStyleSheet(f"QFrame#browseDetail{{background:{BG};border-left:1px solid {BORDER};}}")
        rl = QVBoxLayout(right); rl.setContentsMargins(20, 16, 20, 16); rl.setSpacing(10)
        self._name = _h("", GOLD2, FS_TITLE, True); rl.addWidget(self._name)
        self._view = QTextBrowser(); self._view.setObjectName("browseText"); self._view.setOpenLinks(False)
        self._view.setStyleSheet(f"QTextBrowser{{background:{SURF};border:1px solid {BORDER};border-radius:10px;"
                                 f"color:{TEXT};font-size:{FS_BODY}px;padding:10px;}}")
        rl.addWidget(self._view, 1)
        self._acts = QHBoxLayout(); self._acts.setSpacing(8)
        rl.addLayout(self._acts)
        self._hint = _h("", TEXT2, FS_SMALL); rl.addWidget(self._hint)
        root.addWidget(right)
        self.fill()

    # ── the rows ──────────────────────────────────────────────────────────
    def rows(self):
        return B.rows(self.kind, self.screen.state)

    def _values(self, cap):
        if cap == "TYPE" and self.kind == "monster":
            return B.monster_types()
        if cap == "PANTHEON":
            return B.pantheons()
        if cap == "SOURCE":
            from collections import Counter
            return tuple(s for s, _n in Counter(r.get("source") for r in self.rows() if r.get("source")).most_common(8))
        return ()

    def _toggle(self, cap, v, on):
        self.on.setdefault(cap, set())
        (self.on[cap].add if on else self.on[cap].discard)(v)
        self.fill()

    def clear(self):
        for p in self._pills.values():
            p.blockSignals(True); p.setChecked(False); p.blockSignals(False)
        self.on = {}
        self._find.clear()
        self.fill()

    def shown(self):
        text = self._find.text()
        out = []
        tests = {cap: test for cap, _v, test in self.cfg["filters"]}
        for r in self.rows():
            if text and not B.matches(r, text, self.cfg["search"]):
                continue
            if any(vals and not any(tests[cap](r, v) for v in vals) for cap, vals in self.on.items()):
                continue
            out.append(r)
        return out

    def fill(self):
        rows = self.shown()
        total = len(self.rows())
        bits = [v for cap, vals in self.on.items() for v in sorted(vals)]
        self._count.setText((" · ".join(bits) + " · " if bits else "") + f"{len(rows)} of {total}")
        self._list.blockSignals(True)
        self._list.clear()
        keep = None
        items = []
        for r in rows:
            it = QTreeWidgetItem([str(r.get(k, "")) for _c, k, _w in self.cfg["columns"]])
            it.setData(0, Qt.UserRole, r["name"])
            items.append(it)
            if self.picked and r["name"] == self.picked:
                keep = it
        self._list.addTopLevelItems(items)
        self._list.blockSignals(False)
        if keep is None and items:
            keep = items[0]
        if keep is not None:
            self._list.setCurrentItem(keep)
            self._show(keep)
        else:
            self._show(None)

    def show_named(self, name):
        """Open on one (a note's link to it)."""
        self.clear()
        self.picked = name
        self._find.setText(name); self.fill()
        hit = self._list.findItems(name, Qt.MatchExactly, 0)
        if hit:
            self._list.setCurrentItem(hit[0]); self._list.scrollToItem(hit[0])

    # ── the one picked ────────────────────────────────────────────────────
    def _show(self, it):
        name = it.data(0, Qt.UserRole) if it is not None else None
        r = B.find(self.kind, name, self.screen.state) if name else None
        while self._acts.count():
            w = self._acts.takeAt(0).widget()
            if w is not None:
                w.deleteLater()
        self._hint.setText("")
        self._hint.setStyleSheet(f"color:{TEXT2};font-size:{FS_SMALL}px;")
        if r is None:
            self._name.setText(""); self._view.setHtml(f"<p style='color:{TEXT2}'>Nothing matches.</p>")
            return
        if self.picked != name:
            self._rolled = None
        self.picked = name
        self._name.setText(r["name"])
        detail = _md_detail(r, self._rolled[0]) if self.kind == "table" and self._rolled else self.cfg["detail"](r)
        self._view.setHtml(detail if self.cfg.get("html") else
                           f"<div style='color:{TEXT};font-size:{FS_BODY}px'>{detail}</div>")
        for text, colour, icon, fn, tip in self.actions(r):
            b = _btn(text, colour, variant="cta", height=40, min_height0=True, font_size=FS_BODY,
                     text_color={GOLD: GOLD2, TEAL: TEAL2}.get(colour), hover_text=on_fill(colour))
            _icons.set_button_icon(b, icon, 18)
            b.setToolTip(tip)
            b.clicked.connect(lambda _c=False, fn=fn, b=b: fn(b))
            self._acts.addWidget(b)
        self._acts.addStretch(1)

    def actions(self, r):
        out = []
        if self.kind == "spell" and self.screen.area_for(r):
            out.append(("Put it on the map", GOLD, "map_area", lambda _b, r=r: self.screen.cast_on_map(r),
                        "The Spell area tool, ready with it: aim it from whoever's turn it is"))
            self._hint.setText("Put it on the map: the Spell area tool with this spell, its shape and size.")
        if self.kind == "table" and r.get("die"):
            out.append((f"Roll {r['die']}", GOLD, "dice", lambda _b, r=r: self.roll(r),
                        "Roll on it: the result is picked out in the table"))
            if self._rolled:
                n, res = self._rolled
                self._hint.setText(f"Rolled {n}: {res}" if res else f"Rolled {n}")
        if self.kind == "monster":
            out.append(("Add to the fight", GOLD, "plus", lambda _b, r=r: self.screen.add_to_fight(r["name"]),
                        "Into the turn order (on the map too, if it's open)"))
        if self.kind == "rule" and r.get("note"):
            out.append(("Open the note", TEAL, "notes", lambda _b, r=r: self.screen.open_note(r["note"]),
                        "Your house rule, in Notes"))
        else:
            out.append(("Add to a note", TEAL, "notes", lambda b, r=r: self._note_menu(b, r),
                        "A link to it in one of your notes"))
        return out

    def roll(self, r):
        self._rolled = B.roll(r)
        self._show(self._list.currentItem())
        if self._rolled:
            from PySide6.QtWidgets import QApplication
            self._hint.setStyleSheet(f"color:{GOLD2};font-size:{FS_BODY}px;font-weight:800;")

    def _note_menu(self, anchor, r):
        m = QMenu(self)
        nb = N.notebook(self.screen.state)
        for s in nb["sections"]:
            sub = m.addMenu(_icons.icon(s.get("icon") or N.OWN_ICON, 16), s["name"])
            sub.addAction(_icons.icon("plus", 16), "A new note here",
                          lambda sid=s["id"]: self.screen.link_in_note(None, sid, self.kind, r["name"]))
            notes = N.notes_in(self.screen.state, s["id"])
            if notes:
                sub.addSeparator()
            for n in notes:
                sub.addAction(n["title"], lambda nid=n["id"]: self.screen.link_in_note(nid, None, self.kind, r["name"]))
        m.exec(anchor.mapToGlobal(anchor.rect().bottomLeft()))
