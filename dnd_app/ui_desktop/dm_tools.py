"""The DM screen's Tools tab (desktop): things made up by rolling on the
reference tables (loot, an encounter, names, a shop, a tavern, the weather,
an adventure hook), each roll kept as a card for the session, newest on
top; and the calculators, all on one page, worked out as you type.
The rolling and sums: core/dm_tools.py."""
import time

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QButtonGroup, QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
                               QPushButton, QScrollArea, QSpinBox, QStackedWidget, QVBoxLayout, QWidget)

from dnd_app.core import dm_browse as B
from dnd_app.core import dm_notes as N
from dnd_app.core import dm_screen as dm
from dnd_app.core import dm_tools as T
from dnd_app.ui_desktop import icons as _icons
from dnd_app.ui_desktop.dm_browse import Justified, _pill
from dnd_app.ui_desktop.shared import _btn, h as _h
from dnd_app.ui_desktop.style.theme import *

COIN_COLOURS = {"cp": "#d08c5c", "sp": "#ced4da", "ep": "#8ce99a", "gp": "#f2cb5e", "pp": "#e9ecef"}
DIFF_COLOURS = {"Trivial": "#adb5bd", "Easy": "#69db7c", "Medium": "#ffd43b", "Hard": "#ff922b", "Deadly": "#ff6b6b"}
MAKE = (("loot", "Loot", "dice"), ("encounter", "Encounter", "skull"), ("names", "Names", "identity"),
        ("shop", "Shop", "coins"), ("tavern", "Tavern", "home"), ("weather", "Weather", "orb"),
        ("hook", "Adventure hook", "star"))
WORK = (("travel", "Travel", "wagon"), ("falling", "Falling and jumping", "arrow_down"),
        ("carrying", "Carrying", "package"), ("coins", "Coins", "coins"), ("dice", "Dice", "dice"),
        ("difficulty", "Encounter difficulty", "combat"))


def _choice(values, current, on_pick, name):
    """Chips to pick one of, in rows that fill the width."""
    holder = QWidget(); lay = Justified(4); holder.setLayout(lay)
    group = QButtonGroup(holder); group.setExclusive(True)
    for v in values:
        p = _pill(v, v == current); p.setAccessibleName(f"{name}: {v}")
        group.addButton(p); lay.addWidget(p)
        p.clicked.connect(lambda _c=False, v=v: on_pick(v))
    holder._group = group
    natural = sum(b.sizeHint().width() for b in group.buttons()) + 4 * (len(values) - 1)
    holder.setMinimumWidth(min(natural, 280))      # (narrower, they wrap onto more rows)
    return holder


def _row_height(w):
    """A box a row's height (32), not a form's."""
    w.setFixedHeight(32)
    # (only the box itself: a bare rule would squash a drop-down's list to one line)
    w.setStyleSheet(w.styleSheet() + f"{type(w).__name__}{{min-height:30px;max-height:32px;padding-top:0;padding-bottom:0;}}")
    return w


def _cap(text):
    return _h(text, TEXT3, FS_TINY, True, wrap=False)


