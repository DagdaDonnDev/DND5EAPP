"""
Main application window.
Shows:  StartMenu → CharacterWizard → CharacterSheet
        StartMenu → Load → CharacterSheet

Author: Ethan O'Brien
Date: 2026-08-20
"""
import os, sys
from PySide6.QtWidgets import *
from PySide6.QtCore import Qt, Signal, QEvent, QTimer
from PySide6.QtGui import QFont, QAction, QWindow
from dnd_app.ui_desktop.style.theme import *
from ..shared import *
# `import *` skips underscore-prefixed names when a module has no
# __all__ (shared.py doesn't) — _btn needs an explicit import for that
# reason, same as sheet.py.
from ..shared import _btn
from .wizard import CharacterWizard
from .sheet import CharacterSheet
from dnd_app.core.character import new_character
from dnd_app.core.save_load import (
    list_saved_characters, load_character, delete_character, set_character_folder,
    rename_character_folder, delete_character_folder,
)

# ── Recent files helpers ──────────────────────────────────────────────────────
import json as _json_mod
from dnd_app.ui_desktop import icons as _icons
from dnd_app.ui_desktop.popups import Ask, Tell
_RECENT_FILE = os.path.join(os.path.expanduser("~"), ".dnd5e_recent.json")

def _load_recent() -> list:
    try:
        with open(_RECENT_FILE) as _f: paths = _json_mod.load(_f)
        return [p for p in paths if os.path.exists(p)][:8]
    except Exception: return []

def _save_recent(path: str):
    recent = _load_recent(); path = os.path.abspath(path)
    if path in recent: recent.remove(path)
    recent.insert(0, path)
    try:
        with open(_RECENT_FILE, "w") as _f: _json_mod.dump(recent[:8], _f)
    except Exception: pass



# Same shape/param order as shared.py's h() — safe direct alias.
_lbl = h



# Every keyboard shortcut on desktop, for Reference (and the README's list)
SHORTCUTS = [
    ("Ctrl+N", "New character"),
    ("Ctrl+O", "Open a character file"),
    ("Ctrl+S", "Save"),
    ("Ctrl+E", "Export"),
    ("Ctrl+Shift+D", "Duplicate the character"),
    ("Ctrl+D", "Dice Roller (the d20 at the top of the sheet)"),
    ("Ctrl+B", "Bestiary, in a window of its own"),
    ("Ctrl+Shift+B", "Your creatures (the Creatures tab)"),
    ("Ctrl+R", "Rest, short rest picked"),
    ("Ctrl+Shift+R", "Rest, long rest picked"),
    ("Ctrl+1 … Ctrl+9", "Jump to that tab"),
    ("Ctrl+K", "Search everywhere: any spell, action, item, feature, creature or page"),
    ("Ctrl+F", "The search box of the tab you're on, or the start screen's"),
    ("Ctrl+Right / Ctrl+Left", "DM screen: next turn / back a turn"),
    ("Ctrl+M", "DM screen: add monsters from the Bestiary"),
    ("Ctrl+I", "DM screen: import a player's character"),
    ("Ctrl+K", "DM screen: search the fight, notes, maps and every book"),
    ("V B F W T G K A L H M N E", "DM screen map: Select, Room, Ground, Wall, Trace, Environment, Shape, "
                                  "Spell area, Light, Fog, Mark, Twinkle, Erase"),
    ("O / S", "DM screen map: the Wall tool putting in doors / the Room tool putting down stairs"),
    ("Ctrl+C / V / X / D", "DM screen map: copy, paste, cut, duplicate (Ctrl+Z / Ctrl+Y undo, redo)"),
    ("Right-drag / middle-drag", "DM screen map: move the view / turn it (in 3D, tilt it too)"),
    ("Ctrl+3", "DM screen map: 2D or 3D"),
    ("Ctrl+Enter", "DM screen map: show the players what your map shows"),
    ("Alt+click", "DM screen map: ping a spot on both maps"),
    ("Ctrl+,", "Settings"),
    ("Ctrl+Q", "Quit"),
]

