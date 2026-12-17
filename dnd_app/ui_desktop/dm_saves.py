"""A spell area's saves (desktop): everyone caught in it, the save and DC
the DM sets, the damage the player rolled. Each creature's save rolled
(its own bonus) or typed in from the table, then the damage dealt by who
failed and who saved, after immunities and resistances."""
import random

from PySide6.QtCore import Qt
from PySide6.QtGui import QIntValidator
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
                               QPushButton, QScrollArea, QSpinBox, QVBoxLayout, QWidget)

from dnd_app.core import dm_combat as C
from dnd_app.core import dm_screen as dm
from dnd_app.ui_desktop.shared import _btn, h as _h
from dnd_app.ui_desktop.style.theme import *


def open_saves(page, area, pieces):
    """The saves for a spell area; True if damage was dealt."""
    from dnd_app.ui_desktop.popups import Popup
    screen = page.screen
    known = C.spell_save(area.get("name", "")) or {}
    caster = page.find("piece", area["from"]) if area.get("from") else None
    dc0 = screen.state.get("last_dc", 13)
    if caster is not None and caster.get("pc"):
        st = screen._stats(caster["pc"]) or {}
        if st.get("spell_dc"):
            dc0 = int(st["spell_dc"])
    d = Popup(page, area.get("name") or "Spell area",
              f"{len(pieces)} in it · {area.get('size', '')}-ft {area.get('shape', '')}. Set the save and the DC; "
              "the damage is the player's roll.")
    d.wide = 900
    top = QHBoxLayout(); top.setSpacing(16)

    def field(label, w):
        w.setFixedHeight(32)
        # (only the box itself: a bare rule would squash a drop-down's list to one line)
        w.setStyleSheet(w.styleSheet() + f"{type(w).__name__}{{min-height:30px;max-height:32px;"
                                         "padding-top:0;padding-bottom:0;}")
        w.setMinimumWidth(110)
        col = QVBoxLayout(); col.setSpacing(4)
        col.addWidget(_h(label, TEXT3, FS_TINY, True, wrap=False)); col.addWidget(w)
        top.addLayout(col)
    ability = QComboBox(); ability.setAccessibleName("Saving throw")
    for k, v in C.ABILITY_NAMES.items():
        ability.addItem(v, k)
    ability.setCurrentIndex(max(0, ability.findData(known.get("ability", "DEX"))))
    field("SAVE", ability)
    dc = QSpinBox(); dc.setRange(1, 40); dc.setValue(dc0); dc.setAccessibleName("DC")
    field("DC", dc)
    amount = QSpinBox(); amount.setRange(0, 999); amount.setAccessibleName("Damage")
    field("DAMAGE (THEIR ROLL)", amount)
    dtype = QComboBox(); dtype.setAccessibleName("Damage type")
    dtype.addItem("No damage", "")
    for t in C.DAMAGE_TYPES:
        dtype.addItem(t, t)
    dtype.setCurrentIndex(max(0, dtype.findData(known.get("damage_type", ""))))
    field("TYPE", dtype)
    half = QCheckBox("Half on a save"); half.setChecked(known.get("half", True))
    top.addWidget(half, 0, Qt.AlignBottom)
    top.addStretch(1)
    d.extra.addLayout(top)

    grid = QGridLayout(); grid.setHorizontalSpacing(10); grid.setVerticalSpacing(4)
    for i, t in enumerate(("", "WHO", "BONUS", "", "THEIR SAVE", "", "RESULT", "DAMAGE")):
        grid.addWidget(_h(t, TEXT3, FS_TINY, True, wrap=False), 0, i)
    rows = []
    for n, p in enumerate(pieces, 1):
        rec, _mx, name = page.record(p)
        e = page.entry(p.get("entry")) if p.get("entry") else None
        creature = e.get("creature") if e else None
        stats = screen._stats(p["pc"]) if p.get("pc") else None
        r = {"piece": p, "rec": rec, "creature": creature, "stats": stats, "name": name, "how": ""}
        r["on"] = QCheckBox(); r["on"].setChecked(True); r["on"].setAccessibleName(f"Include {name}")
        r["bonus"] = _h("", TEXT2, FS_SMALL, wrap=False)
        r["roll"] = _btn("Roll", SURF2, variant="neutral", height=28, min_height0=True, font_size=FS_SMALL)
        r["roll"].setAccessibleName(f"Roll {name}'s save")
        r["val"] = QLineEdit(); r["val"].setValidator(QIntValidator(-10, 60, r["val"])); r["val"].setFixedWidth(60)
        r["val"].setFixedHeight(30)
        r["val"].setStyleSheet("QLineEdit{min-height:28px;max-height:30px;padding-top:0;padding-bottom:0;}")
        r["val"].setAlignment(Qt.AlignCenter); r["val"].setPlaceholderText("—"); r["val"].setAccessibleName(f"{name}'s save")
        r["note"] = _h("", TEXT3, FS_SMALL, wrap=False)
        r["result"] = _h("waiting", TEXT2, FS_BODY, True, wrap=False)
        r["dmg"] = _h("", CRIM2, FS_BODY, True, wrap=False); r["dmg"].setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        for col, w in enumerate((r["on"], _h(name, TEXT, FS_BODY, True, wrap=False), r["bonus"], r["roll"], r["val"],
                                 r["note"], r["result"], r["dmg"])):
            grid.addWidget(w, n, col)
        rows.append(r)
    host = QWidget(); host.setLayout(grid)
    scroll = QScrollArea(); scroll.setWidgetResizable(True); scroll.setWidget(host)
    scroll.setMinimumHeight(min(420, 46 + 38 * len(rows)))
    d.extra.addWidget(scroll)
    bottom = QHBoxLayout(); bottom.setSpacing(10)
    rest = _btn("Roll the rest", GOLD, variant="cta", height=36, min_height0=True, font_size=FS_SMALL,
                text_color=GOLD2, hover_text=on_fill(GOLD))
    bottom.addWidget(rest)
    summary = _h("", TEXT, FS_BODY, wrap=False); summary.setTextFormat(Qt.RichText)
    bottom.addWidget(summary, 1)
    d.extra.addLayout(bottom)

    def bonus(r):
        return C.save_bonus(r["creature"], r["stats"], ability.currentData())

    def update():
        failed = saved = waiting = 0
        for r in rows:
            b = bonus(r)
            r["bonus"].setText(f"{ability.currentData()} {b:+d}".replace("-", "−"))
            text = r["val"].text().strip()
            if not r["on"].isChecked():
                r["result"].setText("left out"); r["result"].setStyleSheet(f"color:{TEXT3};")
                r["dmg"].setText(""); continue
            if not text or text == "-":
                r["result"].setText("waiting"); r["result"].setStyleSheet(f"color:{TEXT2};")
                r["dmg"].setText(""); r["note"].setText(""); waiting += 1; continue
            ok = int(text) >= dc.value()
            saved += ok; failed += not ok
            r["result"].setText("Saved" if ok else "Failed")
            r["result"].setStyleSheet(f"color:{GREEN2 if ok else CRIM2};")
            dmg = amount.value() // 2 if ok and half.isChecked() else (0 if ok else amount.value())
            taken, why = C.damage_taken(dmg, dtype.currentData(), r["creature"])
            r["taken"] = taken if dtype.currentData() or amount.value() else 0
            r["dmg"].setText((f"−{taken}" if taken else "0") + (f" ({why})" if why else "") if amount.value() else "")
            if r["how"] == "typed":
                r["note"].setText("typed in")
        summary.setText(f"<span style='color:{CRIM2}'><b>{failed} failed</b></span> · "
                        f"<span style='color:{GREEN2}'><b>{saved} saved</b></span>"
                        + (f" · {waiting} waiting" if waiting else ""))
        rest.setText(f"Roll the rest ({waiting})" if waiting else "Roll the rest")
        rest.setEnabled(bool(waiting))

    def roll(r):
        n = random.randint(1, 20)
        r["how"] = "roll"
        r["val"].blockSignals(True); r["val"].setText(str(n + bonus(r))); r["val"].blockSignals(False)
        r["note"].setText(f"rolled {n} {bonus(r):+d}".replace("-", "−"))
        update()

    for r in rows:
        r["roll"].clicked.connect(lambda _c=False, r=r: roll(r))
        r["val"].textEdited.connect(lambda _t, r=r: (r.__setitem__("how", "typed"), update()))
        r["on"].toggled.connect(lambda _on: update())
    rest.clicked.connect(lambda: [roll(r) for r in rows if r["on"].isChecked() and not r["val"].text().strip()])
    for w in (ability, dtype):
        w.currentIndexChanged.connect(lambda _i: update())
    for w in (dc, amount):
        w.valueChanged.connect(lambda _v: update())
    half.toggled.connect(lambda _on: update())
    update()
    d.add_button("Cancel", "back", d.reject)
    d.add_button("Apply the damage", "danger", d.accept).setDefault(True)
    amount.setFocus()
    if d.run() != QDialog.Accepted:
        return False
    screen.state["last_dc"] = dc.value()
    dealt = False
    for r in rows:
        if r["on"].isChecked() and r["val"].text().strip() and r["rec"] is not None and r.get("taken"):
            screen.hurt(r["rec"], r["taken"])
            dealt = True
    page.changed(everything=True)
    return dealt