class Card(QFrame):
    """A roll's result, kept for the session."""

    def __init__(self, title, sub=""):
        super().__init__()
        self.setObjectName("toolCard")
        self.setStyleSheet(f"QFrame#toolCard{{background:{SURF};border:2px solid {GOLD};border-radius:12px;}}"
                           f"QLabel{{border:none;background:transparent;}}")
        self.lay = QVBoxLayout(self); self.lay.setContentsMargins(16, 12, 16, 12); self.lay.setSpacing(6)
        top = QHBoxLayout(); top.setSpacing(10)
        top.addWidget(_h(title, TEXT, FS_LABEL, True, wrap=False))
        if sub:
            top.addWidget(_h(sub, TEXT2, FS_SMALL, wrap=False))
        top.addStretch(1)
        self._when = time.time()
        self._when_lbl = _h("just now", TEXT2, FS_SMALL, wrap=False)
        top.addWidget(self._when_lbl)
        self.lay.addLayout(top)
        self.acts = None

    def older(self):
        self.setStyleSheet(f"QFrame#toolCard{{background:{SURF};border:1px solid {BORDER};border-radius:12px;}}"
                           f"QLabel{{border:none;background:transparent;}}")
        mins = int((time.time() - self._when) // 60)
        self._when_lbl.setText("just now" if mins < 1 else f"{mins} min ago")

    def line(self, text, value="", colour=None, link=None, size=FS_BODY):
        r = QHBoxLayout(); r.setSpacing(10)
        lbl = _h(text, TEXT, size); lbl.setTextFormat(Qt.RichText)
        r.addWidget(lbl, 1)
        if value:
            r.addWidget(_h(value, colour or GOLD2, size, True, wrap=False))
        if link is not None:
            b = QPushButton("open ›"); b.setCursor(Qt.PointingHandCursor)
            b.setStyleSheet(f"QPushButton{{background:transparent;border:none;color:{PURP2};font-weight:700;"
                            f"font-size:{FS_SMALL}px;}} QPushButton:hover{{color:{TEXT};}}")
            b.clicked.connect(link)
            r.addWidget(b)
        w = QWidget(); w.setObjectName("toolLine"); w.setLayout(r)
        r.setContentsMargins(0, 4, 0, 4)
        w.setStyleSheet(f"QWidget#toolLine{{border-bottom:1px solid {SURF2};}}")
        self.lay.addWidget(w)
        return w

    def cap(self, text):
        c = _cap(text); c.setContentsMargins(0, 6, 0, 0); self.lay.addWidget(c)

    def actions(self, *buttons, text=""):
        r = QHBoxLayout(); r.setSpacing(8); r.setContentsMargins(0, 8, 0, 0)
        if text:
            t = _h(text, TEXT, FS_BODY); t.setTextFormat(Qt.RichText); r.addWidget(t, 1)
        else:
            r.addStretch(1)
        for b in buttons:
            r.addWidget(b)
        self.lay.addLayout(r)


def _act(text, colour, icon, fn, variant="chip"):
    b = _btn(text, colour, variant=variant, height=32, min_height0=True, font_size=FS_SMALL,
             text_color={GOLD: GOLD2, TEAL: TEAL2}.get(colour), hover_text=on_fill(colour))
    _icons.set_button_icon(b, icon, 16)
    b.clicked.connect(lambda _c=False: fn(b))
    return b


class ToolsPage(QWidget):
    def __init__(self, screen):
        super().__init__()
        self.screen = screen
        self.opts = {"band": "5–10", "loot": "A hoard", "place": "Forest", "time": "Day", "people": "Dwarf",
                     "gender": "Either", "count": 6, "culture": "", "shop": "General store", "town": "Town",
                     "hook": ""}
        self.setObjectName("dmToolsPage")
        self.setStyleSheet(f"QWidget#dmToolsPage{{background:{BG};}} QLabel{{border:none;background:transparent;}}")
        root = QHBoxLayout(self); root.setContentsMargins(0, 0, 0, 0); root.setSpacing(0)
        rail = QFrame(); rail.setObjectName("toolsRail"); rail.setFixedWidth(240)
        rail.setStyleSheet(f"QFrame#toolsRail{{background:{SURF};border-right:1px solid {BORDER};}}")
        rl = QVBoxLayout(rail); rl.setContentsMargins(12, 14, 12, 14); rl.setSpacing(2)
        self._rail = {}
        for cap, rows in (("MAKE ONE UP", MAKE), ("WORK IT OUT", WORK)):
            c = _cap(cap); c.setContentsMargins(10, 8, 0, 6); rl.addWidget(c)
            for key, name, icon in rows:
                b = QPushButton(name); b.setCheckable(True); b.setCursor(Qt.PointingHandCursor)
                b.setObjectName(f"tool_{key}")
                _icons.set_button_icon(b, icon, 16)
                b.setStyleSheet(f"QPushButton{{background:transparent;border:none;border-radius:8px;color:{TEXT};"
                                f"font-size:{FS_BODY}px;text-align:left;padding:0 10px;min-height:36px;max-height:36px;}}"
                                f"QPushButton:hover{{background:{SURF2};}}"
                                f"QPushButton:checked{{background:{qa(GOLD, 0x22)};color:{GOLD2};font-weight:800;}}")
                b.clicked.connect(lambda _c=False, k=key: self.show_tool(k))
                rl.addWidget(b); self._rail[key] = b
        rl.addStretch(1)
        rl.addWidget(_h("Each roll stays here for the session; put the ones you keep in a note.", TEXT2, FS_SMALL))
        root.addWidget(rail)
        self.stack = QStackedWidget()
        root.addWidget(self.stack, 1)
        self.pages, self.feeds = {}, {}
        for key, name, icon in MAKE:
            self.pages[key] = self._maker(key, name, icon)
            self.stack.addWidget(self.pages[key])
        self.calc_page, self._calc_cards = self._calculators()
        self.stack.addWidget(self.calc_page)
        self.show_tool("loot")

    # ── pages ─────────────────────────────────────────────────────────────
    def show_tool(self, key):
        for k, b in self._rail.items():
            b.setChecked(k == key)
        if key == "difficulty":
            self.screen._show_page(0)          # the Party tab's encounter builder
            return
        if key in self.pages:
            self.stack.setCurrentWidget(self.pages[key])
        else:
            self.stack.setCurrentWidget(self.calc_page)
            card = self._calc_cards.get(key)
            if card is not None:
                self.calc_page.ensureWidgetVisible(card, 0, 40)
                for k, c in self._calc_cards.items():
                    c.setStyleSheet(c.styleSheet().replace(GOLD, BORDER) if k != key else
                                    c.styleSheet().replace(f"1px solid {BORDER}", f"1px solid {GOLD}"))

    def _maker(self, key, name, icon):
        page = QWidget()
        pl = QVBoxLayout(page); pl.setContentsMargins(24, 18, 24, 0); pl.setSpacing(12)
        head = QHBoxLayout(); head.setSpacing(10)
        ic = QLabel(); ic.setPixmap(_icons.pixmap(icon, 22, GOLD2)); head.addWidget(ic)
        head.addWidget(_h({"encounter": "Random encounter"}.get(key, name), GOLD2, FS_TITLE, True, wrap=False))
        head.addWidget(_h({"loot": "Rolled on the treasure tables", "encounter": "Rolled on the encounter tables for "
                           "where they are", "names": "From the name tables", "shop": "What's for sale, and its price",
                           "tavern": "A name for an inn or a tavern", "weather": "Temperature, wind and rain",
                           "hook": "Something to set them off"}[key], TEXT2, FS_SMALL, wrap=False))
        head.addStretch(1)
        pl.addLayout(head)
        controls = QHBoxLayout(); controls.setSpacing(18); controls.setAlignment(Qt.AlignLeft | Qt.AlignBottom)
        getattr(self, f"_controls_{key}")(controls)
        go = _btn({"loot": "Roll the loot", "encounter": "Roll an encounter", "names": "Make names", "shop": "Stock the shop",
                   "tavern": "Name a tavern", "weather": "Roll the weather", "hook": "Roll a hook"}[key], GOLD,
                  variant="cta", height=40, min_height0=True, font_size=FS_BODY, text_color=GOLD2,
                  hover_text=on_fill(GOLD))
        go.setObjectName(f"toolRoll_{key}")
        _icons.set_button_icon(go, "dice", 18)
        go.clicked.connect(lambda _c=False, k=key: self.roll(k))
        head.addWidget(go, 0, Qt.AlignVCenter)        # (top right: the row of choices has the width)
        controls.addStretch(1)
        pl.addLayout(controls)
        scroll = QScrollArea(); scroll.setWidgetResizable(True); scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        feed = QWidget(); feed.setObjectName("toolFeed"); feed.setStyleSheet(f"QWidget#toolFeed{{background:{BG};}}")
        fl = QVBoxLayout(feed); fl.setContentsMargins(0, 4, 0, 18); fl.setSpacing(12)
        empty = _h("Nothing rolled yet.", TEXT2, FS_BODY); fl.addWidget(empty)
        fl.addStretch(1)
        scroll.setWidget(feed)
        pl.addWidget(scroll, 1)
        self.feeds[key] = (fl, empty)
        return page

    def _field(self, lay, cap, w):
        if isinstance(w, (QSpinBox, QComboBox)):
            _row_height(w)
        if isinstance(w, QComboBox):
            # (as wide as about 22 letters, not its longest entry: the page fits a narrower window)
            w.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            w.setMinimumContentsLength(14)
        col = QVBoxLayout(); col.setSpacing(6)
        col.addWidget(_cap(cap)); col.addWidget(w)
        lay.addLayout(col)

    def _set(self, k, v):
        self.opts[k] = v

    def _controls_loot(self, lay):
        self._field(lay, "WHAT", _choice(("One creature's", "A hoard"), self.opts["loot"],
                                          lambda v: self._set("loot", v), "What"))
        self._field(lay, "CHALLENGE", _choice(T.BANDS, self.opts["band"], lambda v: self._set("band", v), "Challenge"))
        self._split = QSpinBox(); self._split.setRange(1, 12); self._split.setFixedHeight(32)
        self._split.setValue(max(1, len(self.screen._party))); self._split.setSuffix(" sharing")
        self._split.setAccessibleName("How many share it")
        self._field(lay, "SPLIT BETWEEN", self._split)

    def _controls_encounter(self, lay):
        w = _choice(T.PLACES, self.opts["place"], lambda v: self._set("place", v), "Where")
        self._field(lay, "WHERE", w)
        self._party_lbl = _h("", TEXT, FS_BODY)
        self._party_lbl.setMaximumWidth(260)
        self._field(lay, "THE PARTY", self._party_lbl)
        self._field(lay, "TIME", _choice(("Day", "Night"), self.opts["time"], lambda v: self._set("time", v), "Time"))

    def _controls_names(self, lay):
        w = _choice(T.peoples(), self.opts["people"], self._pick_people, "Who")
        self._field(lay, "WHO", w)
        self._culture = QComboBox(); self._culture.setFixedHeight(32); self._culture.setAccessibleName("Culture")
        self._culture.addItem("Any culture", "")
        for c in T.cultures("Human"):
            self._culture.addItem(c, c)
        self._culture.activated.connect(lambda _i: self._set("culture", self._culture.currentData()))
        self._field(lay, "HUMAN NAMES", self._culture)
        self._culture.setEnabled(self.opts["people"] == "Human")
        self._field(lay, "NAME", _choice(("Male", "Female", "Either"), self.opts["gender"],
                                         lambda v: self._set("gender", v), "Name"))
        n = QSpinBox(); n.setRange(1, 20); n.setValue(self.opts["count"]); n.setFixedHeight(32)
        n.setAccessibleName("How many"); n.valueChanged.connect(lambda v: self._set("count", v))
        self._field(lay, "HOW MANY", n)

    def _pick_people(self, v):
        self.opts["people"] = v
        self._culture.setEnabled(v == "Human")

    def _controls_shop(self, lay):
        self._field(lay, "WHAT SHOP", _choice(T.SHOPS + ("Roll one",), self.opts["shop"],
                                               lambda v: self._set("shop", v), "Shop"))
        self._field(lay, "WHERE", _choice(tuple(t for t, _n, _r in T.TOWNS), self.opts["town"],
                                          lambda v: self._set("town", v), "Where"))

    def _controls_tavern(self, lay):
        pass

    def _controls_weather(self, lay):
        pass

    def _controls_hook(self, lay):
        box = QComboBox(); box.setFixedHeight(32); box.setAccessibleName("Which hooks")
        box.addItem("Any of them", "")
        for t in T.hook_tables():
            box.addItem(t, t)
        box.activated.connect(lambda _i: self._set("hook", box.currentData()))
        self._field(lay, "FROM", box)

    def showEvent(self, e):
        super().showEvent(e)
        levels = self.levels()
        if hasattr(self, "_party_lbl"):
            lv = round(sum(levels) / len(levels)) if levels else 1
            band = T.encounter_table(self.opts["place"], lv) or ""
            self._party_lbl.setText(f"{len(levels)} character{'s' if len(levels) != 1 else ''} · level {lv}"
                                    if levels else "No characters yet: level 1")

    def levels(self):
        return [int(st.get("level") or 1) for *_x, st in self.screen._party]

    # ── rolling ───────────────────────────────────────────────────────────
    def roll(self, key):
        card = getattr(self, f"_roll_{key}")()
        fl, empty = self.feeds[key]
        empty.hide()
        for i in range(fl.count()):
            w = fl.itemAt(i).widget()
            if isinstance(w, Card):
                w.older()
        fl.insertWidget(0, card)
        # the last dozen kept
        cards = [fl.itemAt(i).widget() for i in range(fl.count()) if isinstance(fl.itemAt(i).widget(), Card)]
        for old in cards[12:]:
            old.hide(); old.deleteLater()
        return card

    def _note_btn(self, section, title, body, text=None):
        sec = N.section(self.screen.state, section) or {}

        def go(b):
            self.screen.notes.save()
            n = N.new_note(self.screen.state, section, title)
            N.edit_note(n, body=body)
            self.screen._save()
            b.setText(f"In {sec.get('name', 'Notes')} ✓"); b.setEnabled(False)
        return _act(text or f"Add to {sec.get('name', 'a note')}", TEAL, "notes", go)

    def _again(self, key):
        return _act("Roll again", SURF2, "dice", lambda _b: self.roll(key), "neutral")

    def _item_link(self, name):
        r = B.find("item", name) or next((x for x in B.items() if x["name"].lower() == name.lower()), None)
        return (lambda: self.screen.browse("item", r["name"])) if r else None

    def _roll_loot(self):
        hoard = self.opts["loot"] == "A hoard"
        band = self.opts["band"]
        res = T.hoard(band) if hoard else T.individual(band)
        card = Card(f"{'Hoard' if hoard else 'One creature'} · Challenge {band}",
                    f"rolled {res['roll']} on the d100" if res.get("roll") else "")
        row = QHBoxLayout(); row.setSpacing(26)
        for coin in T.COINS:
            if coin in res["coins"]:
                amt, how = res["coins"][coin]
                col = QVBoxLayout(); col.setSpacing(0)
                col.addWidget(_h(f"{amt:,}", COIN_COLOURS[coin], FS_STAT, True, wrap=False))
                col.addWidget(_h(f"{coin} · {how}", TEXT3, FS_TINY, wrap=False))
                row.addLayout(col)
        if not res["coins"]:
            row.addWidget(_h("No coins", TEXT2, FS_BODY))
        row.addStretch(1)
        card.lay.addLayout(row)
        lines = []
        val = res.get("valuables")
        if val:
            card.cap(f"{val['count']} {'GEMS' if val['kind'] == 'gems' else 'ART OBJECTS'} · {val['each']:,} GP EACH")
            from collections import Counter
            for it, n in Counter(val["items"]).most_common():
                card.line(f"{n} × {it}" if n > 1 else it, f"{n * val['each']:,} gp")
                lines.append(f"- {n} × {it} ({n * val['each']:,} gp)" if n > 1 else f"- {it} ({val['each']:,} gp)")
        for letter, how, items in res.get("magic", []):
            card.cap(f"MAGIC ITEMS · {how.upper()} ON TABLE {letter}")
            for it in items:
                r = B.find("item", it) or next((x for x in B.items() if x["name"].lower() == it.lower()), None)
                card.line(f"<i>{it}</i>" + (f"  <span style='color:{TEXT2}'>{r['rarity'].lower()}</span>"
                                            if r and r.get("rarity") else ""), link=self._item_link(it))
                lines.append(f"- *{it}*")
        total = T.loot_value(res)
        each = T.split(total, self._split.value())
        share = f"{each['gp']:,} gp" + (f" {each['sp']} sp" if each["sp"] else "") + (f" {each['cp']} cp" if each["cp"] else "")
        coins_txt = ", ".join(f"{a:,} {c}" for c, (a, _h2) in res["coins"].items())
        body = (f"Coins: {coins_txt or 'none'}\n" + ("\n".join(lines) + "\n" if lines else "")
                + f"Worth {total:,.0f} gp in coin and valuables; {share} each for {self._split.value()}.")
        card.actions(self._note_btn("loot", card_title(card), body), self._again("loot"),
                     text=f"Worth <b style='color:{GOLD2}'>{total:,.0f} gp</b> in coin and valuables · "
                          f"<b>{share}</b> each for {self._split.value()}")
        return card

    def _roll_encounter(self):
        levels = self.levels() or [1]
        lv = round(sum(levels) / len(levels))
        res = T.encounter(self.opts["place"], lv, self.opts["time"] == "Night")
        table = res["table"] or f"{self.opts['place']} (no table)"
        card = Card(table.replace(" Encounters", " ·").replace("(Levels ", "levels ").rstrip(")"),
                    f"rolled {res['roll']} on the d100" if res["roll"] else "")
        txt = _h(res["text"] or "No encounter found for that.", TEXT, FS_BODY + 1); card.lay.addWidget(txt)
        xps = []
        from dnd_app.data.bestiary import get_creature
        for name, count, how in res["creatures"]:
            c = get_creature(name) or {}
            xp = int(c.get("xp") or 0)
            xps += [xp] * count
            card.line(f"<b style='color:{CRIM2}'>{count} × {name}</b>  <span style='color:{TEXT2}'>"
                      f"{('rolled ' + how + ' → ' + str(count) + ' · ') if how and 'd' in how else ''}CR {c.get('cr', '?')}"
                      f" · {xp:,} XP each</span>", link=lambda n=name: self.screen.browse("monster", n))
        acts = [self._again("encounter")]
        body = res["text"] + ("\n" + "\n".join(f"- {c} × {n}" for n, c, _h2 in res["creatures"]) if res["creatures"] else "")
        acts.insert(0, self._note_btn("enemies", card_title(card), body))
        text = ""
        if xps:
            d = dm.difficulty(levels, xps)
            col = DIFF_COLOURS.get(d["rating"], TEXT2)
            text = (f"<span style='background:{qa(col, 0x33)};color:{col};font-weight:800'>&nbsp;{d['rating'].upper()} "
                    f"for this party&nbsp;</span> &nbsp;<span style='color:{TEXT2}'>{d['base']:,} XP · ×{d['multiplier']:g}"
                    f" = {d['adjusted']:,} adjusted · {d['per_character']:,} XP each</span>")

            def fight(b, cs=res["creatures"]):
                for n, c, _h2 in cs:
                    dm.add_monsters(self.screen.state, n, c)
                self.screen._save(); self.screen.refresh()
                b.setText("In the fight ✓"); b.setEnabled(False)
            acts.append(_act("Add to the fight", GOLD, "plus", fight, "cta"))
        card.actions(*acts, text=text)
        return card

    def _roll_names(self):
        o = self.opts
        got = T.names(o["people"], o["gender"], o["count"], o.get("culture") or None)
        card = Card(f"{o['people']} names" + (f" · {o['culture']}" if o["people"] == "Human" and o.get("culture") else ""))
        grid = QGridLayout(); grid.setSpacing(8)
        for i, nm in enumerate(got):
            b = QPushButton(f"{nm}   + NPC"); b.setCursor(Qt.PointingHandCursor)
            b.setToolTip(f"Start a note for {nm} in NPCs"); b.setAccessibleName(f"{nm}: make an NPC note")
            b.setStyleSheet(f"QPushButton{{background:{SURF2};border:1px solid {BORDER};border-radius:8px;color:{TEXT};"
                            f"font-size:{FS_BODY}px;font-weight:700;text-align:left;padding:0 12px;min-height:40px;}}"
                            f"QPushButton:hover{{border-color:{TEAL};}}")

            def npc(_c=False, nm=nm, b=b):
                self.screen.notes.save()
                N.new_note(self.screen.state, "npcs", nm)
                self.screen._save(); b.setText(f"{nm}   ✓ in NPCs"); b.setEnabled(False)
            b.clicked.connect(npc)
            grid.addWidget(b, i // 3, i % 3)
        card.lay.addLayout(grid)
        card.actions(self._again("names"))
        return card

    def _roll_shop(self):
        res = T.shop(self.opts["shop"], self.opts["town"])
        title = res["what"] if res["what"] != res["kind"] else res["kind"]
        card = Card(f"{title} · {res['town']}", f"stocked as a {res['kind'].lower()}" if title != res["kind"] else "")
        for name, price, note in res["stock"]:
            link = self._item_link(name)
            card.line(f"{name}  <span style='color:{TEXT2}'>{note}</span>", price, link=link)
        body = "\n".join(f"- {n}: {p}" for n, p, _x in res["stock"])
        card.actions(self._note_btn("places", f"{title} ({res['town']})", body), self._again("shop"))
        return card

    def _roll_tavern(self):
        name = T.tavern_name()
        card = Card(name or "A tavern")
        card.lay.addWidget(_h(name, GOLD2, FS_STAT, True))
        card.actions(self._note_btn("places", name, f"A tavern: {name}."), self._again("tavern"))
        return card

    def _roll_weather(self):
        res = T.weather()
        card = Card("The weather")
        for what, text in res:
            card.line(f"<span style='color:{TEXT2}'>{what}</span>&nbsp;&nbsp;{text}")
        body = "\n".join(f"- {w}: {t}" for w, t in res)
        card.actions(self._note_btn("sessions", "Weather", body, "Add to a session note"), self._again("weather"))
        return card

    def _roll_hook(self):
        table, n, text = T.hook(self.opts.get("hook") or None)
        card = Card(table, f"rolled {n}" if n else "")
        card.lay.addWidget(_h(text, TEXT, FS_BODY + 1))
        card.actions(self._note_btn("quests", table, text), self._again("hook"))
        return card

    # ── the calculators ───────────────────────────────────────────────────
    def _calculators(self):
        scroll = QScrollArea(); scroll.setWidgetResizable(True); scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        body = QWidget(); body.setObjectName("calcBody"); body.setStyleSheet(f"QWidget#calcBody{{background:{BG};}}")
        bl = QVBoxLayout(body); bl.setContentsMargins(24, 18, 24, 18); bl.setSpacing(14)
        head = QHBoxLayout(); head.setSpacing(10)
        ic = QLabel(); ic.setPixmap(_icons.pixmap("toolkit", 22, GOLD2)); head.addWidget(ic)
        head.addWidget(_h("Work it out", GOLD2, FS_TITLE, True, wrap=False))
        head.addWidget(_h("Worked out as you type", TEXT2, FS_SMALL, wrap=False)); head.addStretch(1)
        bl.addLayout(head)
        grid = QGridLayout(); grid.setSpacing(14)
        cards = {}

        def card(key, title, icon):
            f = QFrame(); f.setObjectName(f"calc_{key}")
            f.setStyleSheet(f"QFrame#calc_{key}{{background:{SURF};border:1px solid {BORDER};border-radius:12px;}}"
                            f"QLabel{{border:none;background:transparent;}}")
            lay = QVBoxLayout(f); lay.setContentsMargins(14, 12, 14, 14); lay.setSpacing(8)
            t = QHBoxLayout(); t.setSpacing(8)
            i = QLabel(); i.setPixmap(_icons.pixmap(icon, 16, GOLD2)); t.addWidget(i)
            t.addWidget(_h(title, TEXT, FS_LABEL, True, wrap=False)); t.addStretch(1)
            lay.addLayout(t)
            cards[key] = f
            return lay

        def spin(lo, hi, v, suffix, name, step=1):
            s = QSpinBox(); s.setRange(lo, hi); s.setValue(v); s.setSuffix(suffix); s.setSingleStep(step)
            s.setAccessibleName(name)
            return _row_height(s)

        def big():
            return _h("", GOLD2, FS_STAT, True)

        def small():
            return _h("", TEXT2, FS_SMALL)

        def row(*ws):
            r = QHBoxLayout(); r.setSpacing(8)
            for w in ws:
                r.addWidget(w)
            r.addStretch(1)
            return r

        # travel
        lay = card("travel", "Travel", "wagon")
        miles = spin(1, 5000, 48, " miles", "Distance")
        hours = spin(1, 24, 8, " hours a day", "Hours a day")
        way = _row_height(QComboBox()); way.setAccessibleName("How")
        for k in T.CRAFT:
            way.addItem(k, k)
        pace = {"v": "Normal"}
        pace_w = _choice(tuple(T.PACES), "Normal", lambda v: (pace.__setitem__("v", v), do_travel()), "Pace")
        lay.addLayout(row(miles, way)); lay.addWidget(pace_w); lay.addLayout(row(hours))
        t_big, t_small = big(), small(); lay.addWidget(t_big); lay.addWidget(t_small)

        def do_travel():
            r = T.travel(miles.value(), pace["v"], hours.value(), way.currentData())
            d = r["days"]
            num = lambda x: f"{round(x, 1):g}"
            t_big.setText(f"{num(d)} day{'s' if num(d) != '1' else ''}" if d >= 1 else f"{num(r['hours'])} hours")
            t_small.setText(f"{num(r['hours'])} hours at {r['mph']:g} mph" + (f" · {r['note']}" if r["note"] else ""))
        for w in (miles, hours):
            w.valueChanged.connect(lambda _v: do_travel())
        way.currentIndexChanged.connect(lambda _i: do_travel()); do_travel()

        # falling and jumping
        lay = card("falling", "Falling and jumping", "arrow_down")
        fall = spin(0, 1000, 45, " ft fallen", "Fall", 5)
        f_big, f_small = big(), small()
        strength = spin(1, 30, 16, " Strength", "Strength")
        run = {"v": True}
        run_w = _choice(("Run-up", "Standing"), "Run-up", lambda v: (run.__setitem__("v", v == "Run-up"), do_fall()),
                        "Jump")
        j_lbl = _h("", TEXT, FS_BODY)
        lay.addLayout(row(fall)); lay.addWidget(f_big); lay.addWidget(f_small)
        lay.addLayout(row(strength)); lay.addWidget(run_w); lay.addWidget(j_lbl)

        def do_fall():
            r = T.falling(fall.value())
            f_big.setText(f"{r['dice']} bludgeoning" if r["dice"] else "No damage")
            f_small.setText(f"average {r['average']:g} · lands prone" if r["dice"] else "under 10 ft")
            j = T.jumping(strength.value(), run["v"])
            j_lbl.setText(f"Long jump {j['long']} ft · high jump {j['high']} ft")
        fall.valueChanged.connect(lambda _v: do_fall()); strength.valueChanged.connect(lambda _v: do_fall()); do_fall()

        # carrying
        lay = card("carrying", "Carrying", "package")
        cstr = spin(1, 30, 14, " Strength", "Strength")
        size = _row_height(QComboBox()); size.setAccessibleName("Size")
        for s in T.SIZES:
            size.addItem(s, s)
        size.setCurrentIndex(2)
        c_big, c_small = big(), small()
        lay.addLayout(row(cstr, size)); lay.addWidget(c_big); lay.addWidget(c_small)

        def do_carry():
            r = T.carrying(cstr.value(), size.currentData())
            c_big.setText(f"{r['carry']:g} lb"); c_small.setText(f"push, drag or lift {r['push']:g} lb")
        cstr.valueChanged.connect(lambda _v: do_carry()); size.currentIndexChanged.connect(lambda _i: do_carry()); do_carry()

        # coins
        lay = card("coins", "Coins", "coins")
        boxes = {c: spin(0, 10_000_000, 0, f" {c}", c.upper()) for c in T.COINS}
        people = spin(1, 12, max(1, len(self.screen._party)), " sharing", "How many share it")
        lay.addLayout(row(*[boxes[c] for c in ("cp", "sp", "ep")]))
        lay.addLayout(row(boxes["gp"], boxes["pp"], people))
        k_big, k_small = big(), small()
        lay.addWidget(k_big); lay.addWidget(k_small)

        def do_coins():
            r = T.coins({c: b.value() for c, b in boxes.items()}, people.value())
            e = r["each"]
            k_big.setText(f"{r['gp']:,.2f} gp".replace(".00 gp", " gp"))
            k_small.setText(f"split {people.value()} ways: {e['gp']:,} gp, {e['sp']} sp, {e['cp']} cp each")
        for b in list(boxes.values()) + [people]:
            b.valueChanged.connect(lambda _v: do_coins())
        do_coins()

        # dice
        lay = card("dice", "Dice", "dice")
        expr = _row_height(QLineEdit("8d6 + 4")); expr.setAccessibleName("Dice to roll")
        expr.setPlaceholderText("2d6 + 3")
        go = _btn("Roll", GOLD, variant="cta", height=32, min_height0=True, font_size=FS_SMALL, text_color=GOLD2,
                  hover_text=on_fill(GOLD))
        d_big, d_small = big(), small()
        lay.addLayout(row(expr, go)); lay.addWidget(d_big); lay.addWidget(d_small)

        def do_dice():
            r = T.roll_text(expr.text())
            d_big.setText(str(r["total"]))
            flat = f", {r['flat']:+d}" if r["flat"] else ""
            d_small.setText(" · ".join(map(str, r["faces"])) + flat + f" · average {r['average']:g}")
        go.clicked.connect(do_dice); expr.returnPressed.connect(do_dice); do_dice()

        # encounter difficulty: the Party tab's builder
        lay = card("difficulty", "Encounter difficulty", "combat")
        lay.addWidget(_h("The Party tab's encounter builder: pick monsters, see how hard the fight is for your party.",
                         TEXT2, FS_SMALL))
        op = _btn("Open it", TEAL, variant="chip", height=32, min_height0=True, font_size=FS_SMALL)
        op.clicked.connect(lambda: self.screen._show_page(0))
        lay.addLayout(row(op)); lay.addStretch(1)

        for i, key in enumerate(("travel", "falling", "coins", "carrying", "dice", "difficulty")):
            grid.addWidget(cards[key], i // 2, i % 2)
        bl.addLayout(grid)
        bl.addStretch(1)
        scroll.setWidget(body)
        return scroll, cards


def card_title(card):
    lbl = card.findChild(QLabel)
    return lbl.text() if lbl is not None else "Rolled"