class StartMenu(QWidget):
    new_char  = Signal()
    load_char = Signal(str)
    import_pdf = Signal()
    dm_screen = Signal(str)            # a campaign folder's DM screen

    def __init__(self, parent=None):
        super().__init__(parent)
        from dnd_app.ui_desktop.style.theme import sync_globals as _sg; _sg(globals())
        # no gap between the header and the saved list -- it showed the bare
        # window background as a bright stripe
        root = QVBoxLayout(self); root.setContentsMargins(0,0,0,0); root.setSpacing(0)

        hero = QFrame(); hero.setStyleSheet(f"QFrame{{background:{SURF};}}")
        hl = QVBoxLayout(hero); hl.setContentsMargins(60,48,60,36); hl.setSpacing(16)
        hl.setAlignment(Qt.AlignCenter)

        title = QLabel("MIMIC")
        title.setAlignment(Qt.AlignCenter)
        # size in the stylesheet: the theme's QLabel font-size rule would
        # otherwise override a QFont point size and shrink the title
        title.setStyleSheet(f"color:{GOLD2};background:transparent;border:none;"
                            f"font-size:{FS_BIG + 6}px;font-weight:800;letter-spacing:4px;")
        hl.addWidget(_icons.icon_header("combat", title, size=40, spacing=14, center=True))
        hl.addWidget(_lbl("A D&D 5e Character Creator", GOLD, FS_BODY, bold=True, align=Qt.AlignCenter))
        hl.addWidget(_lbl("Build, track, and play your character from creation to legend.", TEXT2, FS_BODY+2, align=Qt.AlignCenter))

        btn_row = QHBoxLayout(); btn_row.setSpacing(20); btn_row.setAlignment(Qt.AlignCenter)
        # Continue: the character played last, one click away. It shows
        # when there is one (_refresh_continue), and then Create New is the
        # quieter button beside it.
        self._continue_path = ""
        self._continue_btn = pill_btn("Continue", INDIGO)
        _icons.set_button_icon(self._continue_btn, "arrow_right", 18, color=on_fill(INDIGO))
        self._continue_btn.setFixedHeight(54)
        self._continue_btn.setMinimumWidth(280); self._continue_btn.setMaximumWidth(460)
        self._continue_btn.clicked.connect(lambda: self._continue_path and self.load_char.emit(self._continue_path))
        btn_row.addWidget(self._continue_btn)
        self._new_btn = pill_btn("Create New Character", INDIGO)
        self._new_primary = None           # set by _refresh_continue
        self._new_btn.setFixedSize(280, 54)
        self._new_btn.clicked.connect(self.new_char)
        btn_row.addWidget(self._new_btn)
        pdf_btn = pill_btn("Import PDF Sheet", SURF3)
        _icons.set_button_icon(pdf_btn, "file", 18, color=on_fill(SURF3))
        pdf_btn.setFixedSize(220, 54)
        pdf_btn.setToolTip("Bring in a character typed into the official 5e character sheet PDF")
        pdf_btn.clicked.connect(self.import_pdf)
        btn_row.addWidget(pdf_btn)
        # the DM's way in: the campaign run last, or pick one
        run = QHBoxLayout(); run.setSpacing(0)
        self._run_btn = _btn("Run a game: DM screen", GOLD, variant="cta", height=54, font_size=FS_BODY,
                             text_color=GOLD2, hover_text=on_fill(GOLD))
        self._run_btn.setObjectName("startRunGame")
        _icons.set_button_icon(self._run_btn, "screen", 20)
        self._run_btn.setMinimumWidth(240)
        self._run_btn.clicked.connect(self._run_game)
        self._run_more = _btn("", GOLD, variant="cta", height=54, width=40, font_size=FS_BODY,
                              text_color=GOLD2, hover_text=on_fill(GOLD))
        _icons.set_button_icon(self._run_more, "chevron_down", 18)
        self._run_more.setObjectName("startRunPick")
        self._run_more.setToolTip("Pick the campaign"); self._run_more.setAccessibleName("Pick the campaign to run")
        self._run_more.clicked.connect(lambda: self._run_menu(self._run_more))
        self._run_btn.setStyleSheet(self._run_btn.styleSheet() + "QPushButton{border-top-right-radius:0;"
                                                                 "border-bottom-right-radius:0;}")
        self._run_more.setStyleSheet(self._run_more.styleSheet() + "QPushButton{border-top-left-radius:0;"
                                                                   "border-bottom-left-radius:0;border-left-width:0;}")
        run.addWidget(self._run_btn); run.addWidget(self._run_more)
        btn_row.addLayout(run)
        hl.addLayout(btn_row)
        root.addWidget(hero, 1)

        self._saved_frame = QFrame(); self._saved_frame.setStyleSheet(f"QFrame{{background:{BG};}}")
        outer = QVBoxLayout(self._saved_frame)
        outer.setContentsMargins(40, 24, 40, 24); outer.setSpacing(12)
        # The heading and the search stay put; the list under them is what
        # gets rebuilt (so a search survives moving or deleting a character)
        head = QHBoxLayout(); head.setContentsMargins(0, 0, 0, 0); head.setSpacing(12)
        head.addWidget(_lbl("Saved Characters", GOLD, FS_HEAD, bold=True))
        head.addStretch(1)
        # with no folders in use, the one DM screen (for all the characters)
        # is here; with folders, each folder's heading has its own
        self._dm_btn = self._dm_button("Uncategorized")
        head.addWidget(self._dm_btn)
        self._saved_search = QLineEdit()
        self._saved_search.setPlaceholderText("Search characters…")
        self._saved_search.setClearButtonEnabled(True)
        self._saved_search.setFixedWidth(280)
        self._saved_search.setAccessibleName("Search saved characters")
        self._saved_search.setToolTip("By name, class, subclass, race or folder.\nEnter opens the first one found.  (Ctrl+F)")
        self._saved_search.textChanged.connect(lambda *_: self._apply_saved_filter())
        self._saved_search.returnPressed.connect(self._open_first_found)
        head.addWidget(self._saved_search)
        outer.addLayout(head)
        from PySide6.QtGui import QShortcut, QKeySequence
        find = QShortcut(QKeySequence.Find, self)
        find.setContext(Qt.WidgetWithChildrenShortcut)
        find.activated.connect(lambda: (self._saved_search.setFocus(), self._saved_search.selectAll()))
        list_host = QWidget(); list_host.setStyleSheet("background:transparent;")
        self._saved_layout = QVBoxLayout(list_host)
        self._saved_layout.setContentsMargins(0, 0, 0, 0); self._saved_layout.setSpacing(12)
        outer.addWidget(list_host, 1)
        # Per-folder collapse state -- session-only (not persisted),
        # same as a typical file manager's expand/collapse.
        self._collapsed_folders: set[str] = set()
        self._saved_rows = []          # (row, its folder, the text it's found by, its file)
        self._folder_heads = {}        # folder -> (its heading's widgets, its chevron)
        self._none_found = None
        self._flat = True              # no folder in use: a plain list (set by _rebuild_saved_list)
        self._rebuild_saved_list()
        root.addWidget(self._saved_frame, 2)

    def _clear_layout(self, layout):
        while layout.count():
            item = layout.takeAt(0)
            w = item.widget()
            if w is not None:
                # (detached first: deleteLater alone leaves it drawn until
                # the event loop comes round)
                w.setParent(None)
                w.deleteLater()

    def _refresh_continue(self, saved: list):
        """The Continue button for the character played last (the list is
        the newest first); none saved, and Create New is the main button."""
        last = saved[0] if saved else None
        self._continue_path = last.get("filepath", "") if last else ""
        self._continue_btn.setVisible(last is not None)
        if last is not None:
            name = last.get("name") or "Unknown"
            shown = name if len(name) <= 30 else name[:29].rstrip() + "…"
            self._continue_btn.setText(f"Continue  ·  {shown}")
            tip = [name, last.get("summary", "")]
            if last.get("played"):
                tip.append(f"Played {last['played']}")
            self._continue_btn.setToolTip("\n".join(t for t in tip if t))
        primary = last is None
        if primary != self._new_primary:
            self._new_primary = primary
            fill = INDIGO if primary else SURF3
            self._new_btn.setStyleSheet(pill_btn("", fill).styleSheet())
            _icons.set_button_icon(self._new_btn, "combat", 20, color=on_fill(fill))
            self._new_btn.setFixedSize(280 if primary else 250, 54)

    def _campaigns(self):
        """[(campaign, how many characters)]: the folders in use, then Uncategorized."""
        groups = {}
        for e in list_saved_characters():
            if e.get("filepath") and os.path.exists(e["filepath"]):
                f = e.get("folder", "") or ""
                groups[f] = groups.get(f, 0) + 1
        return [(f or "Uncategorized", groups[f]) for f in sorted(x for x in groups if x)] + \
               ([("Uncategorized", groups[""])] if "" in groups else [])

    def _run_game(self):
        """Run a game: the campaign whose DM screen was opened last, else pick one."""
        from dnd_app.core import dm_screen as dm
        last = dm.last_campaign()
        names = [c for c, _n in self._campaigns()]
        if last and (last in names or not names):
            self.dm_screen.emit(last)
        elif len(names) == 1:
            self.dm_screen.emit(names[0])
        else:
            self._run_menu(self._run_btn)

    def _run_menu(self, anchor):
        from PySide6.QtWidgets import QMenu
        from dnd_app.core import dm_screen as dm
        menu = QMenu(self)
        menu.addSection("Which campaign")
        last = dm.last_campaign()
        camps = self._campaigns() or [("Uncategorized", 0)]
        for name, n in camps:
            a = menu.addAction(_icons.icon("folder", 16), f"{name}   ({n})" if n else name)
            if name == last:
                f = a.font(); f.setBold(True); a.setFont(f)
            a.triggered.connect(lambda _c=False, c=name: self.dm_screen.emit(c))
        menu.exec(anchor.mapToGlobal(anchor.rect().bottomLeft()))

    def _dm_button(self, folder, height=32):
        b = _btn(" DM screen", GOLD, variant="cta", height=height, font_size=FS_SMALL,
                 text_color=GOLD2, hover_text=on_fill(GOLD), min_height0=True)
        b.setFixedHeight(height)
        _icons.set_button_icon(b, "screen", 16)
        b.setToolTip(f"DM screen for {folder}: the party, initiative, encounters and notes")
        b.setAccessibleName(f"DM screen for {folder}")
        b.clicked.connect(lambda _c=False, f=folder: self.dm_screen.emit(f))
        return b

    def _rebuild_saved_list(self):
        """(Re)builds the list under "Saved Characters" from scratch, the
        newest first, grouped into campaign/folder sections once any
        folder is in use -- named folders alphabetically, then
        "Uncategorized" for the rest. Called from __init__ and again after
        a move, rename or delete, since those can change sections, counts
        and which character Continue opens."""
        self._clear_layout(self._saved_layout)
        self._saved_rows = []
        self._folder_heads = {}
        self._none_found = None
        saved = [e for e in list_saved_characters()
                 if e.get("filepath") and os.path.exists(e["filepath"])]
        self._refresh_continue(saved)
        # a search box once there are enough to want one
        self._saved_search.setVisible(len(saved) > 5)
        if len(saved) <= 5 and self._saved_search.text():
            self._saved_search.clear()

        if not saved:
            self._dm_btn.setVisible(False)
            # empty state: a quiet card near the top, centred
            empty = QFrame()
            empty.setStyleSheet(f"QFrame{{background:{SURF};border:1px dashed {BORDER2};border-radius:12px;}}"
                                f"QLabel{{border:none;background:transparent;}}")
            el = QVBoxLayout(empty); el.setContentsMargins(24, 28, 24, 28); el.setSpacing(8)
            el.addWidget(_icons.icon_label("folder", 34), 0, Qt.AlignHCenter)
            el.addWidget(_lbl("No saved characters yet", TEXT, FS_LABEL, bold=True, align=Qt.AlignCenter))
            el.addWidget(_lbl("Create one, or import a filled-in PDF sheet, to get started.",
                              TEXT2, FS_SMALL, align=Qt.AlignCenter))
            self._saved_layout.addWidget(empty)
            self._saved_layout.addStretch(1)
            return

        groups: dict[str, list] = {}
        for entry in saved:
            groups.setdefault(entry.get("folder", "") or "", []).append(entry)
        named_folders = sorted(f for f in groups if f)
        ordered_folders = named_folders + ([""] if "" in groups else [])
        # No folder in use: a plain list, with no "Uncategorized" heading over it
        self._flat = not named_folders
        self._dm_btn.setVisible(self._flat)

        scroll = QScrollArea(); scroll.setWidgetResizable(True)
        inner = QWidget(); inner.setStyleSheet(f"background:{BG};")
        il = QVBoxLayout(inner); il.setSpacing(8)
        for folder in ordered_folders:
            if not self._flat:
                header_btn = QPushButton(f"  {folder or 'Uncategorized'}  ({len(groups[folder])})")
                _icons.set_button_icon(header_btn, "folder", 18)
                header_btn.setFlat(True)
                header_btn.setCursor(Qt.PointingHandCursor)
                header_btn.setStyleSheet(
                    f"QPushButton{{color:{GOLD2};background:transparent;border:none;"
                    f"font-size:{FS_BODY}px;font-weight:bold;text-align:left;padding:2px 0;}}"
                    f"QPushButton:hover{{color:{GOLD};}}"
                )
                header_btn.clicked.connect(lambda checked, f=folder: self._toggle_folder(f))
                header_row = QHBoxLayout(); header_row.setSpacing(8)
                chevron = _icons.icon_label("chevron_down", 14)
                header_row.addWidget(chevron)
                # the DM screen first, then the campaign's name
                dm_btn = self._dm_button(folder or "Uncategorized")
                header_row.addWidget(dm_btn)
                header_row.addWidget(header_btn, 1)
                head_widgets = [chevron, dm_btn, header_btn]
                # "Uncategorized" (folder == "") isn't a real campaign -- just
                # the default bucket for characters with no folder set -- so
                # it can't be renamed or deleted the way a named folder can.
                if folder:
                    rename_btn = _btn("", SURF2, variant="ghost", width=28, height=24, radius=6,
                                       border_alpha=0x55, text_color=TEXT3, font_size=12)
                    _icons.set_button_icon(rename_btn, "pencil", 14)
                    rename_btn.setToolTip("Rename folder…")
                    rename_btn.clicked.connect(lambda checked, f=folder: self._rename_folder(f))
                    header_row.addWidget(rename_btn)
                    delfolder_btn = _btn("", CRIMSON, variant="ghost", width=28, height=24, radius=6,
                                          border_alpha=0x55, text_color=TEXT3, font_size=12)
                    _icons.set_button_icon(delfolder_btn, "trash", 14)
                    delfolder_btn.setToolTip("Delete folder…")
                    delfolder_btn.clicked.connect(
                        lambda checked, f=folder, n=len(groups[folder]): self._delete_folder(f, n))
                    header_row.addWidget(delfolder_btn)
                    head_widgets += [rename_btn, delfolder_btn]
                self._folder_heads[folder] = (head_widgets, chevron)
                il.addLayout(header_row)
            # (every row is built, a collapsed folder's too: collapsing only
            # hides them, so a search still finds what's inside)
            for entry in groups[folder]:
                path = entry["filepath"]
                # (drawn from the list's own summary: loading every character
                # in full just for its row slowed the start menu down)
                row = QFrame()
                row.setObjectName("savedRow")
                row.setStyleSheet(f"QFrame#savedRow{{background:{SURF};border:1px solid {BORDER};border-radius:10px;}}"
                                  f"QFrame#savedRow:hover{{border-color:{BORDER2};background:{SURF2};}}")
                rl = QHBoxLayout(row); rl.setContentsMargins(16,10,16,10); rl.setSpacing(12)
                from dnd_app.ui_desktop.portrait import PortraitView
                pic = PortraitView({"name": entry.get("name", ""), "classes": entry.get("classes", []),
                                    "portrait": entry.get("portrait")}, 48)
                rl.addWidget(pic)
                col = QVBoxLayout(); col.setSpacing(3)
                col.addWidget(_lbl(entry.get("name") or "Unknown", TEXT, FS_BODY+2, bold=True, wrap=False))
                col.addWidget(_lbl(entry.get("summary", ""), TEXT2, FS_SMALL, wrap=False))
                rl.addLayout(col, 1)
                if entry.get("played"):
                    played = _lbl(f"Played {entry['played']}", TEXT3, FS_SMALL, wrap=False)
                    played.setToolTip("When this character was last saved")
                    rl.addWidget(played)
                # double-click anywhere on the row opens it, as Load does
                row.setToolTip("Double-click to open")
                row.mouseDoubleClickEvent = lambda e, p=path: self.load_char.emit(p)
                self._saved_rows.append((row, folder, " ".join(
                    (entry.get("name") or "", entry.get("summary", ""), folder)).casefold(), path))
                load_btn = _btn("Load →", INDIGO, variant="cta", width=100, height=38,
                                 radius=8, text_color=IND2, hover_text="white", font_size=FS_SMALL)
                load_btn.setToolTip("Open this character")
                load_btn.clicked.connect(lambda checked, p=path: self.load_char.emit(p))
                rl.addWidget(load_btn)
                move_btn = _btn("", SURF2, variant="ghost", width=38, height=38, radius=8,
                                 border_alpha=0x55, text_color=TEXT3, font_size=14)
                _icons.set_button_icon(move_btn, "folder", 18)
                move_btn.setToolTip("Move to folder…")
                move_btn.clicked.connect(lambda checked, p=path, nf=named_folders: self._move_saved_row(p, nf))
                rl.addWidget(move_btn)
                del_btn = _btn("", CRIMSON, variant="ghost", width=38, height=38, radius=8,
                                border_alpha=0x55, text_color=TEXT3, font_size=16)
                _icons.set_button_icon(del_btn, "trash", 18)
                del_btn.setToolTip("Delete character…")
                del_btn.setStyleSheet(del_btn.styleSheet() + f"QPushButton:hover{{background:{qa(CRIMSON,0x55)};}}")
                del_btn.clicked.connect(lambda checked, p=path, n=entry.get("name") or "this character":
                                        self._delete_saved_row(p, n))
                rl.addWidget(del_btn)
                il.addWidget(row)
        self._none_found = _lbl("", TEXT3, FS_BODY, align=Qt.AlignCenter)
        self._none_found.setVisible(False)
        il.addWidget(self._none_found)
        il.addStretch(); scroll.setWidget(inner); self._saved_layout.addWidget(scroll, 1)
        self._apply_saved_filter()

    def _apply_saved_filter(self):
        """Which rows show: with a search, the characters it finds (every
        word typed, in the name, class, subclass, race or folder), from
        collapsed folders too; without one, every folder that's open. A
        folder with nothing to show while searching hides its heading."""
        text = self._saved_search.text()
        words = text.casefold().split()
        shown_in = {}
        for row, folder, hay, _path in self._saved_rows:
            if words:
                show = all(w in hay for w in words)
            else:
                show = self._flat or folder not in self._collapsed_folders
            row.setVisible(show)
            shown_in[folder] = shown_in.get(folder, 0) + (1 if show else 0)
        for folder, (widgets, chevron) in self._folder_heads.items():
            for w in widgets:
                w.setVisible(not words or shown_in.get(folder, 0) > 0)
            open_ = bool(words) or folder not in self._collapsed_folders
            _icons.set_label_icon(chevron, "chevron_down" if open_ else "chevron_right", 14)
        if self._none_found is not None:
            none = bool(words) and not any(shown_in.values())
            self._none_found.setText(f"No character matches “{text.strip()}”." if none else "")
            self._none_found.setVisible(none)

    def _open_first_found(self):
        """Enter in the search box: open the first character it shows."""
        for row, _folder, _hay, path in self._saved_rows:
            if not row.isHidden():
                self.load_char.emit(path)
                return

    def _toggle_folder(self, folder: str):
        if folder in self._collapsed_folders:
            self._collapsed_folders.discard(folder)
        else:
            self._collapsed_folders.add(folder)
        self._apply_saved_filter()

    def _rename_folder(self, folder: str):
        new_name, ok = Ask.getText(
            self, "Rename Folder", f"New name for “{folder}”:", text=folder,
        )
        if not ok:
            return
        new_name = new_name.strip()
        if not new_name or new_name == folder:
            return
        rename_character_folder(None, folder, new_name)
        if folder in self._collapsed_folders:       # it stays as it was, under its new name
            self._collapsed_folders.discard(folder); self._collapsed_folders.add(new_name)
        self._rebuild_saved_list()

    def _delete_folder(self, folder: str, count: int):
        """Permanently deletes every character currently filed under
        `folder` -- a real bulk delete, not just un-filing them to
        Uncategorized. Requires typing the word "Delete" to confirm
        when it's non-empty, since a single misclick here could
        otherwise destroy hours of someone's work with no way back."""
        if count > 0:
            confirm_text, ok = Ask.getText(
                self, "Delete Folder",
                f"This will PERMANENTLY delete all {count} character"
                f"{'s' if count != 1 else ''} in “{folder}”. "
                f"This cannot be undone.\n\nType Delete to confirm:",
            )
            if not ok or confirm_text.strip() != "Delete":
                return
        delete_character_folder(None, folder)
        self._collapsed_folders.discard(folder)
        self._rebuild_saved_list()

    def _move_saved_row(self, path: str, named_folders: list[str]):
        try:
            current = load_character(path).get("folder", "")
        except Exception:
            current = ""
        options = ["Uncategorized"] + [f for f in named_folders if f]
        start_index = options.index(current) if current in options else 0
        text, ok = Ask.getItem(
            self, "Move to Folder",
            "Pick an existing folder or type a new campaign name:",
            options, start_index, editable=True,
        )
        if not ok:
            return
        new_folder = "" if text.strip() in ("", "Uncategorized") else text.strip()
        set_character_folder(path, new_folder)
        self._rebuild_saved_list()

    def _delete_saved_row(self, path: str, name: str = "this character"):
        if Tell.question(
            self, "Delete?", f"Delete {name} permanently?",
            QMessageBox.Yes | QMessageBox.No,
        ) == QMessageBox.Yes:
            delete_character(path)
            # (the whole list: its counts, and which character Continue opens)
            self._rebuild_saved_list()


