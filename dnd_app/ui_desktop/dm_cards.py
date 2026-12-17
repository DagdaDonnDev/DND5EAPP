"""The Party tab's cards for the other side (desktop): the enemies and the
allies, like the party's cards. A card's size goes by its chess piece (king
or queen full and open, rook or bishop half, knight or pawn small); the
same creatures share one, a hit point bar each; Open shows the whole stat
block. Abilities that recharge, and timers, show on them. (core/dm_combat.py)"""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel, QMenu, QPushButton, QSizePolicy,
                               QVBoxLayout, QWidget)

from dnd_app.core import dm_combat as C
from dnd_app.core import dm_screen as dm
from dnd_app.ui_desktop import icons as _icons
from dnd_app.ui_desktop.shared import _btn, h as _h
from dnd_app.ui_desktop.style.theme import *

PIECE_NAMES = {"pawn": "Pawn", "knight": "Knight", "bishop": "Bishop", "rook": "Rook", "queen": "Queen", "king": "King"}


def _signed(n):
    return f"+{n}" if n >= 0 else f"−{abs(n)}"


def _mod(score):
    return (int(score) - 10) // 2


def _tile(label, value):
    t = QLabel(f"<span style='color:{TEXT2};font-size:{FS_SMALL}px'>{label}</span>")
    t.setTextFormat(Qt.RichText)
    w = QFrame(); w.setObjectName("monTile")
    w.setStyleSheet(f"QFrame#monTile{{background:{BG};border:1px solid {BORDER};border-radius:6px;}}")
    l = QHBoxLayout(w); l.setContentsMargins(10, 4, 10, 4)
    l.addWidget(t); l.addStretch(1)
    v = _h(str(value), TEXT, FS_BODY, True, wrap=False); l.addWidget(v)
    w.setFixedHeight(34)
    return w


def _chip(text, colour, icon=None, tip=""):
    b = QPushButton(text); b.setCursor(Qt.PointingHandCursor); b.setFixedHeight(26)
    if icon:
        _icons.set_button_icon(b, icon, 13, colour)
    b.setStyleSheet(f"QPushButton{{background:{qa(colour, 0x26)};border:none;border-radius:13px;color:{colour};"
                    f"font-size:{FS_SMALL}px;font-weight:700;padding:0 10px;min-height:26px;max-height:26px;}}"
                    f"QPushButton:hover{{border:1px solid {colour};}}")
    if tip:
        b.setToolTip(tip)
    return b


def clean(c):
    """A creature without the book's side notes caught in its last action
    ('##### Customizing Dragons' and what follows)."""
    import copy
    out = copy.deepcopy(c)
    for sec in out.get("sections", []):
        keep = []
        for ent in sec.get("entries", []):
            text = ent.get("text", "")
            if "#####" in text:
                ent["text"] = text.split("#####")[0].rstrip()
                keep.append(ent)
                break
            keep.append(ent)
        sec["entries"] = keep
    return out


def _real_actions(c, everything=False):
    """[(section, entry)] worth listing: attacks, saves, Multiattack, recharges (all of them, open)."""
    out = []
    for sec in c.get("sections", []):
        title = sec.get("title", "")
        for ent in sec.get("entries", []):
            name = ent.get("name", "")
            text = ent.get("text", "")
            if everything:
                if title in ("Actions", "Bonus Actions", "Reactions", "Legendary Actions") or "DC" in text:
                    out.append((title, ent))
                continue
            if title not in ("Actions", "Bonus Actions", "Reactions", "Legendary Actions"):
                continue
            if ent.get("attack") or name.startswith("Multiattack") or "Recharge" in name or "saving throw" in text:
                out.append((title, ent))
    return out


