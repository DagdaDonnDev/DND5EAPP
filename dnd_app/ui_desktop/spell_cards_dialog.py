"""Export → Spell cards (PDF): which spells, what size, and whether to put
your own numbers on them, then where to save (core/spell_cards.py)."""
import os

from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QFileDialog, QHBoxLayout, QLabel,
                               QPushButton, QRadioButton)

import dnd_app.ui_desktop.style.theme as T
from dnd_app.core import spell_cards as SC


def _heading(text):
    lab = QLabel(text.upper())
    lab.setStyleSheet(f"color:{T.GOLD2};font-weight:700;font-size:{T.FS_SMALL}px;"
                      "letter-spacing:1px;background:transparent;margin-top:4px;")
    return lab


def export_spell_cards(sheet):
    """The Spell cards pop-up on `sheet` (the character sheet page)."""
    from dnd_app.ui_desktop.popups import Popup, Tell
    from dnd_app.core.save_load import character_export_dir, character_folder_name
    char = sheet.char
    choices = SC.spell_choices(char)
    if not any(n for _k, _l, n in choices):
        Tell.information(sheet, "Spell cards", "This character doesn't know any spells yet.")
        return
    pop = Popup(sheet, "Spell cards", "Cards to print and cut out, one for each spell.")

    pop.extra.addWidget(_heading("Which spells"))
    which = QButtonGroup(pop)
    first = True
    for key, label, n in choices:
        rb = QRadioButton(f"{label}   ({n})")
        rb.setObjectName(f"spellCards_{key}")
        rb.setEnabled(n > 0)
        rb.setProperty("key", key)
        if n and first:
            rb.setChecked(True)
            first = False
        which.addButton(rb)
        pop.extra.addWidget(rb)

    pop.extra.addWidget(_heading("Card size"))
    size = QButtonGroup(pop)
    size_row = QHBoxLayout(); size_row.setSpacing(6)
    for i, (key, label) in enumerate(SC.SIZES):
        b = QPushButton(label)
        b.setObjectName(f"spellCards_{key}")
        b.setCheckable(True)
        b.setChecked(i == 0)
        b.setProperty("key", key)
        size.addButton(b)
        size_row.addWidget(b, 1)
    pop.extra.addLayout(size_row)

    pop.extra.addWidget(_heading("Print"))
    numbers = QCheckBox("Your numbers on each card (save DC, attack, damage)")
    numbers.setObjectName("spellCardsNumbers")
    numbers.setChecked(True)
    ink = QCheckBox("Save ink (white cards, black lines and text)")
    ink.setObjectName("spellCardsInk")
    pop.extra.addWidget(numbers)
    pop.extra.addWidget(ink)

    picked = {}

    def save():
        picked.update(which=which.checkedButton().property("key"),
                      size=size.checkedButton().property("key"),
                      numbers=numbers.isChecked(), ink=ink.isChecked())
        pop.accept()

    pop.add_button("Cancel", "back", pop.reject)
    ok = pop.add_button("Save PDF…", "ok", save)
    ok.setDefault(True)
    pop.run()
    if not picked:
        return
    name = character_folder_name(char)
    default = os.path.join(character_export_dir(char), f"{name} - Spell cards.pdf")
    path, _ = QFileDialog.getSaveFileName(sheet, "Save spell cards", default, "PDF Files (*.pdf)")
    if not path:
        return
    try:
        n = SC.export_spell_cards(char, path, picked["which"], picked["size"],
                                  picked["numbers"], picked["ink"])
        sheet._toast(f"{n} spell card{'s' if n != 1 else ''} saved to {os.path.basename(path)}")
    except Exception as e:
        Tell.warning(sheet, "Export Failed", f"Could not write the PDF:\n{e}")