class SettingsDialog(QDialog):
    """Consolidates the theme chooser, a font-size scale option, and
    optional-rules toggles. Only wires toggles for rules that already
    have real, meaningful enforcement built — feat prerequisites and
    multiclass ability score requirements — rather than adding
    switches for things with no actual mechanic behind them."""

    def __init__(self, app_window, parent=None):
        super().__init__(parent)
        # main_window.py's `from .theme import *` only ever captured
        # whatever the theme was at the moment this module was first
        # imported (Python's `import *` is a one-time snapshot, not a
        # live binding) -- every dialog/window built here was frozen at
        # startup's theme regardless of later switches, unlike sheet.py/
        # wizard.py/levelup_panel.py, which already call this at the top
        # of their own __init__.
        from dnd_app.ui_desktop.style.theme import sync_globals as _sg; _sg(globals())
        self.app_window = app_window
        self.setWindowTitle("Settings")
        self.setMinimumSize(420, 420)
        self.setStyleSheet(f"QDialog{{background:{BG};}}")
        root = QVBoxLayout(self); root.setContentsMargins(20,18,20,18); root.setSpacing(14)
        root.addWidget(_lbl("Settings", GOLD2, size=22, bold=True))
        # The cards scroll -- together they're taller than a laptop screen
        _scroll = QScrollArea(); _scroll.setWidgetResizable(True)
        _scroll.setFrameShape(QFrame.NoFrame)
        _scroll.setStyleSheet("QScrollArea{background:transparent;border:none;}")
        _body = QWidget(); _body.setStyleSheet("background:transparent;")
        body = QVBoxLayout(_body); body.setContentsMargins(0,0,6,0); body.setSpacing(14)
        _scroll.setWidget(_body)
        root.addWidget(_scroll, 1)

        # ── Appearance ────────────────────────────────────────────────────
        app_card = QFrame(); app_card.setStyleSheet(
            f"QFrame{{background:{SURF};border:1px solid {BORDER};border-radius:10px;}}")
        acl = QVBoxLayout(app_card); acl.setContentsMargins(14,12,14,14); acl.setSpacing(8)
        acl.addWidget(_lbl("APPEARANCE", TEAL2, FS_SMALL, bold=True))

        theme_row = QHBoxLayout()
        theme_row.addWidget(_lbl("Theme:", TEXT2, FS_BODY))
        self._theme_combo = QComboBox()
        for name in THEMES:
            self._theme_combo.addItem(name)
        current = getattr(app_window, "_current_theme_name", "(Dark) Obsidian")
        idx = self._theme_combo.findText(current)
        if idx >= 0:
            self._theme_combo.setCurrentIndex(idx)
        self._theme_combo.currentTextChanged.connect(self._on_theme_changed)
        theme_row.addWidget(self._theme_combo, 1)
        acl.addLayout(theme_row)

        font_row = QHBoxLayout()
        font_row.addWidget(_lbl("UI text size:", TEXT2, FS_BODY))
        self._font_combo = QComboBox()
        self._font_combo.addItems(["Small", "Medium (default)", "Large"])
        char = getattr(app_window, "_sheet", None)
        saved_scale = "Medium (default)"
        if char and char.char.get("ui_font_scale"):
            saved_scale = char.char["ui_font_scale"]
        idxf = self._font_combo.findText(saved_scale)
        if idxf >= 0:
            self._font_combo.setCurrentIndex(idxf)
        self._font_combo.currentTextChanged.connect(self._on_font_scale_changed)
        font_row.addWidget(self._font_combo, 1)
        acl.addLayout(font_row)
        from dnd_app.core.app_settings import get_menu_health_bar, set_menu_health_bar
        self._health_bar_cb = QCheckBox("Health bar on the menu bar")
        self._health_bar_cb.setChecked(get_menu_health_bar())
        self._health_bar_cb.setToolTip(
            "With a character open, the menu bar fills with their hit points, "
            "temp HP after them")

        def _on_health_bar(on):
            set_menu_health_bar(on)     # (app-wide, saved at once, like the theme)
            last = getattr(app_window, "_last_health", None)
            if last is not None:
                app_window._set_health_bar(*last)
        self._health_bar_cb.toggled.connect(_on_health_bar)
        acl.addWidget(self._health_bar_cb)
        acl.addWidget(_lbl("With a character open, the menu bar fills with their hit points.",
                           TEXT3, FS_TINY))
        body.addWidget(app_card)

        # ── Immersion: Immersive Health / Immersive Exhaustion ────────────
        # (app-wide, like the theme; saved as soon as they change)
        from dnd_app.core import immersive as _imm
        from dnd_app.ui_desktop.immersive import mode_combo as _mode_combo
        imm_card = QFrame(); imm_card.setStyleSheet(
            f"QFrame{{background:{SURF};border:1px solid {BORDER};border-radius:10px;}}")
        icl = QVBoxLayout(imm_card); icl.setContentsMargins(14,12,14,14); icl.setSpacing(8)
        icl.addWidget(_lbl("IMMERSION", TEAL2, FS_SMALL, bold=True))

        def _refresh_sheet():
            sheet = getattr(app_window, "_sheet", None)
            if sheet is not None and getattr(sheet, "_immersion", None) is not None:
                sheet._immersion.update()
        for kind in ("health", "exhaustion"):
            name, what = _imm.SETTINGS[kind]
            row = QHBoxLayout()
            row.addWidget(_lbl(f"{name}:", TEXT2, FS_BODY))
            row.addWidget(_mode_combo(kind, _refresh_sheet), 1)
            icl.addLayout(row)
            icl.addWidget(_lbl(what, TEXT3, FS_TINY))
        icl.addWidget(_lbl("Reduced is a gentler version: half the colour fade, and the "
                           "exhaustion frame never covers any text.", TEXT3, FS_TINY))
        body.addWidget(imm_card)

        # ── Character folder: where characters are saved ──────────────────
        folder_card = QFrame(); folder_card.setStyleSheet(
            f"QFrame{{background:{SURF};border:1px solid {BORDER};border-radius:10px;}}")
        fcl = QVBoxLayout(folder_card); fcl.setContentsMargins(14,12,14,14); fcl.setSpacing(8)
        fcl.addWidget(_lbl("CHARACTER FOLDER", TEAL2, FS_SMALL, bold=True))
        self._save_dir_lbl = _lbl("", TEXT, FS_SMALL)
        self._save_dir_lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
        fcl.addWidget(self._save_dir_lbl)
        folder_btns = QHBoxLayout(); folder_btns.setSpacing(8)
        change_dir = _btn("Change…", INDIGO, variant="cta", height=32)
        change_dir.clicked.connect(self._choose_save_dir)
        default_dir = _btn("Use default", None, variant="neutral", height=32, padding="4px 16px")
        default_dir.clicked.connect(self._reset_save_dir)
        open_dir = _btn("Open folder", None, variant="neutral", height=32, padding="4px 16px")
        open_dir.clicked.connect(self._open_save_dir)
        for b in (change_dir, default_dir, open_dir):
            folder_btns.addWidget(b)
        folder_btns.addStretch()
        fcl.addLayout(folder_btns)
        body.addWidget(folder_card)
        self._refresh_save_dir_label()

        # ── Advancement: milestone vs. tracked XP ──────────────────────────
        adv_card = QFrame(); adv_card.setStyleSheet(
            f"QFrame{{background:{SURF};border:1px solid {qa(GOLD,0x33)};border-radius:10px;}}")
        advl = QVBoxLayout(adv_card); advl.setContentsMargins(14,12,14,14); advl.setSpacing(8)
        advl.addWidget(_lbl("ADVANCEMENT", GOLD2, FS_SMALL, bold=True))

        adv_row = QHBoxLayout()
        adv_row.addWidget(_lbl("Leveling:", TEXT2, FS_BODY))
        self._leveling_combo = QComboBox()
        self._leveling_combo.addItem("Milestone (DM decides when you level up)", "milestone")
        self._leveling_combo.addItem("Experience Points (XP)", "xp")
        cur_mode = char.char.get("leveling_mode", "milestone") if char else "milestone"
        idxl = self._leveling_combo.findData(cur_mode)
        if idxl >= 0:
            self._leveling_combo.setCurrentIndex(idxl)
        adv_row.addWidget(self._leveling_combo, 1)
        advl.addLayout(adv_row)
        advl.addWidget(_lbl(
            "XP mode adds an experience tracker to the header and the "
            "Choices tab, and flags your character as ready to level up "
            "once you cross the next threshold — leveling up itself is "
            "still a manual click, same as milestone.", TEXT3, FS_TINY))
        body.addWidget(adv_card)

        # ── Character Rules, Tasha's Cauldron Options, and DM Secrets are
        # three separate cards, split by what kind of toggle each one is:
        # core enforcement rules, Tasha's Cauldron of Everything's "swap
        # something at an ASI level" class options, and purely cosmetic
        # flavor toggles.
        rules_card = QFrame(); rules_card.setStyleSheet(
            f"QFrame{{background:{SURF};border:1px solid {BORDER};border-radius:10px;}}")
        rcl = QVBoxLayout(rules_card); rcl.setContentsMargins(14,12,14,14); rcl.setSpacing(8)
        rcl.addWidget(_lbl("CHARACTER RULES", TEAL2, FS_SMALL, bold=True))

        opt_rules = {}
        if char:
            opt_rules = char.char.setdefault("optional_rules", {
                "feat_prereqs": True, "multiclass_ability_reqs": True,
                "dmg_xge_optional_actions": True,
                "eldritch_versatility": False, "harness_divine_power": False,
                "martial_versatility": False,
                "cantrip_versatility": False, "bardic_versatility": False,
                "sorcerous_versatility": False, "max_hp_per_level": False,
                "immersive_spells": False, "critical_flavor": False,
                "component_restrictions": False,
            })

        self._feat_prereq_cb = QCheckBox("Enforce feat prerequisites (race, ability scores, etc.)")
        self._feat_prereq_cb.setChecked(opt_rules.get("feat_prereqs", True))
        self._feat_prereq_cb.setToolTip(
            "When off, any feat can be picked at level-up regardless of its "
            "listed prerequisite — useful for tables that allow feat flexibility.")
        rcl.addWidget(self._feat_prereq_cb)

        self._multiclass_cb = QCheckBox("Enforce multiclass ability score requirements (13+)")
        self._multiclass_cb.setChecked(opt_rules.get("multiclass_ability_reqs", True))
        self._multiclass_cb.setToolTip(
            "When off, any class can be multiclassed into regardless of ability "
            "scores — useful for tables that don't use this restriction.")
        rcl.addWidget(self._multiclass_cb)

        self._dmg_xge_cb = QCheckBox("Show DMG/XGE optional combat actions (Disarm, Overrun, "
                                      "Tumble, Mark, Healing Surge, etc.)")
        self._dmg_xge_cb.setChecked(opt_rules.get("dmg_xge_optional_actions", True))
        self._dmg_xge_cb.setToolTip(
            "When off, hides these variant rules from the Actions tab entirely — "
            "useful for tables that stick to core PHB rules only.")
        rcl.addWidget(self._dmg_xge_cb)

        self._max_hp_per_level_cb = QCheckBox(
            "Maximum hit points per level — use each class's maximum hit die "
            "value instead of the average/rolled result")
        self._max_hp_per_level_cb.setChecked(opt_rules.get("max_hp_per_level", False))
        self._max_hp_per_level_cb.setToolTip(
            "When on, every level (not just 1st) uses the hit die's maximum "
            "value + CON modifier instead of the PHB average formula "
            "(floor(hd/2)+1 + CON) — e.g. a Barbarian gains 12 + CON at "
            "every level instead of 12 + CON at 1st and 7 + CON afterward. "
            "A common table variant, not an official rule.")
        rcl.addWidget(self._max_hp_per_level_cb)

        self._component_restrictions_cb = QCheckBox(
            "Component Restrictions — Blinded/Gagged/Restrained block casting "
            "spells needing sight/verbal/somatic components")
        self._component_restrictions_cb.setChecked(opt_rules.get("component_restrictions", False))
        self._component_restrictions_cb.setToolTip(
            "When on, a spell can't be cast if an active condition blocks "
            "something it specifically needs: Blinded blocks any non-self-only "
            "spell (can't see a target), Gagged (a homebrew condition, not an "
            "official one) blocks spells with a verbal component, Restrained "
            "blocks spells with a somatic component. Only checked per-spell — "
            "e.g. a self-only spell with no verbal component still works while "
            "Blinded and Gagged. A table-variant interpretation, not RAW.")
        rcl.addWidget(self._component_restrictions_cb)
        body.addWidget(rules_card)

        # ── Tasha's Cauldron of Everything: "swap something at an ASI
        # level" class options, all the same shape, grouped together ──────
        tasha_card = QFrame(); tasha_card.setStyleSheet(
            f"QFrame{{background:{SURF};border:1px solid {BORDER};border-radius:10px;}}")
        tcl = QVBoxLayout(tasha_card); tcl.setContentsMargins(14,12,14,14); tcl.setSpacing(8)
        tcl.addWidget(_lbl("TASHA'S CAULDRON OPTIONS", TEAL2, FS_SMALL, bold=True))

        self._eldritch_versatility_cb = QCheckBox(
            "Eldritch Versatility (Warlock, TCoE) — swap a cantrip/Pact Boon/"
            "Mystic Arcanum at each ASI level")
        self._eldritch_versatility_cb.setChecked(opt_rules.get("eldritch_versatility", False))
        self._eldritch_versatility_cb.setToolTip(
            "When on, adds the option to change your Pact Magic cantrips, Pact "
            "Boon, or Mystic Arcanum spells whenever you'd gain an Ability Score "
            "Improvement — an optional Tasha's Cauldron of Everything rule.")
        tcl.addWidget(self._eldritch_versatility_cb)

        self._harness_divine_power_cb = QCheckBox(
            "Harness Divine Power (TCE) — Cleric/Paladin: bonus action, expend Channel "
            "Divinity to regain a spell slot")
        self._harness_divine_power_cb.setChecked(opt_rules.get("harness_divine_power", False))
        self._harness_divine_power_cb.setToolTip(
            "When on, Cleric (2nd level+) and Paladin (3rd level+) gain this optional "
            "Tasha's Cauldron of Everything class feature: touch your holy symbol as a "
            "bonus action to regain one expended spell slot of level ≤ half your "
            "proficiency bonus (rounded up), a limited number of times per long rest.")
        tcl.addWidget(self._harness_divine_power_cb)

        self._martial_versatility_cb = QCheckBox(
            "Martial Versatility (TCE) — Fighter/Paladin/Ranger: swap a Fighting Style at any "
            "level that grants an Ability Score Improvement")
        self._martial_versatility_cb.setChecked(opt_rules.get("martial_versatility", False))
        self._martial_versatility_cb.setToolTip(
            "When on, Fighter, Paladin, and Ranger characters can replace one Fighting Style "
            "they know with another available to their class, at each level that grants an "
            "Ability Score Improvement — a Tasha's Cauldron of Everything optional rule.")
        tcl.addWidget(self._martial_versatility_cb)

        self._cantrip_versatility_cb = QCheckBox(
            "Cantrip Versatility (TCE) — Cleric/Druid: swap a cantrip at any level that grants "
            "an Ability Score Improvement")
        self._cantrip_versatility_cb.setChecked(opt_rules.get("cantrip_versatility", False))
        self._cantrip_versatility_cb.setToolTip(
            "When on, Cleric and Druid characters can replace one cantrip they know with "
            "another from their class's spell list, at each level that grants an Ability "
            "Score Improvement — a Tasha's Cauldron of Everything optional rule.")
        tcl.addWidget(self._cantrip_versatility_cb)

        self._bardic_versatility_cb = QCheckBox(
            "Bardic Versatility (TCE) — Bard: swap an Expertise skill or a cantrip at any level "
            "that grants an Ability Score Improvement")
        self._bardic_versatility_cb.setChecked(opt_rules.get("bardic_versatility", False))
        self._bardic_versatility_cb.setToolTip(
            "When on, Bard characters can replace one Expertise skill or one cantrip they know, "
            "at each level that grants an Ability Score Improvement — a Tasha's Cauldron of "
            "Everything optional rule.")
        tcl.addWidget(self._bardic_versatility_cb)

        self._sorcerous_versatility_cb = QCheckBox(
            "Sorcerous Versatility (TCE) — Sorcerer: swap a Metamagic option or a cantrip at "
            "any level that grants an Ability Score Improvement")
        self._sorcerous_versatility_cb.setChecked(opt_rules.get("sorcerous_versatility", False))
        self._sorcerous_versatility_cb.setToolTip(
            "When on, Sorcerer characters can replace one Metamagic option or one cantrip they "
            "know, at each level that grants an Ability Score Improvement — a Tasha's Cauldron "
            "of Everything optional rule.")
        tcl.addWidget(self._sorcerous_versatility_cb)
        body.addWidget(tasha_card)

        # ── DM Secrets: purely cosmetic flavor toggles, grouped separately
        # at the bottom since they have no effect on actual gameplay ──────
        secrets_card = QFrame(); secrets_card.setStyleSheet(
            f"QFrame{{background:{SURF};border:1px solid {BORDER};border-radius:10px;}}")
        scl = QVBoxLayout(secrets_card); scl.setContentsMargins(14,12,14,14); scl.setSpacing(8)
        scl.addWidget(_lbl("DM SECRETS", GOLD2, FS_SMALL, bold=True))

        self._immersive_spells_cb = QCheckBox(
            "Immersive Spells — spell names in the list change to reflect what "
            "your character can actually say")
        self._immersive_spells_cb.setChecked(opt_rules.get("immersive_spells", False))
        self._immersive_spells_cb.setToolTip(
            "Purely cosmetic — only the spell list's title text changes, never "
            "the underlying spell, tooltip, or casting. Wild Shaped without "
            "Beast Spells: titles become your beast form's noise, stretched to "
            "roughly the original word's length. Raging: titles collapse to a "
            "shout (\"SMASH!\" for most, a few iconic spells get their own "
            "line). A Paladin with an Oath: titles are prefixed with a short "
            "phrase themed to that Oath.")
        scl.addWidget(self._immersive_spells_cb)

        self._critical_flavor_cb = QCheckBox(
            "Critical Flavor — a random quip at the bottom of the screen when your character dies")
        self._critical_flavor_cb.setChecked(opt_rules.get("critical_flavor", False))
        self._critical_flavor_cb.setToolTip(
            "Purely cosmetic — a small toast under the death screen, picked at random "
            "from a pool of gallows-humor one-liners. No gameplay effect.")
        scl.addWidget(self._critical_flavor_cb)
        body.addWidget(secrets_card)

        body.addStretch()
        btn_row = QHBoxLayout(); btn_row.addStretch()
        close_btn = QPushButton("Done"); close_btn.setFixedHeight(34)
        close_btn.setStyleSheet(_btn("", GOLD, variant="cta", text_color=GOLD2, padding="4px 24px").styleSheet())
        close_btn.clicked.connect(self._on_done)
        btn_row.addWidget(close_btn)
        root.addLayout(btn_row)
        # Open at the content's natural size, but never taller than the screen
        _hint = _body.sizeHint()
        _w, _h = _hint.width() + 60, _hint.height() + 140
        _scr = self.screen().availableGeometry() if self.screen() else None
        if _scr is not None:
            _w, _h = min(_w, int(_scr.width() * 0.9)), min(_h, int(_scr.height() * 0.85))
        self.resize(_w, _h)

    # ── Character folder ──────────────────────────────────────────────
    def _refresh_save_dir_label(self):
        from dnd_app.core.save_load import get_save_dir, default_save_dir
        cur = get_save_dir()
        note = "  (default)" if os.path.abspath(cur) == os.path.abspath(default_save_dir()) else ""
        # zero-width spaces after separators let a long path wrap
        self._save_dir_lbl.setText(cur.replace("/", "/\u200b").replace("\\", "\\\u200b") + note)

    def _apply_save_dir(self, new_dir: str):
        """Switch to new_dir ("" = the default), offering to copy the
        characters saved in the current folder across."""
        from dnd_app.core.save_load import (get_save_dir, default_save_dir, is_writable_dir,
                                            copy_saved_characters, list_saved_characters)
        from dnd_app.core.app_settings import set_custom_save_dir
        old_dir = get_save_dir()
        target = new_dir or default_save_dir()
        if os.path.abspath(target) == os.path.abspath(old_dir):
            return
        if not is_writable_dir(target):
            Tell.warning(self, "Can't use that folder",
                                f"MIMIC can't save files in:\n{target}")
            return
        if list_saved_characters(old_dir):
            ans = Tell.question(
                self, "Copy your characters?",
                f"Copy the characters saved in\n{old_dir}\ninto the new folder too?\n\n"
                "(The originals stay where they are.)")
            if ans == QMessageBox.Yes:
                copy_saved_characters(old_dir, target)
        set_custom_save_dir(new_dir)
        # An open character keeps saving to the folder it came from unless
        # it's moved along with the rest
        sheet = getattr(self.app_window, "_sheet", None)
        cur = getattr(sheet, "_save_path", None) if sheet is not None else None
        if cur and os.path.dirname(os.path.abspath(cur)) == os.path.abspath(old_dir):
            moved = os.path.join(target, os.path.basename(cur))
            if os.path.exists(moved):
                sheet._save_path = moved
        self._refresh_save_dir_label()
        start = getattr(self.app_window, "_start", None)
        if start is not None and hasattr(start, "_rebuild_saved_list"):
            start._rebuild_saved_list()

    def _choose_save_dir(self):
        from dnd_app.core.save_load import get_save_dir
        path = QFileDialog.getExistingDirectory(self, "Choose where characters are saved", get_save_dir())
        if path:
            self._apply_save_dir(path)

    def _reset_save_dir(self):
        self._apply_save_dir("")

    def _open_save_dir(self):
        from PySide6.QtGui import QDesktopServices
        from PySide6.QtCore import QUrl
        from dnd_app.core.save_load import get_save_dir
        QDesktopServices.openUrl(QUrl.fromLocalFile(get_save_dir()))

    def _on_theme_changed(self, name):
        # _set_theme() below is synchronous and, with a character sheet
        # open, rebuilds the whole CharacterSheet (12 mixins, hundreds of
        # widgets) -- on a big character that's a noticeable freeze with
        # zero visual feedback otherwise, since Qt can't repaint anything
        # (including this combo going disabled) until it's back in the
        # event loop. Disable the combo, switch to a wait cursor, and
        # force a repaint via processEvents() *before* starting the heavy
        # work so the user actually sees something happened.
        self._theme_combo.setEnabled(False)
        QApplication.setOverrideCursor(Qt.WaitCursor)
        QApplication.processEvents()
        try:
            self.app_window._set_theme(name)
        finally:
            QApplication.restoreOverrideCursor()
        # This dialog's own background/labels were built once, from
        # whatever theme was active when it opened -- _set_theme()'s
        # rebuild-in-place only covers the sheet/wizard/start menu, none
        # of which is this dialog. Close and let _open_settings()'s loop
        # reopen a fresh one, which picks up the new colors the same way
        # every other themed window already does at its own __init__.
        self._reopen_for_theme = True
        self.close()

    def _on_font_scale_changed(self, scale_text):
        from dnd_app.ui_desktop.style import theme
        theme.set_font_scale(scale_text)
        sheet = getattr(self.app_window, "_sheet", None)
        if sheet:
            sheet.char["ui_font_scale"] = scale_text
            sheet._mark_dirty()
        # Re-run the same rebuild path theme switching uses: it re-applies
        # build_qss() (now reading the new _font_scale) and reconstructs
        # CharacterSheet, whose __init__ calls sync_globals() to pick up
        # the freshly recomputed FS_* values -- without this, the saved
        # scale had nowhere to actually take effect. Same wait-cursor
        # treatment as _on_theme_changed -- this is the same expensive
        # synchronous rebuild.
        self._font_combo.setEnabled(False)
        QApplication.setOverrideCursor(Qt.WaitCursor)
        QApplication.processEvents()
        try:
            self.app_window._set_theme(self.app_window._current_theme_name)
        finally:
            QApplication.restoreOverrideCursor()
        # Same reasoning as _on_theme_changed: this dialog's own text
        # sizes were also fixed at __init__ and won't reflect the new
        # scale without reopening.
        self._reopen_for_theme = True
        self.close()

    def _on_done(self):
        sheet = getattr(self.app_window, "_sheet", None)
        if sheet:
            sheet.char["leveling_mode"] = self._leveling_combo.currentData()
            sheet.char.setdefault("optional_rules", {})
            sheet.char["optional_rules"]["feat_prereqs"] = self._feat_prereq_cb.isChecked()
            sheet.char["optional_rules"]["multiclass_ability_reqs"] = self._multiclass_cb.isChecked()
            sheet.char["optional_rules"]["dmg_xge_optional_actions"] = self._dmg_xge_cb.isChecked()
            sheet.char["optional_rules"]["eldritch_versatility"] = self._eldritch_versatility_cb.isChecked()
            sheet.char["optional_rules"]["harness_divine_power"] = self._harness_divine_power_cb.isChecked()
            sheet.char["optional_rules"]["martial_versatility"] = self._martial_versatility_cb.isChecked()
            sheet.char["optional_rules"]["cantrip_versatility"] = self._cantrip_versatility_cb.isChecked()
            sheet.char["optional_rules"]["bardic_versatility"] = self._bardic_versatility_cb.isChecked()
            sheet.char["optional_rules"]["sorcerous_versatility"] = self._sorcerous_versatility_cb.isChecked()
            sheet.char["optional_rules"]["max_hp_per_level"] = self._max_hp_per_level_cb.isChecked()
            sheet.char["optional_rules"]["component_restrictions"] = self._component_restrictions_cb.isChecked()
            sheet.char["optional_rules"]["immersive_spells"] = self._immersive_spells_cb.isChecked()
            sheet.char["optional_rules"]["critical_flavor"] = self._critical_flavor_cb.isChecked()
            # Saving here alone doesn't recompute char["resources"]
            # (only a full rebuild does), so a newly-toggled optional
            # feature's resource needs this explicit refresh rather
            # than waiting for some unrelated character change to
            # trigger a rebuild later.
            if hasattr(sheet, "ctrl"):
                sheet.ctrl.refresh()
            if hasattr(sheet, "_refresh_action_tabs"):
                sheet._refresh_action_tabs()
            sheet._mark_dirty()
        self.accept()