def creature_card(screen, creature, entries, opened, current_ids, focus_id=None):
    """A card for one kind of creature, its own (and each one's hit points)."""
    from dnd_app.data.bestiary import get_creature
    from dnd_app.ui_desktop.dm_screen import HpBar, PieceIcon
    c = clean(get_creature(creature) or {})
    rank = C.piece_rank(entries)
    size = C.size_for(rank)
    piece = max((e.get("piece", "pawn") for e in entries), key=lambda p: C.PIECE_RANK.get(p, 0))
    ally = entries[0].get("kind") == "ally"
    accent = GREEN if ally else CRIMSON
    lit = any(e["id"] in current_ids for e in entries) or (focus_id is not None and any(e["id"] == focus_id for e in entries))
    card = QFrame(); card.setObjectName("monCard")
    card.setStyleSheet(f"QFrame#monCard{{background:{SURF};border:{2 if lit else 1}px solid {GOLD if lit else qa(accent, 0x99)};"
                       f"border-left:4px solid {accent};border-radius:10px;}} QLabel{{border:none;background:transparent;}}")
    card.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Maximum)
    lay = QVBoxLayout(card); lay.setContentsMargins(14, 10, 14, 12); lay.setSpacing(6)
    # the head: its piece, its name, what it is
    head = QHBoxLayout(); head.setSpacing(10)
    head.addWidget(PieceIcon(piece, ally, {"full": 44, "half": 38, "small": 32}[size]))
    names = QVBoxLayout(); names.setSpacing(0)
    one = len(entries) == 1
    title = entries[0]["name"] if one else f"{creature} · {len(entries)}"
    names.addWidget(_h(title, TEXT, FS_HEAD if size == "full" else FS_LABEL, True, wrap=False))
    xp = int(c.get("xp") or 0)
    names.addWidget(_h(" · ".join(x for x in (PIECE_NAMES.get(piece), f"{c.get('size', '')} {c.get('type', '')}".strip(),
                                               f"CR {c.get('cr', '?')}", f"{xp:,} XP" + ("" if one else " each")) if x),
                       TEXT2, FS_SMALL, wrap=False))
    head.addLayout(names, 1)
    if any(e["id"] in current_ids for e in entries):
        t = _h(" Its turn ", "#1a1400", FS_SMALL, True, wrap=False)
        t.setStyleSheet(f"background:{GOLD};border-radius:10px;padding:2px 6px;")
        head.addWidget(t, 0, Qt.AlignTop)
    tog = _btn("Fold ▴" if opened else "Open ▾", SURF2, variant="neutral", height=28, min_height0=True,
               font_size=FS_SMALL)
    tog.setToolTip("The whole stat block" if not opened else "Just what you need on its turn")
    tog.clicked.connect(lambda _c=False: screen.toggle_card(creature))
    head.addWidget(tog, 0, Qt.AlignTop)
    lay.addLayout(head)
    # hit points: one bar, or one each
    if one:
        e = entries[0]
        bar = HpBar(18); bar.set(e.get("hp", 0), e.get("max", 1), e.get("temp", 0))
        bar.clicked.connect(lambda e=e: screen._hp_popup(e))
        lay.addWidget(bar)
    # the numbers
    speed = c.get("speed") or {}
    if size != "small" or opened:
        row = QHBoxLayout(); row.setSpacing(6)
        row.addWidget(_tile("AC", c.get("ac", "?")))
        row.addWidget(_tile("Speed", f"{speed.get('walk', 30)} ft"))
        for k in ("fly", "climb", "swim", "burrow"):
            if speed.get(k):
                row.addWidget(_tile(k.title(), f"{speed[k]} ft"))
        if size == "full" or opened:
            per = (c.get("skills") or {}).get("Perception")
            row.addWidget(_tile("Perception", _signed(per) if per is not None else c.get("passive", "")))
            if c.get("immune"):
                row.addWidget(_tile("Immune", str(c["immune"]).split(";")[0][:18]))
        lay.addLayout(row)
        ab = QHBoxLayout(); ab.setSpacing(4)
        saves = c.get("saves") or {}
        for a in dm.ABILITIES:
            score = (c.get("abilities") or {}).get(a, 10)
            sv = saves.get(a)
            txt = (f"<span style='color:{TEXT2};font-size:{FS_SMALL - 1}px'>{a}</span><br><b>{_signed(_mod(score))}"
                   + (f" · save {_signed(sv)}" if sv is not None and (size == "full" or opened) else "") + "</b>")
            cell = QLabel(txt); cell.setTextFormat(Qt.RichText); cell.setAlignment(Qt.AlignCenter)
            cell.setStyleSheet(f"QLabel{{background:{BG};border:1px solid {qa(GOLD, 0x99) if sv is not None else BORDER};"
                               f"border-radius:6px;padding:2px;}}")
            ab.addWidget(cell, 1)
        lay.addLayout(ab)
    else:
        lay.addWidget(_h(f"AC {c.get('ac', '?')} · {speed.get('walk', 30)} ft"
                         + "".join(f" · {k} {v} ft" for k, v in speed.items() if k != "walk" and v), TEXT2, FS_SMALL))
    # conditions and timers (one creature), and what it can do
    if one:
        lay.addLayout(screen._conditions_row(entries[0], lambda e=entries[0]: screen._conds_popup(e), C.ident(entries[0])))
    acts = _real_actions(c)
    rech = dict(C.recharges(creature))
    if not opened:
        shown = acts if size == "full" else [a for a in acts if a[1].get("attack") or a[1]["name"] in rech][:3]
        if size == "small":
            line = " · ".join(f"{C.short_name(ent['name'])} {C.action_line(ent).split(' · ')[0]}"
                              for _t, ent in shown if ent.get("attack"))
            if line:
                lay.addWidget(_h(line, TEXT, FS_SMALL))
            shown = [a for a in shown if a[1]["name"] in rech]
        for _t, ent in shown:
            lay.addWidget(_action_row(screen, ent, entries, rech))
    else:
        from dnd_app.core import bestiary as _b
        for _t, ent in acts:
            if ent["name"] in rech:
                lay.addWidget(_action_row(screen, ent, entries, rech))
        text = QLabel(_b.statblock_html(c, GOLD2)); text.setTextFormat(Qt.RichText); text.setWordWrap(True)
        text.setStyleSheet(f"QLabel{{color:{TEXT};font-size:{FS_SMALL + 1}px;border-top:1px solid {BORDER};padding-top:6px;}}")
        text.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lay.addWidget(text)
    # each one's hit points, when they share the card
    if not one:
        grid = QGridLayout(); grid.setHorizontalSpacing(12); grid.setVerticalSpacing(3)
        cols = 2 if size != "full" else 3
        for i, e in enumerate(entries):
            r = QHBoxLayout(); r.setSpacing(6)
            nm = _h(e["name"], TEXT3 if e.get("hp", 1) <= 0 else TEXT, FS_SMALL, e["id"] in current_ids, wrap=False)
            nm.setFixedWidth(96 if size == "small" else 110)
            r.addWidget(nm)
            bar = HpBar(14); bar.set(e.get("hp", 0), e.get("max", 1), e.get("temp", 0))
            bar.clicked.connect(lambda e=e: screen._hp_popup(e))
            r.addWidget(bar, 1)
            extra = len(e.get("conds", [])) + len(C.timers_on(screen.state, e["id"])) + len(e.get("spent", []))
            if extra:
                m = QPushButton(f"{extra}"); m.setFixedSize(26, 18); m.setCursor(Qt.PointingHandCursor)
                m.setToolTip(", ".join(e.get("conds", []) + [t["name"] for t in C.timers_on(screen.state, e["id"])]
                                       + [C.short_name(s) + " spent" for s in e.get("spent", [])]))
                m.setStyleSheet(f"QPushButton{{background:{qa(PURPLE, 0x33)};border:none;border-radius:9px;color:{PURP2};"
                                f"font-size:{FS_TINY}px;font-weight:800;min-height:0;padding:0;}}")
                m.clicked.connect(lambda _c=False, e=e: screen._conds_popup(e))
                r.addWidget(m)
            w = QWidget(); w.setLayout(r); r.setContentsMargins(0, 0, 0, 0)
            w.setContextMenuPolicy(Qt.CustomContextMenu)
            w.customContextMenuRequested.connect(lambda pos, e=e, w=w: screen._row_menu(e, w.mapToGlobal(pos)))
            grid.addWidget(w, i // cols, i % cols)
        lay.addLayout(grid)
        add = _chip("+ Timer", TEAL, "hourglass", "A timer on one of them")
        add.clicked.connect(lambda _c=False, es=entries: screen._timer_popup(es[0]))
        r = QHBoxLayout(); r.addWidget(add); r.addStretch(1); lay.addLayout(r)
    return card


def _action_row(screen, ent, entries, rech):
    """An action: its name and what it does, short; a recharge's state and buttons."""
    w = QFrame(); w.setObjectName("monAction")
    w.setStyleSheet(f"QFrame#monAction{{border:none;border-bottom:1px solid {SURF2};}}")
    r = QHBoxLayout(w); r.setContentsMargins(0, 4, 0, 4); r.setSpacing(8)
    name = C.short_name(ent["name"])
    extra = ent["name"][len(name):].strip()
    lbl = QLabel(f"<b style='font-size:{FS_BODY}px'>{name}</b> <span style='color:{TEXT2}'>{extra}</span> "
                 f"<span style='color:#c9c6de'>{C.action_line(ent)}</span>")
    lbl.setTextFormat(Qt.RichText); lbl.setWordWrap(True)
    r.addWidget(lbl, 1)
    if ent["name"] in rech:
        low = rech[ent["name"]]
        for e in entries:
            spent = ent["name"] in e.get("spent", [])
            who = "" if len(entries) == 1 else f"{e['name']}: "
            if spent:
                chip = _chip(f"{who}spent", AMBER, "flame",
                             f"Rolled for at the start of its turn: back on {low}–6")
                m = QMenu(chip)
                m.addAction(f"Roll a d6 now (back on {low}–6)", lambda e=e: screen.roll_recharge(e, ent["name"], low))
                m.addAction("It's ready again", lambda e=e: screen.recharge_ready(e, ent["name"]))
                chip.setMenu(m)
            else:
                chip = _chip(f"{who}used it", TEAL, "flame", "Mark it spent: it's rolled for at the start of its turn")
                chip.clicked.connect(lambda _c=False, e=e: screen.recharge_use(e, ent["name"]))
            r.addWidget(chip, 0, Qt.AlignTop)
    return w