class CreditsDialog(QDialog):
    """Shows the project README — what the app is, what it covers, and
    its credits — in a scrollable, read-only view."""

    def __init__(self, parent=None):
        super().__init__(parent)
        from dnd_app.ui_desktop.style.theme import sync_globals as _sg; _sg(globals())
        self.setWindowTitle("Credits")
        self.setMinimumSize(640, 560)
        self.setStyleSheet(parent.styleSheet() if parent else "")

        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16); lay.setSpacing(12)

        viewer = QTextBrowser()
        viewer.setOpenExternalLinks(True)
        viewer.setStyleSheet(
            f"QTextBrowser{{background:{SURF};border:1px solid {BORDER};"
            f"border-radius:8px;padding:10px;color:{TEXT};font-size:{FS_BODY}px;}}")
        from dnd_app.core.readme import readme_text
        viewer.setMarkdown(readme_text())
        lay.addWidget(viewer, 1)

        btn_row = QHBoxLayout(); btn_row.addStretch()
        close_btn = QPushButton("Close"); close_btn.setFixedHeight(34)
        close_btn.setStyleSheet(_btn("", GOLD, variant="cta", text_color=GOLD2, padding="4px 24px").styleSheet())
        close_btn.clicked.connect(self.accept)
        btn_row.addWidget(close_btn)
        lay.addLayout(btn_row)


class CharacterCreatorApp(QMainWindow):
    def __init__(self):
        super().__init__()
        # (its icon is the app's: the d20 in the theme's colours, set with
        # each theme -- style/theme.py apply_theme)
        self.setWindowTitle("MIMIC")
        self.setMinimumSize(1200, 800)
        self.resize(1400, 900)
        from dnd_app.ui_desktop.style.theme import apply_theme, THEMES
        from dnd_app.core.app_settings import get_app_theme
        # The app's own remembered theme (Settings changes made with no
        # character open -- Start Menu or mid-wizard -- persist here,
        # separately from any individual character's own char["theme"]).
        # apply_theme() both returns the qss AND updates theme.py's live
        # color globals, which sync_globals() calls elsewhere (StartMenu,
        # CharacterWizard, etc.) read from at construction time -- must
        # run before those widgets are built, not just at Settings-driven
        # switches later.
        _saved_app_theme = get_app_theme()
        if _saved_app_theme not in THEMES:
            _saved_app_theme = "(Dark) Obsidian"
        _initial_qss = apply_theme(_saved_app_theme)
        self.setStyleSheet(_initial_qss)
        # Also set at the QApplication level -- see _set_theme()'s comment
        # for why a single widget's setStyleSheet() isn't enough to theme
        # QToolTip everywhere (this is the initial app-launch styling,
        # before any theme switch has happened, so it needs the same fix).
        _app = QApplication.instance()
        if _app is not None:
            _app.setStyleSheet(_initial_qss)
        self._current_theme_name = _saved_app_theme

        self._stack = QStackedWidget()
        self.setCentralWidget(self._stack)
        self._wizard = None
        self._sheet  = None
        self._dice_roller = None
        self._bestiary = None

        # Characters used to be saved in the hidden ~/.dnd_characters
        # folder (copied across once, originals kept), then in
        # Documents/MIMIC Characters; they now live in Documents/MIMIC/
        # Characters (or the folder picked in Settings), the DM screens in
        # Documents/MIMIC/Maps. The old folders are moved whenever they're found.
        from dnd_app.core.save_load import migrate_saves_once, update_folders, LEGACY_SAVE_DIR
        moved = update_folders()
        migrate_saves_once(LEGACY_SAVE_DIR, "migrated_legacy_saves")
        if moved["moved"] or moved["older"]:
            QTimer.singleShot(600, lambda m=moved: self._tell_moved(m))

        self._start = StartMenu(self)
        self._start.new_char.connect(self._go_wizard)
        self._start.load_char.connect(self._go_sheet_from_path)
        self._start.import_pdf.connect(self._import_pdf_dialog)
        self._start.dm_screen.connect(self._open_dm_screen)
        self._stack.addWidget(self._start)

        self._build_menu()

        # Easter egg: typing "cheese" anywhere in the app pops a tiny
        # cheese icon in the corner for a few seconds -- no purpose,
        # just for fun. An application-wide event filter is the only
        # way to catch it regardless of which widget currently has
        # focus (a text field, a spell search box, the sheet itself).
        #
        # It watches the focused window only (every keypress reaches that
        # QWindow first) rather than the whole app: an app-wide filter in
        # Python runs for every event of every widget -- hundreds of
        # thousands while a sheet is built -- and slowed everything down.
        self._cheese_buffer = ""
        app = QApplication.instance()
        if app is not None:
            app.focusWindowChanged.connect(self._watch_window)
            from dnd_app.ui_desktop.diagnostics import LOG_WINDOW_SHOWS
            if LOG_WINDOW_SHOWS:          # (the opt-in trace needs every window)
                app.installEventFilter(self)

    def _watch_window(self, w):
        if w is not None:
            w.removeEventFilter(self)    # (never twice)
            w.installEventFilter(self)

    def eventFilter(self, obj, event):
        t = event.type()
        if t == QEvent.KeyPress and isinstance(obj, QWindow) and not event.isAutoRepeat():
            # One physical keypress reaches this app-wide filter several
            # times: once for the top-level QWindow, again for the focused
            # widget, and once more for each parent it propagates to when a
            # widget ignores it -- so "cheese" arrived as "cchheeeessee" and
            # only matched by luck. Every real keypress is delivered to its
            # QWindow exactly once before any widget sees it, so count it
            # there only (same rule as ui_android's EasterEggBridge).
            text = event.text()
            if text:
                self._cheese_buffer = (self._cheese_buffer + text.lower())[-6:]
                if self._cheese_buffer == "cheese":
                    self._show_cheese_easter_egg()
                    self._cheese_buffer = ""
        # Opt-in trace, off by default -- see dnd_app/ui_desktop/diagnostics.py.
        if t == QEvent.Show:
            from dnd_app.ui_desktop.diagnostics import log_window_show
            log_window_show(obj, event)
        return super().eventFilter(obj, event)

    def _show_cheese_easter_egg(self):
        if not hasattr(self, "_cheese_lbl"):
            self._cheese_lbl = QLabel(self)
            self._cheese_lbl.setPixmap(_icons.cheese_pixmap(3))
            self._cheese_lbl.setStyleSheet("background:transparent;border:none;")
            self._cheese_lbl.setAttribute(Qt.WA_TransparentForMouseEvents)
            self._cheese_timer = QTimer(self)
            self._cheese_timer.setSingleShot(True)
            self._cheese_timer.timeout.connect(self._cheese_lbl.hide)
        self._cheese_lbl.adjustSize()
        self._cheese_lbl.move(self.width() - self._cheese_lbl.width() - 18, 46)
        self._cheese_lbl.raise_()
        self._cheese_lbl.show()
        self._cheese_timer.start(5000)

    _GOLDEN_MENU_QSS = (
        "QMenuBar{background:#3a2e05;color:#f5cc50;}"
        "QMenuBar::item{background:transparent;color:#f5cc50;padding:4px 10px;}"
        "QMenuBar::item:selected{background:#f5cc50;color:#3a2e05;}"
        "QMenu{background:#3a2e05;color:#f5cc50;border:2px solid #f5cc50;}"
        "QMenu::item{padding:6px 20px;}"
        "QMenu::item:selected{background:#f5cc50;color:#3a2e05;}"
    )

    def _apply_name_easter_egg(self, char):
        """If the loaded character is named after this app's creator,
        the menu bar goes gold -- regardless of the active theme. A
        widget's own setStyleSheet() takes precedence over the window's,
        so this override survives later theme switches without needing
        to be re-applied from _set_theme()."""
        name = (char.get("name") or "").strip().lower()
        self._golden_menu = name == "ethan o'brien"
        self.menuBar().setStyleSheet(self._GOLDEN_MENU_QSS if self._golden_menu else "")

    def _set_health_bar(self, cur=None, mx=0, tmp=0, beast=False):
        """While a character sheet is open the menu bar is its health bar:
        it fills from the left with current HP -- green, amber below half,
        red below a quarter, purple for a beast form's own -- then temp HP
        in teal. (The numbers are on the sheet, and on hover here.)
        cur=None puts it back to a plain menu bar (the start menu, the
        wizard)."""
        from dnd_app.ui_desktop.style import theme as T
        from dnd_app.core.app_settings import get_menu_health_bar
        mb = self.menuBar()
        golden = getattr(self, "_golden_menu", False)
        plain = self._GOLDEN_MENU_QSS if golden else ""
        self._last_health = (cur, mx, tmp, beast)   # (for the Settings toggle)
        sheet = getattr(self, "_sheet", None)
        name_ink = "#f5cc50" if golden else T.GOLD2
        if cur is None or mx <= 0 or not get_menu_health_bar():
            if mb.styleSheet() != plain:
                mb.setStyleSheet(plain)
            mb.setToolTip("")
            if sheet is not None and cur is not None:
                sheet.set_name_color(T.readable(name_ink, "#3a2e05" if golden else T.SURF))
            return
        cur, tmp = max(0, cur), max(0, tmp)
        whole = max(mx, cur + tmp)          # (temp HP can run past the max)
        f_cur, f_tmp = cur / whole, tmp / whole
        pct = cur * 100 / mx
        col = T.PURPLE if beast else (T.GREEN if pct > 50 else T.AMBER if pct > 25 else T.CRIMSON)
        base = "#3a2e05" if golden else T.SURF
        fill, tfill = T.tint(base, col, 0x66), T.tint(base, T.TEAL, 0x66)
        # the menu's words stay readable (4.5:1) over the fill and the rest
        ink = T.readable("#f5cc50" if golden else T.TEXT, base, fill, tfill)
        stops, pos = [], 0.0
        for colour, width in ((fill, f_cur), (tfill, f_tmp), (base, 1.0 - f_cur - f_tmp)):
            if width <= 0.0005:
                continue
            start = pos if not stops else min(1.0, pos + 0.0005)   # (a hard edge)
            pos = min(1.0, pos + width)
            stops += [f"stop:{start:.4f} {colour}", f"stop:{max(start, pos):.4f} {colour}"]
        qss = plain + (
            f"QMenuBar{{background:qlineargradient(x1:0,y1:0,x2:1,y2:0,{','.join(stops)});"
            f"color:{ink};}}"
            f"QMenuBar::item{{color:{ink};}}")
        if mb.styleSheet() != qss:   # (every refresh sends it; a new sheet re-polishes the bar)
            mb.setStyleSheet(qss)
        mb.setToolTip(f"Health{' (beast form)' if beast else ''}: {cur} of {mx} HP"
                      + (f", +{tmp} temp" if tmp else ""))
        if sheet is not None:   # the name, at the bar's right, reads on it too
            sheet.set_name_color(T.readable(name_ink, base, fill, tfill))

    def _drop(self, w):
        """A sheet, wizard or start menu that's being replaced, gone now
        rather than at the next turn of the event loop (deleteLater): a new
        theme applied while it's still alive restyles every one of its
        thousands of widgets first, which took many seconds. Safe because
        none of its own code is running at the time -- the sheet's Back and
        Refresh reach here queued (see _show_sheet, _force_full_refresh)."""
        if w is None:
            return
        import shiboken6
        self._stack.removeWidget(w)
        w.hide()
        if shiboken6.isValid(w):
            shiboken6.delete(w)

    def _set_menu_corner(self, widget):
        """The menu bar's right-hand corner: the open character's name (an
        editable field the sheet owns), or nothing. The bar takes the
        widget over, so the last one is deleted here -- it goes with its
        sheet."""
        mb = self.menuBar()
        old = mb.cornerWidget(Qt.TopRightCorner)
        if old is not None and old is not widget:
            old.hide(); old.setParent(None); old.deleteLater()
        mb.setCornerWidget(widget, Qt.TopRightCorner)
        if widget is not None:
            widget.show()

    def _build_menu(self):
        mb = self.menuBar()
        fm = mb.addMenu("&File")
        a = QAction("New Character", self); a.setShortcut("Ctrl+N"); a.triggered.connect(self._go_wizard); fm.addAction(a)
        a = QAction("Open…", self);         a.setShortcut("Ctrl+O"); a.triggered.connect(self._load_dialog); fm.addAction(a)
        a = QAction("Import from PDF Sheet…", self); a.triggered.connect(self._import_pdf_dialog); fm.addAction(a)
        self._recent_menu = fm.addMenu("Open Recent"); self._rebuild_recent_menu()
        a = QAction("Save", self);           a.setShortcut("Ctrl+S"); a.triggered.connect(self._save); fm.addAction(a)
        a = QAction("Export…", self);        a.setShortcut("Ctrl+E"); a.triggered.connect(self._export_dialog); fm.addAction(a)
        a = QAction("Duplicate Character", self); a.setShortcut("Ctrl+Shift+D"); a.triggered.connect(self._duplicate_character); fm.addAction(a)
        fm.addSeparator()
        a = QAction("Quit", self);           a.setShortcut("Ctrl+Q"); a.triggered.connect(self.close); fm.addAction(a)

        # No Tools menu: the Dice Roller has its d20 beside Refresh, Rest its
        # button, the Bestiary the Creatures tab. Their keys still work (the
        # window's own actions), and Reference lists them (SHORTCUTS).
        for keys, slot in (("Ctrl+D", self._open_dice_roller), ("Ctrl+B", lambda: self._open_bestiary()),
                           ("Ctrl+Shift+B", self._open_creatures), ("Ctrl+K", self._open_search)):
            a = QAction(self); a.setShortcut(keys); a.triggered.connect(slot); self.addAction(a)

        # Settings/Credits are single actions, not menus with one item
        # inside them -- addAction() straight onto the menu bar makes
        # each a direct single-click, no dropdown to open first.
        a = QAction("Settings…", self); a.setShortcut("Ctrl+,"); a.triggered.connect(self._open_settings); mb.addAction(a)
        a = QAction("Reference", self); a.triggered.connect(self._open_reference); mb.addAction(a)
        a = QAction("Credits", self); a.triggered.connect(self._open_credits); mb.addAction(a)

    def _open_settings(self):
        # SettingsDialog's own background/labels are built once, at
        # __init__, from whatever theme was active at that moment --
        # _set_theme() (fired live as soon as the Theme combo inside this
        # very dialog changes) rebuilds the sheet/wizard/start menu in
        # place, but has no way to restyle a dialog it doesn't own the
        # reference to. Rather than hand-restyle every already-built
        # child widget in place, SettingsDialog closes itself and sets
        # _reopen_for_theme when its own theme combo changes -- this
        # loop just builds a fresh one (picking up the new colors from
        # scratch, same as every other rebuild-on-theme-switch spot)
        # until the user actually dismisses it normally.
        from dnd_app.ui_desktop.pages.main_window import SettingsDialog
        while True:
            dlg = SettingsDialog(self, self)
            dlg.exec()
            if not getattr(dlg, "_reopen_for_theme", False):
                break

    def _open_reference(self):
        """Reference (beside Settings): what the book codes mean, and the
        keyboard shortcuts."""
        from PySide6.QtWidgets import QDialog, QVBoxLayout, QLabel, QTableWidget, QTableWidgetItem, \
            QHeaderView, QDialogButtonBox, QAbstractItemView, QTabWidget, QWidget
        from PySide6.QtGui import QKeySequence
        from dnd_app.data.books import book_rows
        dlg = QDialog(self); dlg.setWindowTitle("Reference"); dlg.setObjectName("referenceDialog")
        dlg.resize(540, 600)
        lay = QVBoxLayout(dlg)
        tabs = QTabWidget(); tabs.setObjectName("referenceTabs")

        def table(name, intro, heads, rows):
            page = QWidget(); pl = QVBoxLayout(page); pl.setContentsMargins(8, 10, 8, 8)
            lbl = QLabel(intro); lbl.setWordWrap(True); pl.addWidget(lbl)
            t = QTableWidget(len(rows), 2); t.setObjectName(name)
            t.setHorizontalHeaderLabels(heads)
            t.verticalHeader().setVisible(False)
            t.setEditTriggers(QAbstractItemView.NoEditTriggers)
            t.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
            t.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
            for i, (a_, b_) in enumerate(rows):
                t.setItem(i, 0, QTableWidgetItem(a_)); t.setItem(i, 1, QTableWidgetItem(b_))
            pl.addWidget(t, 1)
            return page

        tabs.addTab(table("referenceTable", "The book codes beside spells, feats, magic items and creatures, "
                          "and the book each one means.", ["Code", "Book"], book_rows()), "Book codes")
        # (the keys as this computer writes them: ⌘ on a Mac)
        native = lambda k: QKeySequence(k).toString(QKeySequence.NativeText) if "…" not in k else k
        tabs.addTab(table("shortcutsTable", "What the keyboard does on desktop.", ["Keys", "Does"],
                          [(native(k), d) for k, d in SHORTCUTS]), "Shortcuts")
        lay.addWidget(tabs, 1)
        bb = QDialogButtonBox(QDialogButtonBox.Close); bb.rejected.connect(dlg.reject); lay.addWidget(bb)
        dlg.exec()

    def _open_credits(self):
        from dnd_app.ui_desktop.pages.main_window import CreditsDialog
        dlg = CreditsDialog(self)
        dlg.exec()

    def _set_theme(self, name):
        from dnd_app.ui_desktop.style.theme import apply_theme
        self._switching_theme = True
        try:
            # What's rebuilt below goes first, so the new theme isn't
            # applied to it on its way out (see _drop). (Which one was
            # showing is noted before any goes.)
            was_current_start = (self._stack.currentWidget() is self._start)
            sheet_state = None
            if self._sheet:
                sh = self._sheet
                sheet_state = (sh.char, sh._save_path, bool(sh._dirty), sh._tabs.currentIndex())
                self._set_menu_corner(None)
                self._drop(sh); self._sheet = None
            wizard_state = None
            if self._wizard:
                wizard_state = (self._stack.currentWidget() is self._wizard,
                                self._wizard.state, self._wizard._step)
                self._drop(self._wizard); self._wizard = None
            self._drop(self._start); self._start = None
            qss = apply_theme(name)
            self.setStyleSheet(qss)
            # QToolTip (and a few other selectors) don't reliably cascade
            # from a single widget's setStyleSheet() down to tooltips
            # shown by unrelated descendants -- Qt only guarantees that
            # for a stylesheet set at the QApplication level. Without
            # this, a tooltip triggered anywhere outside whichever widget
            # actually got setStyleSheet() falls back to the OS's native
            # tooltip look regardless of the app's active theme.
            app = QApplication.instance()
            if app is not None:
                app.setStyleSheet(qss)
            self._current_theme_name = name
            if sheet_state:
                char, save_path, dirty, cur_tab = sheet_state
                # (what's unsaved stays unsaved on the rebuilt sheet, and a
                # new theme is itself a change to this character)
                unsaved = dirty or char.get("theme") != name
                char["theme"] = name
                # This rebuilds the SAME character (just re-themed), not
                # a different one being loaded -- must carry over its
                # existing _save_path, or the freshly-constructed sheet
                # would fall back to a name-derived path on its next
                # Save, discarding the file identity it already had.
                self._show_sheet(char, save_path=save_path)
                if self._sheet:
                    self._sheet._tabs.setCurrentIndex(cur_tab)
                    if unsaved:
                        self._sheet._mark_dirty()
                        self._sheet._update_title()
            else:
                # No character open (Start Menu, or mid-wizard before one
                # exists to attach a theme to) -- this choice becomes the
                # app's own remembered default instead, so it's what the
                # menu goes back to once a themed character is closed
                # again, per app_settings.py's module docstring.
                from dnd_app.core.app_settings import set_app_theme
                set_app_theme(name)

            # CharacterWizard has the exact same never-rebuilt-on-theme-
            # switch gap StartMenu/CharacterSheet had -- Settings is
            # reachable mid-wizard too, and its own sync_globals() call
            # only ever runs once, at construction. Rebuilt in place,
            # preserving in-progress selections (self.char) and which
            # step the player was on, same pattern as the sheet above.
            if wizard_state:
                was_current_wizard, old_state, old_step = wizard_state
                self._wizard = CharacterWizard(self)
                self._wizard.done.connect(self._show_new_sheet)
                self._stack.addWidget(self._wizard)
                self._wizard.restore(old_state, old_step)
                if was_current_wizard:
                    self._stack.setCurrentWidget(self._wizard)

            # StartMenu is built once at app startup, so a theme switch
            # (Settings is reachable from the menu bar regardless of
            # which screen is showing) needs it explicitly rebuilt in
            # place, restoring which stack widget was current if
            # StartMenu itself was showing.
            self._start = StartMenu(self)
            self._start.new_char.connect(self._go_wizard)
            self._start.load_char.connect(self._go_sheet_from_path)
            self._start.import_pdf.connect(self._import_pdf_dialog)
            self._start.dm_screen.connect(self._open_dm_screen)
            self._stack.insertWidget(0, self._start)
            if was_current_start:
                self._stack.setCurrentWidget(self._start)

            # The Dice Roller is the one persistent, non-modal window
            # that can genuinely outlive a theme switch (it isn't inside
            # self._stack, and isn't rebuilt/closed by anything else
            # here) -- rebuilt in place, preserving its screen position
            # and only re-shown if it was actually visible.
            self._restyle_dice_roller()
        finally:
            self._switching_theme = False

    def _restyle_dice_roller(self):
        """The Dice Roller in the theme now on: built again in its place,
        shown again only if it was showing. (Its colours are set when it's
        made, so a theme change -- from Settings, or a character opened
        with its own theme, or the menu's -- needs a new one.)"""
        if not self._dice_roller:
            return
        from dnd_app.ui_desktop.dialogs.dice_roller import DiceRollerPanel
        was_visible = self._dice_roller.isVisible()
        pos = self._dice_roller.pos()
        dice_char = self._dice_roller.char
        self._dice_roller.hide()
        self._dice_roller.deleteLater()
        self._dice_roller = DiceRollerPanel(dice_char, parent=self)
        self._dice_roller.move(pos)
        if was_visible:
            self._dice_roller.show()

    def _ok_to_leave_sheet(self) -> bool:
        """Before the open character is closed or replaced (another one
        opened, a new one started, the window closed): its unsaved changes
        are asked about -- Save, Discard or Cancel. True if it's fine to go
        on; with no character open there's nothing to ask."""
        return self._sheet is None or self._sheet.confirm_leave()

    def closeEvent(self, event):
        """Closing the window (its X, File > Quit, Ctrl+Q) with unsaved
        changes asks first, the same as going back to the menu does."""
        if not self._ok_to_leave_sheet():
            event.ignore()
            return
        super().closeEvent(event)

    def _go_wizard(self):
        if not self._ok_to_leave_sheet():
            return
        if self._sheet:
            # (the open character is closed, as going back to the menu
            # closes it: left behind the wizard it would still answer to
            # Save, Export and Rest in the menus)
            if self._dice_roller:
                self._dice_roller.set_char(new_character())
            self._stack.removeWidget(self._sheet); self._sheet.deleteLater()
            self._sheet = None
        self.setWindowTitle("MIMIC")
        self._set_health_bar(None)   # (no character's HP to show)
        self._set_menu_corner(None)
        if self._wizard:
            self._stack.removeWidget(self._wizard); self._wizard.deleteLater()
        self._wizard = CharacterWizard(self)
        self._wizard.done.connect(self._show_new_sheet)
        self._stack.addWidget(self._wizard)
        self._stack.setCurrentWidget(self._wizard)

    def _go_sheet_from_path(self, path: str):
        if not self._ok_to_leave_sheet():
            return
        if path.lower().endswith(".pdf"):
            self._import_pdf(path)
            return
        try:
            char = load_character(path)
        except Exception as e:
            Tell.warning(self, "Load Error", str(e))
            return
        # Changes from a session that ended without a save or a discard (a
        # crash, the power going): offered back, once. Restored, they're
        # unsaved changes again -- Save keeps them.
        from dnd_app.core.save_load import pending_backup, discard_backup
        backup = pending_backup(path)
        restored = False
        if backup:
            name = (char.get("name") or "").strip() or "This character"
            when = f" from {backup['when']}" if backup["when"] else ""
            ans = Tell.question(
                self, "Unsaved Changes Found",
                f"{name} has changes{when} that were never saved.\n\nRestore them?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
            if ans == QMessageBox.Yes:
                char, restored = backup["char"], True
            else:
                discard_backup(path)
        self._show_sheet(char, save_path=path)
        if restored and self._sheet is not None:
            self._sheet._mark_dirty()
            self._sheet._update_title()

    def _import_pdf_dialog(self):
        """What a PDF import can and can't do first, then the file picker."""
        from dnd_app.core.pdf_sheet import PDF_IMPORT_INTRO, PDF_IMPORT_LIMITS
        if not Tell.choose(self, "Import from a PDF Character Sheet",
                           PDF_IMPORT_INTRO + "\n\nGood to know:\n"
                           + "\n".join(f"• {l}" for l in PDF_IMPORT_LIMITS), "Choose PDF…"):
            return
        path, _ = QFileDialog.getOpenFileName(self, "Import a 5e Character Sheet (PDF)", "",
                                              "PDF character sheets (*.pdf)")
        if path:
            self._import_pdf(path)

    def _import_pdf(self, path: str):
        """A filled-in official 5e character sheet PDF -> a new character
        (see core/pdf_sheet.py), saved straight away like a new one."""
        from dnd_app.core.pdf_sheet import import_character_pdf, SheetImportError
        from dnd_app.core.save_load import name_in_use, unique_character_name
        try:
            char, notes = import_character_pdf(path)
        except SheetImportError as e:
            Tell.warning(self, "Import from PDF", str(e)); return
        except Exception as e:
            Tell.warning(self, "Import from PDF", f"Couldn't import that sheet: {e}"); return
        if not char.get("name"):
            char["name"] = os.path.splitext(os.path.basename(path))[0]
        if name_in_use(char["name"]):
            char["name"] = unique_character_name(char["name"])
        # (it opens in place of the character that's open: its unsaved
        # changes first)
        if not self._ok_to_leave_sheet():
            return
        self._show_sheet(char)
        if self._sheet is not None:
            self._sheet._auto_save()
        msg = f"Imported {char['name']} from the character sheet."
        if notes:
            msg += "\n\nWorth checking:\n" + "\n".join(f"\u2022 {n}" for n in notes)
            msg += "\n\n(These are also on the \u201cImported from PDF\u201d notes page.)"
        Tell.information(self, "Import from PDF", msg)

    def _show_new_sheet(self, char: dict):
        """The wizard's finish: show the new character's sheet and save
        it straight away, so a fresh character is never only in memory."""
        self._show_sheet(char)
        if self._sheet is not None:
            self._sheet._auto_save()

    def _show_sheet(self, char: dict, save_path: str = None):
        from dnd_app.ui_desktop.style import theme
        theme.set_font_scale(char.get("ui_font_scale", "Medium (default)"))
        self._apply_name_easter_egg(char)
        # Apply this character's own theme (if it has a valid one and it
        # differs from what's currently active) BEFORE building its
        # sheet, not after. Building it after meant constructing a full
        # CharacterSheet with the wrong colors active, immediately
        # discarding it, and building a second one correctly once the
        # right theme was applied -- besides being wasteful, that first,
        # thrown-away construction still runs every bit of _load()'s own
        # logic (LevelUpPanel/ChoiceWidget construction, death-screen
        # state check, etc), which is a very plausible source of a
        # stray dialog flashing and immediately closing again when that
        # first sheet gets torn down moments later.
        # (the old sheet goes before a new theme is applied: see _drop)
        if self._sheet:
            self._set_menu_corner(None)
            self._drop(self._sheet); self._sheet = None
        saved_theme = char.get("theme")
        if saved_theme in THEMES:
            if (saved_theme != self._current_theme_name
                    and not getattr(self, "_switching_theme", False)):
                qss = theme.apply_theme(saved_theme)
                self.setStyleSheet(qss)
                # Same QApplication-level QToolTip fix as _set_theme() --
                # a per-widget setStyleSheet() doesn't reliably theme
                # tooltips shown by unrelated descendants.
                app = QApplication.instance()
                if app is not None:
                    app.setStyleSheet(qss)
                self._current_theme_name = saved_theme
                self._restyle_dice_roller()
        else:
            # New characters (and old saves from before "theme" existed)
            # have no theme of their own recorded yet -- stamp the
            # currently-active one so this character remembers it from
            # here on, not only after an explicit Settings change.
            char["theme"] = self._current_theme_name
        self._stack.setUpdatesEnabled(False)
        try:
            # Explicit parent (self, not the default None) matters here:
            # CharacterSheet.__init__ runs a lot of work -- every tab's
            # _build_tab_* -- before this line's addWidget() reparents it
            # into self._stack a moment later. A parentless QWidget is a
            # genuine independent top-level window as far as Qt/the OS
            # window manager is concerned for that whole window, full
            # min/max/close chrome included, even though nothing here
            # ever calls .show() on it -- an unparented sheet would flash
            # open and shut as a real window during construction.
            # StartMenu()/CharacterWizard() construction sites need the
            # same explicit parent, for the same reason.
            self._sheet = CharacterSheet(char, self, save_path=save_path)
            # (queued: the menu replaces the sheet, which mustn't happen
            # while its own button's code is still running)
            self._sheet.back_to_menu.connect(self._sheet_back_to_menu, Qt.QueuedConnection)
            # the menu bar has this sheet's name on it, and is its health
            # bar from here on
            self._set_menu_corner(self._sheet._name_box)
            self._sheet.health_changed.connect(self._set_health_bar)
            self._sheet._update_hp_bar()
            # an open Dice Roller follows the character: its history is theirs
            if self._dice_roller:
                self._dice_roller.set_char(char)
            self._stack.addWidget(self._sheet)
            self._stack.setCurrentWidget(self._sheet)
            self._sheet._update_title()      # the window is this character's now
        except Exception:
            # Safety net: surface the real failure to the player and log
            # it, instead of letting sheet construction fail silently.
            # (The menu bar loses the old sheet's name and health bar: that
            # sheet is gone.)
            self._sheet = None
            self._set_menu_corner(None)
            self._set_health_bar(None)
            import traceback
            from dnd_app.ui_desktop.shared import write_diagnostic_log
            tb = traceback.format_exc()
            log_path = write_diagnostic_log("mimic_crash_log.txt", tb)
            dlg = QMessageBox(self)
            dlg.setIcon(QMessageBox.Critical)
            dlg.setWindowTitle("Character Sheet Failed to Build")
            dlg.setText("Something went wrong building the character sheet. The details below "
                        + (f"(also saved to {log_path}) " if log_path else "")
                        + "will help fix this.")
            dlg.setDetailedText(tb)
            dlg.exec()
            return
        finally:
            self._stack.setUpdatesEnabled(True)

    def _rebuild_sheet(self):
        """Refresh: the open character on a freshly built sheet. It keeps
        the file it saves to, what's still unsaved and the tab that was
        showing. (Rebuilt without them, the next Save was refused as a name
        already in use -- its own -- and leaving no longer asked about the
        changes.)"""
        sh = self._sheet
        if sh is None:
            return
        char, save_path, unsaved, cur_tab = sh.char, sh._save_path, sh._dirty, sh._tabs.currentIndex()
        self._show_sheet(char, save_path=save_path)
        if self._sheet:
            self._sheet._tabs.setCurrentIndex(cur_tab)
            if unsaved:
                self._sheet._mark_dirty()
                self._sheet._update_title()
            self._sheet._toast("Refreshed")

    def _sheet_back_to_menu(self):
        if self._sheet and not self._sheet.confirm_leave():
            return
        self._go_menu()

    def _go_menu(self):
        if self._dice_roller:          # no character: the Dice Roller's rolls are its own
            self._dice_roller.set_char(new_character())
        # Dispose of the open character the same way _show_sheet() does
        # when swapping to a different one -- previously left dangling
        # (still a live self._sheet reference, just not the current
        # stack widget), which meant Save/Export/Rest menu actions would
        # silently keep operating on it even after "back to menu", and
        # _set_theme() below would misattribute a menu-time theme change
        # to it instead of saving it as the app's own default.
        self._set_menu_corner(None)
        if self._sheet:
            self._drop(self._sheet); self._sheet = None
        self.setWindowTitle("MIMIC")
        self._set_health_bar(None)   # a plain menu bar again
        self._drop(self._start); self._start = None
        # Revert away from that character's theme to the app's own
        # remembered default (Settings changes made with no character
        # open) -- same "only if it actually differs" guard _show_sheet()
        # uses, and must happen before StartMenu(self) below so its own
        # sync_globals() call picks up the right colors.
        from dnd_app.ui_desktop.style.theme import apply_theme, THEMES
        from dnd_app.core.app_settings import get_app_theme
        saved_theme = get_app_theme()
        if saved_theme not in THEMES:
            saved_theme = "(Dark) Obsidian"
        if saved_theme != self._current_theme_name:
            qss = apply_theme(saved_theme)
            self.setStyleSheet(qss)
            app = QApplication.instance()
            if app is not None:
                app.setStyleSheet(qss)
            self._current_theme_name = saved_theme
            self._restyle_dice_roller()
        self._start = StartMenu(self)
        self._start.new_char.connect(self._go_wizard)
        self._start.load_char.connect(self._go_sheet_from_path)
        self._start.import_pdf.connect(self._import_pdf_dialog)
        self._start.dm_screen.connect(self._open_dm_screen)
        self._stack.insertWidget(0, self._start)
        self._stack.setCurrentIndex(0)

    def _load_dialog(self):
        from dnd_app.core.save_load import get_save_dir
        path, _ = QFileDialog.getOpenFileName(self, "Open Character",
                      get_save_dir(), "Characters (*.json *.pdf);;JSON files (*.json);;"
                      "5e character sheets (*.pdf)")
        if path: self._go_sheet_from_path(path)

    def _save(self):
        if self._sheet:
            self._sheet._collect()
            self._sheet._save()

    def _export_dialog(self):
        if self._sheet: self._sheet._export_dialog()

    def _short_rest(self):
        if self._sheet: self._sheet._short_rest()

    def _long_rest(self):
        if self._sheet: self._sheet._long_rest()

    def _rebuild_recent_menu(self):
        self._recent_menu.clear()
        from dnd_app.ui_desktop.pages.main_window import _load_recent
        recent = _load_recent()
        if not recent:
            a = self._recent_menu.addAction("(no recent characters)"); a.setEnabled(False)
        else:
            for path in recent:
                name = os.path.splitext(os.path.basename(path))[0].replace("_"," ").title()
                act = self._recent_menu.addAction(_icons.icon("file"), name)
                act.triggered.connect(lambda checked=False, p=path: self._go_sheet_from_path(p))
            self._recent_menu.addSeparator()
            self._recent_menu.addAction("Clear Recent").triggered.connect(self._clear_recent)

    def _clear_recent(self):
        try:
            import json
            open(_RECENT_FILE,"w").write("[]")
        except Exception: pass
        self._rebuild_recent_menu()

    def _duplicate_character(self):
        if not self._sheet: return
        # (the copy opens in place of this one: its unsaved changes first)
        if not self._ok_to_leave_sheet(): return
        import copy, time
        from dnd_app.core.save_load import save_character, character_filename
        from dnd_app.ui_desktop.pages.main_window import _save_recent
        dup = copy.deepcopy(self._sheet.char)
        from dnd_app.core.save_load import unique_character_name
        # "(Copy 2)" etc. -- a second copy used to overwrite the first
        dup["name"] = unique_character_name(dup.get("name","Character") + " (Copy)")
        dup["_id"] = f"char_{int(time.time())}"
        path = character_filename(dup)
        save_character(dup, path)
        self._show_sheet(dup, save_path=path)
        _save_recent(path)
        if hasattr(self,"_recent_menu"): self._rebuild_recent_menu()
        self.statusBar().showMessage(f"Duplicated → {dup['name']}", 3000)

    def _open_dice_roller(self):
        from dnd_app.ui_desktop.dialogs.dice_roller import DiceRollerPanel
        char = self._sheet.char if self._sheet else new_character()
        if self._dice_roller:
            self._dice_roller.char = char
            # "Roll with Bonus" caches skill/save/ability bonuses at
            # construction time and never refreshed them again -- a
            # level-up or ability score change while the roller sat open
            # (or just in the background) left it showing stale numbers
            # until the whole panel was recreated. Re-deriving them here,
            # every time the roller is (re)opened or brought to front,
            # covers that without needing a live subscription that would
            # also have to survive the sheet being rebuilt from scratch.
            self._dice_roller.refresh_bonuses()
        if not self._dice_roller:
            self._dice_roller = DiceRollerPanel(char, parent=self)
        if self._dice_roller.isHidden():
            geo = self.geometry()
            self._dice_roller.move(geo.right()-400, geo.top()+80)
            self._dice_roller.show()
        else:
            self._dice_roller.raise_(); self._dice_roller.activateWindow()

    def _open_search(self):
        """Ctrl+K: search everywhere on the open sheet (ui_desktop/search_palette.py)."""
        sheet = getattr(self, "_sheet", None)
        if sheet is not None and self._stack.currentWidget() is sheet:
            from dnd_app.ui_desktop.search_palette import open_search
            open_search(sheet)

    def _open_creatures(self):
        """Ctrl+Shift+B: the open sheet's Creatures tab."""
        sheet = getattr(self, "_sheet", None)
        if sheet is not None and self._stack.currentWidget() is sheet:
            sheet._tabs.setCurrentWidget(sheet._creatures_tab_page)

    def _tell_moved(self, moved):
        """Once, after the folders from before 8.0 were moved: where things are now."""
        import os
        msg = (f"Your characters are now in\n{moved['characters']}")
        if moved.get("maps"):
            msg += f"\n\nand your DM screens' maps and notes in\n{moved['maps']}"
        if moved.get("left"):
            msg += ("\n\nSome files couldn't be moved (open in another program?) and are still in\n"
                    + "\n".join(moved["left"]) + "\nMIMIC tries again the next time it starts.")
        else:
            msg += "\n\nThe old \"MIMIC Characters\" folder has been emptied and removed."
        if moved["older"]:
            n = len(moved["older"])
            msg += (f"\n\n{n} file{'s were' if n != 1 else ' was'} in both places and different: the newer "
                    f"is in use, the other kept in an \"Older copies\" folder in case you want it:\n"
                    + "\n".join(sorted({os.path.dirname(f) for f in moved["older"]})))
        Tell.information(self, "Your files have moved", msg)

    def _open_dm_screen(self, campaign: str):
        """A campaign's DM screen (ui_desktop/dm_screen.py): one window per
        campaign, raised if it's already open."""
        from dnd_app.ui_desktop.dm_screen import DmScreen
        screens = self.__dict__.setdefault("_dm_screens", {})
        win = screens.get(campaign)
        if win is not None and not win.isHidden():
            win.raise_(); win.activateWindow()
            return win
        if win is not None:
            win.setParent(None); win.deleteLater()
        win = DmScreen(campaign, self)
        screens[campaign] = win
        geo = self.geometry()
        win.move(geo.left() + 40, geo.top() + 40)
        win.show()
        return win

    def _open_bestiary(self, name: str = ""):
        """Ctrl+B: the Bestiary window, every creature to find and read. One
        window; a closed one is made afresh, so it takes the current theme."""
        from dnd_app.ui_desktop.dialogs.bestiary import BestiaryWindow
        if self._bestiary is None or self._bestiary.isHidden():
            if self._bestiary is not None:
                old = self._bestiary
                old.setParent(None); old.deleteLater()
            self._bestiary = BestiaryWindow(self)
            geo = self.geometry()
            self._bestiary.move(geo.left() + 60, geo.top() + 60)
            self._bestiary.show()
        else:
            self._bestiary.raise_(); self._bestiary.activateWindow()
        if name:
            self._bestiary.show_creature(name)


def main(app=None, splash=None):
    """If app/splash aren't provided (e.g. main_window is imported and run
    directly rather than through run_dnd_creator.py's fast-splash launch
    sequence), fall back to creating them here — just later than ideal,
    since importing this module has already pulled in every heavy
    transitive dependency (wizard, sheet, all game data) by this point."""
    owns_app = app is None
    if app is None:
        app = QApplication(sys.argv)
        app.setApplicationName("MIMIC")
    # what goes wrong is noted in mimic_error_log.txt next to MIMIC.exe
    # (core/error_log.py; the same as Android's, in its save folder)
    from dnd_app.core.error_log import install as _log_errors
    from dnd_app.ui_desktop.shared import diagnostic_log_dir
    _log_errors(diagnostic_log_dir()) or _log_errors(os.path.expanduser("~"))

    if splash is None:
        # Show a splash immediately — building the sheet (magic items, spells,
        # every tab widget) takes a couple of seconds on some machines, and an
        # empty frame during that time reads as a frozen/crashed app
        # (the themed mimic of dnd_app/core/splash.gif; see ui_desktop/splash).
        from dnd_app.ui_desktop.splash import AnimatedSplash
        splash = AnimatedSplash()
        splash.show()
        app.processEvents()

    win = CharacterCreatorApp()   # build eagerly; window itself stays hidden

    def _reveal():
        # (the splash fades, then shows the window: no flash of both)
        splash.finish_and_close(win)

    if splash.loop_complete:
        # Either there's no gif to wait on, or building the window already
        # took at least one full animation cycle — show immediately.
        _reveal()
    else:
        # The window was ready before the splash finished its first loop;
        # hold it back so the animation is never cut off mid-cycle.
        splash.loop_finished.connect(_reveal)

    sys.exit(app.exec())
