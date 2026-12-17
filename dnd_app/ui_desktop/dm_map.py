"""The DM screen's Map tab (desktop): a battle map to build and run fights on.

Simple shapes, no textures: squares of ground, walls, doors and windows,
stairs and slopes between floors, the pieces (the party as checkers in
their class colour with their portrait on top, the monsters as chess
pieces, allies and summons in green), and spell areas that stay on the
map until removed and stop at walls.

Tools (keys in brackets): Select (V), Room (B; stairs and slopes too, S),
Ground (F), Wall (W; windows and doors too, O), Environment (G), Shape (K),
Spell area (A), Light (L), Fog (H), Mark (M), Twinkle (N), Erase (E).
Ctrl+click adds to the
selection, a drag on empty ground selects everything in a box (the ground
and walls in it too, to copy a room). Ctrl+C / Ctrl+V / Ctrl+X copy, paste
and cut, Ctrl+D duplicates, Ctrl+Z / Ctrl+Y undo and redo, Delete removes,
R turns, the arrow keys nudge. The wheel zooms; dragging with the right
button moves the view, with the middle button turns it.

The 3D button (Ctrl+3) shows the same map in 3D where the computer can
(map_3d.py; otherwise the button says why and the map stays 2D): the same
mouse, pieces picked and dragged as in 2D, "Through its eyes" shades what
the one selected piece can see, "Low walls" cuts the walls down to see in.
Picking a building tool goes back to 2D.

For a map made from a picture: the picture goes under a floor (see
map_picture.py), Trace (T) draws walls, cliffs and treelines along it at
any angle, Environment (G) puts down trees and bushes, and Ground brushes on
difficult terrain and water.

The map data and geometry are core/dm_map.py's; Board draws it, so the
players' window can draw the same map.
"""
import json
import math

from PySide6.QtCore import QMimeData, QPoint, QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (QBrush, QColor, QCursor, QDrag, QFont, QFontMetricsF, QImage, QLinearGradient,
                           QPainter, QPainterPath, QPen, QPixmap, QPolygonF, QRadialGradient)
from PySide6.QtWidgets import (QAbstractButton, QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFrame, QGridLayout, QHBoxLayout, QLabel,
                               QLayout, QLineEdit, QListWidget, QListWidgetItem, QMenu, QPushButton, QScrollArea,
                               QSizePolicy, QSpinBox, QStackedWidget, QStyle, QStyledItemDelegate, QTabWidget,
                               QToolButton, QVBoxLayout, QWidget)

from dnd_app.core import dm_map as M
from dnd_app.core import dm_screen as dm
from dnd_app.ui_desktop import icons as _icons
from dnd_app.ui_desktop.shared import _btn, h as _h
from dnd_app.ui_desktop.style.theme import *

PIECE_MIME = "application/x-mimic-dm-piece"

# the board's own colours: a game board, the same in every theme
VOID = "#0d1015"
TERRAIN_FILL = {"floor": "#3b4049", "difficult": "#4a3f30", "water": "#1d4e72", "deep": "#0f2f52",
                "mud": "#4a3b24", "ice": "#8fb8cc", "lava": "#b23a0e", "acid": "#4f7f12", "pit": "#050607"}
# how far past the map's edge things can be built (it grows to fit them)
REACH = 40
GOLD_LIT, CHARCOAL = "#f2b33d", "#2a2a2a"     # a campfire lit, and put out
# what dry ground looks like (M.LOOKS), on the board
LOOK_FILL = {"stone": "#5a5e66", "cobbles": "#56524c", "planks": "#6b4a2e", "dirt": "#4f3d2a", "grass": "#355a2b",
             "sand": "#9c8456", "gravel": "#66625a", "snow": "#9aa5b1", "rug": "#6e2a30"}
_LOOK_TILES = {}


def look_tile(look, px, variant=0) -> QPixmap:
    """One square of a look, px across: its colour and a light pattern
    (slabs, boards, tufts...). A few variants so a floor doesn't repeat."""
    key = (look, px, variant)
    if key in _LOOK_TILES:
        return _LOOK_TILES[key]
    import random
    rng = random.Random(hash((look, variant)) & 0xffff)
    base = QColor(LOOK_FILL.get(look, "#3b4049"))
    pm = QPixmap(px, px); pm.fill(base)
    p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing)
    u = float(px)
    lw = max(1.0, u / 40)

    def shade(k):
        return base.lighter(k) if k >= 100 else base.darker(200 - k)
    if look == "stone":
        cut = (0.55, 0.35) if variant % 2 else (0.4, 0.65)
        for row, c in enumerate(cut):
            y0 = row * u / 2
            for x0, x1 in ((0, c * u), (c * u, u)):
                p.fillRect(QRectF(x0, y0, x1 - x0, u / 2), shade(rng.randint(90, 112)))
        p.setPen(QPen(base.darker(150), lw))
        p.drawLine(QPointF(0, u / 2), QPointF(u, u / 2))
        p.drawLine(QPointF(cut[0] * u, 0), QPointF(cut[0] * u, u / 2))
        p.drawLine(QPointF(cut[1] * u, u / 2), QPointF(cut[1] * u, u))
        p.drawLine(QPointF(0, 0), QPointF(u, 0)); p.drawLine(QPointF(0, 0), QPointF(0, u))
    elif look == "cobbles":
        p.fillRect(QRectF(0, 0, u, u), base.darker(135)); p.setPen(Qt.NoPen)
        n = 3
        for i in range(n):
            for j in range(n):
                cx = (i + 0.5 + rng.uniform(-0.1, 0.1)) * u / n
                cy = (j + 0.5 + rng.uniform(-0.1, 0.1)) * u / n
                p.setBrush(shade(rng.randint(95, 125)))
                p.drawEllipse(QPointF(cx, cy), u / n * 0.42, u / n * 0.38)
    elif look == "planks":
        n = 4
        for i in range(n):
            p.fillRect(QRectF(0, i * u / n, u, u / n), shade(rng.randint(88, 115)))
        p.setPen(QPen(base.darker(165), lw))
        for i in range(n + 1):
            p.drawLine(QPointF(0, i * u / n), QPointF(u, i * u / n))
        for i in range(n):
            x = rng.uniform(0.15, 0.85) * u
            p.drawLine(QPointF(x, i * u / n), QPointF(x, (i + 1) * u / n))
    elif look in ("dirt", "sand", "gravel", "snow"):
        p.setPen(Qt.NoPen)
        many = {"dirt": 14, "sand": 18, "gravel": 26, "snow": 8}[look]
        for _ in range(many):
            p.setBrush(shade(rng.choice((75, 80, 120, 125)) if look != "snow" else rng.choice((108, 112))))
            r = u * rng.uniform(0.02, 0.05 if look != "gravel" else 0.07)
            p.drawEllipse(QPointF(rng.uniform(0, u), rng.uniform(0, u)), r, r)
        if look == "sand":
            p.setPen(QPen(base.lighter(118), lw)); p.setBrush(Qt.NoBrush)
            y = rng.uniform(0.3, 0.7) * u
            path = QPainterPath(QPointF(0, y))
            path.cubicTo(QPointF(u * 0.33, y - u * 0.1), QPointF(u * 0.66, y + u * 0.1), QPointF(u, y))
            p.drawPath(path)
    elif look == "grass":
        for _ in range(11):
            x, y = rng.uniform(0.08, 0.92) * u, rng.uniform(0.15, 0.95) * u
            p.setPen(QPen(shade(rng.choice((78, 125, 135))), lw))
            h = u * rng.uniform(0.06, 0.11)
            p.drawLine(QPointF(x, y), QPointF(x - h * 0.5, y - h))
            p.drawLine(QPointF(x, y), QPointF(x + h * 0.4, y - h))
    elif look == "rug":
        p.setPen(QPen(base.lighter(135), lw)); p.setBrush(Qt.NoBrush)
        c = u / 2
        p.drawPolygon(QPolygonF([QPointF(c, u * 0.15), QPointF(u * 0.85, c), QPointF(c, u * 0.85), QPointF(u * 0.15, c)]))
        p.setPen(Qt.NoPen); p.setBrush(base.lighter(125))
        p.drawEllipse(QPointF(c, c), u * 0.06, u * 0.06)
    p.end()
    if len(_LOOK_TILES) > 400:
        _LOOK_TILES.clear()
    _LOOK_TILES[key] = pm
    return pm


# on a picture only what plays differently is tinted, this strongly
TERRAIN_TINT = {"water": 120, "deep": 170, "mud": 130, "ice": 120, "lava": 170, "acid": 150, "pit": 170}
WALL = "#e9ecef"
DOOR = "#c8893f"
WINDOW = "#74c0fc"
ENEMY = ("#2b1215", "#e03131", "#ffd8d8")       # fill, ring, glyph
ALLY = ("#0e2a18", "#37b24d", "#d3f9d8")
TURN = "#fcc419"
SELECT = "#22b8cf"
GLYPH = {"pawn": "♟", "knight": "♞", "bishop": "♝", "rook": "♜",
         "queen": "♛", "king": "♚"}

TOOLS = (("select", "Select", "V", "Pick, move, Ctrl+click for more, drag a box round things"),
         ("room", "Room", "B", "Drag a rectangle: ground with walls round it"),
         ("ground", "Ground", "F", "Lay ground: floor, difficult terrain, water, a pit (a box, or brush it on)"),
         ("wall", "Wall", "W", "Click corner to corner (straight or at 45°); Esc or right-click to stop"),
         ("trace", "Trace", "T", "Click point to point for a wall, cliff or treeline at any angle, along a "
                                 "picture; double-click, Enter or right-click to finish; click the first point "
                                 "to close it. It snaps lightly onto walls close by (Alt: no snap); Shift keeps to the grid corners"),
         ("tree", "Environment", "G", "Click to put a tree or bush: it hides what's behind it"),
         ("block", "Shape", "K", "Click to put down a crate, a pillar, a dome...; drag for one of your own size. "
                                 "As tall as a person or more, it hides what's behind it"),
         ("door", "Door", "O", "Click on or near a wall to make it a door (it snaps to the wall); click a door to make it a wall again"),
         ("stairs", "Stairs", "S", "Drag from the bottom of the stairs to the top"),
         ("area", "Spell area", "A", "Click where it starts, drag to aim it (in 5° steps). A wall (Wall of "
                                     "Fire): drag from one end to the other, up to its size. One cast from the caster "
                                     "(Thunderwave, Burning Hands): press on them, or anywhere for whoever's turn "
                                     "it is; it starts at the edge of their space"),
         ("light", "Light", "L", "Click to put down a light (a torch on the wall, a campfire) or darkness"),
         ("fog", "Fog", "H", "Drag a box to show the players squares (or hide them again)"),
         ("mark", "Mark", "M", "Paint squares to remember them: a trap, a hazard, something odd. Only you see "
                               "them, or the players too"),
         ("twinkle", "Twinkle", "N", "Click to put a glint on the players' map, even in the fog: a hint "
                                     "of where to look"),
         ("erase", "Erase", "E", "Click a thing to remove it, or drag a box to clear ground and walls"))
TOOL_ICONS = {"select": "map_select", "room": "map_room", "ground": "map_ground", "wall": "map_wall",
              "trace": "map_trace", "tree": "map_tree", "block": "map_block", "door": "map_door",
              "stairs": "map_stairs", "area": "map_area", "light": "map_light", "fog": "map_fog",
              "mark": "map_mark", "twinkle": "map_twinkle", "erase": "map_erase",
              "calib": "picture", "measure": "picture", "picture": "picture"}
# the ribbon along the top: (caption, tools)
TOOL_GROUPS = (("SELECT", ("select",)), ("BUILD", ("room", "ground", "wall", "trace")),
               ("DRESS", ("tree", "block")), ("EFFECTS", ("area", "light", "fog")), ("MARK", ("mark", "twinkle")),
               ("", ("erase",)))
# Keys and help (the ribbon's Map tab)
HELP = (
    ("Build", "Room (B) for ground with walls round it, Wall (W) for the rest; doors (O) go in "
              "with the Wall tool. Stairs and slopes (S) are with the Room tool: drag from the bottom "
              "step to the top. Add a floor (+ at the bottom left) "
              "for a storey or a cellar: the floor below shows faintly to line it up."),
    ("Dress", "Ground (F) lays water, mud, lava and other hazards. Shape (K) puts down crates, "
              "pillars, domes and other shapes; Environment (G) trees and bushes. Light (L) puts down "
              "lights, or darkness; their rings stop at walls, as the light does, and in 3D they "
              "light the room and walls cast their shadows."),
    ("Fight", "Drag the party and monsters on from Turn order. Spell area (A): click where it "
              "starts, drag to aim; a wall (Wall of Fire) drags from end to end, up to 60 ft. "
              "It stays until removed. Thunderwave and the like start at the "
              "edge of their caster's space. Select a piece for its hit points, "
              "conditions and size."),
    ("Hints", "Mark (M) paints squares for you (a trap, something odd) or for the players too. "
              "Twinkle (N) puts a glint on their map to show them where to look."),
    ("Keys", "Ctrl+click: add to the selection · Ctrl+C, Ctrl+V, Ctrl+X, Ctrl+D · Ctrl+Z undo, "
             "Ctrl+Y redo · Delete · R turn · arrows nudge · wheel zooms · right-drag moves the "
             "view · middle-drag turns it (in 3D, tilts it too) · Page Up / Down: floors · Ctrl+3: 3D"))
# what each tool's settings are headed in the panel on the right
TOOL_OPTS = {"ground": "GROUND", "wall": "WHAT TO PUT IN", "trace": "WHAT IT IS", "tree": "WHAT TO PUT DOWN",
             "block": "WHAT TO PUT DOWN", "room": "WHAT TO PUT DOWN", "area": "SPELL", "light": "LIGHT OR DARKNESS", "fog": "SHOW OR HIDE",
             "mark": "MARK", "twinkle": "COLOUR"}
# the tools that are a kind of another's: doors go in with the Wall tool,
# stairs and slopes with the Room tool (their keys still pick them)
PARENT_TOOL = {"door": "wall", "stairs": "room"}
PICTURE_TOOLS = {"calib": "Line up the grid", "measure": "Measure", "picture": "Move the picture"}
# (name, across in ft) for the Environment tool
TREES = (("Bush", 5), ("Small tree", 10), ("Tree", 15), ("Big tree", 25))
CLIFF = "#d9a066"
LEAF = "#69db7c"
# the picture tools the inspector starts, which aren't on the tool list
HINTS = {"calib": "Drag from one corner of a square on the picture to the opposite corner of a square a few "
                  "squares away (the more the better). Esc to stop.",
         "measure": "Drag along something on the picture whose length you know. Esc to stop.",
         "picture": "Drag the picture to move it; the arrow keys nudge it (Shift for more). Esc to stop."}


def _to_segment(px, py, seg):
    """How far a point is from a line segment (x0, y0, x1, y1)."""
    x0, y0, x1, y1 = seg
    dx, dy = x1 - x0, y1 - y0
    ln2 = dx * dx + dy * dy
    t = 0.0 if ln2 == 0 else max(0.0, min(1.0, ((px - x0) * dx + (py - y0) * dy) / ln2))
    return math.hypot(px - (x0 + t * dx), py - (y0 + t * dy))


def _mix(a, b, t):
    ca, cb = QColor(a), QColor(b)
    return QColor(round(ca.red() + (cb.red() - ca.red()) * t), round(ca.green() + (cb.green() - ca.green()) * t),
                  round(ca.blue() + (cb.blue() - ca.blue()) * t))


# colours offered for scenery that may be recoloured: stone, earth, wood, moss
MODEL_COLOURS = ("#6e6e6e", "#3d3d3d", "#5d6b78", "#c4b08a", "#b07a4a", "#8a4b3a",
                 "#7a5a3c", "#4a3622", "#5f7a3a", "#d8d2c4")


def _model_pix(data: bytes, key, tint=None) -> QPixmap:
    """A model's stored picture, in the colour it's been given."""
    from dnd_app.core import dm_decor
    pix = QPixmap(); pix.loadFromData(data, "PNG")
    tf = dm_decor.tinter(key, tint)
    if pix.isNull() or tf is None:
        return pix
    img = pix.toImage().convertToFormat(QImage.Format_ARGB32)
    for yy in range(img.height()):
        for xx in range(img.width()):
            px = img.pixel(xx, yy)
            a = px >> 24 & 255
            if a:
                r, g, b = tf(px >> 16 & 255, px >> 8 & 255, px & 255)
                img.setPixel(xx, yy, a << 24 | r << 16 | g << 8 | b)
    return QPixmap.fromImage(img)


def _two_lines(name: str, width: int = 12) -> str:
    """Break a long name for the picker grid: at the comma if there is one, else at the middle space."""
    if len(name) <= width:
        return name
    if ", " in name:
        a, b = name.split(", ", 1)
        return f"{a}\n{b}"
    words = name.split()
    best = min(range(1, len(words)), key=lambda i: abs(len(" ".join(words[:i])) - len(name) / 2), default=0)
    return " ".join(words[:best]) + "\n" + " ".join(words[best:]) if best else name


def pc_size(char) -> str:
    race = f"{char.get('species') or char.get('race') or ''} {char.get('subrace') or ''}".lower()
    if char.get("size") in M.SIZES:
        return char["size"]
    return "Small" if any(w in race for w in ("halfling", "gnome", "goblin", "kobold")) else "Medium"


# ── drawing ─────────────────────────────────────────────────────────────────

class Board:
    """Draws one floor of a map onto a painter, through a view (anything
    with .scale and .to_s(x, y))."""

    def __init__(self):
        self._pics = {}
        self._areas = {}
        self._images = {}

    def image(self, name):
        """A floor's picture, loaded once."""
        if not name:
            return None
        hit = self._images.get(name)
        if hit is None:
            pm = QPixmap(dm.image_path(name))
            hit = pm if not pm.isNull() else False
            self._images[name] = hit
        return hit or None

    @staticmethod
    def upright(p, view, c):
        """Turn the painter back round a point, so what's drawn there next
        reads the right way up however the view is turned."""
        rot = getattr(view, "rot", 0.0)
        if rot:
            p.translate(c); p.rotate(-rot); p.translate(-c)

    def area_cells(self, m, a):
        key = json.dumps(a, sort_keys=True) + json.dumps(m["edges"].get(a.get("floor", ""), {}), sort_keys=True)
        hit = self._areas.get(a["id"])
        if hit is None or hit[0] != key:
            hit = (key, M.area_cells(m, a))
            self._areas[a["id"]] = hit
        return hit[1]

    def wall_path(self, m, a):
        key = json.dumps(a, sort_keys=True) + json.dumps(m["edges"].get(a.get("floor", ""), {}), sort_keys=True)
        hit = self._areas.get(("path", a["id"]))
        if hit is None or hit[0] != key:
            hit = (key, M.wall_path(m, a))
            self._areas[("path", a["id"])] = hit
        return hit[1]

    def hot_cells(self, m, a):
        """A wall of fire's hot side: the squares within 10 ft of the side its caster picked."""
        if a.get("shape") not in M.WALL_SHAPES or a.get("name") not in M.WALL_SPELLS:
            return set()
        key = json.dumps(a, sort_keys=True) + json.dumps(m["edges"].get(a.get("floor", ""), {}), sort_keys=True)
        hit = self._areas.get(("hot", a["id"]))
        if hit is None or hit[0] != key:
            hit = (key, M.hot_cells(m, a, self.area_cells(m, a)))
            self._areas[("hot", a["id"])] = hit
        return hit[1]

    def picture(self, char):
        from dnd_app.core import portrait as P
        if not P.has_picture(char):
            return None
        por = char.get("portrait") or {}
        key = (char.get("name"), len(por.get("image", "")), P.crop(char))
        hit = self._pics.get(key)
        if hit is None:
            img = P.circle_image(char, 192)
            hit = QPixmap.fromImage(img) if img is not None else None
            self._pics[key] = hit
        return hit

    # ctx: m, fid, entry(id), record(entry or key), char(key), stats(key),
    #      sel (set of (kind, id)), turn (("entry", id) or ("pc", key)),
    #      drag_offset, labels
    def paint(self, p, view, ctx):
        m, fid = ctx["m"], ctx["fid"]
        s = view.scale
        self._later = []          # (stairs' labels: placed with the pieces', so none hides another)
        p.setRenderHint(QPainter.Antialiasing)
        # the map's extent and its grid
        tl, br = view.to_s(0, 0), view.to_s(m["w"], m["h"])
        p.fillRect(QRectF(tl, br), QColor(VOID))
        level = next((f["level"] for f in m["floors"] if f["id"] == fid), 0)
        below = [f for f in m["floors"] if f["level"] < level]
        pic = self._picture(p, view, m, fid)
        if below and not pic and ctx.get("ghost", True):
            # the floor underneath, faintly: to line a storey up over it
            ghost = below[-1]["id"]
            p.setOpacity(0.22)
            self._cells(p, view, m, ghost)
            p.setOpacity(1.0)
            self._edges(p, view, m, ghost, faint=True)
        self._cells(p, view, m, fid, on_picture=pic)
        if s >= 9 and m.get("grid", True):
            pen = QPen(QColor(0, 0, 0, 70) if pic else QColor(255, 255, 255, 22), 1)
            p.setPen(pen)
            for x in range(m["w"] + 1):
                p.drawLine(view.to_s(x, 0), view.to_s(x, m["h"]))
            for y in range(m["h"] + 1):
                p.drawLine(view.to_s(0, y), view.to_s(m["w"], y))
        for st in M.stairs_on(m, fid):
            self._stairs(p, view, m, fid, st, ("stairs", st["id"]) in ctx["sel"])
        for pr in m.get("props", []):
            if pr.get("floor") == fid:
                self._prop(p, view, pr, ("prop", pr["id"]) in ctx["sel"])
        for a in m["areas"]:
            if a.get("floor") == fid:
                self._area(p, view, m, a, ("area", a["id"]) in ctx["sel"])
        self._edges(p, view, m, fid, sel=ctx["sel"])
        self._lines(p, view, m, fid, ctx["sel"], pic)
        if ctx.get("lights"):
            self._night(p, view, m, fid)          # the DM's map at dusk or night: what's lit shows
        if ctx.get("dark_fill"):
            self._dark(p, view, m, fid, ctx["dark_fill"])
        marks = ctx.get("marks", "all")
        if marks == "all":
            for mk in m.get("marks", []):
                if mk.get("floor") == fid:
                    self._mark(p, view, mk, ("mark", mk["id"]) in ctx["sel"])
        if ctx.get("lights"):
            for lt in m.get("lights", []):
                if lt.get("floor") == fid:
                    self._light(p, view, lt, ("light", lt["id"]) in ctx["sel"], m, fid)
        if ctx.get("fog"):
            ctx["fog"](p, view)
        if marks == "shared":
            # what the DM shares shows over the fog
            for mk in m.get("marks", []):
                if mk.get("floor") == fid and mk.get("who") == "all":
                    self._mark(p, view, mk, False)
        show = ctx.get("show_piece") or (lambda pc: True)
        sel_areas = [a for a in m["areas"] if ("area", a["id"]) in ctx["sel"] and a.get("floor") == fid]
        in_area = {}
        for a in sel_areas:
            cells = self.area_cells(m, a)
            for pc in M.pieces_in(m, cells, fid):
                in_area[pc["id"]] = a["colour"]
        for pc in m["pieces"]:
            if pc.get("floor") == fid and show(pc):
                self._piece(p, view, ctx, pc, in_area.get(pc["id"]))
        self._labels(p, view, ctx, [pc for pc in m["pieces"] if pc.get("floor") == fid and show(pc)])
        for tw in m.get("twinkles", []):
            if tw.get("floor") == fid:
                self._twinkle(p, view, tw, ("twinkle", tw["id"]) in ctx["sel"], ctx.get("phase"))

    def _picture(self, p, view, m, fid):
        """The floor's picture, if it has one; True if it was drawn."""
        f = next((f for f in m["floors"] if f["id"] == fid), {})
        img = f.get("image") or {}
        pm = self.image(img.get("file"))
        if pm is None:
            return False
        w = img.get("w", m["w"])
        h = w * pm.height() / max(1, pm.width())
        r = QRectF(view.to_s(img.get("x", 0), img.get("y", 0)),
                   view.to_s(img.get("x", 0) + w, img.get("y", 0) + h))
        p.save()
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.setOpacity(max(0.1, min(1.0, img.get("opacity", 1.0))))
        p.drawPixmap(r, pm, QRectF(pm.rect()))
        p.restore()
        return True

    def _cells(self, p, view, m, fid, on_picture=False):
        s = view.scale
        p.setPen(Qt.NoPen)
        lk = m.get("looks", {}).get(fid, {})
        px = max(4, int(round(s)))
        for k, t in m["cells"].get(fid, {}).items():
            x, y = map(int, k.split(","))
            r = QRectF(view.to_s(x, y), view.to_s(x + 1, y + 1)).adjusted(-0.3, -0.3, 0.3, 0.3)
            if on_picture:
                # the picture is the ground: only mark what plays differently
                if t == "floor":
                    continue
                c = QColor(TERRAIN_FILL.get(t, TERRAIN_FILL["floor"])); c.setAlpha(TERRAIN_TINT.get(t, 0))
                if c.alpha():
                    p.fillRect(r, c)
            else:
                look = lk.get(k) if t in M.HAS_LOOK else None
                if look and s >= 10:
                    p.drawPixmap(r, look_tile(look, px, (x * 7 + y * 13) % 3), QRectF(0, 0, px, px))
                elif look:
                    p.fillRect(r, QColor(LOOK_FILL.get(look, TERRAIN_FILL["floor"])))
                else:
                    p.fillRect(r, QColor(TERRAIN_FILL.get(t, TERRAIN_FILL["floor"])))
            if t == "difficult" and s >= 10:
                p.save(); p.setClipRect(r)
                p.setPen(QPen(QColor("#e0a458" if on_picture else QColor(20, 14, 8, 150) if lk.get(k)
                                     else "#7a6646"), max(1.0, s / 22)))
                for i in range(-2, 3):
                    o = i * s / 2
                    p.drawLine(QPointF(r.left() + o, r.bottom()), QPointF(r.left() + o + s, r.top()))
                p.restore(); p.setPen(Qt.NoPen)
            elif t == "pit":
                p.setPen(QPen(QColor("#2b2f36"), max(1.0, s / 18)))
                p.drawRect(r.adjusted(s * 0.12, s * 0.12, -s * 0.12, -s * 0.12))
                p.setPen(Qt.NoPen)
            elif t in M.LIQUIDS and s >= 10:
                # ripples: two short waves across the square
                p.setPen(QPen(QColor(TERRAIN_FILL[t]).lighter(150 if t != "deep" else 190), max(1.0, s / 26)))
                p.setBrush(Qt.NoBrush)
                for fy in (0.35, 0.72):
                    path = QPainterPath(QPointF(r.left() + s * 0.15, r.top() + s * fy))
                    path.cubicTo(QPointF(r.left() + s * 0.35, r.top() + s * (fy - 0.12)),
                                 QPointF(r.left() + s * 0.55, r.top() + s * (fy + 0.12)),
                                 QPointF(r.left() + s * 0.8, r.top() + s * fy))
                    p.drawPath(path)
                p.setPen(Qt.NoPen)
            elif t == "ice" and s >= 10:
                p.setPen(QPen(QColor("#e7f5ff"), max(1.0, s / 26)))
                p.drawLine(QPointF(r.left() + s * 0.2, r.top() + s * 0.65), QPointF(r.left() + s * 0.45, r.top() + s * 0.3))
                p.drawLine(QPointF(r.left() + s * 0.55, r.top() + s * 0.8), QPointF(r.left() + s * 0.8, r.top() + s * 0.45))
                p.setPen(Qt.NoPen)

    def _edges(self, p, view, m, fid, faint=False, sel=frozenset()):
        s = view.scale
        w = max(2.0, s * 0.14)
        for k, kind in m["edges"].get(fid, {}).items():
            (ax, ay), (bx, by) = M.edge_points(k)
            a, b = view.to_s(ax, ay), view.to_s(bx, by)
            chosen = ("edge", k) in sel
            if faint:
                p.setPen(QPen(QColor("#3d424b"), w * 0.7, Qt.SolidLine, Qt.RoundCap))
                p.drawLine(a, b)
                continue
            if kind == "wall":
                p.setPen(QPen(QColor(SELECT if chosen else WALL), w, Qt.SolidLine, Qt.RoundCap))
                p.drawLine(a, b)
                continue
            # doors and windows: a stub of wall at each end
            def at(t):
                return QPointF(a.x() + (b.x() - a.x()) * t, a.y() + (b.y() - a.y()) * t)
            p.setPen(QPen(QColor(SELECT if chosen else WALL), w, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(a, at(0.14)); p.drawLine(at(0.86), b)
            if kind == "window":
                d = QPointF(-(b.y() - a.y()), b.x() - a.x())
                n = math.hypot(d.x(), d.y()) or 1
                o = QPointF(d.x() / n * w * 0.45, d.y() / n * w * 0.45)
                p.setPen(QPen(QColor(SELECT if chosen else WINDOW), max(1.2, w * 0.35)))
                p.drawLine(at(0.14) + o, at(0.86) + o); p.drawLine(at(0.14) - o, at(0.86) - o)
            elif kind == "door":
                p.setPen(QPen(QColor(SELECT) if chosen else QColor("#5c3b16"), 1))
                p.setBrush(QColor(DOOR))
                poly = QPolygonF()
                d = QPointF(-(b.y() - a.y()), b.x() - a.x())
                n = math.hypot(d.x(), d.y()) or 1
                o = QPointF(d.x() / n * w * 0.8, d.y() / n * w * 0.8)
                for pt in (at(0.16) + o, at(0.84) + o, at(0.84) - o, at(0.16) - o):
                    poly.append(pt)
                p.drawPolygon(poly)
            else:   # open: the door swung back from its hinge
                hinge = at(0.16)
                d = QPointF(-(b.y() - a.y()), b.x() - a.x())
                n = math.hypot(d.x(), d.y()) or 1
                leaf = QPointF(d.x() / n * s * 0.66, d.y() / n * s * 0.66)
                p.setPen(QPen(QColor(SELECT if chosen else DOOR), max(2.0, w * 0.7), Qt.SolidLine, Qt.RoundCap))
                p.drawLine(hinge, hinge + leaf)
                p.setPen(QPen(QColor(DOOR), 1, Qt.DotLine)); p.setBrush(Qt.NoBrush)
                p.drawLine(hinge + leaf, at(0.84))

    def _lines(self, p, view, m, fid, sel, on_picture=False):
        """The traced walls, cliffs and treelines, and the trees."""
        s = view.scale
        w = max(2.0, s * 0.14)
        for ln in m.get("lines", {}).get(fid, []):
            pts = [view.to_s(x, y) for x, y in ln["pts"]]
            if len(pts) < 2:
                continue
            chosen = ("line", ln["id"]) in sel
            kind = ln.get("kind", "wall")
            poly = QPolygonF(pts)
            if kind == "foliage":
                if ln.get("closed"):
                    fill = QColor("#2b8a3e"); fill.setAlpha(70 if on_picture else 150)
                    p.setBrush(fill)
                    p.setPen(QPen(QColor(SELECT if chosen else LEAF), 2 if chosen else 1.4, Qt.DashLine))
                    p.drawPolygon(poly)
                else:
                    p.setBrush(Qt.NoBrush)
                    p.setPen(QPen(QColor(SELECT if chosen else LEAF), max(2.0, w * 0.6), Qt.DashLine,
                                  Qt.RoundCap, Qt.RoundJoin))
                    p.drawPolyline(poly)
                continue
            col = QColor(SELECT if chosen else (WALL if kind == "wall" else CLIFF))
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(col, w if kind == "wall" else w * 0.75, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            if ln.get("closed"):
                p.drawPolygon(poly)
            else:
                p.drawPolyline(poly)
            if kind == "cliff" and s >= 10:
                # short ticks down the drop, a quarter square apart
                p.setPen(QPen(col, max(1.0, w * 0.4), Qt.SolidLine, Qt.RoundCap))
                seq = ln["pts"] + ([ln["pts"][0]] if ln.get("closed") else [])
                for (ax, ay), (bx, by) in zip(seq, seq[1:]):
                    L = math.hypot(bx - ax, by - ay)
                    if L <= 0:
                        continue
                    nx, ny = -(by - ay) / L, (bx - ax) / L
                    n = max(1, int(L * 4))
                    for i in range(n):
                        t = (i + 0.5) / n
                        x, y = ax + (bx - ax) * t, ay + (by - ay) * t
                        p.drawLine(view.to_s(x, y), view.to_s(x + nx * 0.18, y + ny * 0.18))

    def _prop(self, p, view, pr, chosen):
        """A block seen from above: its top (inset, so the taller it is the
        more of its sides show), its closed sides solid and its open ones
        dashed, legs where a top stands on them, its name and height."""
        s = view.scale
        shape = M.prop_shape(pr)
        if shape == "model":
            self._prop_model(p, view, pr, chosen)
            return
        if shape != "box":
            self._prop_shape(p, view, pr, chosen, shape)
            self._prop_label(p, view, pr, chosen)
            return
        pts = [view.to_s(x, y) for x, y in M.prop_corners(pr)]
        poly = QPolygonF(pts)
        col = QColor(pr.get("colour") or M.PROP_COLOURS[0])
        sides = M.prop_sides(pr)
        top = M.prop_top(pr)
        c = view.to_s(pr["x"], pr["y"])
        p.setPen(Qt.NoPen)
        if top == "clear":
            glass = QColor(col); glass.setAlpha(90)
            p.setBrush(glass); p.drawPolygon(poly)
        elif top == "solid":
            p.setBrush(col.darker(140)); p.drawPolygon(poly)
            k = 1 - min(0.3, 0.04 + pr.get("h", 4) / 120)
            inset = QPolygonF([c + (q - c) * k for q in pts])
            p.setPen(QPen(col.lighter(130), 1)); p.setBrush(col)
            p.drawPolygon(inset)
            if all(v == "solid" for v in sides) and pr.get("h", 0) >= M.SIGHT_FT:
                p.setPen(QPen(col.lighter(150), max(1.0, s / 30)))
                p.drawLine(inset[0], inset[2]); p.drawLine(inset[1], inset[3])
        else:
            inside = QColor(col); inside.setAlpha(60)
            p.setBrush(inside); p.drawPolygon(poly)
        edge = QColor(SELECT) if chosen else col.darker(175)
        for i in range(4):
            a, b = pts[i], pts[(i + 1) % 4]
            if sides[i] == "solid":
                p.setPen(QPen(edge, max(2.0, s * 0.09), Qt.SolidLine, Qt.SquareCap))
            elif sides[i] == "clear":       # glass, bars: a light double line
                p.setPen(QPen(edge if chosen else col.lighter(160), max(1.5, s * 0.05), Qt.DashDotLine))
            else:
                p.setPen(QPen(edge if chosen else col.lighter(140), 1.2, Qt.DotLine))
            p.drawLine(a, b)
        if top != "open" and not all(v == "solid" for v in sides):
            # the legs at its corners
            r = max(2.0, s * 0.07)
            p.setPen(Qt.NoPen); p.setBrush(col.darker(200))
            for q in pts:
                p.drawRect(QRectF(c + (q - c) * 0.9 - QPointF(r, r), c + (q - c) * 0.9 + QPointF(r, r)))
        self._prop_label(p, view, pr, chosen)

    def _prop_model(self, p, view, pr, chosen):
        """A ready-made model (a tree, a rock) seen from above: its outline
        in its colour, edged as a Shape is, turned and sized with it. A tall
        tree is its trunk, its crown just faint (see dm_decor.trunk_only).
        Something that burns (a campfire) has a gold middle while it's lit,
        charcoal once it's out."""
        from dnd_app.core import dm_decor
        s = view.scale
        col = QColor(pr.get("tint") or pr.get("colour") or "#808080")
        whole = QPolygonF([view.to_s(x, y) for x, y in dm_decor.outline(pr, whole=True)])
        if dm_decor.trunk_only(pr):
            # the crown, overhead: a wash and a dashed edge; the trunk is what's in the way
            wash = QColor(col); wash.setAlpha(70)
            p.setPen(QPen(QColor(SELECT) if chosen else col.lighter(140), max(1.5, s * 0.05), Qt.DashLine))
            p.setBrush(wash); p.drawPolygon(whole)
            trunk = QPolygonF([view.to_s(x, y) for x, y in M.prop_outline(pr)])
            bark = QColor("#6b4a2e")
            p.setPen(self._side_pen(s, chosen, bark, "solid")); p.setBrush(bark)
            box = trunk.boundingRect()
            if box.width() < 6:         # (never smaller than a dot)
                p.drawEllipse(box.center(), 3, 3)
            else:
                p.drawPolygon(trunk)
        else:
            p.setPen(self._side_pen(s, chosen, col, "solid")); p.setBrush(col)
            p.drawPolygon(whole)
        if pr.get("light"):
            lit = pr.get("lit", True)
            r = max(3.0, min(pr["w"], pr["d"]) / M.SQUARE_FT * s * 0.22)
            p.setPen(QPen(QColor("#7a4a08" if lit else "#0b0b0b"), max(1.5, s * 0.05)))
            p.setBrush(QColor(GOLD_LIT if lit else CHARCOAL))
            p.drawEllipse(view.to_s(pr["x"], pr["y"]), r, r)
        self._prop_label(p, view, pr, chosen)

    def _side_pen(self, s, chosen, col, state):
        edge = QColor(SELECT) if chosen else col.darker(175)
        if state == "solid":
            return QPen(edge, max(2.0, s * 0.09), Qt.SolidLine, Qt.RoundCap)
        if state == "clear":
            return QPen(edge if chosen else col.lighter(160), max(1.5, s * 0.05), Qt.DashDotLine)
        return QPen(edge if chosen else col.lighter(140), 1.2, Qt.DotLine)

    def _prop_shape(self, p, view, pr, chosen, shape):
        """A cylinder, sphere or cone (round from above) or a pyramid."""
        s = view.scale
        col = QColor(pr.get("colour") or M.PROP_COLOURS[0])
        sides = M.prop_sides(pr)
        top = M.prop_top(pr)
        c = view.to_s(pr["x"], pr["y"])
        pts = [view.to_s(x, y) for x, y in M.prop_outline(pr)]
        poly = QPolygonF(pts)
        p.setPen(Qt.NoPen)
        if shape == "sphere":
            r = pr["w"] / M.SQUARE_FT / 2 * s
            g = QRadialGradient(c + QPointF(-r * 0.35, -r * 0.35), r * 1.3)
            g.setColorAt(0, col.lighter(150)); g.setColorAt(1, col.darker(170))
            body = QColor(col); body.setAlpha(90)
            p.setBrush(QBrush(g) if sides[0] == "solid" else body)
            p.drawPolygon(poly)
        elif shape == "cone":
            p.setBrush(col.darker(130) if sides[0] == "solid" else QColor(col.red(), col.green(), col.blue(), 80))
            p.drawPolygon(poly)
            p.setPen(QPen(col.lighter(130), max(1.0, s / 30)))
            for q in pts[::4]:
                p.drawLine(q, c)
            p.setPen(Qt.NoPen); p.setBrush(col.lighter(150)); p.drawEllipse(c, max(2.0, s * 0.06), max(2.0, s * 0.06))
        elif shape == "pyramid":
            for i in range(4):
                tri = QPolygonF([pts[i], pts[(i + 1) % 4], c])
                shade = (110, 135, 160, 125)[i]
                face = col.darker(shade) if sides[i] == "solid" else QColor(col.red(), col.green(), col.blue(), 70)
                p.setBrush(face); p.drawPolygon(tri)
            p.setPen(QPen(col.lighter(130), max(1.0, s / 30)))
            for q in pts:
                p.drawLine(q, c)
        else:   # cylinder: seen from above, its top (inset) on its side
            if top == "clear":
                glass = QColor(col); glass.setAlpha(90); p.setBrush(glass); p.drawPolygon(poly)
            elif top == "solid":
                p.setBrush(col.darker(140)); p.drawPolygon(poly)
                k = 1 - min(0.3, 0.04 + pr.get("h", 4) / 120)
                p.setPen(QPen(col.lighter(130), 1)); p.setBrush(col)
                p.drawPolygon(QPolygonF([c + (q - c) * k for q in pts]))
            else:
                inside = QColor(col); inside.setAlpha(60); p.setBrush(inside); p.drawPolygon(poly)
            if top != "open" and sides[0] != "solid":
                r = max(2.0, s * 0.07)
                p.setPen(Qt.NoPen); p.setBrush(col.darker(200))
                for q in pts[2::4]:
                    p.drawRect(QRectF(c + (q - c) * 0.85 - QPointF(r, r), c + (q - c) * 0.85 + QPointF(r, r)))
        p.setBrush(Qt.NoBrush)
        if shape == "pyramid":
            for i in range(4):
                p.setPen(self._side_pen(s, chosen, col, sides[i])); p.drawLine(pts[i], pts[(i + 1) % 4])
        else:
            p.setPen(self._side_pen(s, chosen, col, sides[0])); p.drawPolygon(poly)

    def _prop_label(self, p, view, pr, chosen):
        s = view.scale
        c = view.to_s(pr["x"], pr["y"])
        if s >= 18 or chosen:
            f = QFont(); f.setPixelSize(max(9, min(13, int(s * 0.27)))); f.setBold(True); p.setFont(f)
            fm = QFontMetricsF(f)
            txt = f"{pr.get('name') or 'Shape'} · {pr.get('h', 0):g} ft"
            tw = fm.horizontalAdvance(txt) + 8
            box = QRectF(c.x() - tw / 2, c.y() - fm.height() / 2, tw, fm.height() + 1)
            p.save(); self.upright(p, view, c)
            p.setPen(Qt.NoPen); p.setBrush(QColor(0, 0, 0, 150)); p.drawRoundedRect(box, 3, 3)
            p.setPen(QColor("#ffffff")); p.drawText(box, Qt.AlignCenter, txt)
            p.restore()

    def reach(self, m, fid, x, y, ft):
        """The outline a light or darkness reaches, cut short by walls, as a
        polygon in squares (worked out again only when it or the walls change)."""
        from dnd_app.core import dm_vision as V
        walls = self._wall_key(m, fid)
        key = (fid, round(x, 3), round(y, 3), ft)
        hit = self._areas.get(("reach",) + key)
        if hit is None or hit[0] != walls:
            if self._areas.get(("segs", fid), (None,))[0] != walls:
                self._areas[("segs", fid)] = (walls, V.merged_segments(m, fid))
            pts = V.reach_outline(x, y, ft / M.SQUARE_FT, self._areas[("segs", fid)][1])
            hit = (walls, pts)
            if len(self._areas) > 600:          # (a light dragged about leaves a trail of old ones)
                for k in [k for k in self._areas if k[0] == "reach"]:
                    del self._areas[k]
            self._areas[("reach",) + key] = hit
        return hit[1]

    def _wall_key(self, m, fid):
        return json.dumps([m["edges"].get(fid, {}), m.get("lines", {}).get(fid, []),
                           [pr for pr in m.get("props", []) if pr.get("floor") == fid],
                           [a for a in m.get("areas", []) if a.get("floor") == fid and M.area_opaque(a)]],
                          sort_keys=True, default=str)

    def _reach_ring(self, p, view, m, fid, lt, ft, pen):
        """A light's reach as a ring, or as far as it gets past the walls."""
        p.setPen(pen)
        if m is None:
            r = ft / M.SQUARE_FT * view.scale
            p.drawEllipse(view.to_s(lt["x"], lt["y"]), r, r)
            return
        pts = self.reach(m, fid, lt["x"], lt["y"], ft)
        if pts:
            p.drawPolygon(QPolygonF([view.to_s(x, y) for x, y in pts]))

    def _light(self, p, view, lt, chosen, m=None, fid=None):
        """A light put down: a flame, its bright and dim reach (DM only); or
        darkness: a black disc and its reach. Given the map, the reach stops
        at the walls, as the light does."""
        s = view.scale
        c = view.to_s(lt["x"], lt["y"])
        on = lt.get("lit", True) is not False
        if lt.get("dark"):
            ring = QColor("#b197fc" if lt["dark"] == "magic" else "#868e96")
            p.setBrush(Qt.NoBrush)
            if on:
                self._reach_ring(p, view, m, fid, lt, lt.get("bright", 15), QPen(ring, 1.4, Qt.DashLine))
            else:
                ring = QColor("#495057")
            r = max(5.0, s * 0.22)
            p.setPen(QPen(QColor(SELECT) if chosen else ring, 2 if chosen else 1.4))
            p.setBrush(QColor("#000000")); p.drawEllipse(c, r, r)
            p.setPen(Qt.NoPen); p.setBrush(ring); p.drawEllipse(c + QPointF(r * 0.3, -r * 0.3), r * 0.35, r * 0.35)
            return
        p.setBrush(Qt.NoBrush)
        bright = lt.get("bright", 20)
        r = max(5.0, s * 0.22)
        if not on:      # put out: no light, a charcoal middle
            p.setPen(QPen(QColor(SELECT if chosen else "#000000"), 2 if chosen else 1))
            p.setBrush(QColor("#495057")); p.drawEllipse(c, r, r)
            p.setPen(Qt.NoPen); p.setBrush(QColor(CHARCOAL)); p.drawEllipse(c, r * 0.45, r * 0.45)
            return
        if bright > 0:
            self._reach_ring(p, view, m, fid, lt, bright, QPen(QColor(252, 196, 25, 120), 1.2, Qt.DashLine))
        self._reach_ring(p, view, m, fid, lt, bright + lt.get("dim", 20),
                         QPen(QColor(252, 196, 25, 70), 1.2, Qt.DotLine))
        r = max(5.0, s * 0.22)
        p.setPen(QPen(QColor(SELECT if chosen else "#000000"), 2 if chosen else 1))
        p.setBrush(QColor(TURN)); p.drawEllipse(c, r, r)
        p.setPen(Qt.NoPen); p.setBrush(QColor("#e8590c")); p.drawEllipse(c, r * 0.45, r * 0.45)

    def dark_cells(self, m, fid):
        """The floor's squares in darkness (worked out again only when the
        darkness or the walls change)."""
        from dnd_app.core import dm_vision as V
        srcs = V.dark_sources(m, fid)
        if not srcs:
            return {}
        key = json.dumps([srcs, m["edges"].get(fid, {}), m.get("lines", {}).get(fid, []),
                          [pr for pr in m.get("props", []) if pr.get("floor") == fid]], sort_keys=True, default=str)
        hit = self._areas.get(("dark", fid))
        if hit is None or hit[0] != key:
            hit = (key, V.dark_cells(m, fid))
            self._areas[("dark", fid)] = hit
        return hit[1]

    def _night(self, p, view, m, fid):
        """Dusk or night on this floor, as a veil over the DM's map: clear
        where a light reaches brightly, lighter where it's dim."""
        from dnd_app.core import dm_vision as V
        amb = V.floor_light(m, fid)
        if amb == "bright":
            return
        key = json.dumps([amb, m["w"], m["h"], V.map_lights(m, fid), m["edges"].get(fid, {}),
                          m.get("lines", {}).get(fid, [])], sort_keys=True, default=str)
        cache = self.__dict__.setdefault("_night_cache", {})
        hit = cache.get(fid)
        if hit is None or hit[0] != key:
            levels = V.light_levels(m, fid, V.map_lights(m, fid))
            full = QPainterPath(); full.addRect(QRectF(-REACH, -REACH, m["w"] + 2 * REACH, m["h"] + 2 * REACH))
            bright, dim = QPainterPath(), QPainterPath()
            for (x, y), lv in levels.items():
                (bright if lv == "bright" else dim).addRect(QRectF(x, y, 1, 1))
            bright = bright.simplified(); dim = dim.simplified()
            veil = full.subtracted(bright).subtracted(dim) if amb == "dark" else full.subtracted(bright)
            hit = (key, veil, dim if amb == "dark" else QPainterPath())
            cache[fid] = hit
        _k, veil, half = hit
        p.save(); p.setPen(Qt.NoPen)
        p.scale(view.scale, view.scale)
        p.setBrush(QColor(6, 8, 24, 150 if amb == "dark" else 80)); p.drawPath(veil)
        if not half.isEmpty():
            p.setBrush(QColor(6, 8, 24, 75)); p.drawPath(half)
        p.restore()

    def _dark(self, p, view, m, fid, alphas):
        """Darkness over the squares it fills: (magical, deep shadow) alpha."""
        p.save(); p.setPen(Qt.NoPen)
        for (x, y), kind in self.dark_cells(m, fid).items():
            p.setBrush(QColor(4, 2, 10, alphas[0] if kind == "magic" else alphas[1]))
            p.drawRect(QRectF(view.to_s(x, y), view.to_s(x + 1, y + 1)).adjusted(-0.3, -0.3, 0.3, 0.3))
        p.restore()

    def _mark(self, p, view, mk, chosen):
        """Marked squares: tinted, edged round the outside (dashed when only
        the DM sees them), with their sign, and the note if there is one."""
        s = view.scale
        _k, _name, colour, sign = M.mark_style(mk.get("kind"))
        cells = set(M.mark_cells(mk))
        if not cells:
            return
        col = QColor(colour)
        fill = QColor(col); fill.setAlpha(70)
        p.setPen(Qt.NoPen); p.setBrush(fill)
        for x, y in cells:
            p.drawRect(QRectF(view.to_s(x, y), view.to_s(x + 1, y + 1)))
        edge = QColor(SELECT) if chosen else col
        p.setPen(QPen(edge, max(1.5, s * 0.06), Qt.SolidLine if mk.get("who") == "all" else Qt.DashLine, Qt.FlatCap))
        for x, y in cells:
            if (x, y - 1) not in cells:
                p.drawLine(view.to_s(x, y), view.to_s(x + 1, y))
            if (x, y + 1) not in cells:
                p.drawLine(view.to_s(x, y + 1), view.to_s(x + 1, y + 1))
            if (x - 1, y) not in cells:
                p.drawLine(view.to_s(x, y), view.to_s(x, y + 1))
            if (x + 1, y) not in cells:
                p.drawLine(view.to_s(x + 1, y), view.to_s(x + 1, y + 1))
        # the sign in its first square (top, then left)
        x, y = min(cells, key=lambda c: (c[1], c[0]))
        c = view.to_s(x + 0.5, y + 0.5)
        if s >= 12:
            r = max(6.0, s * 0.22)
            p.save(); self.upright(p, view, c)
            p.setPen(QPen(QColor("#000000"), 1)); p.setBrush(col); p.drawEllipse(c, r, r)
            f = QFont(); f.setPixelSize(max(8, int(r * 1.3))); f.setBold(True); p.setFont(f)
            p.setPen(QColor("#000000" if QColor(colour).lightness() > 140 else "#ffffff"))
            p.drawText(QRectF(c.x() - r, c.y() - r, r * 2, r * 2), Qt.AlignCenter, sign)
            note = (mk.get("note") or "").strip()
            if note and s >= 16:
                f = QFont(); f.setPixelSize(max(9, min(13, int(s * 0.27)))); f.setBold(True); p.setFont(f)
                fm = QFontMetricsF(f)
                txt = fm.elidedText(note, Qt.ElideRight, s * 5)
                tw = fm.horizontalAdvance(txt) + 8
                box = QRectF(c.x() + r + 3, c.y() - fm.height() / 2, tw, fm.height() + 1)
                p.setPen(Qt.NoPen); p.setBrush(QColor(0, 0, 0, 170)); p.drawRoundedRect(box, 3, 3)
                p.setPen(QColor("#ffffff")); p.drawText(box, Qt.AlignCenter, txt)
            p.restore()

    def _twinkle(self, p, view, tw, chosen, phase=None):
        """A glint: a four-pointed star. On the players' map (phase: seconds)
        it pulses and turns, with small sparks round it."""
        s = view.scale
        c = view.to_s(tw["x"], tw["y"])
        col = QColor(tw.get("colour") or M.TWINKLE_COLOURS[0])
        p.save(); self.upright(p, view, c)
        pulse = 1.0 if phase is None else 0.75 + 0.3 * math.sin(phase * 4.2)
        turn = 0.0 if phase is None else phase * 40
        R = max(8.0, s * 0.42) * pulse

        def star(r, rot, alpha):
            path = QPainterPath()
            for i in range(8):
                a = math.radians(rot + i * 45 - 90)
                rad = r if i % 2 == 0 else r * 0.22
                pt = c + QPointF(math.cos(a) * rad, math.sin(a) * rad)
                path.moveTo(pt) if i == 0 else path.lineTo(pt)
            path.closeSubpath()
            g = QColor(col); g.setAlpha(alpha)
            p.setBrush(g); p.drawPath(path)
        glow = QColor(col); glow.setAlpha(55 if phase is None else int(40 + 50 * pulse))
        p.setPen(Qt.NoPen); p.setBrush(glow); p.drawEllipse(c, R * 0.75, R * 0.75)
        star(R, turn, 245)
        if phase is not None:
            for i in range(3):
                a = math.radians(phase * 70 + i * 120)
                k = 0.5 + 0.5 * math.sin(phase * 3 + i * 2.1)
                pt = c + QPointF(math.cos(a) * R * 1.25, math.sin(a) * R * 1.25)
                g = QColor(col); g.setAlpha(int(200 * k))
                p.setBrush(g); p.drawEllipse(pt, max(1.5, R * 0.09), max(1.5, R * 0.09))
        if chosen:
            p.setPen(QPen(QColor(SELECT), 2, Qt.DashLine)); p.setBrush(Qt.NoBrush)
            p.drawEllipse(c, R * 1.1, R * 1.1)
        elif phase is None:
            p.setPen(QPen(QColor(0, 0, 0, 160), 1)); p.setBrush(Qt.NoBrush)
            p.drawEllipse(c, R * 0.75, R * 0.75)
        p.restore()

    def _stairs(self, p, view, m, fid, st, chosen):
        s = view.scale
        r = QRectF(view.to_s(st["x"], st["y"]), view.to_s(st["x"] + st["w"], st["y"] + st["h"]))
        dx, dy = M.DIRS[st["dir"]]
        c = r.center()
        half = QPointF(dx * r.width() / 2, dy * r.height() / 2)
        g = QLinearGradient(c - half, c + half)          # bottom (dark) to top (light)
        g.setColorAt(0, QColor("#15181d")); g.setColorAt(1, QColor("#b8bfca"))
        p.setPen(QPen(QColor(SELECT if chosen else "#868e96"), 2 if chosen else 1))
        p.setBrush(QBrush(g))
        p.drawRect(r)
        if st.get("kind", "stairs") == "stairs":
            # a step every quarter square, across the way up
            p.setPen(QPen(QColor(0, 0, 0, 120), max(1.0, s / 28)))
            if dx:
                n = int(st["w"] * 4)
                for i in range(1, n):
                    x = r.left() + r.width() * i / n
                    p.drawLine(QPointF(x, r.top()), QPointF(x, r.bottom()))
            else:
                n = int(st["h"] * 4)
                for i in range(1, n):
                    y = r.top() + r.height() * i / n
                    p.drawLine(QPointF(r.left(), y), QPointF(r.right(), y))
        # which way is up, and where it goes
        other = st.get("to") if st.get("floor") == fid else st.get("floor")
        lv = {f["id"]: f["level"] for f in m["floors"]}
        here = lv.get(fid, 0)
        name = M.floor_name(m, other) if other else ""
        up = lv.get(other, here + 1) > here if other else True
        if s >= 14:
            f = QFont(); f.setPixelSize(max(9, int(s * 0.32))); f.setBold(True)
            p.setFont(f)
            txt = ("▲ " if up else "▼ ") + (name or ("Up" if st.get("kind") == "stairs" else "Slope up"))
            fm = QFontMetricsF(f)
            tw = fm.horizontalAdvance(txt) + 8
            self._later.append((c, txt, f))

    def _area(self, p, view, m, a, chosen):
        s = view.scale
        col = QColor(a.get("colour", "#e8590c"))
        fill = QColor(col); fill.setAlpha(110 if a.get("colour") == "#343a40" else 70)
        p.setPen(Qt.NoPen); p.setBrush(fill)
        for x, y in self.area_cells(m, a):
            p.drawRect(QRectF(view.to_s(x, y), view.to_s(x + 1, y + 1)))
        edge = QColor(col); edge.setAlpha(255)
        wall = a.get("name") in M.WALL_SPELLS and a["shape"] in M.WALL_SHAPES
        if wall:
            # a wall of fire: its squares, its hot side's (fainter), and the
            # wall itself a foot thick, a thin glow on its hot side
            warm = QColor(col); warm.setAlpha(44); p.setBrush(warm)
            for x, y in self.hot_cells(m, a):
                p.drawRect(QRectF(view.to_s(x, y), view.to_s(x + 1, y + 1)))
            path = self.wall_path(m, a)
            glow = QColor(col); glow.setAlpha(150)
            gp = QPen(glow, max(1.5, s * 0.06)); gp.setCapStyle(Qt.FlatCap)
            p.setPen(gp)
            for x0, y0, x1, y1, nx, ny in path:
                p.drawLine(view.to_s(x0 + nx * .14, y0 + ny * .14), view.to_s(x1 + nx * .14, y1 + ny * .14))
            wp = QPen(QColor(SELECT) if chosen else edge, max(2.5, s * 0.1)); wp.setCapStyle(Qt.RoundCap)
            p.setPen(wp)
            for x0, y0, x1, y1, _nx, _ny in path:
                p.drawLine(view.to_s(x0, y0), view.to_s(x1, y1))
        else:
            poly = QPolygonF([view.to_s(x, y) for x, y in M.area_outline(a)])
            pen = QPen(QColor(SELECT) if chosen else edge, 2.4 if chosen else 1.6, Qt.DashLine)
            p.setPen(pen); p.setBrush(Qt.NoBrush)
            p.drawPolygon(poly)
        o = view.to_s(a["x"], a["y"])
        p.setPen(QPen(QColor("#000000"), 1)); p.setBrush(edge)
        p.drawEllipse(o, max(3.0, s * 0.12), max(3.0, s * 0.12))
        if s >= 12:
            f = QFont(); f.setPixelSize(max(9, int(s * 0.3))); f.setBold(True); p.setFont(f)
            fm = QFontMetricsF(f)
            txt = a.get("name") or "Area"
            tw = fm.horizontalAdvance(txt) + 8
            if a["shape"] in ("sphere", "cylinder", "ring"):
                at = o                          # (over its middle, which is its point of origin)
                box = QRectF(o.x() - tw / 2, o.y() - s * 0.2 - fm.height() - 2, tw, fm.height() + 2)
            else:
                # in the middle of it, clear of whoever it starts from
                pts = M.area_outline(a)
                at = view.to_s(sum(x for x, _y in pts) / len(pts), sum(y for _x, y in pts) / len(pts))
                box = QRectF(at.x() - tw / 2, at.y() - (fm.height() + 2) / 2, tw, fm.height() + 2)
            p.save(); self.upright(p, view, at)
            p.setPen(Qt.NoPen); p.setBrush(QColor(0, 0, 0, 160)); p.drawRoundedRect(box, 4, 4)
            p.setPen(QColor("#ffffff")); p.drawText(box, Qt.AlignCenter, txt)
            p.restore()

    def _piece(self, p, view, ctx, pc, area_colour):
        s = view.scale
        cx, cy = M.piece_centre(pc)
        c = view.to_s(cx, cy)
        d = M.SIZE_DRAW.get(pc.get("size", "Medium"), 0.9) * s
        r = QRectF(c.x() - d / 2, c.y() - d / 2, d, d)
        p.save(); self.upright(p, view, c)        # the portrait and the chess piece stand up
        rec, mx, name = ctx["record"](pc)
        down = rec is not None and rec.get("hp", 1) <= 0
        turn = ctx.get("turn")
        is_turn = turn is not None and ((pc.get("entry") and turn == ("entry", pc["entry"]))
                                         or (pc.get("pc") and turn == ("pc", pc["pc"])))
        if is_turn:
            p.setPen(QPen(QColor(TURN), max(2.5, s * 0.09))); p.setBrush(Qt.NoBrush)
            p.drawEllipse(r.adjusted(-s * 0.08, -s * 0.08, s * 0.08, s * 0.08))
        if area_colour:
            p.setPen(QPen(QColor(area_colour), max(2.5, s * 0.1))); p.setBrush(Qt.NoBrush)
            p.drawEllipse(r.adjusted(-s * 0.16, -s * 0.16, s * 0.16, s * 0.16))
        if pc.get("pc"):
            from dnd_app.ui_desktop.portrait import _paint
            from dnd_app.data.class_colors import class_color
            char = ctx["char"](pc["pc"]) or {"name": name}
            st = ctx["stats"](pc["pc"]) or {}
            ring = class_color(st.get("first_class", "")) or "#868e96"
            if QColor(ring).lightness() < 50:
                ring = "#8f8da8"           # a black checker needs a visible rim
            # the checker: a disc in the class colour, the portrait on top
            p.setPen(Qt.NoPen); p.setBrush(QColor(ring))
            p.drawEllipse(r)
            inner = r.adjusted(d * 0.13, d * 0.13, -d * 0.13, -d * 0.13)
            p.save(); _paint(p, inner, char, self.picture(char)); p.restore()
        else:
            e = ctx["entry"](pc.get("entry")) or {}
            fill, ring, ink = ALLY if e.get("kind") == "ally" else ENEMY
            p.setPen(QPen(QColor(ring), max(1.5, d * 0.07))); p.setBrush(QColor(fill))
            p.drawEllipse(r.adjusted(d * 0.035, d * 0.035, -d * 0.035, -d * 0.035))
            f = QFont(); f.setPixelSize(max(8, int(d * 0.62))); p.setFont(f)
            p.setPen(QColor(ink))
            p.drawText(r.adjusted(0, -d * 0.03, 0, 0), Qt.AlignCenter, GLYPH.get(e.get("piece", "pawn"), GLYPH["pawn"]))
        if down:
            p.setPen(Qt.NoPen); p.setBrush(QColor(0, 0, 0, 150)); p.drawEllipse(r)
            p.setPen(QPen(QColor("#ff6b6b"), max(2.0, d * 0.08), Qt.SolidLine, Qt.RoundCap))
            k = d * 0.22
            p.drawLine(c + QPointF(-k, -k), c + QPointF(k, k)); p.drawLine(c + QPointF(-k, k), c + QPointF(k, -k))
        elif rec is not None and mx and rec.get("hp", mx) <= mx // 2:
            # bloodied: an amber notch at the top left
            p.setPen(QPen(QColor("#000000"), 1)); p.setBrush(QColor("#f59f00"))
            p.drawEllipse(QPointF(r.left() + d * 0.15, r.top() + d * 0.15), max(3.0, d * 0.1), max(3.0, d * 0.1))
        conds = (rec or {}).get("conds", [])
        if conds and s >= 14:
            q = QPointF(r.right() - d * 0.12, r.top() + d * 0.12)
            rad = max(5.0, d * 0.16)
            p.setPen(QPen(QColor("#000000"), 1)); p.setBrush(QColor("#9c36b5"))
            p.drawEllipse(q, rad, rad)
            f = QFont(); f.setPixelSize(max(8, int(rad * 1.3))); f.setBold(True); p.setFont(f)
            p.setPen(QColor("#ffffff"))
            p.drawText(QRectF(q.x() - rad, q.y() - rad, rad * 2, rad * 2), Qt.AlignCenter, str(len(conds)))
        if ("piece", pc["id"]) in ctx["sel"]:
            p.setPen(QPen(QColor(SELECT), max(2.0, s * 0.07), Qt.DashLine)); p.setBrush(Qt.NoBrush)
            p.drawEllipse(r.adjusted(-s * 0.1, -s * 0.1, s * 0.1, s * 0.1))
        p.restore()

    @staticmethod
    def short_name(name):
        """A name cut down to fit: "Goblin 6" -> "Gob 6", "Brannoc Redhelm" -> "Brannoc"."""
        words = name.split()
        if len(words) >= 2 and words[-1].isdigit():
            return f"{words[0][:3]} {words[-1]}"
        return words[0] if words else name

    def _labels(self, p, view, ctx, pieces):
        """The names under the pieces and the stairs' signs, each put where it
        doesn't cover another or a piece: below, above, right or left; a
        name that fits nowhere is shortened, then left off (unless picked)."""
        s = view.scale
        t = p.transform()
        k = math.hypot(t.m11(), t.m12()) or 1.0          # (a thumbnail's painter is scaled)
        circles = {}
        for pc in pieces:
            cx, cy = M.piece_centre(pc)
            d = M.SIZE_DRAW.get(pc.get("size", "Medium"), 0.9) * s
            sc = t.map(view.to_s(cx, cy))
            circles[pc["id"]] = (view.to_s(cx, cy), sc, d, QRectF(sc.x() - d * k / 2, sc.y() - d * k / 2, d * k, d * k))
        placed = []

        def fits(rect, own=None):
            return not any(rect.intersects(r) for r in placed) and \
                not any(rect.intersects(cr[3].adjusted(2, 2, -2, -2)) for i, cr in circles.items() if i != own)

        def draw(c, box, txt, alpha, radius):
            p.save(); self.upright(p, view, c)
            p.setPen(Qt.NoPen); p.setBrush(QColor(0, 0, 0, alpha)); p.drawRoundedRect(box, radius, radius)
            p.setPen(QColor("#ffffff")); p.drawText(box, Qt.AlignCenter, txt)
            p.restore()

        def screen(c, box):
            sc = t.map(c)
            return QRectF(sc.x() + (box.x() - c.x()) * k, sc.y() + (box.y() - c.y()) * k, box.width() * k, box.height() * k)

        for c, txt, f in self._later:                        # the stairs' signs
            p.setFont(f); fm = QFontMetricsF(f)
            tw, th = fm.horizontalAdvance(txt) + 8, fm.height() + 2
            for dy in (0, -th - 2, th + 2):
                box = QRectF(c.x() - tw / 2, c.y() - th / 2 + dy, tw, th)
                if fits(screen(c, box)):
                    break
            else:
                box = QRectF(c.x() - tw / 2, c.y() - th / 2, tw, th)
            placed.append(screen(c, box)); draw(c, box, txt, 150, 4)
        if not ctx.get("labels", True):
            return
        turn = ctx.get("turn")
        key = (lambda pc: (("piece", pc["id"]) not in ctx["sel"],
                           not (turn and pc.get("pc" if turn[0] == "pc" else "entry") == turn[1])))
        for pc in sorted(pieces, key=key):
            chosen = ("piece", pc["id"]) in ctx["sel"]
            if s < 24 and not chosen:
                continue
            name = ctx["record"](pc)[2]
            c, _sc, d, _r = circles[pc["id"]]
            f = QFont(); f.setPixelSize(max(9, min(13, int(s * 0.27)))); f.setBold(True); p.setFont(f)
            fm = QFontMetricsF(f)
            th = fm.height() + 1
            spot = None
            for txt in dict.fromkeys((fm.elidedText(name, Qt.ElideRight, max(s * 2.2, d * 1.2)), self.short_name(name))):
                tw = fm.horizontalAdvance(txt) + 8
                for bx, by in ((-tw / 2, d / 2 + 1), (-tw / 2, -d / 2 - 1 - th),
                               (d / 2 + 2, -th / 2), (-d / 2 - 2 - tw, -th / 2)):
                    box = QRectF(c.x() + bx, c.y() + by, tw, th)
                    if fits(screen(c, box), pc["id"]):
                        spot = (box, txt)
                        break
                if spot:
                    break
            if spot is None:
                if not chosen:
                    continue                                 # (crowded out: hover or pick it to see who)
                txt = fm.elidedText(name, Qt.ElideRight, max(s * 2.2, d * 1.2)); tw = fm.horizontalAdvance(txt) + 8
                spot = (QRectF(c.x() - tw / 2, c.y() + d / 2 + 1, tw, th), txt)
            placed.append(screen(c, spot[0])); draw(c, spot[0], spot[1], 170, 3)


# ── the canvas ──────────────────────────────────────────────────────────────

class OnOff(QAbstractButton):
    """An on/off switch: a pill with its knob at one end and On or Off at
    the other (the same one for every light)."""

    def __init__(self, on, name, tip=""):
        super().__init__()
        self.setCheckable(True); self.setChecked(bool(on))
        self.setFixedSize(68, 28); self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAccessibleName(name)
        if tip:
            self.setToolTip(tip)

    def sizeHint(self):
        return QSize(68, 28)

    def paintEvent(self, _e):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        on = self.isChecked()
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        p.setPen(QPen(QColor(GOLD if self.hasFocus() else BORDER2), 2 if self.hasFocus() else 1))
        p.setBrush(QColor(GOLD if on else SURF3)); p.drawRoundedRect(r, 13, 13)
        k = r.height() - 6
        knob = QRectF(r.right() - k - 3 if on else r.left() + 3, r.top() + 3, k, k)
        p.setPen(Qt.NoPen); p.setBrush(QColor(BG if on else TEXT2)); p.drawEllipse(knob)
        f = QFont(self.font()); f.setPixelSize(FS_SMALL); f.setBold(True); p.setFont(f)
        p.setPen(QColor(BG if on else TEXT))
        text = QRectF(r.left() + 8, r.top(), r.width() - k - 14, r.height()) if on else \
            QRectF(knob.right() + 4, r.top(), r.right() - knob.right() - 10, r.height())
        p.drawText(text, Qt.AlignCenter, "On" if on else "Off")


class MapCanvas(QWidget):
    """The map you build on and run the fight on."""

    def __init__(self, page):
        super().__init__(page)
        self.page = page
        self.board = Board()
        self.scale = 34.0
        self.ox, self.oy = 20.0, 20.0
        self.rot = 0.0              # the view turned, in degrees (middle-drag)
        self._turn = None           # (start x, start rot, the map point in the middle, moved)
        self._trace = []            # the Trace tool's points so far
        self.tool = "select"
        self._drag = None           # what the left button is doing
        self._pan = None            # (start pos, ox, oy, moved)
        self._chain = None          # the Wall tool's last corner
        self._hover = (0.0, 0.0)
        self._fitted = False
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAcceptDrops(True)
        self.setMinimumSize(300, 240)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setAccessibleName("Battle map")

    # coordinates: the map is drawn scaled, then turned by rot and moved
    # to ox, oy; to_s is a point on the scaled map (what the painter draws
    # in), to_w the same point on the widget, to_u a widget point back on
    # the map (in squares)
    def to_s(self, x, y):
        return QPointF(x * self.scale, y * self.scale)

    def to_w(self, x, y):
        a = math.radians(self.rot)
        px, py = x * self.scale, y * self.scale
        return QPointF(self.ox + px * math.cos(a) - py * math.sin(a), self.oy + px * math.sin(a) + py * math.cos(a))

    def to_u(self, pt):
        a = math.radians(-self.rot)
        dx, dy = pt.x() - self.ox, pt.y() - self.oy
        return ((dx * math.cos(a) - dy * math.sin(a)) / self.scale, (dx * math.sin(a) + dy * math.cos(a)) / self.scale)

    def _keep(self, u, at):
        """Move the view so the map point u is at the widget point at."""
        w = self.to_w(*u)
        self.ox += at.x() - w.x(); self.oy += at.y() - w.y()

    def moved_by(self, dx, dy):
        """Everything on the map moved dx, dy squares (it grew left or up):
        move the view with it, so nothing seems to jump."""
        a = math.radians(self.rot)
        ux, uy = dx * self.scale, dy * self.scale
        self.ox -= ux * math.cos(a) - uy * math.sin(a)
        self.oy -= ux * math.sin(a) + uy * math.cos(a)
        self.update()

    def _outside_grid(self, p, m):
        """Faint squares past the map's edge: there's room to build there."""
        if self.scale < 9 or not m.get("grid", True):
            return
        pts = [self.to_u(QPointF(x, y)) for x in (0, self.width()) for y in (0, self.height())]
        x0 = max(-REACH, math.floor(min(q[0] for q in pts))); x1 = min(m["w"] + REACH, math.ceil(max(q[0] for q in pts)))
        y0 = max(-REACH, math.floor(min(q[1] for q in pts))); y1 = min(m["h"] + REACH, math.ceil(max(q[1] for q in pts)))
        p.setPen(QPen(QColor(255, 255, 255, 12), 1))
        for x in range(x0, x1 + 1):
            p.drawLine(self.to_s(x, y0), self.to_s(x, y1))
        for y in range(y0, y1 + 1):
            p.drawLine(self.to_s(x0, y), self.to_s(x1, y))

    def fit(self):
        m = self.page.map()
        if not m or self.width() < 50:
            return
        s = min((self.width() - 30) / max(1, m["w"]), (self.height() - 30) / max(1, m["h"]))
        self.scale = max(4.0, min(80.0, s))
        self.rot = 0.0
        self.ox = (self.width() - m["w"] * self.scale) / 2
        self.oy = (self.height() - m["h"] * self.scale) / 2
        self.update()

    def centre_on(self, x, y):
        self._keep((x, y), QPointF(self.width() / 2, self.height() / 2))
        self.update()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if not self._fitted and self.width() > 100:
            self._fitted = True
            self.fit()
        self.page.place_huds()

    def set_tool(self, tool):
        if self._trace and self.tool == "trace":
            self.page.add_line(self._trace)
        self.tool = tool
        self._chain = None
        self._trace = []
        self._drag = None
        self.setCursor(Qt.ArrowCursor if tool == "select" else Qt.CrossCursor)
        self.update()

    # ── drawing ───────────────────────────────────────────────────────────
    def paintEvent(self, _e):
        p = QPainter(self)
        self.draw(p)
        self.page.place_stairs_hud()

    def draw(self, p, still=False):
        """The map, onto p (the canvas, or a picture of the map: still)."""
        p.fillRect(self.rect(), QColor("#07090c"))
        m = self.page.map()
        if not m or (self.page.in_3d() and not still):
            p.end()
            return
        p.translate(self.ox, self.oy)
        p.rotate(self.rot)
        self._outside_grid(p, m)
        self.board.paint(p, self, self.page.ctx())
        self._paint_tool(p, m)
        from dnd_app.ui_desktop.dm_players import paint_pings
        paint_pings(p, self, self.page.players.pings, m["id"], self.page.fid())
        p.resetTransform()
        if still:
            p.end()
            return
        if self.tool in HINTS:
            self._banner(p, HINTS[self.tool])
        if self.rot:
            self._tag(p, None, f"Turned {round(self.rot) % 360}°  ·  Fit puts it straight", at_w=QPointF(10, 10))
        p.end()

    def _banner(self, p, txt):
        f = QFont(); f.setPixelSize(FS_SMALL); f.setBold(True); p.setFont(f)
        fm = QFontMetricsF(f)
        w = min(self.width() - 20, fm.horizontalAdvance(txt) + 24)
        r = QRectF((self.width() - w) / 2, 62, w, fm.height() * 3 + 4)        # under the turn
        p.setPen(QPen(QColor(SELECT), 1)); p.setBrush(QColor(0, 0, 0, 215)); p.drawRoundedRect(r, 8, 8)
        p.setPen(QColor("#ffffff")); p.drawText(r.adjusted(12, 2, -12, -2), Qt.AlignCenter | Qt.TextWordWrap, txt)

    def _paint_walk(self, p):
        """The way the creature picked would walk to the square under the
        pointer, and how far that is."""
        if self.tool != "select" or self._drag is not None or self.page.walking:
            return
        w = self.page.walk_preview(*self._hover)
        if not w:
            return
        pc, path, ft = w
        n = M.SIZE_SQUARES.get(pc.get("size", "Medium"), 1) / 2
        s = self.scale
        pen = QPen(QColor(GOLD), max(2.0, s * 0.07), Qt.DashLine); pen.setCapStyle(Qt.RoundCap)
        p.setPen(pen); p.setBrush(Qt.NoBrush)
        pts = [self.to_s(x + n, y + n) for x, y in path]
        for a, b in zip(pts, pts[1:]):
            p.drawLine(a, b)
        p.setPen(Qt.NoPen); p.setBrush(QColor(GOLD))
        for q in pts[1:-1]:
            p.drawEllipse(q, max(2.0, s * 0.06), max(2.0, s * 0.06))
        end = pts[-1]
        p.setPen(QPen(QColor(GOLD), 2)); p.setBrush(QColor(242, 203, 94, 60))
        p.drawEllipse(end, n * s * 0.85, n * s * 0.85)
        f = QFont(); f.setPixelSize(max(11, min(14, int(s * 0.32)))); f.setBold(True); p.setFont(f)
        fm = QFontMetricsF(f)
        txt = f"{ft} ft"
        tw, th = fm.horizontalAdvance(txt) + 16, fm.height() + 6
        box = QRectF(end.x() + n * s + 4, end.y() - th / 2, tw, th)
        p.save(); self.board.upright(p, self, end)
        p.setPen(Qt.NoPen); p.setBrush(QColor(SURF)); p.drawRoundedRect(box, th / 2, th / 2)
        p.setPen(QPen(QColor(GOLD), 1.5)); p.setBrush(Qt.NoBrush); p.drawRoundedRect(box, th / 2, th / 2)
        p.setPen(QColor(GOLD2)); p.drawText(box, Qt.AlignCenter, txt)
        p.restore()

    def _paint_tool(self, p, m):
        self._paint_walk(p)
        s = self.scale
        hx, hy = self._hover
        d = self._drag
        if self.tool == "wall" and self._chain is not None:
            ax, ay = self._chain
            bx, by = M.snap_line(ax, ay, round(hx), round(hy))
            p.setPen(QPen(QColor(SELECT), max(2.0, s * 0.12), Qt.DashLine, Qt.RoundCap))
            p.drawLine(self.to_s(ax, ay), self.to_s(bx, by))
            n = max(abs(bx - ax), abs(by - ay))
            self._tag(p, self.to_s(bx, by), f"{n * 5} ft")
        if self.tool == "trace":
            pts = [self.to_s(x, y) for x, y in self._trace]
            kind = self.page.line_kind()
            col = QColor(WALL if kind == "wall" else CLIFF if kind == "cliff" else LEAF)
            hov = self.to_s(*self._snap_trace(hx, hy))
            p.setPen(QPen(col, max(2.0, s * 0.12), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)); p.setBrush(Qt.NoBrush)
            if len(pts) > 1:
                p.drawPolyline(QPolygonF(pts))
            if pts:
                p.setPen(QPen(QColor(SELECT), max(2.0, s * 0.1), Qt.DashLine, Qt.RoundCap))
                p.drawLine(pts[-1], hov)
                if len(pts) > 2 and math.hypot(hx - self._trace[0][0], hy - self._trace[0][1]) < 0.35:
                    p.setPen(QPen(QColor(SELECT), 2)); p.drawEllipse(pts[0], 9, 9)    # click to close it
            p.setPen(QPen(QColor(SELECT), 2)); p.drawEllipse(hov, 4, 4)
            if getattr(self, "_trace_snap", None):     # it's snapped on: show where
                p.setPen(QPen(QColor(TURN), 2)); p.setBrush(Qt.NoBrush)
                if self._trace_snap == "end":
                    p.drawRect(QRectF(hov.x() - 7, hov.y() - 7, 14, 14))
                else:
                    p.drawEllipse(hov, 8, 8)
        if d and d.get("kind") == "fog":
            x0, y0, x1, y1 = self._cell_rect(d["start"], (hx, hy))
            col = QColor(TURN if self.page.fog_show() else "#868e96")
            fill = QColor(col); fill.setAlpha(50)
            p.setPen(QPen(col, 1.5, Qt.DashLine)); p.setBrush(fill)
            p.drawRect(QRectF(self.to_s(x0, y0), self.to_s(x1, y1)))
        if self.tool == "light" and not d:
            self.board._light(p, self, {**self.page.light_preset(), "x": math.floor(hx) + 0.5,
                                        "y": math.floor(hy) + 0.5}, True, self.page.map(), self.page.fid())
        if self.tool == "twinkle" and not d:
            self.board._twinkle(p, self, {"x": round(hx * 2) / 2, "y": round(hy * 2) / 2,
                                          "colour": self.page.twinkle_colour()}, True)
        if self.tool == "mark" and not d or d and d.get("kind") == "mark":
            n = self.page.mark_brush()
            x0, y0 = math.floor(hx) - (n - 1) // 2, math.floor(hy) - (n - 1) // 2
            kind = self.page.mark_kind()
            col = QColor("#ff6b6b" if kind is None else M.mark_style(kind)[2])
            p.setPen(QPen(col, 1.5, Qt.DashLine)); p.setBrush(Qt.NoBrush)
            p.drawRect(QRectF(self.to_s(x0, y0), self.to_s(x0 + n, y0 + n)))
        if self.tool == "block" and not d:
            self.board._prop(p, self, self.page.prop_at_point(hx, hy), True)
        if d and d.get("kind") == "block":
            pr = self.page.prop_from_drag(d["start"], (hx, hy))
            if pr:
                self.board._prop(p, self, pr, True)
                self._tag(p, self.to_s(hx, hy), f"{pr['w']:g} × {pr['d']:g} ft")
        if self.tool == "tree" and not d and self.page.env_model():
            p.setOpacity(0.6)
            self.board._prop_model(p, self, self.page.model_at(hx, hy, preview=True), False)
            p.setOpacity(1.0)
        elif self.tool == "tree" and not d:
            a = self.page.tree_at(hx, hy)
            fill = QColor("#2b8a3e"); fill.setAlpha(110)
            p.setPen(QPen(QColor(LEAF), 1.4, Qt.DashLine)); p.setBrush(fill)
            p.drawPolygon(QPolygonF([self.to_s(x, y) for x, y in a["pts"]]))
        if self.tool == "ground" and self.page.brush() and not d:
            n = self.page.brush()
            x0, y0 = math.floor(hx) - (n - 1) // 2, math.floor(hy) - (n - 1) // 2
            p.setPen(QPen(QColor(SELECT), 1.5, Qt.DashLine)); p.setBrush(Qt.NoBrush)
            p.drawRect(QRectF(self.to_s(x0, y0), self.to_s(x0 + n, y0 + n)))
        if d and d.get("kind") in ("calib", "measure"):
            a, b = self.to_s(*d["start"]), self.to_s(hx, hy)
            p.setPen(QPen(QColor(SELECT), 2, Qt.DashLine)); p.setBrush(QColor(34, 184, 207, 40))
            if d["kind"] == "calib":
                p.drawRect(QRectF(a, b).normalized())
            else:
                p.drawLine(a, b)
                p.drawEllipse(a, 4, 4); p.drawEllipse(b, 4, 4)
                L = math.hypot(hx - d["start"][0], hy - d["start"][1]) * 5
                self._tag(p, b, f"{L:.0f} ft now")
        if self.tool in ("wall",):
            c = self.to_s(round(hx), round(hy))
            p.setPen(QPen(QColor(SELECT), 2)); p.setBrush(Qt.NoBrush)
            p.drawEllipse(c, 4, 4)
        if self.tool in ("door", "erase") and not d:
            near = (M.door_spot(self.page.map(), self.page.fid(), hx, hy) if self.tool == "door"
                    else M.nearest_edge(hx, hy))
            if near and near[1] < (1.1 if self.tool == "door" else 0.3):
                a, b = M.edge_points(near[0])
                p.setPen(QPen(QColor(SELECT if self.tool == "door" else "#ff6b6b"), max(3.0, s * 0.16),
                              Qt.SolidLine, Qt.RoundCap))
                p.drawLine(self.to_s(*a), self.to_s(*b))
        if d and d.get("kind") in ("rect", "band"):
            x0, y0, x1, y1 = self._cell_rect(d["start"], (hx, hy)) if d["kind"] == "rect" else (
                min(d["start"][0], hx), min(d["start"][1], hy), max(d["start"][0], hx), max(d["start"][1], hy))
            r = QRectF(self.to_s(x0, y0), self.to_s(x1, y1))
            col = QColor("#ff6b6b" if self.tool == "erase" else SELECT)
            fill = QColor(col); fill.setAlpha(40)
            p.setPen(QPen(col, 1.5, Qt.DashLine)); p.setBrush(fill)
            p.drawRect(r)
            if d["kind"] == "rect":
                self._tag(p, self.to_s(max(x0, x1), max(y0, y1)), f"{(x1 - x0) * 5} × {(y1 - y0) * 5} ft")
                if self.tool == "stairs":
                    st = self._stairs_from(d["start"], (hx, hy))
                    self.board._stairs(p, self, m, self.page.fid(), st, True)
        if d and d.get("kind") == "area":
            a = self.page.area_preview(d["origin"], (hx, hy))
            self.board._area(p, self, m, a, True)
            aim = f" · {int(a.get('angle', 0)) % 360}°" if a["shape"] in ("cone", "line", "cube") else ""
            self._tag(p, self.to_s(hx, hy), f"{a['name']}: {a['size']} ft {a['shape']}{aim}", off=(12, 12))
        if d and d.get("kind") == "move" and d.get("moved") and d.get("lead"):
            pc = d["lead"]
            ox, oy = d["orig_xy"][pc["id"]]
            self._tag(p, self.to_s(*M.piece_centre(pc)), f"{M.distance_ft(ox, oy, pc['x'], pc['y'])} ft",
                      off=(s * 0.6, -s * 0.6))
        if d and d.get("kind") == "move" and d.get("region") and d.get("moved"):
            x0, y0, x1, y1 = d["region"]
            dx, dy = d["delta"]
            p.setPen(QPen(QColor(SELECT), 1.5, Qt.DashLine)); p.setBrush(Qt.NoBrush)
            p.drawRect(QRectF(self.to_s(x0 + dx, y0 + dy), self.to_s(x1 + dx, y1 + dy)))
        region = self.page.region()
        if region and not (d and d.get("kind") == "move" and d.get("moved")):
            x0, y0, x1, y1 = region
            p.setPen(QPen(QColor(SELECT), 1.2, Qt.DashLine)); p.setBrush(Qt.NoBrush)
            p.drawRect(QRectF(self.to_s(x0, y0), self.to_s(x1, y1)))

    def _tag(self, p, at, txt, off=(10, -10), at_w=None):
        """A label by a point on the map (or at a widget point), always
        upright and the same size on screen."""
        if at_w is None:
            at_w = p.transform().map(at) + QPointF(*off)
        p.save(); p.resetTransform()
        f = QFont(); f.setPixelSize(FS_SMALL); f.setBold(True); p.setFont(f)
        fm = QFontMetricsF(f)
        r = QRectF(at_w.x(), at_w.y(), fm.horizontalAdvance(txt) + 12, fm.height() + 6)
        p.setPen(Qt.NoPen); p.setBrush(QColor(0, 0, 0, 200)); p.drawRoundedRect(r, 4, 4)
        p.setPen(QColor("#ffffff")); p.drawText(r, Qt.AlignCenter, txt)
        p.restore()

    def _snap_trace(self, x, y):
        """Where a traced point lands: Shift keeps to grid corners; else it's
        pulled gently onto a wall's end or line close by (Alt: not at all)."""
        from PySide6.QtWidgets import QApplication
        mods = QApplication.keyboardModifiers()
        self._trace_snap = None
        if mods & Qt.ShiftModifier:
            return (round(x), round(y))
        if not mods & Qt.AltModifier:
            # a fifth of a square to an end, a tenth to a line; never more than a few pixels on screen
            px = 1 / max(self.scale, 1)
            hit = M.wall_snap(self.page.map(), self.page.fid(), x, y, min(0.2, 14 * px), min(0.1, 8 * px))
            if hit:
                self._trace_snap = hit[1]
                return hit[0]
        return (round(x * 20) / 20, round(y * 20) / 20)

    def finish_trace(self):
        if self._trace:
            self.page.add_line(self._trace)
        self._trace = []
        self.update()

    # ── helpers ───────────────────────────────────────────────────────────
    def _cell_rect(self, a, b):
        x0, x1 = sorted((math.floor(a[0]), math.floor(b[0])))
        y0, y1 = sorted((math.floor(a[1]), math.floor(b[1])))
        m = self.page.map()
        # past the map's edge is fine (it grows to fit), within reason
        x0, y0 = max(-REACH, x0), max(-REACH, y0)
        x1, y1 = min(m["w"] + REACH, x1 + 1), min(m["h"] + REACH, y1 + 1)
        return x0, y0, max(x0, x1), max(y0, y1)

    def _stairs_from(self, a, b):
        x0, y0, x1, y1 = self._cell_rect(a, b)
        dx, dy = b[0] - a[0], b[1] - a[1]
        if (x1 - x0) >= (y1 - y0):
            d = 1 if dx >= 0 else 3
        else:
            d = 2 if dy >= 0 else 0
        return M.new_stairs(self.page.fid(), x0, y0, x1 - x0, y1 - y0, d, self.page.stairs_kind(),
                            self.page.other_floor())

    def _piece_tip(self, ux, uy, gpos):
        """Hovering a creature: who it is and everything on it."""
        from PySide6.QtWidgets import QToolTip
        hit = self.hit(ux, uy)
        if not hit or hit[0] != "piece":
            if getattr(self, "_tip_for", None):
                QToolTip.hideText(); self._tip_for = None
            return
        if getattr(self, "_tip_for", None) == hit[1]:
            return
        self._tip_for = hit[1]
        pc = self.page.find("piece", hit[1])
        name, facts = self.page.piece_facts(pc)
        html = f"<b>{name}</b>" + "".join(f"<br><span style='color:{c}'>{t}</span>" for t, c in facts)
        QToolTip.showText(gpos, html, self)

    def hit(self, ux, uy):
        """What's under a point on this floor: a piece, an area's handle, a
        stair, an edge."""
        m, fid = self.page.map(), self.page.fid()
        for pc in reversed(m["pieces"]):
            if pc.get("floor") != fid:
                continue
            cx, cy = M.piece_centre(pc)
            if math.hypot(ux - cx, uy - cy) <= M.SIZE_DRAW.get(pc.get("size"), 0.9) / 2 + 0.05:
                return ("piece", pc["id"])
        for a in reversed(m["areas"]):
            if a.get("floor") == fid and math.hypot(ux - a["x"], uy - a["y"]) <= 0.45:
                return ("area", a["id"])
        for a in reversed(m["areas"]):
            # a wall of fire is a foot thin: anywhere along it, or in its squares, picks it
            if a.get("floor") == fid and a.get("name") in M.WALL_SPELLS and a.get("shape") in M.WALL_SHAPES:
                board = self.board
                if (math.floor(ux), math.floor(uy)) in board.area_cells(m, a) or any(
                        _to_segment(ux, uy, q[:4]) <= 0.3 for q in board.wall_path(m, a)):
                    return ("area", a["id"])
        for tw in reversed(m.get("twinkles", [])):
            if tw.get("floor") == fid and math.hypot(ux - tw["x"], uy - tw["y"]) <= 0.4:
                return ("twinkle", tw["id"])
        for lt in reversed(m.get("lights", [])):
            if lt.get("floor") == fid and math.hypot(ux - lt["x"], uy - lt["y"]) <= 0.35:
                return ("light", lt["id"])
        pr = M.prop_at(m, fid, ux, uy)
        if pr is not None:
            return ("prop", pr["id"])
        near = M.nearest_edge(ux, uy)
        if near and near[1] < 0.18 and near[0] in m["edges"][fid]:
            return ("edge", near[0])
        ln = M.nearest_line(m, fid, ux, uy)
        if ln and ln[1] < 0.2:
            return ("line", ln[0]["id"])
        for ln in reversed(m.get("lines", {}).get(fid, [])):
            if ln.get("closed") and ln.get("kind") == "foliage" and M._in_poly(ux, uy, ln["pts"]):
                return ("line", ln["id"])
        for st in reversed(M.stairs_on(m, fid)):
            if st["x"] <= ux <= st["x"] + st["w"] and st["y"] <= uy <= st["y"] + st["h"]:
                return ("stairs", st["id"])
        mk = M.mark_at(m, fid, ux, uy)
        if mk is not None:
            return ("mark", mk["id"])
        return None

    # ── the mouse ─────────────────────────────────────────────────────────
    def mousePressEvent(self, e):
        self.setFocus()
        pos = e.position()
        ux, uy = self.to_u(pos)
        if e.button() == Qt.RightButton:
            self._pan = (pos, self.ox, self.oy, False, e.button())
            return
        if e.button() == Qt.MiddleButton:
            # turning the view round the middle of the window
            mid = QPointF(self.width() / 2, self.height() / 2)
            self._turn = (pos.x(), self.rot, self.to_u(mid), False)
            return
        if e.button() != Qt.LeftButton:
            return
        page = self.page
        ctrl = bool(e.modifiers() & Qt.ControlModifier)
        if e.modifiers() & Qt.AltModifier:
            page.players.ping(page.map()["id"], page.fid(), ux, uy)      # both maps see it
            return
        t = self.tool
        if t == "select":
            hit = self.hit(ux, uy)
            if hit and hit[0] == "area" and not ctrl and page.walk_preview(ux, uy):
                hit = None          # (a creature picked walks into a spell's area: picking the area is for its dot or line)
            if hit:
                if ctrl:
                    page.toggle_select(hit)
                    return
                if hit not in page.sel:
                    page.set_selection({hit})
                self._start_move(ux, uy)
            else:
                walk = None if ctrl else page.walk_preview(ux, uy)
                if not ctrl and walk is None:
                    page.set_selection(set())
                self._drag = {"kind": "band", "start": (ux, uy), "ctrl": ctrl, "walk": walk}
        elif t == "ground" and page.brush():
            page.push_undo()
            self._drag = {"kind": "brush", "done": set()}
            self._brush(ux, uy)
        elif t in ("room", "ground", "stairs"):
            self._drag = {"kind": "rect", "start": (ux, uy)}
        elif t == "trace":
            pt = self._snap_trace(ux, uy)
            if len(self._trace) > 2 and math.hypot(ux - self._trace[0][0], uy - self._trace[0][1]) < 0.35:
                page.add_line(self._trace, closed=True)
                self._trace = []
            elif not self._trace or pt != tuple(self._trace[-1]):
                self._trace.append(pt)
        elif t == "tree":
            if page.env_model():
                page.add_model(ux, uy)
            else:
                page.add_tree(ux, uy)
        elif t == "block":
            self._drag = {"kind": "block", "start": (ux, uy)}
        elif t in ("calib", "measure"):
            self._drag = {"kind": t, "start": (ux, uy)}
        elif t == "fog":
            self._drag = {"kind": "fog", "start": (ux, uy)}
        elif t == "light":
            page.add_light(math.floor(ux) + 0.5, math.floor(uy) + 0.5)
        elif t == "twinkle":
            page.add_twinkle(round(ux * 2) / 2, round(uy * 2) / 2)
        elif t == "mark":
            page.push_undo()
            self._drag = {"kind": "mark", "done": set(), "into": None}
            self._mark_brush(ux, uy)
        elif t == "picture":
            img = page.floor_image()
            if img:
                page.push_undo()
                self._drag = {"kind": "picture", "start": (ux, uy), "orig": (img.get("x", 0), img.get("y", 0))}
        elif t == "erase":
            self._drag = {"kind": "rect", "start": (ux, uy), "click": (ux, uy)}
        elif t == "wall":
            c = (round(ux), round(uy))
            if self._chain is not None and c != self._chain:
                page.add_wall(self._chain, c)
                self._chain = M.snap_line(*self._chain, *c)
            elif self._chain is None:
                self._chain = c
            self._drag = {"kind": "wall", "start": c}
        elif t == "door":
            near = M.door_spot(page.map(), page.fid(), ux, uy)      # (snaps to a wall nearby)
            if near:
                page.toggle_door(near[0])
        elif t == "area":
            o = (round(ux * 2) / 2, round(uy * 2) / 2)
            self._drag = {"kind": "area", "origin": o}
        self.update()

    def _brush(self, ux, uy):
        n = self.page.brush()
        x0, y0 = math.floor(ux) - (n - 1) // 2, math.floor(uy) - (n - 1) // 2
        cells = {(x, y) for x in range(x0, x0 + n) for y in range(y0, y0 + n)} - self._drag["done"]
        if cells:
            self._drag["done"] |= cells
            self.page.paint_ground(cells)

    def _mark_brush(self, ux, uy):
        n = self.page.mark_brush()
        x0, y0 = math.floor(ux) - (n - 1) // 2, math.floor(uy) - (n - 1) // 2
        cells = {(x, y) for x in range(x0, x0 + n) for y in range(y0, y0 + n)} - self._drag["done"]
        if cells:
            self._drag["done"] |= cells
            self._drag["into"] = self.page.paint_mark(cells, self._drag["into"])

    def _start_move(self, ux, uy):
        page = self.page
        m = page.map()
        orig = {}
        lead = None
        for kind, i in page.sel:
            obj = page.find(kind, i)
            if obj is not None and kind == "line":
                orig[i] = M.clone(obj["pts"])
            elif obj is not None and kind == "mark":
                orig[i] = M.mark_cells(obj)
            elif obj is not None and kind in ("piece", "area", "stairs", "light", "prop", "twinkle"):
                orig[i] = (obj["x"], obj["y"])
                if kind == "piece" and lead is None:
                    lead = obj
        self._drag = {"kind": "move", "start": (ux, uy), "orig_xy": orig, "moved": False,
                      "lead": lead if sum(1 for k, _ in page.sel if k == "piece") == 1 else None,
                      "region": page.region(), "delta": (0, 0)}

    def mouseMoveEvent(self, e):
        pos = e.position()
        ux, uy = self.to_u(pos)
        self._hover = (ux, uy)
        if e.buttons() == Qt.NoButton:
            self._piece_tip(ux, uy, e.globalPosition().toPoint())
            sq = (math.floor(ux), math.floor(uy))
            if self.tool == "select" and sq != getattr(self, "_walk_sq", None):
                self._walk_sq = sq
                self.update()
        if self._pan is not None:
            start, ox, oy, moved, btn = self._pan
            dpos = pos - start
            if moved or dpos.manhattanLength() > 8:
                self.ox, self.oy = ox + dpos.x(), oy + dpos.y()
                self._pan = (start, ox, oy, True, btn)
                self.setCursor(Qt.ClosedHandCursor)
        if self._turn is not None:
            x0, rot0, mid_u, moved = self._turn
            dx = pos.x() - x0
            if moved or abs(dx) > 3:
                rot = rot0 + dx * 0.4
                near = round(rot / 90) * 90
                self.rot = (near if abs(rot - near) < 3 else rot) % 360     # straight is easy to find
                self._keep(mid_u, QPointF(self.width() / 2, self.height() / 2))
                self._turn = (x0, rot0, mid_u, True)
                self.setCursor(Qt.SizeHorCursor)
        d = self._drag
        if d and d["kind"] == "brush":
            self._brush(ux, uy)
        if d and d["kind"] == "mark":
            self._mark_brush(ux, uy)
        if d and d["kind"] == "picture":
            img = self.page.floor_image()
            if img:
                img["x"] = round((d["orig"][0] + ux - d["start"][0]) * 100) / 100
                img["y"] = round((d["orig"][1] + uy - d["start"][1]) * 100) / 100
        if d and d["kind"] == "move":
            dx = round(ux - d["start"][0]); dy = round(uy - d["start"][1])
            if (dx, dy) != d["delta"]:
                if not d["moved"]:
                    self.page.push_undo()
                    d["moved"] = True
                d["delta"] = (dx, dy)
                m = self.page.map()
                for kind, i in self.page.sel:
                    obj = self.page.find(kind, i)
                    if obj is not None and i in d["orig_xy"]:
                        if kind == "line":
                            obj["pts"] = [[px + dx, py + dy] for px, py in d["orig_xy"][i]]
                            continue
                        if kind == "mark":
                            obj["cells"] = [f"{cx + dx},{cy + dy}" for cx, cy in d["orig_xy"][i]]
                            continue
                        ox, oy = d["orig_xy"][i]
                        obj["x"], obj["y"] = ox + dx, oy + dy
        self.update()

    def mouseReleaseEvent(self, e):
        pos = e.position()
        ux, uy = self.to_u(pos)
        page = self.page
        if self._pan is not None and e.button() == self._pan[4]:
            moved = self._pan[3]
            self._pan = None
            self.setCursor(Qt.ArrowCursor if self.tool == "select" else Qt.CrossCursor)
            if not moved and e.button() == Qt.RightButton:
                hit = self.hit(ux, uy) if not e.modifiers() & Qt.ShiftModifier else None
                if self._trace:
                    self.finish_trace()
                elif self._chain is not None:
                    self._chain = None
                    self.update()
                elif self.tool in HINTS:
                    self.page.pick_tool("select")
                elif hit and hit[0] == "piece":
                    # through its eyes (again: back to the whole map)
                    self.page.set_eyes(None if self.page.eyes_id == hit[1] else hit[1])
                elif self.page.eyes_id and not e.modifiers() & Qt.ShiftModifier:
                    self.page.set_eyes(None)
                else:
                    self._context_menu(ux, uy, e.globalPosition().toPoint())
            return
        if self._turn is not None and e.button() == Qt.MiddleButton:
            self._turn = None
            self.setCursor(Qt.ArrowCursor if self.tool == "select" else Qt.CrossCursor)
            return
        d, self._drag = self._drag, None
        if not d or e.button() != Qt.LeftButton:
            return
        k = d["kind"]
        if k in ("brush", "mark"):
            page.changed()
        elif k == "fog":
            page.fog_box(self._cell_rect(d["start"], (ux, uy)))
        elif k == "block":
            page.add_prop(page.prop_from_drag(d["start"], (ux, uy)) or page.prop_at_point(ux, uy))
        elif k == "picture":
            page.changed()
        elif k in ("calib", "measure"):
            if math.hypot(ux - d["start"][0], uy - d["start"][1]) * self.scale > 8:
                (page.calibrate if k == "calib" else page.measure)(d["start"], (ux, uy))
        elif k == "move":
            if d["moved"]:
                if d.get("region"):
                    page.move_region(d["region"], *d["delta"])
                page.climb_after_move(d["orig_xy"])
                page.changed()
        elif k == "band":
            x0, y0 = min(d["start"][0], ux), min(d["start"][1], uy)
            x1, y1 = max(d["start"][0], ux), max(d["start"][1], uy)
            if (x1 - x0) * self.scale > 4 or (y1 - y0) * self.scale > 4:
                page.select_box(x0, y0, x1, y1, add=d["ctrl"])
            elif d.get("walk"):
                page.walk(*d["walk"])               # (a click: it walks there)
        elif k == "rect":
            rect = self._cell_rect(d["start"], (ux, uy))
            if self.tool == "room":
                page.add_room(rect)
            elif self.tool == "ground":
                page.lay_ground(rect)
            elif self.tool == "stairs":
                page.add_stairs(self._stairs_from(d["start"], (ux, uy)))
            elif self.tool == "erase":
                cx, cy = d["click"]
                if abs(ux - cx) * self.scale < 4 and abs(uy - cy) * self.scale < 4:
                    page.erase_at(ux, uy)
                else:
                    page.erase_rect(rect)
        elif k == "wall":
            c = (round(ux), round(uy))
            if c != d["start"] and self._chain == d["start"]:
                page.add_wall(d["start"], c)
                self._chain = M.snap_line(*d["start"], *c)
        elif k == "area":
            page.add_area(page.area_preview(d["origin"], (ux, uy)), ask_saves=True)
        self.update()

    def mouseDoubleClickEvent(self, e):
        ux, uy = self.to_u(e.position())
        if self.tool == "wall":
            self._chain = None; self.update(); return
        if self.tool == "trace":
            self.finish_trace(); return
        if self.tool not in ("select", "door"):
            return
        hit = self.hit(ux, uy)
        if not hit:
            return
        kind, i = hit
        if kind == "edge" and self.page.map()["edges"][self.page.fid()].get(i) in ("door", "open"):
            self.page.toggle_open(i)
        elif kind == "piece":
            self.page.hp_popup_for(i)

    def wheelEvent(self, e):
        steps = e.angleDelta().y() / 120
        if not steps:
            return
        pos = e.position()
        ux, uy = self.to_u(pos)
        self.scale = max(4.0, min(160.0, self.scale * (1.15 ** steps)))
        self._keep((ux, uy), pos)
        self.update()

    def leaveEvent(self, e):
        self.update()

    def _context_menu(self, ux, uy, gpos):
        hit = self.hit(ux, uy)
        page = self.page
        if hit and hit not in page.sel:
            page.set_selection({hit})
        menu = QMenu(self)
        if hit:
            kind, i = hit
            if kind == "piece":
                menu.addAction("Damage or heal…", lambda: page.hp_popup_for(i))
                menu.addAction("Conditions…", lambda: page.conds_popup_for(i))
                sm = menu.addMenu("Size")
                pc = page.find("piece", i)
                for z in M.SIZES:
                    a = sm.addAction(z, lambda z=z: page.set_size([i], z))
                    a.setCheckable(True); a.setChecked(pc.get("size") == z)
            if kind == "edge" and page.map()["edges"][page.fid()].get(i) in ("door", "open"):
                menu.addAction("Open or close the door", lambda: page.toggle_open(i))
            if kind == "piece":
                pc = page.find("piece", i)
                way = M.stairs_for(page.map(), pc) if pc else None
                if way:
                    menu.addAction(f"{'Up' if way[2] == 'up' else 'Down'} the stairs to "
                                   f"{M.floor_name(page.map(), way[1])}", lambda: page.take_stairs(i))
                menu.addAction("Through its eyes", lambda: page.set_eyes(None if page.eyes_id == i else i))
            menu.addAction("Copy", page.copy)
            menu.addAction("Duplicate", page.duplicate)
            menu.addSeparator()
            menu.addAction("Remove", page.delete_selection)
        else:
            menu.addAction("Paste here", page.paste)
            menu.addAction("Fit the map in view", self.fit)
            if self.rot:
                menu.addAction("Put the view straight", self.fit)
        menu.exec(gpos)

    # ── the keyboard ──────────────────────────────────────────────────────
    def keyPressEvent(self, e):
        page = self.page
        key, mods = e.key(), e.modifiers()
        ctrl = bool(mods & Qt.ControlModifier)
        if ctrl:
            acts = {Qt.Key_C: page.copy, Qt.Key_V: page.paste, Qt.Key_X: page.cut, Qt.Key_D: page.duplicate,
                    Qt.Key_Z: page.redo if mods & Qt.ShiftModifier else page.undo, Qt.Key_Y: page.redo,
                    Qt.Key_A: page.select_all, Qt.Key_Return: page.players.publish, Qt.Key_S: page.save_now,
                    Qt.Key_F: lambda: (page._find.show(), page._find.setFocus(), page._find.selectAll()),
                    Qt.Key_Enter: page.players.publish,
                    Qt.Key_3: lambda: page.set_3d(not page.in_3d()) if page._3d_btn.isEnabled() else None}
            if key in acts:
                acts[key](); return
            super().keyPressEvent(e); return
        if self.tool == "trace" and self._trace:
            if key == Qt.Key_Backspace:
                self._trace.pop(); self.update(); return
            if key in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Escape):
                self.finish_trace(); return
        if self.tool == "picture" and key in (Qt.Key_Left, Qt.Key_Right, Qt.Key_Up, Qt.Key_Down):
            step = 0.5 if mods & Qt.ShiftModifier else 0.05
            dx, dy = {Qt.Key_Left: (-step, 0), Qt.Key_Right: (step, 0), Qt.Key_Up: (0, -step),
                      Qt.Key_Down: (0, step)}[key]
            page.nudge_picture(dx, dy); return
        if key in (Qt.Key_Delete, Qt.Key_Backspace):
            page.delete_selection(); return
        if key == Qt.Key_Escape and page.eyes_id and not self._chain and not self._drag:
            page.set_eyes(None); return
        if key == Qt.Key_Escape:
            if self._chain is not None or self._drag:
                self._chain = None; self._drag = None
            elif self.tool != "select":
                page.pick_tool("select")
            else:
                page.set_selection(set())
            self.update(); return
        if key == Qt.Key_R:
            page.rotate(); return
        arrows = {Qt.Key_Left: (-1, 0), Qt.Key_Right: (1, 0), Qt.Key_Up: (0, -1), Qt.Key_Down: (0, 1)}
        if key in arrows:
            page.nudge(*arrows[key]); return
        letters = {Qt.Key_V: "select", Qt.Key_B: "room", Qt.Key_F: "ground", Qt.Key_W: "wall",
                   Qt.Key_T: "trace", Qt.Key_G: "tree", Qt.Key_K: "block", Qt.Key_O: "door", Qt.Key_S: "stairs",
                   Qt.Key_A: "area", Qt.Key_L: "light", Qt.Key_H: "fog", Qt.Key_M: "mark", Qt.Key_N: "twinkle",
                   Qt.Key_E: "erase"}
        if key in letters:
            page.pick_tool(letters[key]); return
        if key in (Qt.Key_PageUp, Qt.Key_PageDown):
            # a creature picked, standing on stairs that go that way: it takes them; else the floors
            way = page.stairs_way()
            if way and (way[1] == "up") == (key == Qt.Key_PageUp):
                page.take_stairs(way[0]["id"]); return
            page.step_floor(1 if key == Qt.Key_PageUp else -1); return
        super().keyPressEvent(e)

    # ── dropping pieces and creatures ─────────────────────────────────────
    def dragEnterEvent(self, e):
        from dnd_app.ui_desktop.widgets import DRAG_MIME
        md = e.mimeData()
        if md.hasFormat(PIECE_MIME) or md.hasFormat(DRAG_MIME + "creature"):
            e.acceptProposedAction()

    def dragMoveEvent(self, e):
        self._hover = self.to_u(e.position())
        e.acceptProposedAction()

    def dropEvent(self, e):
        from dnd_app.ui_desktop.widgets import DRAG_MIME
        md = e.mimeData()
        ux, uy = self.to_u(e.position())
        if md.hasFormat(PIECE_MIME):
            self.page.place(bytes(md.data(PIECE_MIME)).decode("utf-8"), math.floor(ux), math.floor(uy))
        elif md.hasFormat(DRAG_MIME + "creature"):
            self.page.add_creature_at(bytes(md.data(DRAG_MIME + "creature")).decode("utf-8"),
                                      math.floor(ux), math.floor(uy))
        e.acceptProposedAction()
        self.setFocus()


def floor_tag(f) -> str:
    """A floor's short name on its button: G for the ground, 1, 2 up, B, B2 down."""
    lv = f.get("level", 0)
    return "G" if lv == 0 else str(lv) if lv > 0 else ("B" if lv == -1 else f"B{-lv}")


class RibbonButton(QToolButton):
    """A tool on the ribbon: its icon over its name, its key in the corner."""

    def __init__(self, icon, text, key="", width=64, icon_colour=None, parent=None):
        super().__init__(parent)
        f = QFont(); f.setPixelSize(FS_SMALL); f.setBold(True)
        width = max(width, round(QFontMetricsF(f).horizontalAdvance(text)) + 18)   # its name fits
        self.key, self.full_w = key, width
        self.setText(text)
        self.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        _icons.set_button_icon(self, icon, 22, icon_colour)
        self.setFixedSize(width, 54)
        self.setCursor(Qt.PointingHandCursor)
        self.setAccessibleName(text)

    def set_compact(self, on):
        self.setToolButtonStyle(Qt.ToolButtonIconOnly if on else Qt.ToolButtonTextUnderIcon)
        self.setFixedSize(44 if on else self.full_w, 54)

    def paintEvent(self, e):
        super().paintEvent(e)
        if self.key:
            p = QPainter(self)
            f = QFont(); f.setPixelSize(FS_TINY); f.setBold(True); p.setFont(f)
            p.setPen(QColor(TEXT3))
            p.drawText(QRectF(self.rect()).adjusted(0, 3, -5, 0), Qt.AlignTop | Qt.AlignRight, self.key)
            p.end()


class TurnDelegate(QStyledItemDelegate):
    """A row of the turn order: initiative, the piece, the name and where
    it is, and its hit points as a short bar."""

    def sizeHint(self, option, index):
        return QSize(200, 34)

    def paint(self, p, option, index):
        info = index.data(Qt.UserRole + 1) or {}
        r = QRectF(option.rect).adjusted(1, 1, -1, -1)
        p.save(); p.setRenderHint(QPainter.Antialiasing)
        if option.state & QStyle.State_Selected:
            p.setPen(Qt.NoPen); p.setBrush(QColor(qa(TEAL, 0x40))); p.drawRoundedRect(r, 5, 5)
        if info.get("now"):
            p.setPen(QPen(QColor(GOLD), 1)); p.setBrush(QColor(qa(GOLD, 0x26))); p.drawRoundedRect(r, 5, 5)
        f = QFont(); f.setPixelSize(FS_SMALL); f.setBold(True); p.setFont(f)
        init = info.get("init")
        p.setPen(QColor(TEXT3))
        p.drawText(QRectF(r.left() + 2, r.top(), 20, r.height()), Qt.AlignVCenter | Qt.AlignRight,
                   "" if init is None else str(init))
        icon = index.data(Qt.DecorationRole)
        if icon is not None:
            icon.paint(p, QRectF(r.left() + 28, r.top() + 4, 24, 24).toRect())
        hp, mx = info.get("hp"), info.get("mx") or 0
        right = r.right() - 4
        if hp is not None and mx:
            f2 = QFont(); f2.setPixelSize(FS_TINY); p.setFont(f2)
            p.setPen(QColor(TEXT2))
            txt = "Down" if hp <= 0 else f"{hp}/{mx}"
            p.drawText(QRectF(right - 38, r.top(), 38, r.height()), Qt.AlignVCenter | Qt.AlignRight, txt)
            bar = QRectF(right - 86, r.center().y() - 3, 44, 6)
            p.setPen(Qt.NoPen); p.setBrush(QColor(SURF3)); p.drawRoundedRect(bar, 3, 3)
            frac = max(0.0, min(1.0, hp / mx))
            p.setBrush(QColor(GREEN if frac > 0.5 else AMBER if frac > 0 else CRIMSON))
            p.drawRoundedRect(QRectF(bar.left(), bar.top(), bar.width() * frac, 6), 3, 3)
            right -= 92
        p.setFont(f); f.setBold(False); p.setFont(f)
        p.setPen(QColor(TEXT2 if info.get("placed") else TEXT))
        fm = QFontMetricsF(f)
        name = fm.elidedText(index.data(Qt.DisplayRole) or "", Qt.ElideRight, right - (r.left() + 58))
        p.drawText(QRectF(r.left() + 58, r.top(), right - (r.left() + 58), r.height()), Qt.AlignVCenter, name)
        p.restore()


class PieceList(QListWidget):
    """The party and the fight's creatures, to drag onto the map."""

    def __init__(self, page):
        super().__init__(page)
        self.page = page
        self.setDragEnabled(True)
        self.setObjectName("dmPieceList")
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setTextElideMode(Qt.ElideRight)
        self.itemDoubleClicked.connect(lambda it: page.place_or_find(it.data(Qt.UserRole)))

    def startDrag(self, actions):
        it = self.currentItem()
        if it is None:
            return
        md = QMimeData()
        md.setData(PIECE_MIME, it.data(Qt.UserRole).encode("utf-8"))
        drag = QDrag(self)
        drag.setMimeData(md)
        pm = it.icon().pixmap(36, 36)
        if not pm.isNull():
            drag.setPixmap(pm); drag.setHotSpot(QPoint(18, 18))
        drag.exec(Qt.CopyAction)


# ── the page ────────────────────────────────────────────────────────────────

class MapPage(QWidget):
    """The Map tab: maps and floors along the top, the tools and pieces on
    the left, the map, and what's selected on the right."""

    def __init__(self, screen):
        super().__init__(screen)
        from dnd_app.ui_desktop.style.theme import sync_globals as _sg; _sg(globals())
        self.screen = screen
        st = screen.state
        st.setdefault("maps", [])
        if not st["maps"]:
            st["maps"].append(M.blank_map("Map 1"))
        for m in st["maps"]:
            M.tidy(m)
        st["map_index"] = max(0, min(int(st.get("map_index", 0) or 0), len(st["maps"]) - 1))
        self._fid = st["maps"][st["map_index"]]["floors"][0]["id"]
        self.sel = set()
        self._region = None
        self._undo, self._redo = [], []
        self._clip = None
        self._rolls = {}            # which of the right panel's sections are open
        from dnd_app.ui_desktop.dm_players import PlayersLink
        self.players = PlayersLink(self)
        self._compact = False
        self.view3d = None          # the 3D view, once asked for
        self._3d = False
        self.eyes_id = None         # right-clicked: the piece whose eyes the map is shown through
        self._eyes_cache = (None, None)
        self._low_walls = False
        self._drag3d = None
        self._build_tool_options()
        # the maps (dm_maps_home), or one open to work on
        self._stack = QStackedWidget()
        outer = QVBoxLayout(self); outer.setContentsMargins(0, 0, 0, 0); outer.addWidget(self._stack)
        from dnd_app.ui_desktop.dm_maps_home import MapsHome
        self.home = MapsHome(self)
        self._stack.addWidget(self.home)
        self.editor = QWidget(); self.editor.setObjectName("dmMapEditor")
        root = QVBoxLayout(self.editor); root.setContentsMargins(12, 6, 12, 12); root.setSpacing(6)
        self._build_ribbon(root)
        body = QHBoxLayout(); body.setSpacing(10)
        self.canvas = MapCanvas(self)
        frame = QFrame(); frame.setObjectName("dmMapFrame")
        frame.setStyleSheet(f"QFrame#dmMapFrame{{background:#07090c;border:1px solid {BORDER};border-radius:8px;}}")
        fl = QVBoxLayout(frame); fl.setContentsMargins(1, 1, 1, 1); fl.addWidget(self.canvas)
        body.addWidget(frame, 1)
        body.addWidget(self._build_side())
        root.addLayout(body, 1)
        self._stack.addWidget(self.editor)
        self._build_huds()
        self._build_eyes_hud()
        self.pick_tool("select")
        self.refresh()
        self.players_state()
        if st.get("map_open"):
            self._stack.setCurrentWidget(self.editor)
        else:
            self.home.refresh()

    # ── the maps, and opening one ─────────────────────────────────────────
    def in_editor(self):
        return self._stack.currentWidget() is self.editor

    def state_index(self, i):
        """Make map i the one the map's own functions (rename, delete...) act on."""
        if i != self.screen.state["map_index"]:
            self._pick_map(i)

    def open_map(self, i):
        import time
        self.screen.state["map_open"] = True
        self._stack.setCurrentWidget(self.editor)
        self._pick_map(i)
        self.map()["opened"] = time.time()
        self.screen._save()
        self.canvas.setFocus()
        QTimer.singleShot(0, self._fit_ribbon)

    def go_home(self):
        """← Maps: the list of maps."""
        if self.view3d is not None and self._3d:
            self.set_3d(False)
        self.screen.state["map_open"] = False
        self.screen._save()
        self.home.picked = self.screen.state["map_index"]
        self._stack.setCurrentWidget(self.home)
        self.home.refresh()

    def map_thumb(self, i):
        """A picture of map i (drawn once, again only when it's changed)."""
        st = self.screen.state
        m = st["maps"][i]
        cache = self.__dict__.setdefault("_thumbs", {})
        key = json.dumps([m.get(k) for k in ("w", "h", "cells", "edges", "lines", "looks", "props", "lights",
                                             "floors", "stairs", "marks", "grid")], sort_keys=True, default=str)
        hit = cache.get(m["id"])
        if hit and hit[0] == key:
            return hit[1]
        c = self.canvas
        keep = (st["map_index"], self._fid, set(self.sel), self._region, self.eyes_id, c.size(), c.scale, c.rot,
                c.ox, c.oy)
        st["map_index"], self._fid, self.sel, self._region, self.eyes_id = i, m["floors"][0]["id"], set(), None, None
        size = c.size()
        c.resize(640, 400)
        c.fit()
        pix = QPixmap(640, 400)
        p = QPainter(pix); p.setRenderHint(QPainter.Antialiasing)
        c.draw(p, still=True)
        (st["map_index"], self._fid, self.sel, self._region, self.eyes_id, size, c.scale, c.rot, c.ox, c.oy) = keep
        c.resize(size)
        cache[m["id"]] = (key, pix)
        return pix

    # ── state ─────────────────────────────────────────────────────────────
    def map(self):
        st = self.screen.state
        return st["maps"][st["map_index"]] if st.get("maps") else None

    def fid(self):
        m = self.map()
        if self._fid not in M.floor_ids(m):
            self._fid = m["floors"][0]["id"]
        return self._fid

    def region(self):
        return self._region

    def entry(self, eid):
        return next((e for e in self.screen.state["init"]["order"] if e["id"] == eid), None)

    def record(self, pc):
        """(the hit point record, max, name) for a piece."""
        if pc.get("pc"):
            return self.screen._record(pc["pc"])
        e = self.entry(pc.get("entry"))
        if e is None:
            return None, 0, "?"
        return self.screen._record(e)

    def ctx(self):
        cur = self.screen._current_entry()
        turn = None
        if cur is not None:
            turn = ("pc", cur["key"]) if cur.get("kind") == "pc" else ("entry", cur["id"])
        ctx = {"m": self.map(), "fid": self.fid(), "entry": self.entry, "record": self.record,
               "char": self.screen._char, "stats": self.screen._stats, "sel": self.sel, "turn": turn,
               "lights": True, "marks": "all", "dark_fill": (150, 90)}
        eyes = self.eyes_piece()
        if eyes is not None:
            # through its eyes: only what it sees, and only who it sees
            from dnd_app.ui_desktop.dm_players import paint_fog
            seen = self.eyes_seen(eyes)
            ctx.update(lights=False, marks="shared",
                       fog=lambda p, view: paint_fog(p, view, self.map(), seen, set(), True),
                       show_piece=lambda pc: pc["id"] == eyes["id"] or bool(M.piece_cells(pc) & seen.keys()))
            return ctx
        snap = self.players.snap
        if self.players.preview and snap is not None and snap.map_id == self.map()["id"] and snap.fid == self.fid():
            from dnd_app.ui_desktop.dm_players import paint_fog
            ctx["fog"] = lambda p, view: paint_fog(p, view, self.map(), snap.seen, snap.known, snap.fog_on, True)
        return ctx

    def find(self, kind, i):
        m = self.map()
        if kind == "line":
            return next((o for o in m.get("lines", {}).get(self.fid(), []) if o["id"] == i), None)
        if kind == "light":
            return next((o for o in m.get("lights", []) if o["id"] == i), None)
        if kind in ("prop", "mark", "twinkle"):
            return next((o for o in m.get(kind + "s", []) if o["id"] == i), None)
        key = {"piece": "pieces", "area": "areas", "stairs": "stairs"}.get(kind)
        if key:
            return next((o for o in m[key] if o["id"] == i), None)
        return None

    def push_undo(self):
        st = self.screen.state
        self._undo.append(json.dumps({"maps": st["maps"], "order": st["init"]["order"], "moved": st.get("moved", {})}))
        del self._undo[:-100]
        self._redo.clear()

    def _restore(self, snap_text, other_stack):
        st = self.screen.state
        other_stack.append(json.dumps({"maps": st["maps"], "order": st["init"]["order"], "moved": st.get("moved", {})}))
        snap = json.loads(snap_text)
        st["maps"] = snap["maps"]
        if "moved" in snap:
            st["moved"] = snap["moved"]             # (a walk undone gives its feet back)
        # the creatures put in or taken out come back or go; hit points and
        # conditions are left as they are now
        now = {e["id"]: e for e in st["init"]["order"]}
        cur = self.screen._current_entry()
        st["init"]["order"] = [now.get(e["id"], e) for e in snap["order"]]
        if cur is not None:
            st["init"]["turn"] = next((i for i, e in enumerate(st["init"]["order"]) if e["id"] == cur["id"]),
                                      min(st["init"]["turn"], max(0, len(st["init"]["order"]) - 1)))
        st["map_index"] = min(st["map_index"], len(st["maps"]) - 1)
        self.sel = {s for s in self.sel if s[0] == "edge" or self.find(*s) is not None}
        self._region = None
        self.changed(everything=True)

    def undo(self):
        if self._undo:
            self._restore(self._undo.pop(), self._redo)

    def redo(self):
        if self._redo:
            self._restore(self._redo.pop(), self._undo)

    def changed(self, everything=False):
        """After any change: grow the map to fit what's on it, save, redraw,
        and refresh what shows it."""
        m = self.map()
        if m:
            for a in m["areas"]:
                M.wall_clipped(m, a)      # (moved, a wall of fire still stops at a wall in its way)
            dx, dy = M.grow_to_fit(m)
            if dx or dy:
                self.canvas.moved_by(dx, dy)
        self.screen._save()
        if everything:
            self.screen.refresh()
        else:
            self.refresh()

    def refresh(self):
        M.follow_casters(self.map() or {})
        self._prune()
        self._fill_top()
        self._fill_pieces()
        self._fill_inspector()
        self._fill_map_tab()
        self.canvas.update()
        if self._3d and self.view3d is not None:
            self.view3d.refresh()
        self.players.dirty()

    def _prune(self):
        """Pieces whose creature has left the fight, or whose character has
        left the campaign, leave the map."""
        ids = {e["id"] for e in self.screen.state["init"]["order"]}
        keys = {k for k, *_ in self.screen._party}
        loaded = bool(keys) or not self.screen.state.get("party")     # (the party not read yet: keep theirs)
        for m in self.screen.state["maps"]:
            m["pieces"] = [p for p in m["pieces"]
                           if (p.get("entry") in ids) or (p.get("pc") and (p["pc"] in keys or not loaded))]
        self.sel = {s for s in self.sel if s[0] != "piece" or self.find(*s) is not None}

    # ── the top, laid out as Word's: save, undo, redo, the map's name, a search
    # and the players' window; then the tabs; then the ribbon of the tab picked
    def _build_ribbon(self, root):
        from dnd_app.ui_desktop import dm_ribbon as R
        self._tool_btns = {}
        self._rw = {}                 # the ribbon's own boxes, kept in step by _sync_ribbon
        tools = {t[0]: t for t in TOOLS}

        def tool(key, text=None):
            _k, name, letter, tip = tools[key]
            it = R.Item(text or name, TOOL_ICONS[key], lambda k=key: self.pick_tool(k), letter, tip, tool=key)
            self._tool_items.append(it)
            return it

        def act(text, icon, fn, key="", tip="", check=None, menu=None):
            return R.Item(text, icon, fn, key, tip, check=check, menu=menu)

        self._tool_items = []
        # quick row
        q = QWidget(); q.setObjectName("dmQuick")
        ql = QHBoxLayout(q); ql.setContentsMargins(0, 0, 0, 0); ql.setSpacing(4)

        def qbtn(icon, tip, fn, name):
            b = _btn("", SURF2, variant="neutral", width=32, height=30, min_height0=True)
            _icons.set_button_icon(b, icon, 16); b.setToolTip(tip); b.setAccessibleName(name)
            b.clicked.connect(fn)
            ql.addWidget(b)
            return b
        qbtn("save", "Save  (Ctrl+S)\nThe map saves as you go too", self.save_now, "Save")
        self._undo_btn = qbtn("undo", "Undo  (Ctrl+Z)", self.undo, "Undo")
        self._redo_btn = qbtn("refresh", "Redo  (Ctrl+Y)", self.redo, "Redo")
        ql.addSpacing(10)
        self._name_lbl = _h("", TEXT, FS_LABEL, True, wrap=False); self._name_lbl.setObjectName("dmMapName")
        ql.addWidget(self._name_lbl)
        self._name_more = QPushButton(); self._name_more.setObjectName("dmMapMenu")
        self._name_more.setCursor(Qt.PointingHandCursor)
        self._name_more.setToolTip("This map: rename or resize, its category, save it to a file, copy or delete it")
        self._name_more.setStyleSheet(f"QPushButton{{background:transparent;border:none;color:{TEXT2};"
                                      f"font-size:{FS_BODY}px;padding:0 6px;}} QPushButton:hover{{color:{TEXT};}}")
        self._name_more.clicked.connect(lambda: self._map_menu(self._name_more))
        ql.addWidget(self._name_more)
        ql.addStretch(1)
        self._find = QLineEdit(); self._find.setObjectName("dmMapFind"); self._find.setFixedHeight(30)
        self._find.setMinimumWidth(200); self._find.setMaximumWidth(440)
        self._find.setPlaceholderText("Find on this map: a creature, a light, a shape")
        self._find.addAction(_icons.icon("search", 16, TEXT2), QLineEdit.LeadingPosition)
        self._find.returnPressed.connect(self._find_on_map)
        ql.addWidget(self._find, 2)
        self._find_btn = qbtn("search", "Find on this map", lambda: (self._find_btn.hide(), self._find.show(),
                                                                       self._find.setFocus()), "Find on this map")
        self._find_btn.hide()
        ql.addStretch(1)
        self._pw_btn = _btn("Players' window", PURPLE, variant="chip", height=30, min_height0=True, font_size=FS_SMALL)
        self._pw_btn.setObjectName("dmPlayersOpen"); self._pw_btn.setCheckable(True)
        _icons.set_button_icon(self._pw_btn, "screen", 16)
        self._pw_btn.setToolTip("Open the map the players see, on a second screen or a TV")
        self._pw_btn.clicked.connect(lambda: (self.players.open(), self.players_state()))
        ql.addWidget(self._pw_btn)
        self._show_btn = _btn("Show players", GOLD, variant="cta", height=30, min_height0=True, font_size=FS_SMALL,
                              text_color=GOLD2, hover_text=on_fill(GOLD))
        self._show_btn.setObjectName("dmShowPlayers")
        _icons.set_button_icon(self._show_btn, "eye", 16)
        self._show_btn.setToolTip("Show the players what your map shows now: what you moved, put down or "
                                  "cast since last time  (Ctrl+Enter)")
        self._show_btn.clicked.connect(self.players.publish)
        ql.addWidget(self._show_btn)
        root.addWidget(q)

        # the tabs
        tabs = QWidget(); tl = QHBoxLayout(tabs); tl.setContentsMargins(0, 0, 0, 0); tl.setSpacing(2)
        back = QPushButton("Maps"); back.setObjectName("dmBackToMaps"); back.setCursor(Qt.PointingHandCursor)
        _icons.set_button_icon(back, "arrow_left", 14, TEAL2)
        back.setToolTip("Back to the list of maps"); back.clicked.connect(self.go_home)
        back.setStyleSheet(f"QPushButton{{background:transparent;border:none;color:{TEAL2};font-size:{FS_BODY}px;"
                           f"font-weight:700;padding:0 14px 0 6px;min-height:32px;}} QPushButton:hover{{color:{TEXT};}}")
        tl.addWidget(back)
        self._tab_btns = {}
        for name in ("Build", "Dress", "Play", "View", "Map"):
            b = QPushButton(name); b.setCheckable(True); b.setCursor(Qt.PointingHandCursor)
            b.setObjectName(f"dmRibbonTab_{name}")
            b.setStyleSheet(f"QPushButton{{background:transparent;border:none;border-bottom:3px solid transparent;"
                            f"color:{TEXT2};font-size:{FS_BODY}px;padding:0 14px;min-height:30px;max-height:30px;}}"
                            f"QPushButton:hover{{color:{TEXT};}}"
                            f"QPushButton:checked{{color:{GOLD2};font-weight:800;border-bottom-color:{GOLD};}}")
            b.clicked.connect(lambda _c=False, n=name: self.show_ribbon_tab(n))
            tl.addWidget(b); self._tab_btns[name] = b
        tl.addStretch(1)
        self._side_btn = _btn("Side bar", TEAL, variant="chip", height=28, min_height0=True, font_size=FS_SMALL)
        self._side_btn.setObjectName("dmSideToggle"); self._side_btn.setCheckable(True); self._side_btn.setChecked(True)
        _icons.set_button_icon(self._side_btn, "layers", 16)
        self._side_btn.setToolTip("Show or hide the side bar (what's selected, the turn order)")
        self._side_btn.clicked.connect(lambda on: self.show_side(on))
        tl.addWidget(self._side_btn)
        root.addWidget(tabs)

        # the ribbon
        rb = self._ribbon = R.Ribbon()
        launch = lambda: self.show_side(True, 0)
        rb.add_tab("Build", [
            R.Group("Clipboard", [act("Paste", "package", self.paste, "Ctrl+V", "Put down what was copied")],
                    [act("Cut", "dagger", self.cut, "Ctrl+X"), act("Copy", "file", self.copy, "Ctrl+C"),
                     act("Duplicate", "package", self.duplicate, "Ctrl+D")], fold=True),
            R.Group("Select", [tool("select")],
                    [act("Everything", "map_select", self.select_all, "Ctrl+A", "Everything on this floor"),
                     act("Nothing", "map_select", lambda: self.set_selection(set()), "Esc"),
                     act("Delete", "trash", self.delete_selection, "Del", "Remove what's selected")]),
            R.Group("Build", [tool("room"), tool("wall")], [tool("ground"), tool("trace"), tool("stairs")],
                    launch=launch),
            R.Group("Doors", [tool("door")], [act("Open them all", "map_door", lambda: self._all_doors(True)),
                                              act("Close them all", "map_door", lambda: self._all_doors(False))],
                    fold=True),
            R.Group("Floors", [act("Add a floor", "layers", self._add_floor, "", "A storey above, or a cellar")],
                    [act("Floor above", "arrow_up", lambda: self.step_floor(1), "PgUp"),
                     act("Floor below", "arrow_down", lambda: self.step_floor(-1), "PgDn"),
                     act("Rename floor", "pencil", self._rename_floor)], fold=True),
            R.Group("Fix", [tool("erase")], [act("Undo", "undo", self.undo, "Ctrl+Z"),
                                             act("Redo", "refresh", self.redo, "Ctrl+Y")], fold=True),
        ])
        rb.add_tab("Dress", [
            R.Group("Scenery", [tool("tree"), tool("block")], launch=launch),
            R.Group("Light", [tool("light")],
                    [act("Light them all", "map_light", lambda: self._all_lights(True)),
                     act("Put them all out", "map_light", lambda: self._all_lights(False))], launch=launch),
        ])
        # spells: what the Spell area tool puts down, picked here too
        sp = QWidget(); spl = QVBoxLayout(sp); spl.setContentsMargins(4, 2, 4, 0); spl.setSpacing(4)
        self._rw["preset"] = QComboBox(); self._rw["preset"].setAccessibleName("Spell")
        for i in range(self._preset.count()):
            self._rw["preset"].addItem(self._preset.itemText(i), self._preset.itemData(i))
        self._rw["preset"].setFixedWidth(170)
        self._rw["preset"].activated.connect(lambda i: (self._preset.setCurrentIndex(i), self.pick_tool("area")))
        spl.addWidget(self._rw["preset"])
        r2 = QHBoxLayout(); r2.setSpacing(4)
        self._rw["shape"] = QComboBox(); self._rw["shape"].setAccessibleName("Shape")
        for sh in M.SHAPES:
            self._rw["shape"].addItem(M.SHAPE_NAMES[sh].split(" (")[0], sh)
        self._rw["shape"].activated.connect(lambda i: self._shape.setCurrentIndex(i))
        self._rw["size"] = QSpinBox(); self._rw["size"].setRange(5, 300); self._rw["size"].setSingleStep(5)
        self._rw["size"].setSuffix(" ft"); self._rw["size"].setAccessibleName("Size")
        self._rw["size"].valueChanged.connect(lambda v: self._size.setValue(v))
        r2.addWidget(self._rw["shape"]); r2.addWidget(self._rw["size"])
        spl.addLayout(r2); spl.addStretch(1)
        self._preset.currentIndexChanged.connect(lambda _i: self._sync_ribbon())
        self._shape.currentIndexChanged.connect(lambda _i: self._sync_ribbon())
        self._size.valueChanged.connect(lambda _v: self._sync_ribbon())
        rb.add_tab("Play", [
            R.Group("Spells", [tool("area")], extra=[sp], launch=launch),
            R.Group("Fog of war", [tool("fog")],
                    [act("Show all this floor", "eye", lambda: self._fog_all(True), "", "Clear their fog on this floor"),
                     act("Hide it all again", "map_fog", lambda: self._fog_all(False), "", "Fog all of this floor again"),
                     act("Their fog on my map", "sliders", lambda: self._toggle_preview(),
                         check=lambda: self.players.preview)], fold=True, launch=launch),
            R.Group("Hints", [tool("mark"), tool("twinkle")], fold=True, fold_icon="map_mark", launch=launch),
            R.Group("The fight", [act("Add monster", "skull", lambda: self.screen._add_monster(), "Ctrl+M"),
                                  act("Add summon", "paw", lambda: self.screen._add_monster(ally=True), "",
                                      "A creature on the party's side: green")],
                    [act("Next turn", "arrow_right", self.screen._next, "Ctrl+→"),
                     act("Back a turn", "arrow_left", self.screen._prev, "Ctrl+←"),
                     act("Turn order", "pawn", lambda: self.show_side(True, 1))], fold=True, fold_icon="combat"),
        ])

        def checks(*rows):
            w = QWidget(); l = QVBoxLayout(w); l.setContentsMargins(6, 4, 6, 0); l.setSpacing(2)
            for key, text, tip, fn in rows:
                cb = QCheckBox(text); cb.setToolTip(tip); cb.toggled.connect(fn)
                self._rw[key] = cb; l.addWidget(cb)
            l.addStretch(1)
            return w
        link = self.players
        # two boxes, one over the other, an icon beside each for what it is (headings over
        # them don't fit a ribbon's height at larger text sizes)
        eyes = QWidget(); eg = QGridLayout(eyes); eg.setContentsMargins(6, 4, 6, 0)
        eg.setHorizontalSpacing(6); eg.setVerticalSpacing(6)

        def tag(icon, tip):
            t = QLabel(); t.setPixmap(_icons.pixmap(icon, 16, TEXT2)); t.setToolTip(tip)
            return t
        self._rw["eyes"] = QComboBox(); self._rw["eyes"].setAccessibleName("Whose eyes the players see through")
        self._rw["eyes"].setFixedWidth(196)
        self._rw["eyes"].setToolTip("Whose eyes the players see the map through")
        self._rw["eyes"].activated.connect(lambda _i: (setattr(link, "eyes", self._rw["eyes"].currentData()),
                                                       link.publish()))
        eg.addWidget(tag("eye", "Whose eyes the players see the map through"), 0, 0)
        eg.addWidget(self._rw["eyes"], 0, 1)
        self._rw["order"] = QComboBox(); self._rw["order"].setAccessibleName("The turn order on their screen")
        for text, k in (("Order: off", "off"), ("Order: names", "names"),
                        ("Order: + bloodied", "bloodied")):
            self._rw["order"].addItem(text, k)
        self._rw["order"].setFixedWidth(196)
        self._rw["order"].setToolTip("The turn order on the players' screen: off, names, or names and who's bloodied")
        self._rw["order"].activated.connect(lambda _i: self._turn_mode(self._rw["order"].currentData()))
        eg.addWidget(tag("hourglass", "The turn order on the players' screen"), 1, 0)
        eg.addWidget(self._rw["order"], 1, 1); eg.setRowStretch(2, 1)
        # the time of day on this floor, and whose eyes to see through
        from dnd_app.core import dm_vision as V
        tod = QWidget(); tl2 = QVBoxLayout(tod); tl2.setContentsMargins(6, 4, 6, 0); tl2.setSpacing(4)
        row = QHBoxLayout(); row.setSpacing(4)
        self._rw["time"] = {}
        for k in V.AMBIENT:
            b = QPushButton(V.AMBIENT_SHORT[k]); b.setCheckable(True); b.setCursor(Qt.PointingHandCursor)
            b.setObjectName(f"dmTime_{k}"); b.setAccessibleName(V.AMBIENT_NAMES[k])
            b.setToolTip(V.AMBIENT_NAMES[k] + " on this floor (lights and darkvision work from it)")
            b.setFixedHeight(28)
            b.setStyleSheet(f"QPushButton{{background:{SURF2};border:1px solid {BORDER2};border-radius:14px;color:{TEXT2};"
                            f"font-size:{FS_SMALL}px;font-weight:700;padding:0 12px;min-height:28px;max-height:28px;}}"
                            f"QPushButton:checked{{background:{qa(GOLD, 0x33)};border-color:{GOLD};color:{GOLD2};}}")
            b.clicked.connect(lambda _c=False, k=k: self._set_key(self.floor(), "light", k))
            row.addWidget(b); self._rw["time"][k] = b
        tl2.addLayout(row); tl2.addStretch(1)

        def eyes_menu():
            menu = QMenu(self)
            a = menu.addAction("The whole map"); a.setCheckable(True); a.setChecked(not self.eyes_id)
            a.triggered.connect(lambda: self.set_eyes(None))
            menu.addSeparator()
            for pc in self.map()["pieces"]:
                if pc.get("floor") == self.fid():
                    a = menu.addAction(self.record(pc)[2]); a.setCheckable(True); a.setChecked(self.eyes_id == pc["id"])
                    a.triggered.connect(lambda _c=False, i=pc["id"]: self.set_eyes(i))
            return menu
        rb.add_tab("View", [
            R.Group("Time of day", extra=[tod]),
            R.Group("Through their eyes", [act("Whose eyes", "eye", None, "", "See the map as one of them does "
                                              "(or right-click them on the map)", menu=eyes_menu)]),
            R.Group("My view", extra=[checks(
                ("grid", "Show the grid", "Hide it for a picture that has its own grid", self._set_grid),
                ("low", "Low walls (3D)", "In 3D, walls cut down low so you see over them", self._toggle_low_walls))]),
            R.Group("Players see", extra=[checks(
                ("fog", "Fog of war", "They see only what their characters have seen", self._set_fog_on),
                ("live", "Live updates", "On: they see every change at once. Off: they see your changes when you Show players",
                 lambda on: (setattr(link, "live", bool(on)), on and link.publish(), self.players_state()))),
                checks(("follow", "Follow the turn", "Their view goes to whoever's turn it is",
                        lambda on: (setattr(link, "follow", bool(on)), on and link._follow())),
                       ("three", "Their map in 3D", "Their window shows the map in 3D", link.set_3d)), eyes]),
            R.Group("Their camera", [], [act("Send them my view", "screen", link.send_view, "",
                                             "Their camera goes where yours is"),
                                         act("Fit their view", "fit", link.fit_view, "", "Their camera fits the map")],
                    fold=True, fold_icon="screen"),
            R.Group("Their fog", [], [act("Show all this floor", "eye", lambda: self._fog_all(True)),
                                      act("Forget what they saw", "map_fog", lambda: self._fog_all(False)),
                                      act("Their fog on my map", "sliders", lambda: self._toggle_preview(),
                                          check=lambda: self.players.preview)], fold=True, fold_icon="map_fog"),
        ])
        fl = QWidget(); fll = QVBoxLayout(fl); fll.setContentsMargins(6, 2, 6, 0); fll.setSpacing(2)
        fll.addWidget(_h("LIGHT ON THIS FLOOR", TEXT3, FS_TINY, True, wrap=False))
        from dnd_app.core import dm_vision as V
        self._rw["light"] = QComboBox(); self._rw["light"].setAccessibleName("Light on this floor")
        for k in V.AMBIENT:
            self._rw["light"].addItem(V.AMBIENT_NAMES[k], k)
        self._rw["light"].setFixedWidth(170)
        self._rw["light"].activated.connect(lambda _i: self._set_key(self.floor(), "light",
                                                                     self._rw["light"].currentData()))
        fll.addWidget(self._rw["light"]); fll.addStretch(1)
        pic = QWidget(); pl = QVBoxLayout(pic); pl.setContentsMargins(6, 2, 6, 0); pl.setSpacing(4)
        self._rw["across"] = QDoubleSpinBox(); self._rw["across"].setRange(1, 200); self._rw["across"].setDecimals(2)
        self._rw["across"].setSuffix(" sq across"); self._rw["across"].setAccessibleName("Squares across")
        self._rw["across"].setSingleStep(0.25)
        self._rw["across"].editingFinished.connect(lambda: self.set_picture("w", round(self._rw["across"].value(), 4)))
        self._rw["strength"] = QSpinBox(); self._rw["strength"].setRange(10, 100); self._rw["strength"].setSingleStep(10)
        self._rw["strength"].setSuffix(" % strong"); self._rw["strength"].setAccessibleName("Picture strength")
        self._rw["strength"].editingFinished.connect(lambda: self.set_picture("opacity", self._rw["strength"].value() / 100))
        pl.addWidget(self._rw["across"]); pl.addWidget(self._rw["strength"]); pl.addStretch(1)
        self._pic_items = [act("Line up", "fit", lambda: self.pick_tool("calib"), "",
                               "Drag corner to corner across a few of the picture's own squares"),
                           act("Measure", "map_trace", lambda: self.pick_tool("measure"), "",
                               "For a picture without a grid: drag along something you know the length of"),
                           act("Move it", "arrow_right", lambda: self.pick_tool("picture"), "",
                               "Drag the picture, or nudge it with the arrow keys"),
                           act("Take it away", "trash", self.remove_picture)]
        rb.add_tab("Map", [
            R.Group("This floor", extra=[fl]),
            R.Group("Picture under it", [act("Picture", "picture", self.add_picture, "",
                                             "A battle map you like, with a grid on it or without")],
                    self._pic_items, extra=[pic], fold=True),
            R.Group("This map", [], [act("Rename or resize", "pencil", self._edit_map),
                                     act("Category", "folder", None, menu=lambda: self._category_menu()),
                                     act("Save to a file", "save", self.export_map),
                                     act("Make a copy", "package", self._copy_map),
                                     act("Delete it", "trash", self._delete_map)], fold=True, fold_icon="map"),
            R.Group("Help", [act("Keys and help", "info", self._show_help)]),
        ])
        for it in self._tool_items:
            self._tool_btns.setdefault(it.tool, []).extend(it.buttons)
        # the ribbon's boxes: a small button's height, not a form's
        for w in self._rw.values():
            if isinstance(w, QWidget) and not isinstance(w, QCheckBox):
                w.setFixedHeight(28)
                # (only the box itself: a bare rule would squash a drop-down's list to one line)
                w.setStyleSheet(w.styleSheet() + f"{type(w).__name__}{{min-height:26px;max-height:28px;"
                                                 "padding-top:0;padding-bottom:0;}")
        self._find.setStyleSheet("QLineEdit{min-height:28px;max-height:30px;padding-top:0;padding-bottom:0;}")
        rb.collapsed_changed.connect(lambda _on: self.place_huds())
        root.addWidget(rb)
        self.show_ribbon_tab("Build")

    def show_ribbon_tab(self, name):
        for n, b in self._tab_btns.items():
            b.setChecked(n == name)
        self._ribbon.show_tab(name)
        self._fit_ribbon()

    def _fit_ribbon(self):
        if not hasattr(self, "_ribbon"):
            return
        width = self.width()
        tier = self._ribbon.fit(width - 24)
        squeezed = tier >= 1 or width < 1250
        self._find.setVisible(not squeezed or self._find.hasFocus() or bool(self._find.text()))
        self._find_btn.setVisible(not self._find.isVisible())
        self._pw_btn.setText("" if squeezed else "Players' window")
        self._side_btn.setText("" if tier >= 2 else "Side bar")

    def show_side(self, on, tab=None):
        """The side bar (what's selected, the turn order), shown or hidden; tab: which of its tabs."""
        self._side.setVisible(bool(on))
        self._side_btn.setChecked(bool(on))
        if on and tab is not None:
            self._side.setCurrentIndex(tab)
        QTimer.singleShot(0, self.place_huds)

    def save_now(self):
        self.screen._save()
        self._name_more.setText("•  Saved ▾")

    def _find_on_map(self):
        """The search: the first piece, light, shape or mark whose name has the words, selected and shown."""
        words = self._find.text().lower().split()
        if not words:
            return
        m = self.map()
        hits = []
        for pc in m["pieces"]:
            hits.append((self.record(pc)[2], "piece", pc))
        for kind in ("prop", "light", "mark"):
            for o in m.get(kind + "s", []):
                hits.append((o.get("name") or o.get("note") or "", kind, o))
        for a in m["areas"]:
            hits.append((a.get("name", ""), "area", a))
        for name, kind, o in hits:
            if all(w in (name or "").lower() for w in words):
                if o.get("floor") and o["floor"] != self.fid():
                    self.set_floor(o["floor"])
                self.set_selection({(kind, o["id"])})
                x, y = (M.piece_centre(o) if kind == "piece" else
                        (o.get("x", 0), o.get("y", 0)) if kind != "mark" else
                        tuple(map(float, (o.get("cells") or ["0,0"])[0].split(","))))
                self.canvas.centre_on(x, y)
                self._find.setStyleSheet("QLineEdit{min-height:28px;max-height:30px;padding-top:0;padding-bottom:0;}")
                return
        self._find.setStyleSheet(f"QLineEdit{{border-color:{CRIMSON};min-height:28px;max-height:30px;"
                                 f"padding-top:0;padding-bottom:0;}}")

    def _turn_mode(self, mode):
        link = self.players
        link.turn_mode = mode
        self.screen.state["turn_mode"] = mode
        self.screen._save()
        if link.window is not None and link.snap is not None:
            link.window.show_snapshot(link.snap)

    def _toggle_preview(self):
        self.players.preview = not self.players.preview
        self.canvas.update(); self._sync_ribbon()

    def _all_doors(self, open_):
        edges = self.map()["edges"][self.fid()]
        frm, to = ("door", "open") if open_ else ("open", "door")
        if any(v == frm for v in edges.values()):
            self.push_undo()
            for k, v in edges.items():
                if v == frm:
                    edges[k] = to
            self.changed()

    def _all_lights(self, on):
        m, fid = self.map(), self.fid()
        objs = [o for o in m.get("lights", []) if o.get("floor") == fid] + \
               [o for o in m.get("props", []) if o.get("floor") == fid and o.get("light")]
        if objs:
            self.push_undo()
            for o in objs:
                o["lit"] = bool(on)
            self.changed()

    def _rename_floor(self):
        from dnd_app.ui_desktop.popups import Ask
        f = self.floor()
        name, ok = Ask.getText(self, "Rename floor", "Its name", text=f["name"])
        if ok and name.strip():
            self.push_undo(); f["name"] = name.strip(); self.changed()

    def _map_menu(self, anchor):
        menu = QMenu(self)
        for icon, text, fn in (("pencil", "Rename or resize…", self._edit_map),
                               ("save", "Save it to a file…", self.export_map),
                               ("package", "Make a copy", self._copy_map)):
            menu.addAction(_icons.icon(icon, 16), text, fn)
        cat = self._category_menu(); cat.setTitle("Category"); cat.setIcon(_icons.icon("folder", 16))
        menu.addMenu(cat)
        menu.addSeparator()
        menu.addAction(_icons.icon("arrow_left", 16), "Back to the maps", self.go_home)
        menu.addAction(_icons.icon("trash", 16), "Delete it…", self._delete_map)
        menu.exec(anchor.mapToGlobal(anchor.rect().bottomLeft()))

    def _category_menu(self):
        from dnd_app.ui_desktop.dm_maps_home import cats
        st = self.screen.state
        menu = QMenu(self)

        def fill():
            menu.clear()
            i = st["map_index"]
            for c in cats(st):
                a = menu.addAction(_icons.icon("folder", 16), c)
                a.setCheckable(True); a.setChecked(self.map().get("category") == c)
                a.triggered.connect(lambda _c=False, c=c: (self.home.file(i, c), self._fill_top()))
            menu.addSeparator()
            menu.addAction("In no category", lambda: (self.home.file(i, None), self._fill_top()))
        menu.aboutToShow.connect(fill)
        return menu

    def _copy_map(self):
        i = self.screen.state["map_index"]
        self.home.duplicate(i)
        self.open_map(i + 1)

    def _show_help(self):
        from dnd_app.ui_desktop.popups import Popup
        d = Popup(self, "Keys and help", "How the map works.")
        for title, text in HELP:
            d.extra.addWidget(_h(title, TEXT, FS_SMALL, True))
            d.extra.addWidget(_h(text, TEXT2, FS_SMALL))
        d.add_button("Close", "ok", d.accept)
        d.run()

    def _sync_ribbon(self):
        """The ribbon's boxes and switches, as things are now."""
        rw = getattr(self, "_rw", None)
        m = self.map() if rw else None
        if not rw or not m:
            return
        from dnd_app.core import dm_vision as V
        link = self.players

        def put(w, fn):
            w.blockSignals(True); fn(); w.blockSignals(False)
        put(rw["preset"], lambda: rw["preset"].setCurrentIndex(self._preset.currentIndex()))
        put(rw["shape"], lambda: rw["shape"].setCurrentIndex(self._shape.currentIndex()))
        put(rw["size"], lambda: rw["size"].setValue(self._size.value()))
        put(rw["grid"], lambda: rw["grid"].setChecked(m.get("grid", True)))
        put(rw["low"], lambda: rw["low"].setChecked(self._low_walls))
        rw["low"].setEnabled(self.in_3d())
        put(rw["fog"], lambda: rw["fog"].setChecked(V.fog(m)["on"]))
        put(rw["live"], lambda: rw["live"].setChecked(link.live))
        put(rw["follow"], lambda: rw["follow"].setChecked(link.follow))
        from dnd_app.ui_desktop import map_3d
        put(rw["three"], lambda: rw["three"].setChecked(link.three_d))
        rw["three"].setEnabled(map_3d.available())

        def eyes():
            rw["eyes"].clear()
            rw["eyes"].addItem("The whole party", None)
            for key, _p, _c, st in self.screen._party:
                rw["eyes"].addItem(st["name"], key)
            rw["eyes"].setCurrentIndex(max(0, rw["eyes"].findData(link.eyes)))
        put(rw["eyes"], eyes)
        put(rw["order"], lambda: rw["order"].setCurrentIndex(max(0, rw["order"].findData(
            getattr(link, "turn_mode", "bloodied")))))
        put(rw["light"], lambda: rw["light"].setCurrentIndex(max(0, rw["light"].findData(V.floor_light(m, self.fid())))))
        for k, b in rw["time"].items():
            b.setChecked(V.floor_light(m, self.fid()) == k)
        img, size = self.floor_image(), self.picture_size()
        has = bool(img) and size is not None
        for w in (rw["across"], rw["strength"]):
            w.setEnabled(has)
        if has:
            put(rw["across"], lambda: rw["across"].setValue(size[0]))
            put(rw["strength"], lambda: rw["strength"].setValue(round(img.get("opacity", 1.0) * 100)))
        for it in self._pic_items:
            for b in it.buttons:
                b.setEnabled(has)
        for g in [g for _p, gs in self._ribbon.tabs.values() for g in gs]:
            for it in g.items:
                if it.check is not None:
                    for b in it.buttons:
                        b.setChecked(bool(it.check()))
        self._undo_btn.setEnabled(bool(self._undo)); self._redo_btn.setEnabled(bool(self._redo))

    def _ribbon_sep(self):
        sep = QFrame(); sep.setFixedWidth(1)
        sep.setStyleSheet(f"background:{BORDER};border:none;")
        sep.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Expanding)
        return sep

    def resizeEvent(self, e):
        super().resizeEvent(e)
        QTimer.singleShot(0, self._fit_ribbon)

    # ── over the map: the turn, the floors, the view ──────────────────────
    def _hud(self, name):
        f = QFrame(self.canvas); f.setObjectName(name)
        f.setStyleSheet(f"QFrame#{name}{{background:{qa(SURF, 0xe8)};border:1px solid {BORDER};border-radius:10px;}}"
                        f"QLabel{{border:none;background:transparent;}}")
        return f

    def _build_eyes_hud(self):
        self._hud_eyes = self._hud("dmHudEyes")
        el = QHBoxLayout(self._hud_eyes); el.setContentsMargins(12, 4, 4, 4); el.setSpacing(8)
        ic = QLabel(); ic.setPixmap(_icons.pixmap("eye", 16, TEAL)); el.addWidget(ic)
        self._eyes_lbl = _h("", TEXT, FS_BODY, True, wrap=False); self._eyes_lbl.setObjectName("dmEyesLabel")
        el.addWidget(self._eyes_lbl)
        back = _btn("Whole map", TEAL, variant="chip", height=32, min_height0=True, font_size=FS_SMALL)
        back.setToolTip("Back to the whole map (Esc, or right-click the ground)")
        back.setAccessibleName("Back to the whole map")
        back.clicked.connect(lambda: self.set_eyes(None))
        el.addWidget(back)
        self._hud_eyes.hide()

    def _build_huds(self):
        # the turn, at the top
        self._hud_turn = self._hud("dmHudTurn")
        tl = QHBoxLayout(self._hud_turn); tl.setContentsMargins(12, 4, 4, 4); tl.setSpacing(8)
        self._turn = _h("", TEXT, FS_BODY, True, wrap=False); self._turn.setObjectName("dmMapTurn")
        tl.addWidget(self._turn)
        back = _btn("", SURF2, variant="neutral", width=32, height=32, min_height0=True)
        _icons.set_button_icon(back, "arrow_left", 16)
        back.setToolTip("Back a turn"); back.setAccessibleName("Back a turn")
        back.clicked.connect(self.screen._prev)
        tl.addWidget(back)
        self._back_hud = back
        self._next_hud = _btn("Next turn", GOLD, variant="cta", height=32, min_height0=True, font_size=FS_SMALL,
                              text_color=GOLD2, hover_text=on_fill(GOLD))
        self._next_hud.setToolTip("Next turn  (Ctrl+Right)")
        self._next_hud.clicked.connect(self.screen._next)
        tl.addWidget(self._next_hud)
        # the floors, bottom left: the top storey at the top
        self._hud_floors = self._hud("dmHudFloors")
        fl = QVBoxLayout(self._hud_floors); fl.setContentsMargins(5, 5, 5, 5); fl.setSpacing(4)
        cap = _h("Floor", TEXT2, FS_SMALL, True, wrap=False); cap.setAlignment(Qt.AlignCenter)
        fl.addWidget(cap)
        self._floors_box = QVBoxLayout(); self._floors_box.setSpacing(4)
        fl.addLayout(self._floors_box)
        addf = _btn("", TEAL, variant="ghost", width=44, height=32, min_height0=True, border_alpha=0x88)
        addf.setFixedSize(44, 32)
        _icons.set_button_icon(addf, "plus", 16)
        addf.setToolTip("Add a floor: a storey above, or a cellar"); addf.setAccessibleName("Add a floor")
        addf.clicked.connect(self._add_floor)
        fl.addWidget(addf)
        # the view, bottom right
        self._hud_view = self._hud("dmHudView")
        vl = QHBoxLayout(self._hud_view); vl.setContentsMargins(4, 4, 4, 4); vl.setSpacing(4)
        fit = _btn("", SURF2, variant="neutral", width=32, height=32, min_height0=True)
        _icons.set_button_icon(fit, "fit", 16)
        fit.setToolTip("Fit the map in view, turned straight"); fit.setAccessibleName("Fit the map in view")
        fit.clicked.connect(self._fit_view)
        vl.addWidget(fit)
        self._2d_btn, self._3d_btn = self._dims_pair(vl, "dm3dButton")

    def _dims_pair(self, lay, name=""):
        """2D | 3D, side by side, the one in use filled."""
        from dnd_app.ui_desktop import map_3d
        pair = []
        for text, three in (("2D", False), ("3D", True)):
            b = _btn(text, TEAL, variant="chip", width=44, height=32, min_height0=True, font_size=FS_SMALL)
            b.setCheckable(True); b.setChecked(self._3d == three)
            b.setStyleSheet(b.styleSheet() + f"QPushButton:checked{{background:{TEAL};color:{on_fill(TEAL)};}}")
            b.setAccessibleName(f"{text} view")
            b.clicked.connect(lambda _c=False, three=three: self.set_3d(three))
            lay.addWidget(b); pair.append(b)
        b2, b3 = pair
        b2.setToolTip("The flat map")
        if name:
            b3.setObjectName(name)
        if map_3d.available():
            b3.setToolTip("See the map in 3D  (Ctrl+3)\nMiddle-drag turns it, right-drag moves it, "
                          "the wheel zooms; drag a piece to move it")
        else:
            b3.setEnabled(False)
            b3.setToolTip(map_3d.why_not() + " The map stays 2D.")
        return b2, b3

    def place_huds(self):
        if not hasattr(self, "_hud_view"):
            return
        w, h = self.canvas.width(), self.canvas.height()
        if self.view3d is not None:
            self.view3d.setGeometry(0, 0, w, h)
        for hud in (self._hud_turn, self._hud_floors, self._hud_view):
            for child in hud.findChildren(QWidget, options=Qt.FindDirectChildrenOnly):
                if child.isHidden() and not child.testAttribute(Qt.WA_WState_ExplicitShowHide):
                    child.show()             # (just put in: Qt would show it later)
            hud.layout().activate()
            hud.adjustSize()
        self._hud_turn.move(max(10, (w - self._hud_turn.width()) // 2), 10)
        eyes = getattr(self, "_hud_eyes", None)
        if eyes is not None and not eyes.isHidden():
            eyes.layout().activate(); eyes.adjustSize()
            eyes.move(max(10, (w - eyes.width()) // 2), 10 + self._hud_turn.height() + 8)
            eyes.raise_()
        self._hud_floors.move(10, max(10, h - self._hud_floors.height() - 10))
        self._hud_view.move(max(10, w - self._hud_view.width() - 10), max(10, h - self._hud_view.height() - 10))
        for hud in (self._hud_turn, self._hud_floors, self._hud_view):
            hud.raise_()

    def _picture_button(self):
        if self.floor_image():
            self.show_ribbon_tab("Map")            # its settings: the ribbon's Map tab
        else:
            self.add_picture()

    # ── the right: what's selected or the tool's settings, the turn order, the map ──
    def _build_side(self):
        tabs = QTabWidget(); tabs.setObjectName("dmSideTabs")
        tabs.setFixedWidth(340)
        tabs.setDocumentMode(True)
        bar = tabs.tabBar()
        bar.setExpanding(True); bar.setUsesScrollButtons(False); bar.setElideMode(Qt.ElideRight)
        host_style = (f"QScrollArea{{background:{SURF};border:none;}} QScrollArea > QWidget > QWidget"
                      f"{{background:{SURF};}} QLabel{{border:none;background:transparent;}}")
        self._inspector_host = QScrollArea(); self._inspector_host.setWidgetResizable(True)
        self._inspector_host.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._inspector_host.setObjectName("dmInspector")
        self._inspector_host.setStyleSheet(host_style)
        tabs.addTab(self._inspector_host, "Selected")
        # the fight's order, to drag onto the map
        turn = QWidget(); turn.setObjectName("dmTurnTab")
        turn.setStyleSheet(f"QWidget#dmTurnTab{{background:{SURF};}} QLabel{{border:none;background:transparent;}}"
                           f"QListWidget{{background:{BG};border:1px solid {BORDER};border-radius:6px;color:{TEXT};"
                           f"font-size:{FS_SMALL}px;outline:none;}}")
        tlay = QVBoxLayout(turn); tlay.setContentsMargins(12, 12, 12, 12); tlay.setSpacing(8)
        r = QHBoxLayout()
        r.addWidget(_icons.icon_header("pawn", _h("TURN ORDER", GOLD2, FS_SMALL, True, wrap=False)))
        r.addStretch(1)
        self._round_lbl = _h("", TEXT2, FS_SMALL, True, wrap=False)
        r.addWidget(self._round_lbl)
        tlay.addLayout(r)
        tlay.addWidget(_h("Drag onto the map. Double-click to place it, or to find it.", TEXT2, FS_SMALL))
        self._pieces = PieceList(self)
        self._pieces.setIconSize(QPixmap(24, 24).size())
        self._pieces.setItemDelegate(TurnDelegate(self._pieces))
        tlay.addWidget(self._pieces, 1)
        row = QHBoxLayout(); row.setSpacing(6)
        for text, ally, tip in (("Add monster", False, "From the Bestiary  (Ctrl+M)"),
                                ("Add summon", True, "A creature on the party's side: green")):
            b = _btn(text, GREEN if ally else CRIMSON, variant="chip", height=32, min_height0=True, font_size=FS_SMALL)
            _icons.set_button_icon(b, "plus", 14, GREEN if ally else CRIMSON)
            b.setToolTip(tip)
            b.clicked.connect(lambda _c=False, a=ally: self.screen._add_monster(ally=a))
            row.addWidget(b)
        tlay.addLayout(row)
        tabs.addTab(turn, "Turn order")
        _icons.set_tab_icon(tabs, turn, "pawn")
        self._side = tabs
        return tabs

    # ── 3D ────────────────────────────────────────────────────────────────
    def in_3d(self):
        return self._3d and self.view3d is not None

    def lost_3d(self):
        """The 3D view stopped working (map_3d): 2D from here on, and the 3D button says why."""
        from dnd_app.ui_desktop import map_3d
        self.set_3d(False)
        if self.view3d is not None:
            self.view3d.deleteLater()
            self.view3d = None
        self._3d_btn.setEnabled(False)
        self._3d_btn.setToolTip(map_3d.why_not() + " The map stays 2D.")
        self._fill_map_tab()

    def set_3d(self, on):
        from dnd_app.ui_desktop import map_3d
        on = bool(on)
        if on and self.view3d is None:
            self.view3d = map_3d.make_view(self, self.canvas)
            if self.view3d is None:
                from dnd_app.ui_desktop.popups import Tell
                self._3d_btn.setEnabled(False)
                self._3d_btn.setToolTip(map_3d.why_not() + " The map stays 2D.")
                Tell.information(self, "3D", map_3d.why_not() + " The map stays 2D.")
                on = False
            else:
                self.view3d.set_back("#07090c")
        if on and self.canvas.tool != "select":
            self.pick_tool("select")
        self._3d = on
        self._3d_btn.setChecked(on); self._2d_btn.setChecked(not on)
        self._fill_map_tab()
        if self.view3d is not None:
            self.view3d.setVisible(on)
            if on:
                self.place_huds()
                self.view3d.rebuild()
                self.view3d.setFocus()
        self.place_huds()
        self.canvas.update()
        if not on:
            self.canvas.setFocus()

    def _fit_view(self):
        if self.in_3d():
            self.view3d.fit()
        else:
            self.canvas.fit()

    def eyes_piece(self):
        """The piece the map is shown through the eyes of, if it's on this floor."""
        if not self.eyes_id or not self.map():
            return None
        pc = self.find("piece", self.eyes_id)
        if pc is None:
            self.eyes_id = None
            self._eyes_hud()
            return None
        return pc if pc.get("floor") == self.fid() else None

    def eyes_seen(self, pc):
        """What a piece sees ({(x, y): "bright" | "dim" | "grey"}), kept until something changes."""
        from dnd_app.core import dm_vision as V
        m, fid = self.map(), self.fid()
        eyes = self.eyes_of(pc)
        key = (m["id"], fid, eyes, json.dumps([m["cells"].get(fid), m["edges"].get(fid), m.get("lines", {}).get(fid),
                                               m.get("props"), m.get("lights"), m.get("areas"),
                                               [f.get("light") for f in m["floors"]]], sort_keys=True, default=str))
        if self._eyes_cache[0] != key:
            self._eyes_cache = (key, V.visible(m, fid, [eyes]))
        return self._eyes_cache[1]

    def set_eyes(self, pid):
        """Show the map through a piece's eyes (None: the whole map again)."""
        self.eyes_id = pid
        self._eyes_hud()
        self.canvas.update()
        if self.in_3d():
            self.view3d.refresh()

    def _eyes_hud(self):
        pc = self.find("piece", self.eyes_id) if self.eyes_id else None
        hud = getattr(self, "_hud_eyes", None)
        if hud is None:
            return
        if pc is None:
            hud.hide(); return
        _rec, _mx, name = self.record(pc)
        dv = self.eyes_of(pc)[2]
        self._eyes_lbl.setText(f"Through {name}'s eyes" + (f" · darkvision {dv} ft" if dv else " · no darkvision"))
        hud.show(); self.place_huds()

    def right_click_3d(self, pid):
        if pid:
            self.set_eyes(None if self.eyes_id == pid else pid)
        elif self.eyes_id:
            self.set_eyes(None)

    def _toggle_low_walls(self, on):
        self._low_walls = bool(on)
        if self.view3d is not None:
            self.view3d.refresh()

    def eyes_of(self, pc):
        """(x, y, darkvision ft) for a piece's eyes."""
        cx, cy = M.piece_centre(pc)
        if pc.get("pc"):
            return cx, cy, int((self.screen._stats(pc["pc"]) or {}).get("darkvision") or 0)
        from dnd_app.ui_desktop.map_3d import darkvision_of
        e = self.entry(pc.get("entry")) or {}
        return cx, cy, darkvision_of(e.get("creature"))

    def scene_3d(self):
        from dnd_app.core import dm_mesh as D
        from dnd_app.core import dm_vision as V
        m, fid = self.map(), self.fid()
        if not m:
            return None
        ctx = self.ctx()
        seen, dv = None, None
        looker = self.eyes_piece()
        if looker is not None:
            seen, dv = self.eyes_seen(looker), self.eyes_of(looker)[2]
        board = self.canvas.board
        sc = D.build(m, fid, area_cells=lambda a: board.area_cells(m, a), seen=seen,
                     low_walls=self._low_walls, dm=True, sel=self.sel, turn=ctx["turn"],
                     record=self.record, entry=self.entry, stats=self.screen._stats,
                     darkness=board.dark_cells(m, fid), darkvision=dv)
        sc["map_id"] = m["id"]
        sc["floor_y"] = D.floor_y(m, fid)
        img = sc.get("picture")
        if img and self.picture_size() is not None:
            pix = board.image(img.get("file"))
            qimg = pix.toImage() if pix is not None else None
            if qimg is not None and max(qimg.width(), qimg.height()) > 2048:
                qimg = qimg.scaled(2048, 2048, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            if qimg is not None:
                w, h = self.picture_size()
                sc["picture_image"] = qimg
                sc["picture_key"] = img.get("file")
                sc["picture_rect"] = (img.get("x", 0), img.get("y", 0), w, h)
        return sc

    def portrait_image(self, key):
        from dnd_app.ui_desktop.map_3d import portrait_disc
        char = self.screen._char(key) or {"name": key}
        return portrait_disc(char, self.canvas.board.picture(char))

    def clicked_3d(self, x, y, mods):
        ctrl = bool(mods & Qt.ControlModifier)
        hit = self.canvas.hit(x, y) if x >= 0 else None
        if ctrl:
            if hit:
                self.toggle_select(hit)
        else:
            self.set_selection({hit} if hit else set())
        if self.in_3d():
            self.view3d.refresh()

    def press_piece_3d(self, pid, mods):
        item = ("piece", pid)
        if mods & Qt.ControlModifier:
            self.toggle_select(item)
            self.view3d.refresh()
            return False
        if item not in self.sel:
            self.set_selection({item})
            self.view3d.refresh()
        self._drag3d = {"id": pid, "moved": False}
        return True

    def drag_piece_3d(self, pid, x, y):
        pc = self.find("piece", pid)
        d = self._drag3d
        if pc is None or d is None or d["id"] != pid:
            return
        m = self.map()
        n = M.SIZE_SQUARES.get(pc.get("size", "Medium"), 1)
        nx = max(0, min(m["w"] - n, math.floor(x - n / 2 + 0.5)))
        ny = max(0, min(m["h"] - n, math.floor(y - n / 2 + 0.5)))
        if (nx, ny) == (pc["x"], pc["y"]):
            return
        if not d["moved"]:
            self.push_undo()
            d["moved"] = True
        pc["x"], pc["y"] = nx, ny
        self.view3d.refresh()

    def drop_piece_3d(self, pid):
        d, self._drag3d = self._drag3d, None
        if d and d["moved"]:
            self.changed()

    def key_3d(self, e):
        if e.key() == Qt.Key_3 and e.modifiers() & Qt.ControlModifier:
            self.set_3d(False)
            return True
        self.canvas.keyPressEvent(e)
        if self.in_3d():
            self.view3d.refresh()
        return True

    def players_state(self):
        """The Show players button says when there's something new to show."""
        link = self.players
        open_ = link.is_open()
        self._pw_btn.setChecked(open_)
        self._pw_btn.setAccessibleName("Players' window" + (", open" if open_ else ""))
        if link.live and open_:
            self._show_btn.setText("Live")
            self._show_btn.setEnabled(False)
        else:
            self._show_btn.setEnabled(True)
            self._show_btn.setText("Show players  ●" if link.pending and open_ else "Show players")
        self._show_btn.setAccessibleName("Show players" + (", changes not shown yet" if link.pending else ""))
        self._pw_btn.setToolTip("The players' window is open" if open_ else
                                "Open the map the players see, on a second screen or a TV")
        self._sync_ribbon()

    def _set_fog_on(self, on):
        from dnd_app.core import dm_vision as V
        self.push_undo()
        V.fog(self.map())["on"] = bool(on)
        self.changed()

    def _fog_all(self, show):
        from dnd_app.core import dm_vision as V
        self.push_undo()
        (V.reveal_all if show else V.reset_fog)(self.map(), self.fid())
        self.changed()

    def fog_show(self):
        return self._fog_mode.currentData()

    def fog_box(self, rect):
        from dnd_app.core import dm_vision as V
        x0, y0, x1, y1 = rect
        if x1 <= x0 or y1 <= y0:
            return
        self.push_undo()
        V.reveal(self.map(), self.fid(), {(x, y) for x in range(x0, x1) for y in range(y0, y1)}, self.fog_show())
        self.changed()

    def light_preset(self):
        """The light (or darkness) the Light tool puts down."""
        from dnd_app.core import dm_vision as V
        name = self._light_kind.currentData()
        if name == "~own":
            return {"name": "Light", "bright": self._light_b.value(), "dim": self._light_d.value()}
        dark = V.dark_preset(name)
        if dark:
            return {"name": dark[0], "bright": dark[1], "dim": 0, "dark": dark[2]}
        n, b, d = V.light_preset(name) or ("Torch", 20, 20)
        return {"name": n, "bright": b, "dim": d}

    def add_light(self, x, y):
        self.push_undo()
        lt = {"id": M.new_id(), "floor": self.fid(), "x": x, "y": y, **self.light_preset()}
        self.map().setdefault("lights", []).append(lt)
        self.sel, self._region = {("light", lt["id"])}, None
        self.changed()

    def _fill_top(self):
        st = self.screen.state
        cur = self.map()
        self._name_lbl.setText(cur["name"])
        self._name_more.setText(("•  " + cur["category"] + "  " if cur.get("category") else "") + "•  Saved ▾")
        while self._floors_box.count():
            it = self._floors_box.takeAt(0)
            if it.widget():
                it.widget().hide(); it.widget().setParent(None); it.widget().deleteLater()
        m = self.map()
        for f in reversed(m["floors"]):          # the top storey first
            b = QPushButton(floor_tag(f)); b.setCheckable(True); b.setChecked(f["id"] == self.fid())
            b.setCursor(Qt.PointingHandCursor)
            b.setFixedSize(44, 32)
            b.setStyleSheet(f"QPushButton{{background:{SURF2};border:1px solid {BORDER2};border-radius:6px;"
                            f"color:{TEXT2};font-size:{FS_SMALL}px;font-weight:800;padding:0;"
                            f"min-height:30px;max-height:30px;}}"
                            f"QPushButton:checked{{background:{qa(TEAL, 0x55)};border-color:{TEAL};color:{TEXT};}}")
            b.clicked.connect(lambda _c=False, fid=f["id"]: self.set_floor(fid))
            b.setContextMenuPolicy(Qt.CustomContextMenu)
            b.customContextMenuRequested.connect(lambda _p, fid=f["id"], w=b: self._floor_menu(fid, w))
            b.setToolTip(f"{f['name']}\nPage Up / Page Down go between floors; right-click to rename or remove")
            b.setAccessibleName(f["name"])
            self._floors_box.addWidget(b)
        self._hud_floors.setVisible(True)
        init = st["init"]
        cur = self.screen._current_entry()
        if cur is not None and init.get("round"):
            self._turn.setText(f"Round {init['round']} · {self.screen._record(cur)[2]}'s turn")
            self._next_hud.setText("Next turn")
        else:
            self._turn.setText("Not fighting yet")
            self._next_hud.setText("Start combat")
        self._back_hud.setVisible(bool(init.get("round")))
        self._hud_turn.setVisible(bool(init.get("order")))
        self._round_lbl.setText(f"Round {init['round']}" if init.get("round") else "Not started")
        self.place_huds()

    def _pick_map(self, i):
        self.screen.state["map_index"] = i
        self._fid = self.map()["floors"][0]["id"]
        self.sel, self._region = set(), None
        self.screen._save(); self.refresh(); self.canvas.fit()

    def _new_map(self):
        from dnd_app.ui_desktop.popups import Ask
        name, ok = Ask.getText(self, "New map", "Its name", text=f"Map {len(self.screen.state['maps']) + 1}")
        if not ok or not name.strip():
            return
        self.push_undo()
        self.screen.state["maps"].append(M.blank_map(name.strip()))
        self._pick_map(len(self.screen.state["maps"]) - 1)

    def _add_map(self, m):
        """A new map in the list (its name made different from the others'), shown."""
        names = {x["name"] for x in self.screen.state["maps"]}
        base, n = m["name"], 2
        while m["name"] in names:
            m["name"] = f"{base} ({n})"; n += 1
        self.push_undo()
        self.screen.state["maps"].append(m)
        self.open_map(len(self.screen.state["maps"]) - 1)

    def export_map(self):
        """This map to a file: for another campaign, or another DM."""
        import os
        from PySide6.QtWidgets import QFileDialog
        from dnd_app.ui_desktop.popups import Tell
        m = self.map()
        safe = "".join(c for c in m["name"] if c.isalnum() or c in " -_").strip() or "Map"
        path, _f = QFileDialog.getSaveFileName(self, "Save this map", os.path.join(dm.dm_dir(), safe + dm.MAP_EXT), f"Maps (*{dm.MAP_EXT})")
        if not path:
            return
        if not path.endswith(dm.MAP_EXT):
            path += dm.MAP_EXT
        try:
            dm.export_map(m, path)
        except OSError as e:
            Tell.warning(self, "Couldn't save the map", str(e))
            return
        Tell.information(self, "Map saved", f"{os.path.basename(path)}: its floors, walls, ground, scenery, "
                                            "lights and pictures. Import it with Import, Map (full). The "
                                            "creatures and spells on it stay here.")

    def import_map(self):
        """A map saved to a file (Save it to a file…), as a new map."""
        import os
        from PySide6.QtWidgets import QFileDialog
        from dnd_app.ui_desktop.popups import Tell
        path, _f = QFileDialog.getOpenFileName(self, "Import a map", dm.dm_dir(),
                                               f"Maps (*{dm.MAP_EXT})")
        if not path:
            return
        try:
            m = dm.import_map(path)
        except (OSError, ValueError, KeyError, TypeError) as e:
            Tell.warning(self, "Couldn't import the map", str(e) or "That file can't be read.")
            return
        self._add_map(m)

    def import_picture_map(self):
        """A battle map picture, as a new map with it on the ground floor."""
        from dnd_app.ui_desktop.map_picture import setup_picture
        title = []
        got = setup_picture(self, title)
        if not got:
            return
        img, hide_grid = got
        m = M.blank_map(title[0] if title else "Map")
        m["floors"][0]["image"] = img
        if hide_grid is not None:
            m["grid"] = not hide_grid
        self._add_map(m)
        self.fit_to_picture()
        self.changed()
        self.canvas.fit()
        self.show_ribbon_tab("Map")            # Line up, Measure: the ribbon's Map tab

    def _edit_map(self):
        from dnd_app.ui_desktop.popups import Popup
        m = self.map()
        d = Popup(self, "This map", "Its name, and its size in squares (5 ft each).")
        name = QLineEdit(m["name"]); name.setStyleSheet(f"QLineEdit{{{d.field_style()}}}")
        d.extra.addWidget(name)
        row = QHBoxLayout()
        boxes = []
        for label, val in (("Across", m["w"]), ("Down", m["h"])):
            row.addWidget(_h(label, TEXT2, FS_SMALL, wrap=False))
            sb = QSpinBox(); sb.setRange(5, 200); sb.setValue(val); sb.setMinimumWidth(80)
            row.addWidget(sb); boxes.append(sb)
        row.addStretch(1)
        d.extra.addLayout(row)
        d.add_button("Cancel", "back", d.reject)
        d.add_button("Save", "ok", d.accept).setDefault(True)
        if d.run() != QDialog.Accepted:
            return
        self.push_undo()
        m["name"] = name.text().strip() or m["name"]
        m["w"], m["h"] = boxes[0].value(), boxes[1].value()
        self.changed(); self.canvas.fit()

    def _delete_map(self):
        from dnd_app.ui_desktop.popups import Tell
        st = self.screen.state
        m = self.map()
        if not Tell.choose(self, f"Delete {m['name']}?", "The map goes, with everything on it. "
                           "Ctrl+Z brings it back.", "Delete", ):
            return
        self.push_undo()
        del st["maps"][st["map_index"]]
        if not st["maps"]:
            st["maps"].append(M.blank_map("Map 1"))
        self._pick_map(max(0, st["map_index"] - 1))

    def set_floor(self, fid):
        self._fid = fid
        self.sel, self._region = set(), None
        self.refresh()

    def step_floor(self, d):
        floors = self.map()["floors"]
        i = next((n for n, f in enumerate(floors) if f["id"] == self.fid()), 0)
        self.set_floor(floors[max(0, min(len(floors) - 1, i + d))]["id"])

    def other_floor(self):
        """The floor new stairs lead to: the next one up, else down."""
        floors = self.map()["floors"]
        i = next((n for n, f in enumerate(floors) if f["id"] == self.fid()), 0)
        if i + 1 < len(floors):
            return floors[i + 1]["id"]
        return floors[i - 1]["id"] if i > 0 else None

    def _add_floor(self):
        from dnd_app.ui_desktop.popups import Ask
        m = self.map()
        top = max(f["level"] for f in m["floors"])
        choice, ok = Ask.getItem(self, "Add a floor", "Where?", ["Upstairs (a storey above)", "A cellar (below)"],
                                 0, False)
        if not ok:
            return
        up = choice.startswith("Up")
        level = top + 1 if up else min(f["level"] for f in m["floors"]) - 1
        default = f"Floor {level}" if up else ("Cellar" if level == -1 else f"Cellar {-level}")
        name, ok = Ask.getText(self, "Add a floor", "Its name", text=default)
        if not ok or not name.strip():
            return
        self.push_undo()
        here = self.fid()
        fid = M.add_floor(m, name.strip(), level)
        # stairs on this floor that led nowhere now lead to the new one
        for s in m["stairs"]:
            if s.get("floor") == here and not s.get("to"):
                s["to"] = fid
        self._fid = fid
        self.changed()

    def _floor_menu(self, fid, w):
        from dnd_app.ui_desktop.popups import Ask, Tell
        m = self.map()
        menu = QMenu(self)

        def rename():
            f = next(f for f in m["floors"] if f["id"] == fid)
            t, ok = Ask.getText(self, "Rename floor", "Its name", text=f["name"])
            if ok and t.strip():
                self.push_undo(); f["name"] = t.strip(); self.changed()

        def remove():
            if Tell.choose(self, f"Remove {M.floor_name(m, fid)}?", "Its ground, walls, stairs, spell areas and "
                           "pieces go with it. Ctrl+Z brings it back.", "Remove"):
                self.push_undo(); M.remove_floor(m, fid); self.changed()
        menu.addAction("Rename…", rename)
        a = menu.addAction("Remove…", remove)
        a.setEnabled(len(m["floors"]) > 1)
        menu.exec(QCursor.pos())

    # ── each tool's settings (shown on the right while it's picked) ───────
    def _build_tool_options(self):
        self._opts = QWidget(self); self._opts.hide()
        opts_lay = QVBoxLayout(self._opts); opts_lay.setContentsMargins(0, 0, 0, 0); opts_lay.setSpacing(0)
        self._opt_pages = {}

        def page(key, widgets):
            w = QWidget(); l = QVBoxLayout(w); l.setContentsMargins(0, 0, 0, 0); l.setSpacing(8)
            for x in widgets:
                l.addWidget(x)
            opts_lay.addWidget(w); self._opt_pages[key] = w

        def hint(text):
            return _h(text, TEXT2, FS_SMALL)

        def combo(name, items, current=0):
            box = QComboBox(); box.setAccessibleName(name)
            for label, data in items:
                box.addItem(label, data)
            box.setCurrentIndex(current)
            box.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            box.setMinimumContentsLength(8)
            return box
        self._terrain = combo("Ground", [(M.TERRAIN_NAMES[t], t) for t in M.TERRAIN] +
                              [("Just its look (keep the ground)", "look"), ("Rub out (no ground)", "")])
        self._look = combo("Looks like", [("Plain", "")] + [(M.LOOK_NAMES[k], k) for k in M.LOOKS])
        from PySide6.QtGui import QIcon
        for i, k in enumerate(M.LOOKS, 1):
            self._look.setItemIcon(i, QIcon(look_tile(k, 40)))
        self._look.setIconSize(QSize(18, 18))
        self._terrain.currentIndexChanged.connect(
            lambda _i: self._look.setEnabled(self._terrain.currentData() in M.HAS_LOOK | {"look"}))
        self._ground_mode = combo("How to lay it", [("Drag a box", 0), ("Brush, 1 square", 1), ("Brush, 3 squares", 3),
                                                    ("Brush, 5 squares", 5)])
        self._wall_kind = combo("What to put in", [("Wall", "wall"), ("Window (blocks moving, not seeing)", "window"),
                                                   ("Door (click a wall)", "door")])
        self._wall_kind.activated.connect(
            lambda _i: self.pick_tool("door" if self._wall_kind.currentData() == "door" else "wall"))
        self._line_kind = combo("What it is", [(M.LINE_NAMES[k], k) for k in M.LINE_KINDS])
        self._tree_size = combo("Size", [(f"{name}, {ft} ft across", ft) for name, ft in TREES], 2)
        self._room_kind = combo("What to put down", [("Room", "room"), ("Stairs", "stairs"),
                                                     ("Slope (tunnel, cave)", "slope")])
        self._room_kind.activated.connect(
            lambda _i: self.pick_tool("room" if self._room_kind.currentData() == "room" else "stairs"))
        self._preset = combo("Spell", [(name, name) for name, *_r in M.AREA_PRESETS] + [("Custom…", "")])
        self._shape = combo("Shape", [(M.SHAPE_NAMES[sh], sh) for sh in M.SHAPES])
        self._size = QSpinBox(); self._size.setRange(5, 300); self._size.setSingleStep(5); self._size.setSuffix(" ft")
        self._size.setAccessibleName("Size")
        self._preset.currentIndexChanged.connect(self._preset_changed)
        self._shape.currentIndexChanged.connect(lambda _i: self._preset.setCurrentIndex(self._preset.count() - 1)
                                                if self._shape.hasFocus() else None)
        self._size.valueChanged.connect(lambda _v: self._preset.setCurrentIndex(self._preset.count() - 1)
                                        if self._size.hasFocus() else None)
        size_row = QWidget(); sr = QHBoxLayout(size_row); sr.setContentsMargins(0, 0, 0, 0)
        sr.addWidget(self._shape, 1); sr.addWidget(self._size)
        page("ground", [self._terrain, self._look, self._ground_mode,
                        hint("Looks like: what floor and difficult terrain look like (stone, planks, sand...), "
                             "in 2D and 3D. Liquids, ice and pits have their own look, and show on the "
                             "players' map too.")])
        page("room", [self._room_kind,
                      hint("A room is ground with walls round it: drag a box. Stairs and slopes: drag from the "
                           "bottom to the top; they lead to the next floor up (or down).")])
        page("wall", [self._wall_kind, hint("Put doors in a wall with Door: click the wall. Click a door "
                                            "to make it a wall again.")])
        page("trace", [self._line_kind, hint("Backspace takes the last point back.")])
        # trees and bushes of the simple kind, or the ready-made models
        from dnd_app.core import dm_decor
        self._env_group = combo("What to put down", [("Simple trees and bushes", "")]
                                + [(g, g) for g in dm_decor.groups()], 1 if dm_decor.available() else 0)
        self._env_list = QListWidget(); self._env_list.setAccessibleName("Which one")
        self._env_list.setViewMode(QListWidget.IconMode); self._env_list.setIconSize(QSize(56, 56))
        self._env_list.setGridSize(QSize(92, 116)); self._env_list.setMovement(QListWidget.Static)
        self._env_list.setResizeMode(QListWidget.Adjust); self._env_list.setWordWrap(True)
        self._env_list.setTextElideMode(Qt.ElideNone)
        self._env_list.setFixedHeight(330)
        self._env_list.setStyleSheet(f"QListWidget{{background:{BG};border:1px solid {BORDER};border-radius:6px;"
                                     f"color:{TEXT};font-size:{FS_TINY}px;outline:none;"
                                     f"min-height:330px;max-height:330px;}}"
                                     f"QListWidget::item:selected{{background:{SURF2};border:1px solid {SELECT};"
                                     f"border-radius:6px;color:{TEXT};}}")
        self._env_scale = QSpinBox(); self._env_scale.setRange(25, 400); self._env_scale.setSingleStep(25)
        self._env_scale.setSuffix(" %"); self._env_scale.setValue(100); self._env_scale.setAccessibleName("Size")
        self._env_scale.setToolTip("Size, against its usual size")
        self._env_vary = QCheckBox("Vary each one: turn it, and size it a little")
        self._env_vary.setChecked(True)
        scale_row = QWidget(); scr = QHBoxLayout(scale_row); scr.setContentsMargins(0, 0, 0, 0); scr.setSpacing(8)
        scr.addWidget(_h("Size", TEXT2, FS_SMALL, wrap=False)); scr.addWidget(self._env_scale, 1)
        self._env_hint = hint("Click the map to put one down; select it to turn it (R) or size it.")
        self._env_group.currentIndexChanged.connect(lambda _i: self._fill_env())
        page("tree", [self._env_group, self._tree_size, self._env_list, scale_row, self._env_vary, self._env_hint])
        self._fill_env()
        page("area", [self._preset, size_row])
        # lights, and darkness
        from dnd_app.core import dm_vision as V
        self._light_kind = combo("Light or darkness",
                                 [(f"{n}  ({b} + {d} ft)" if b else f"{n}  (dim, {d} ft)", n) for n, b, d in V.LIGHTS]
                                 + [(f"{n}  ({r} ft)", n) for n, r, _k in V.DARKS] + [("A light of your own", "~own")])
        self._light_kind.insertSeparator(len(V.LIGHTS))
        self._light_kind.insertSeparator(len(V.LIGHTS) + len(V.DARKS) + 1)
        self._light_kind.setCurrentIndex(self._light_kind.findData("Torch"))
        own = QWidget(); ol = QHBoxLayout(own); ol.setContentsMargins(0, 0, 0, 0); ol.setSpacing(8)
        self._light_b = QSpinBox(); self._light_d = QSpinBox()
        for sb, name, v in ((self._light_b, "Bright", 20), (self._light_d, "Dim beyond", 20)):
            sb.setRange(0, 300); sb.setSingleStep(5); sb.setSuffix(" ft"); sb.setValue(v); sb.setAccessibleName(name)
            sb.setToolTip(name)
            box = QVBoxLayout(); box.setSpacing(2)
            box.addWidget(_h(name, TEXT2, FS_SMALL, wrap=False)); box.addWidget(sb)
            ol.addLayout(box)
        self._light_kind.currentIndexChanged.connect(lambda _i: own.setVisible(self._light_kind.currentData() == "~own"))
        own.setVisible(False)
        self._fog_mode = combo("Show or hide", [("Show them these squares", True), ("Hide them again", False)])
        page("light", [self._light_kind, own,
                       hint("Lights matter on a floor that's dim or dark (View tab). Darkness from the spell lets "
                            "no light in and darkvision can't see into it; a deep shadow is just dark.")])
        page("fog", [self._fog_mode, hint("What they've seen stays on their map, dimmed.")])
        # blocks and other shapes
        self._prop_kind = QComboBox(); self._prop_kind.setAccessibleName("What to put down")
        for name, w, d, h in M.PROPS:
            shape = M.PROP_PRESET_SHAPE.get(name, "box")
            size = f"{w:g} ft across" if shape in ("cylinder", "sphere", "cone") else f"{w:g} × {d:g} ft"
            self._prop_kind.addItem(f"{name}  ({size}, {h:g} ft high)", name)
        self._prop_kind.insertSeparator(self._prop_kind.count())
        for shape in M.PROP_SHAPES:
            self._prop_kind.addItem(f"A {M.PROP_SHAPE_NAMES[shape].split(',')[0].lower()} of your own (drag it out)",
                                    "~" + shape)
        self._prop_h = QSpinBox(); self._prop_h.setRange(1, 200); self._prop_h.setSuffix(" ft high")
        self._prop_h.setAccessibleName("Height")
        self._prop_kind.currentIndexChanged.connect(
            lambda _i: self._prop_h.setValue(int(round(self._prop_preset()[3]))) if not str(
                self._prop_kind.currentData()).startswith("~") else None)
        self._prop_h.setValue(4)
        self._prop_kind.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self._prop_kind.setMinimumContentsLength(8)
        page("block", [self._prop_kind, self._prop_h,
                       hint(f"{M.SIGHT_FT} ft high or more hides what's behind it. Drag for your own size.")])
        # marked squares
        self._mark_kind = QComboBox(); self._mark_kind.setAccessibleName("Mark")
        for kind, name, colour, _sign in M.MARKS:
            pm = QPixmap(14, 14); pm.fill(Qt.transparent)
            pp = QPainter(pm); pp.setRenderHint(QPainter.Antialiasing); pp.setPen(Qt.NoPen)
            pp.setBrush(QColor(colour)); pp.drawEllipse(1, 1, 12, 12); pp.end()
            from PySide6.QtGui import QIcon
            self._mark_kind.addItem(QIcon(pm), name, kind)
        self._mark_kind.addItem("Rub marks out", "~rub")
        self._mark_who = combo("Who sees it", [("Only you see it", "dm"), ("The players see it too", "all")])
        self._mark_size = combo("Brush", [("Brush, 1 square", 1), ("Brush, 3 squares", 3)])
        page("mark", [self._mark_kind, self._mark_who, self._mark_size,
                      hint("Drag to paint. Painting next to a mark of the same kind makes it bigger. Click a mark "
                           "with Select to write a note on it.")])
        # twinkles
        self._tw_colour = M.TWINKLE_COLOURS[0]
        sw = QWidget(); swl = QHBoxLayout(sw); swl.setContentsMargins(0, 0, 0, 0); swl.setSpacing(6)
        self._tw_swatches = []
        for c in M.TWINKLE_COLOURS:
            b = QPushButton(); b.setFixedSize(26, 26); b.setCursor(Qt.PointingHandCursor)
            b.setToolTip("Colour"); b.setAccessibleName(f"Colour {c}")
            b.clicked.connect(lambda _c=False, c=c: self._pick_twinkle_colour(c))
            swl.addWidget(b); self._tw_swatches.append((c, b))
        swl.addStretch(1)
        self._pick_twinkle_colour(self._tw_colour)
        page("twinkle", [sw, hint("They see it sparkle on their map, even in the fog, once you Show players. "
                                  "Take it away when they've found what it marks.")])
        page("other", [])
        for sub, parent in PARENT_TOOL.items():
            self._opt_pages[sub] = self._opt_pages[parent]
        self._preset_changed(0)

    def _pick_twinkle_colour(self, c):
        self._tw_colour = c
        for col, b in self._tw_swatches:
            b.setStyleSheet(f"QPushButton{{background:{col};border:2px solid {'#22b8cf' if col == c else '#00000066'};"
                            f"border-radius:13px;min-height:0;max-height:26px;padding:0;}}")

    def twinkle_colour(self):
        return self._tw_colour

    def mark_kind(self):
        k = self._mark_kind.currentData()
        return None if k == "~rub" else k

    def mark_brush(self):
        return self._mark_size.currentData() or 1

    def paint_mark(self, cells, into):
        """Paint (or rub out) marks on squares while the Mark tool drags."""
        m, fid = self.map(), self.fid()
        kind = self.mark_kind()
        if kind is None:
            M.unmark(m, fid, cells)
            into = None
        else:
            into = M.mark(m, fid, cells, kind, self._mark_who.currentData(), into)
        self.canvas.update()
        return into

    def add_twinkle(self, x, y):
        self.push_undo()
        tw = M.new_twinkle(self.fid(), x, y, self._tw_colour)
        self.map().setdefault("twinkles", []).append(tw)
        self.sel, self._region = {("twinkle", tw["id"])}, None
        self.changed()

    def _preset_changed(self, _i):
        self._area_name = None
        name = self._preset.currentData()
        p = next((p for p in M.AREA_PRESETS if p[0] == name), None)
        if p:
            self._shape.blockSignals(True); self._size.blockSignals(True)
            self._shape.setCurrentIndex(M.SHAPES.index(p[1])); self._size.setValue(p[2])
            self._shape.blockSignals(False); self._size.blockSignals(False)

    def stairs_kind(self):
        k = self._room_kind.currentData()
        return k if k in ("stairs", "slope") else "stairs"

    def area_preview(self, origin, at):
        name = self._preset.currentData()
        a = M.area_from_preset(name or "Area", self.fid(), origin[0], origin[1])
        if not name:
            a["name"] = getattr(self, "_area_name", None) or "Area"     # (a spell from Spells)
        a["shape"] = self._shape.currentData()
        a["size"] = self._size.value()
        # a spell cast from the caster's own space starts from them: the one
        # pressed on, else the one whose turn it is
        caster = None
        if name in M.FROM_CASTER:
            caster = M.piece_at(self.map(), self.fid(), *origin)
            if caster is None:
                caster = self._turn_piece()
                if caster is not None and caster.get("floor") != self.fid():
                    caster = None
        if caster is not None:
            origin = M.piece_centre(caster)
        dx, dy = at[0] - origin[0], at[1] - origin[1]
        if math.hypot(dx, dy) > 0.3:
            step = 90 if a["shape"] == "cube" else 5      # aimed to within 5°
            a["angle"] = round(math.degrees(math.atan2(dy, dx)) / step) * step % 360
        if a["shape"] == "line" and caster is None and name not in M.FROM_CASTER and math.hypot(dx, dy) > 0.3:
            # a wall (Wall of Fire): from where it's pressed to where it's let
            # go, in 5-ft steps, up to its size
            a["size"] = a["full"] = max(5, min(a["size"], round(math.hypot(dx, dy)) * 5))
            M.wall_clipped(self.map(), a)         # (it stops at a wall in its way)
        if caster is not None:
            a["x"], a["y"] = M.caster_origin(caster, a["shape"], a["angle"])
            a["from"], a["follows"] = caster["id"], name in M.MOVES_WITH_CASTER
            a["from_at"] = [caster["x"], caster["y"], caster.get("floor")]
        return a

    def pick_tool(self, key):
        if key in HINTS and not self.floor_image():
            key = "select"
        for k, bs in self._tool_btns.items():
            for b in bs:
                b.setChecked(k == key or (k == PARENT_TOOL.get(key) and key not in self._tool_btns))
        tab = next((name for name, (_p, gs) in self._ribbon.tabs.items()
                    if any(it.tool == key for g in gs for it in g.items)), None)
        if tab and not self._tab_btns[tab].isChecked() and key != "select":
            self.show_ribbon_tab(tab)
        # the kind shown matches the tool (O or S picked it from the keyboard)
        for box, sub, same in ((self._wall_kind, "door", ("door",)), (self._room_kind, "stairs", ("stairs", "slope"))):
            parent = PARENT_TOOL[sub]
            if key == sub and box.currentData() not in same:
                box.setCurrentIndex(box.findData(same[0]))
            elif key == parent and box.currentData() in same:
                box.setCurrentIndex(0)
        cur = self._opt_pages.get(key, self._opt_pages["other"])
        for w in self._opt_pages.values():
            w.setVisible(w is cur)       # (a hidden one takes no room)
        self.canvas.set_tool(key)
        if key != "select":
            self._side.setCurrentIndex(0)       # its settings
            if self._3d:
                self.set_3d(False)              # (the tools build on the 2D map)
        self._fill_inspector()
        self.canvas.setFocus()

    def _piece_icon(self, kind, data):
        pm = QPixmap(52, 52); pm.fill(Qt.transparent)
        p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(2, 2, 48, 48)
        if kind == "pc":
            from dnd_app.ui_desktop.portrait import _paint
            _paint(p, r, data, self.canvas.board.picture(data))
        else:
            fill, ring, ink = ALLY if data.get("kind") == "ally" else ENEMY
            p.setPen(QPen(QColor(ring), 3)); p.setBrush(QColor(fill)); p.drawEllipse(r.adjusted(1, 1, -1, -1))
            f = QFont(); f.setPixelSize(30); p.setFont(f); p.setPen(QColor(ink))
            p.drawText(r, Qt.AlignCenter, GLYPH.get(data.get("piece", "pawn"), GLYPH["pawn"]))
        p.end()
        from PySide6.QtGui import QIcon
        return QIcon(pm)

    def _fill_pieces(self):
        """The turn order (the party and the fight's creatures), to drag on."""
        m = self.map()
        where = {}
        for pc in m["pieces"]:
            where[pc.get("pc") or pc.get("entry")] = pc.get("floor")
        cur = self._pieces.currentItem().data(Qt.UserRole) if self._pieces.currentItem() else None
        self._pieces.clear()
        now = self.screen._current_entry()
        fighting = bool(self.screen.state["init"].get("round"))
        party = {key: char for key, _p, char, _st in self.screen._party}
        rows, listed = [], set()
        for e in self.screen.state["init"]["order"]:
            if e.get("kind") == "pc":
                if e.get("key") not in party:
                    continue
                listed.add(e["key"])
                data, icon, ident = "pc:" + e["key"], self._piece_icon("pc", party[e["key"]]), e["key"]
            else:
                data, icon, ident = "entry:" + e["id"], self._piece_icon("e", e), e["id"]
            rows.append((data, icon, ident, e, e.get("init"), fighting and e is now))
        for key, _p, char, _st in self.screen._party:
            if key not in listed:
                rows.append(("pc:" + key, self._piece_icon("pc", char), key, key, None, False))
        for data, icon, ident, who, init, is_now in rows:
            rec, mx, name = self.screen._record(who)
            fl = where.get(ident)
            tag = "" if fl is None or fl == self.fid() else f"  ({M.floor_name(m, fl)})"
            it = QListWidgetItem(icon, name + tag)
            it.setData(Qt.UserRole, data)
            it.setData(Qt.UserRole + 1, {"init": init, "now": is_now, "placed": fl is not None,
                                         "hp": (rec or {}).get("hp") if rec is not None else None, "mx": mx})
            it.setToolTip(f"{name}: on the map" if fl else f"{name}: not on the map yet, drag it on")
            self._pieces.addItem(it)
            if data == cur:
                self._pieces.setCurrentItem(it)

    # ── selection ─────────────────────────────────────────────────────────
    def set_selection(self, sel, region=None):
        self.sel = set(sel)
        self._region = region
        self._box = None
        if self.sel or region:
            self._side.setCurrentIndex(0)
        self._fill_inspector()
        self.canvas.update()

    def toggle_select(self, item):
        self.sel ^= {item}
        self._side.setCurrentIndex(0)
        self._fill_inspector(); self.canvas.update()

    def select_all(self):
        m, fid = self.map(), self.fid()
        sel = {("piece", p["id"]) for p in m["pieces"] if p.get("floor") == fid}
        sel |= {("area", a["id"]) for a in m["areas"] if a.get("floor") == fid}
        sel |= {("stairs", s["id"]) for s in m["stairs"] if s.get("floor") == fid}
        for kind in ("prop", "light", "twinkle"):
            sel |= {(kind, o["id"]) for o in m.get(kind + "s", []) if o.get("floor") == fid}
        self.set_selection(sel, (0, 0, m["w"], m["h"]))

    def select_box(self, x0, y0, x1, y1, add=False):
        m, fid = self.map(), self.fid()
        sel = set(self.sel) if add else set()
        for p in m["pieces"]:
            cx, cy = M.piece_centre(p)
            if p.get("floor") == fid and x0 <= cx <= x1 and y0 <= cy <= y1:
                sel.add(("piece", p["id"]))
        for a in m["areas"]:
            if a.get("floor") != fid:
                continue
            if x0 <= a["x"] <= x1 and y0 <= a["y"] <= y1:
                sel.add(("area", a["id"]))
            elif a.get("name") in M.WALL_SPELLS and any(x0 <= cx + .5 <= x1 and y0 <= cy + .5 <= y1
                                                         for cx, cy in self.canvas.board.area_cells(m, a)):
                sel.add(("area", a["id"]))          # (a wall of fire: any of its squares in the box)
        for s in m["stairs"]:
            if s.get("floor") == fid and x0 <= s["x"] + s["w"] / 2 <= x1 and y0 <= s["y"] + s["h"] / 2 <= y1:
                sel.add(("stairs", s["id"]))
        for kind in ("prop", "light", "twinkle"):
            for o in m.get(kind + "s", []):
                if o.get("floor") == fid and x0 <= o["x"] <= x1 and y0 <= o["y"] <= y1:
                    sel.add((kind, o["id"]))
        rx0, ry0 = max(0, round(x0)), max(0, round(y0))
        rx1, ry1 = min(m["w"], round(x1)), min(m["h"], round(y1))
        region = (rx0, ry0, rx1, ry1) if rx1 > rx0 and ry1 > ry0 else None
        # a box round creatures or things takes just them; round bare ground, the ground and walls
        caught = sel - (self.sel if add else set())
        keep = self._region if add else None
        self.set_selection(sel, keep if caught else region)
        self._box = region if caught else None
        if caught and region and not keep:
            self._fill_inspector()

    def _selected(self, kind):
        return [o for k, i in self.sel if k == kind and (o := self.find(k, i)) is not None]

    # ── building ──────────────────────────────────────────────────────────
    def add_room(self, rect):
        x0, y0, x1, y1 = rect
        if x1 <= x0 or y1 <= y0:
            return
        self.push_undo()
        m, fid = self.map(), self.fid()
        for x in range(x0, x1):
            for y in range(y0, y1):
                m["cells"][fid][f"{x},{y}"] = "floor"
        # walls round it (a door or window already on its line stays)
        for k in M.rect_outline(x0, y0, x1, y1):
            if m["edges"][fid].get(k) not in ("door", "open", "window"):
                m["edges"][fid][k] = "wall"
        # and none left inside it
        for k in list(m["edges"][fid]):
            (ax, ay), (bx, by) = M.edge_points(k)
            if x0 < (ax + bx) / 2 < x1 and y0 < (ay + by) / 2 < y1:
                del m["edges"][fid][k]
        self.changed()

    def lay_ground(self, rect):
        x0, y0, x1, y1 = rect
        self.push_undo()
        m, fid = self.map(), self.fid()
        t, look = self._terrain.currentData(), self._look.currentData()
        for x in range(x0, x1):
            for y in range(y0, y1):
                M.set_ground(m, fid, x, y, t, look)
        self.changed()

    def add_wall(self, a, b):
        edges = M.line_edges(*a, *b)
        if not edges:
            return
        self.push_undo()
        m, fid = self.map(), self.fid()
        kind = self._wall_kind.currentData()
        for k in edges:
            x, y, _o = M.parse_ekey(k)
            if -REACH <= x <= m["w"] + REACH and -REACH <= y <= m["h"] + REACH:
                m["edges"][fid][k] = kind
        self.changed()

    def line_kind(self):
        return self._line_kind.currentData()

    def brush(self):
        """The Ground tool's brush size in squares, or 0 to drag a box."""
        return self._ground_mode.currentData()

    def paint_ground(self, cells):
        m, fid = self.map(), self.fid()
        t, look = self._terrain.currentData(), self._look.currentData()
        for x, y in cells:
            if -REACH <= x < m["w"] + REACH and -REACH <= y < m["h"] + REACH:
                M.set_ground(m, fid, x, y, t, look)
        self.canvas.update()

    def add_line(self, pts, closed=False):
        pts = [list(p) for p in pts]
        if len(pts) < 2:
            return
        self.push_undo()
        ln = {"id": M.new_id(), "kind": self.line_kind(), "pts": pts}
        if closed:
            ln["closed"] = True
            pts.append(list(pts[0]))      # a closed line ends where it began
        self.map()["lines"].setdefault(self.fid(), []).append(ln)
        self.changed()

    def _fill_env(self):
        """The Environment tool's choices for the group picked."""
        from dnd_app.core import dm_decor
        from PySide6.QtGui import QIcon
        group = self._env_group.currentData()
        simple = not group
        self._tree_size.setVisible(simple)
        for w in (self._env_list, self._env_scale.parentWidget(), self._env_vary):
            w.setVisible(not simple)
        self._env_hint.setText("Click to put a tree or bush down: it hides what's behind it." if simple else
                               "Click the map to put one down; select it to turn it (R) or size it.")
        if simple:
            return
        icons = self.__dict__.setdefault("_env_icons", {})
        self._env_list.clear()
        for it in dm_decor.items(group):
            if it["key"] not in icons:
                pix = QPixmap(); pix.loadFromData(dm_decor.thumb_bytes(it["key"]), "PNG")
                icons[it["key"]] = QIcon(pix)
            li = QListWidgetItem(icons[it["key"]], _two_lines(it["name"].split(", ")[0]))
            li.setData(Qt.UserRole, it["key"]); li.setSizeHint(QSize(88, 112))
            li.setToolTip(f"{it['name']}: {it['feet'][0]:g} × {it['feet'][2]:g} ft, {it['feet'][1]:g} ft tall")
            self._env_list.addItem(li)
        self._env_list.setCurrentRow(0)
        self._env_vary.setChecked(group in ("Trees", "Rocks", "Cliffs"))

    def env_model(self):
        """The ready-made model the Environment tool puts down, or None for a
        simple tree."""
        if not self._env_group.currentData():
            return None
        li = self._env_list.currentItem()
        return li.data(Qt.UserRole) if li is not None else None

    def model_at(self, x, y, preview=False):
        """A ready-made model put down at a point: fences and docks snap to
        half squares; varied ones turn and size at random (not the preview)."""
        import random
        from dnd_app.core import dm_decor
        key = self.env_model()
        it = dm_decor.item(key) or {}
        if it.get("group") in ("Fences", "Docks"):
            x, y = round(x * 2) / 2, round(y * 2) / 2
        scale, angle = self._env_scale.value() / 100, 0
        if self._env_vary.isChecked() and not preview:
            scale *= random.uniform(0.85, 1.15)
            angle = random.randrange(0, 360, 15)
        return dm_decor.new_prop(self.fid(), key, round(x, 3), round(y, 3), scale, angle)

    def add_model(self, x, y):
        if self.env_model():
            self.add_prop(self.model_at(x, y))

    def tree_at(self, x, y):
        """A tree or bush of the picked size, centred on a point: a closed
        treeline, round."""
        r = self._tree_size.currentData() / M.SQUARE_FT / 2
        n = 10 if r > 0.6 else 8
        pts = [[round(x + r * math.cos(i * 2 * math.pi / n), 3), round(y + r * math.sin(i * 2 * math.pi / n), 3)]
               for i in range(n)]
        pts.append(list(pts[0]))
        return {"id": M.new_id(), "kind": "foliage", "closed": True, "tree": True, "pts": pts}

    def _prop_preset(self):
        """(name, w, d, h, shape) of what the Shape tool puts down."""
        name = self._prop_kind.currentData() or ""
        if name.startswith("~"):
            shape = name[1:]
            return ({"box": "Box"}.get(shape, M.PROP_SHAPE_NAMES[shape].split(",")[0]), 5, 5,
                    self._prop_h.value(), shape)
        pp = next((pp for pp in M.PROPS if pp[0] == name), ("Box", 5, 5, self._prop_h.value()))
        return (*pp, M.PROP_PRESET_SHAPE.get(pp[0], "box"))

    def prop_at_point(self, x, y):
        """The picked block, on the squares under the pointer."""
        name, w, d, h, shape = self._prop_preset()
        h = self._prop_h.value()
        # an even number of squares across sits on the grid lines, anything
        # else in the middle of the square under the pointer
        def snap(v, size):
            n = size / M.SQUARE_FT
            return float(round(v)) if abs(n - round(n)) < 1e-6 and round(n) % 2 == 0 else math.floor(v) + 0.5
        return M.new_prop(self.fid(), name, snap(x, w), snap(y, d), w, d, h, colour=self._prop_colour(),
                          shape=shape)

    def prop_from_drag(self, a, b):
        """A block the size of a box dragged out (to half squares), or None
        for a click."""
        x0, x1 = sorted((round(a[0] * 2) / 2, round(b[0] * 2) / 2))
        y0, y1 = sorted((round(a[1] * 2) / 2, round(b[1] * 2) / 2))
        if x1 - x0 < 0.5 or y1 - y0 < 0.5:
            return None
        name, _w, _d, _h, shape = self._prop_preset()
        w, d = (x1 - x0) * M.SQUARE_FT, (y1 - y0) * M.SQUARE_FT
        if shape in ("cylinder", "sphere", "cone"):      # round: as wide as the box's longer side
            w = d = max(w, d)
            x1, y1 = x0 + w / M.SQUARE_FT, y0 + d / M.SQUARE_FT
        return M.new_prop(self.fid(), name, (x0 + x1) / 2, (y0 + y1) / 2, w, d, self._prop_h.value(),
                          colour=self._prop_colour(), shape=shape)

    def _prop_colour(self):
        name = self._prop_kind.currentData()
        c = M.PROP_COLOURS
        return {"Chest": c[1], "Barrel": c[4], "Bookcase": c[4], "Round table": c[0], "Cart": c[4],
                "Pillar": c[2], "Round pillar": c[2], "Statue": c[2], "Obelisk": c[3], "Spire": c[2],
                "Well": c[2], "Boulder": c[3], "Dome": c[2], "Orb": c[5], "Potted plant": c[6],
                "Tree trunk": c[4], "Huge tree": c[6], "Tent": c[1], "Haystack": c[1]}.get(name, c[0])

    def add_prop(self, pr):
        self.push_undo()
        self.map().setdefault("props", []).append(pr)
        self.sel, self._region = {("prop", pr["id"])}, None
        self.changed()

    def add_tree(self, x, y):
        self.push_undo()
        self.map()["lines"].setdefault(self.fid(), []).append(self.tree_at(x, y))
        self.changed()

    # ── a picture under the floor ─────────────────────────────────────────
    def floor(self):
        return next(f for f in self.map()["floors"] if f["id"] == self.fid())

    def floor_image(self):
        return self.floor().get("image")

    def picture_size(self):
        """(width, height) of the floor's picture in squares, or None."""
        img = self.floor_image()
        pm = self.canvas.board.image(img.get("file")) if img else None
        if pm is None:
            return None
        return img.get("w", 1), img.get("w", 1) * pm.height() / max(1, pm.width())

    def fit_to_picture(self):
        """The map just big enough for the picture."""
        img, size = self.floor_image(), self.picture_size()
        if not size:
            return
        m = self.map()
        m["w"] = max(5, min(200, math.ceil(img.get("x", 0) + size[0] - 0.05)))
        m["h"] = max(5, min(200, math.ceil(img.get("y", 0) + size[1] - 0.05)))

    def add_picture(self):
        from dnd_app.ui_desktop.map_picture import setup_picture
        got = setup_picture(self)
        if not got:
            return
        self.push_undo()
        img, hide_grid = got
        self.floor()["image"] = img
        if hide_grid is not None:
            self.map()["grid"] = not hide_grid
        self.fit_to_picture()
        self.changed()
        self.canvas.fit()

    def remove_picture(self):
        self.push_undo()
        self.floor().pop("image", None)
        self.map()["grid"] = True
        self.changed()

    def set_picture(self, key, value):
        img = self.floor_image()
        if img is None or img.get(key) == value:
            return
        self.push_undo()
        img[key] = value
        if key == "w":
            self.fit_to_picture()
        self.changed()

    def nudge_picture(self, dx, dy):
        img = self.floor_image()
        if img:
            self.push_undo()
            img["x"] = round(img.get("x", 0) + dx, 3); img["y"] = round(img.get("y", 0) + dy, 3)
            self.changed()

    def calibrate(self, a, b):
        """The DM dragged corner to corner across some of the picture's own
        squares: scale it so they're the map's squares, and line its grid
        up with the map's."""
        from dnd_app.ui_desktop.popups import Ask
        img = self.floor_image()
        if not img:
            return
        dx, dy = abs(b[0] - a[0]), abs(b[1] - a[1])
        nx, ok = Ask.getInt(self, "Line up the grid", "How many of the picture's squares across did you drag?",
                            max(1, round(dx)), 1, 200)
        if not ok:
            return
        k = nx / max(0.01, dx)
        ny = max(1, round(dy * k))
        self.push_undo()
        x0, y0 = img.get("x", 0), img.get("y", 0)
        # where the drag started, as a share of the picture, stays on a
        # corner of the map's squares
        ux, uy = (min(a[0], b[0]) - x0) / img["w"], (min(a[1], b[1]) - y0) / img["w"]
        img["w"] = round(img["w"] * k, 4)
        cx, cy = x0 + ux * img["w"], y0 + uy * img["w"]
        img["x"] = round(x0 + round(cx) - cx, 4)
        img["y"] = round(y0 + round(cy) - cy, 4)
        self.map()["grid"] = False
        self.fit_to_picture()
        self.changed()
        self.pick_tool("select")
        self.canvas.fit()

    def measure(self, a, b):
        """The DM dragged along something of known length on a picture
        without a grid: scale the picture to match."""
        from dnd_app.ui_desktop.popups import Ask
        img = self.floor_image()
        if not img:
            return
        now = math.hypot(b[0] - a[0], b[1] - a[1]) * M.SQUARE_FT
        ft, ok = Ask.getInt(self, "Measure", "How long is that, in feet?", max(5, round(now / 5) * 5), 1, 2000)
        if not ok:
            return
        self.push_undo()
        img["w"] = round(img["w"] * ft / max(0.01, now), 4)
        self.fit_to_picture()
        self.changed()
        self.pick_tool("select")
        self.canvas.fit()

    def toggle_door(self, k):
        self.push_undo()
        edges = self.map()["edges"][self.fid()]
        edges[k] = "wall" if edges.get(k) in ("door", "open") else "door"
        self.changed()

    def toggle_open(self, k):
        edges = self.map()["edges"][self.fid()]
        if edges.get(k) in ("door", "open"):
            self.push_undo()
            edges[k] = "door" if edges[k] == "open" else "open"
            self.changed()

    def add_stairs(self, st):
        self.push_undo()
        self.map()["stairs"].append(st)
        self.sel, self._region = {("stairs", st["id"])}, None
        self.changed()

    def add_area(self, a, ask_saves=False):
        self.push_undo()
        self.map()["areas"].append(a)
        self.sel, self._region = {("area", a["id"])}, None
        self.changed()
        if ask_saves:
            # a spell that calls for a save, put down on someone: their saves, straight away
            from dnd_app.core import dm_combat as C
            caught = M.pieces_in(self.map(), self.canvas.board.area_cells(self.map(), a), a.get("floor"))
            if caught and C.spell_save(a.get("name", "")):
                QTimer.singleShot(0, lambda: self.saves_for(a, caught))

    def climb_after_move(self, orig_xy):
        """Pieces moved onto the top step of stairs go to the floor they lead to (the view with them)."""
        m = self.map()
        went = {}
        for kind, i in list(self.sel):
            if kind != "piece" or i not in orig_xy:
                continue
            pc = self.find("piece", i)
            hit = M.climbs(m, pc, orig_xy[i]) if pc else None
            if hit:
                pc["floor"] = hit[0]
                went.setdefault(hit[0], []).append(i)
        if len(went) == 1:
            fid, ids = next(iter(went.items()))
            self._fid = fid
            self.sel, self._region = {("piece", i) for i in ids}, None

    walking = False

    def speed_of(self, pc):
        """A creature's walking speed in feet (its character's, or its stat block's)."""
        if pc.get("pc"):
            st = self.screen._stats(pc["pc"]) or {}
            return int((st.get("speed") or {}).get("walk", 30) or 30)
        e = self.entry(pc.get("entry")) or {}
        from dnd_app.data.bestiary import get_creature
        c = get_creature(e.get("creature", "")) or {}
        return int((c.get("speed") or {}).get("walk", 30) or 30)

    def moved(self, pc):
        """How far it's walked this turn (counted from the start of its turn)."""
        return self.screen.state.get("moved", {}).get(pc.get("pc") or pc.get("entry") or "", 0)

    def walk_preview(self, ux, uy):
        """(the piece, its path, feet) for walking the one creature picked to
        the square at a point, or None (nothing picked, the square taken or
        out of reach, or it's where it stands)."""
        ids = [i for k, i in self.sel if k == "piece"]
        if len(ids) != 1 or self.in_3d():
            return None
        pc = self.find("piece", ids[0])
        if pc is None or pc.get("floor") != self.fid() or M.piece_at(self.map(), self.fid(), ux, uy):
            return None
        n = M.SIZE_SQUARES.get(pc.get("size", "Medium"), 1)
        dest = (math.floor(ux - (n - 1) / 2), math.floor(uy - (n - 1) / 2))
        key = (pc["id"], pc["x"], pc["y"], dest, len(self._undo))
        if getattr(self, "_walk_cache", (None,))[0] != key:
            sides = {e["id"]: e.get("kind") for e in self.screen.state["init"]["order"]}
            self._walk_cache = (key, M.walk_path(self.map(), pc, dest, sides=sides))
        got = self._walk_cache[1]
        return (pc, got[0], got[1]) if got else None

    def walk(self, pc, path, ft):
        """It walks there, square by square, as a rook slides; the feet are
        added to what it's moved this turn."""
        from PySide6.QtCore import QVariantAnimation
        if self.walking or len(path) < 2:
            return
        self.push_undo()
        self.walking = True
        orig = {pc["id"]: (pc["x"], pc["y"])}
        anim = QVariantAnimation(self)
        anim.setStartValue(0.0); anim.setEndValue(float(len(path) - 1))
        anim.setDuration(min(1400, 110 * (len(path) - 1)))

        def step(v):
            i = min(int(v), len(path) - 2); t = v - i
            (ax, ay), (bx, by) = path[i], path[i + 1]
            pc["x"], pc["y"] = ax + (bx - ax) * t, ay + (by - ay) * t
            self.canvas.update()

        def done():
            pc["x"], pc["y"] = path[-1]
            self.walking = False
            who = pc.get("pc") or pc.get("entry") or ""
            moved = self.screen.state.setdefault("moved", {})
            moved[who] = moved.get(who, 0) + ft
            self.sel = {("piece", pc["id"])}
            self.climb_after_move(orig)
            self.changed(everything=True)
        anim.valueChanged.connect(step)
        anim.finished.connect(done)
        self._walk_anim = anim
        anim.start()

    def stairs_way(self):
        """(the one piece picked, "up" | "down", the floor it leads to) when it stands on stairs, else None."""
        ids = [i for k, i in self.sel if k == "piece"]
        pc = self.find("piece", ids[0]) if len(ids) == 1 else None
        if pc is None or pc.get("floor") != self.fid():
            return None
        way = M.stairs_for(self.map(), pc)
        return (pc, way[2], way[1]) if way else None

    def piece_facts(self, pc):
        """What's true of a creature on the map, for its card and its tooltip:
        [(text, colour)] -- hit points, bloodied or down, its conditions, what
        it's concentrating on, the timers on it, its spent abilities, its light."""
        from dnd_app.core import dm_combat as C
        rec, mx, name = self.record(pc)
        rec = rec or {}
        out = []
        hp, temp = rec.get("hp", mx), rec.get("temp", 0)
        state = " · down" if hp <= 0 else (" · bloodied" if mx and hp <= mx / 2 else "")
        out.append((f"{hp} / {mx} hit points" + (f" (+{temp} temporary)" if temp else "") + state,
                    CRIM2 if hp <= 0 else (AMBER if state else TEXT)))
        conds = rec.get("conds") or []
        if conds:
            out.append(("Conditions: " + ", ".join(conds), PURP2))
        who = pc.get("pc") or pc.get("entry") or ""
        held = [t for t in C.timers(self.screen.state) if t.get("by") == who]
        if held:
            out.append(("Concentrating on " + ", ".join(f"{t['name']} ({t['rounds']} rounds)" for t in held), TEAL2))
        on = [t for t in C.timers(self.screen.state) if t.get("on") == who and t.get("by") != who]
        for t in on:
            by = self.screen._record(t["by"])[2] if t.get("by") else ""
            out.append((f"{t['name']}: {t['rounds']} rounds" + (f", {by}'s" if by else "")
                        + (f" · {t['note']}" if t.get("note") else ""), TEXT2))
        e = self.entry(pc.get("entry")) if pc.get("entry") else None
        spent = (e or {}).get("spent") or []
        if spent:
            out.append(("Spent: " + ", ".join(C.short_name(a) for a in spent) + " (recharges)", AMBER))
        if pc.get("light"):
            out.append((f"Carries: {pc['light']}", GOLD2))
        speed, moved = self.speed_of(pc), self.moved(pc)
        out.append((f"Speed {speed} ft" + (f" · moved {moved} ft this turn" if moved else "")
                    + (" (more than its speed: a Dash?)" if moved > speed else ""), AMBER if moved > speed else TEXT2))
        return name, out

    def place_stairs_hud(self):
        """The card by the one creature picked: everything on it (hit points,
        conditions, concentration, timers, what it's spent), and the stairs
        when it stands on them."""
        card = getattr(self, "_piece_card", None)
        if card is None:
            card = self._piece_card = QFrame(self.canvas)
            card.setObjectName("dmPieceCard"); card.hide()
            card.setFixedWidth(280)                 # (its lines wrap inside it)
            card.setStyleSheet(f"QFrame#dmPieceCard{{background:{SURF2};border:1px solid {BORDER2};border-radius:10px;}}"
                               f"QLabel{{border:none;background:transparent;}}")
            lay = QVBoxLayout(card); lay.setContentsMargins(12, 8, 12, 10); lay.setSpacing(3)
            card._key = None
            b = self._hud_stairs = QPushButton()
            b.setObjectName("dmStairsHud"); b.setCursor(Qt.PointingHandCursor)
            b.setStyleSheet(f"QPushButton#dmStairsHud{{background:{SURF};border:2px solid {GOLD};border-radius:14px;"
                            f"color:{GOLD2};font-size:{FS_SMALL}px;font-weight:800;padding:0 12px;"
                            f"min-height:28px;max-height:28px;}}"
                            f"QPushButton#dmStairsHud:hover{{background:{GOLD};color:{on_fill(GOLD)};}}")
            b.clicked.connect(lambda: self.stairs_way() and self.take_stairs(self.stairs_way()[0]["id"]))
        ids = [i for k, i in self.sel if k == "piece"]
        pc = self.find("piece", ids[0]) if len(ids) == 1 and not self.in_3d() else None
        if pc is None or pc.get("floor") != self.fid() or self.screen._map_page is not self:
            card.hide(); return
        name, facts = self.piece_facts(pc)
        way = self.stairs_way()
        key = (pc["id"], name, tuple(facts), way and (way[1], way[2]))
        if card._key != key:
            card._key = key
            lay = card.layout()
            while lay.count():
                it = lay.takeAt(0)
                if it.widget() and it.widget() is not self._hud_stairs:
                    it.widget().deleteLater()
            head = _h(name, GOLD2, FS_BODY, True, wrap=False); lay.addWidget(head); head.show()
            for text, colour in facts:
                lab = _h(text, colour, FS_SMALL); lay.addWidget(lab); lab.show()
            b = self._hud_stairs
            if way:
                _pc, up, dest = way
                txt = f"{'▲  Up' if up == 'up' else '▼  Down'} to {M.floor_name(self.map(), dest)}"
                b.setText(txt)
                b.setToolTip(f"Take the stairs: to {M.floor_name(self.map(), dest)}  ({'Page Up' if up == 'up' else 'Page Down'})")
                b.setAccessibleName(txt.replace("▲", "").replace("▼", "").strip())
                lay.addSpacing(4); lay.addWidget(b, 0, Qt.AlignLeft); b.show()
            else:
                b.hide()
            lay.activate(); card.setFixedHeight(lay.heightForWidth(280) if lay.hasHeightForWidth() else lay.sizeHint().height())
        cx, cy = M.piece_centre(pc)
        r = M.SIZE_DRAW.get(pc.get("size", "Medium"), 0.9) / 2
        at = self.canvas.to_w(cx, cy)
        x = int(at.x() + r * self.canvas.scale + 12)
        if x + card.width() > self.canvas.width() - 8:
            x = int(at.x() - r * self.canvas.scale - 12 - card.width())          # (no room: the other side)
        y = int(at.y() - card.height() / 2)
        card.move(max(8, x), max(8, min(y, self.canvas.height() - card.height() - 8)))
        card.show(); card.raise_()

    def take_stairs(self, pid):
        pc = self.find("piece", pid)
        way = M.stairs_for(self.map(), pc) if pc else None
        if not way:
            return
        self.push_undo()
        pc["floor"] = way[1]
        self._fid = way[1]
        self.sel, self._region = {("piece", pid)}, None
        self.changed()

    def saves_for(self, a, pieces):
        from dnd_app.ui_desktop.dm_saves import open_saves
        open_saves(self, a, pieces)

    def erase_at(self, ux, uy):
        m, fid = self.map(), self.fid()
        near = M.nearest_edge(ux, uy)
        self.push_undo()
        if near and near[1] < 0.3 and near[0] in m["edges"][fid]:
            del m["edges"][fid][near[0]]
        else:
            hit = self.canvas.hit(ux, uy)
            if hit and hit[0] == "line":
                m["lines"][fid] = [ln for ln in m["lines"][fid] if ln["id"] != hit[1]]
            elif hit and hit[0] == "light":
                m["lights"] = [lt for lt in m["lights"] if lt["id"] != hit[1]]
            elif hit and hit[0] in ("prop", "mark", "twinkle"):
                key = hit[0] + "s"
                m[key] = [o for o in m.get(key, []) if o["id"] != hit[1]]
            elif hit and hit[0] in ("area", "stairs"):
                key = {"area": "areas", "stairs": "stairs"}[hit[0]]
                m[key] = [o for o in m[key] if o["id"] != hit[1]]
            else:
                M.set_ground(m, fid, math.floor(ux), math.floor(uy), "")
        self.changed()

    def erase_rect(self, rect):
        self.push_undo()
        M.clear_region(self.map(), self.fid(), rect)
        self.changed()

    def move_region(self, region, dx, dy):
        m, fid = self.map(), self.fid()
        stuff = M.region_contents(m, fid, region)
        M.clear_region(m, fid, region)
        M.paste_region(m, fid, stuff, region[0] + dx, region[1] + dy)
        x0, y0, x1, y1 = region
        self._region = (x0 + dx, y0 + dy, x1 + dx, y1 + dy)
        self.sel = {s for s in self.sel if s[0] != "edge"}

    def nudge(self, dx, dy):
        objs = [o for k in ("piece", "area", "stairs", "light", "prop", "twinkle") for o in self._selected(k)]
        lines = self._selected("line")
        marks = self._selected("mark")
        if not objs and not lines and not marks and not self._region:
            return
        self.push_undo()
        for o in objs:
            o["x"] += dx; o["y"] += dy
        for mk in marks:
            mk["cells"] = [f"{x + dx},{y + dy}" for x, y in M.mark_cells(mk)]
        for ln in lines:
            ln["pts"] = [[x + dx, y + dy] for x, y in ln["pts"]]
        if self._region:
            self.move_region(self._region, dx, dy)
        self.changed()

    def rotate(self):
        objs = self._selected("area") + self._selected("stairs") + self._selected("prop")
        if not objs:
            return
        self.push_undo()
        for o in self._selected("prop"):
            o["angle"] = (o.get("angle", 0) + 45) % 360
        for o in self._selected("area"):
            o["angle"] = (o.get("angle", 0) + (90 if o["shape"] == "cube" else 45)) % 360
        for o in self._selected("stairs"):
            o["dir"] = (o["dir"] + 1) % 4
        self.changed()

    # ── pieces ────────────────────────────────────────────────────────────
    def place(self, data, x, y):
        """Put a piece ("pc:<key>" or "entry:<id>") on this floor at a
        square, or move it there if it's on the map already."""
        m, fid = self.map(), self.fid()
        kind, ident = data.split(":", 1)
        field = "pc" if kind == "pc" else "entry"
        pc = next((p for p in m["pieces"] if p.get(field) == ident), None)
        self.push_undo()
        if pc is None:
            if kind == "pc":
                size = pc_size(self.screen._char(ident) or {})
            else:
                from dnd_app.data.bestiary import get_creature
                e = self.entry(ident) or {}
                size = e.get("size") or M.size_of_creature(get_creature(e.get("creature", "")) or {})
            pc = {"id": M.new_id(), field: ident, "floor": fid, "x": 0, "y": 0, "size": size}
            m["pieces"].append(pc)
        others = [p for p in m["pieces"] if p is not pc]
        holder = dict(m); holder["pieces"] = others
        pc["floor"] = fid
        pc["x"], pc["y"] = M.free_spot(holder, fid, max(0, x), max(0, y), pc.get("size", "Medium"))
        self.sel, self._region = {("piece", pc["id"])}, None
        self.changed()
        self.canvas.setFocus()

    def place_or_find(self, data):
        m = self.map()
        kind, ident = data.split(":", 1)
        field = "pc" if kind == "pc" else "entry"
        pc = next((p for p in m["pieces"] if p.get(field) == ident), None)
        if pc is None:
            ux, uy = self.canvas.to_u(QPointF(self.canvas.width() / 2, self.canvas.height() / 2))
            self.place(data, math.floor(ux), math.floor(uy))
        else:
            if pc.get("floor") != self.fid():
                self._fid = pc["floor"]
            self.set_selection({("piece", pc["id"])})
            self.canvas.centre_on(*M.piece_centre(pc))
            self.refresh()

    def place_new_entries(self, entries):
        """Monsters just picked from the Bestiary, near the middle of the view."""
        ux, uy = self.canvas.to_u(QPointF(self.canvas.width() / 2, self.canvas.height() / 2))
        for e in entries:
            self.place("entry:" + e["id"], math.floor(ux), math.floor(uy))

    def add_creature_at(self, name, x, y):
        self.push_undo()
        added = dm.add_monsters(self.screen.state, name, 1)
        self.screen._save()
        for e in added:
            self.place("entry:" + e["id"], x, y)
        self.screen.refresh()

    def set_size(self, ids, size):
        self.push_undo()
        for i in ids:
            pc = self.find("piece", i)
            if pc:
                pc["size"] = size
        self.changed()

    def hp_popup_for(self, piece_id):
        pc = self.find("piece", piece_id)
        if pc:
            who = pc["pc"] if pc.get("pc") else self.entry(pc.get("entry"))
            if who:
                self.screen._hp_popup(who)

    def conds_popup_for(self, piece_id):
        pc = self.find("piece", piece_id)
        if pc:
            who = pc["pc"] if pc.get("pc") else self.entry(pc.get("entry"))
            if who:
                self.screen._conds_popup(who)

    # ── copy, paste, delete ───────────────────────────────────────────────
    def copy(self):
        m, fid = self.map(), self.fid()
        items = {"pieces": [], "areas": [], "stairs": [], "lines": [], "props": [], "lights": [], "twinkles": [],
                 "marks": [], "region": None, "origin": None}
        xs, ys = [], []
        for pc in self._selected("piece"):
            c = M.clone(pc)
            if pc.get("entry"):
                c["_entry"] = M.clone(self.entry(pc["entry"]) or {})
            items["pieces"].append(c); xs.append(pc["x"]); ys.append(pc["y"])
        for a in self._selected("area"):
            items["areas"].append(M.clone(a)); xs.append(math.floor(a["x"])); ys.append(math.floor(a["y"]))
        for s in self._selected("stairs"):
            items["stairs"].append(M.clone(s)); xs.append(s["x"]); ys.append(s["y"])
        for kind in ("prop", "light", "twinkle"):
            for o in self._selected(kind):
                items[kind + "s"].append(M.clone(o)); xs.append(math.floor(o["x"])); ys.append(math.floor(o["y"]))
        if not self._region:           # (a box of ground takes its marks with it)
            for mk in self._selected("mark"):
                items["marks"].append(M.clone(mk))
                cells = M.mark_cells(mk)
                xs.append(min(x for x, _y in cells)); ys.append(min(y for _x, y in cells))
        for ln in self._selected("line"):
            items["lines"].append(M.clone(ln))
            xs.append(math.floor(min(x for x, _y in ln["pts"]))); ys.append(math.floor(min(y for _x, y in ln["pts"])))
        if self._region:
            items["region"] = M.region_contents(m, fid, self._region)
            items["region_at"] = self._region[:2]
            xs.append(self._region[0]); ys.append(self._region[1])
        if not xs:
            return False
        items["origin"] = (min(xs), min(ys))
        self._clip = items
        return True

    def cut(self):
        if self.copy():
            self.delete_selection()

    def duplicate(self):
        if self.copy():
            ox, oy = self._clip["origin"]
            self.paste(at=(ox + 1, oy + 1))

    def paste(self, at=None):
        clip = self._clip
        if not clip:
            return
        m, fid = self.map(), self.fid()
        if at is None:
            hx, hy = self.canvas._hover
            at = (math.floor(hx), math.floor(hy))
        dx, dy = at[0] - clip["origin"][0], at[1] - clip["origin"][1]
        self.push_undo()
        sel = set()
        for a in clip["areas"]:
            n = M.clone(a); n["id"] = M.new_id(); n["floor"] = fid; n["x"] += dx; n["y"] += dy
            m["areas"].append(n); sel.add(("area", n["id"]))
        for kind in ("prop", "light", "twinkle"):
            for o in clip.get(kind + "s", []):
                n = M.clone(o); n["id"] = M.new_id(); n["floor"] = fid; n["x"] += dx; n["y"] += dy
                m.setdefault(kind + "s", []).append(n); sel.add((kind, n["id"]))
        for mk in clip.get("marks", []):
            cells = [(x + dx, y + dy) for x, y in M.mark_cells(mk)]
            cells = [f"{x},{y}" for x, y in cells if 0 <= x < m["w"] and 0 <= y < m["h"]]
            if cells:
                n = {**M.clone(mk), "id": M.new_id(), "floor": fid, "cells": cells}
                m.setdefault("marks", []).append(n); sel.add(("mark", n["id"]))
        for ln in clip.get("lines", []):
            n = M.clone(ln); n["id"] = M.new_id(); n["pts"] = [[x + dx, y + dy] for x, y in n["pts"]]
            m["lines"].setdefault(fid, []).append(n); sel.add(("line", n["id"]))
        for s in clip["stairs"]:
            n = M.clone(s); n["id"] = M.new_id(); n["floor"] = fid; n["x"] += dx; n["y"] += dy
            if n.get("to") == fid or n.get("to") not in M.floor_ids(m):
                n["to"] = self.other_floor()
            m["stairs"].append(n); sel.add(("stairs", n["id"]))
        for pc in clip["pieces"]:
            if pc.get("pc"):
                # a character is only on the map once: pasting moves them here
                # if they aren't on it yet
                if any(p.get("pc") == pc["pc"] for p in m["pieces"]) or not self.screen._stats(pc["pc"]):
                    continue
                n = {k: v for k, v in pc.items() if not k.startswith("_")}
            else:
                old = pc.get("_entry") or {}
                if old.get("creature"):
                    e = dm.add_monsters(self.screen.state, old["creature"], 1,
                                        ally=old.get("kind") == "ally")[0]
                    e["piece"] = old.get("piece", "pawn")
                else:
                    e = M.clone(old); e["id"] = dm._new_id(); e["init"] = None
                    e["hp"] = e.get("max", e.get("hp", 1)); e["conds"] = []
                    self.screen.state["init"]["order"].append(e)
                n = {k: v for k, v in pc.items() if not k.startswith("_")}
                n["entry"] = e["id"]
            n["id"] = M.new_id(); n["floor"] = fid; n["x"] += dx; n["y"] += dy
            m["pieces"].append(n); sel.add(("piece", n["id"]))
        region = None
        if clip.get("region"):
            rx, ry = clip["region_at"]
            M.paste_region(m, fid, clip["region"], rx + dx, ry + dy)
            region = (rx + dx, ry + dy, rx + dx + clip["region"]["w"], ry + dy + clip["region"]["h"])
        self.sel, self._region = sel, region
        self.changed(everything=True)

    def delete_selection(self):
        m, fid = self.map(), self.fid()
        if not self.sel and not self._region:
            return
        self.push_undo()
        order = self.screen.state["init"]["order"]
        for kind, i in list(self.sel):
            if kind == "piece":
                pc = self.find("piece", i)
                if pc and pc.get("entry"):
                    # a creature taken off the map leaves the fight too
                    dm.remove_entry(self.screen.state, pc["entry"])
                m["pieces"] = [p for p in m["pieces"] if p["id"] != i]
            elif kind == "area":
                m["areas"] = [a for a in m["areas"] if a["id"] != i]
            elif kind == "stairs":
                m["stairs"] = [s for s in m["stairs"] if s["id"] != i]
            elif kind == "edge":
                m["edges"][fid].pop(i, None)
            elif kind == "line":
                m["lines"][fid] = [ln for ln in m["lines"].get(fid, []) if ln["id"] != i]
            elif kind == "light":
                m["lights"] = [lt for lt in m.get("lights", []) if lt["id"] != i]
            elif kind in ("prop", "mark", "twinkle"):
                m[kind + "s"] = [o for o in m.get(kind + "s", []) if o["id"] != i]
        if self._region:
            M.clear_region(m, fid, self._region)
        self.sel, self._region = set(), None
        self.changed(everything=True)

    # ── the right: what's selected ────────────────────────────────────────
    # Laid out as a CAD program's property panel: a header (what it is, and
    # icon buttons for what's done to it), then sections that fold away,
    # their open or shut kept while you work; the help at the bottom, shut.
    def _fill_inspector(self):
        """The first tab on the right: the tool's settings, then what's selected."""
        old = self._inspector_host.takeWidget()
        if self._opts.parent() is not self:
            self._opts.setParent(self); self._opts.hide()      # (kept: the tools' settings live on)
        if old is not None:
            from dnd_app.ui_desktop.map_picture import PropCube
            cube = old.findChild(PropCube, "dmPropCube")
            if cube is not None:
                self._cube_yaw = cube.yaw          # it stays turned the way the DM left it
            old.deleteLater()
        w = QWidget(); w.setObjectName("dmInspectorBody")
        lay = QVBoxLayout(w); lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(0)
        tool = self.canvas.tool
        tab = ("Selected", "pawn")
        if tool != "select":
            shown = PARENT_TOOL.get(tool, tool)
            name, key, _tip = next(((n, k, t) for t0, n, k, t in TOOLS if t0 == shown),
                                   (PICTURE_TOOLS.get(tool, tool.capitalize()), "", HINTS.get(tool, "")))
            tip = next((t for t0, _n, _k, t in TOOLS if t0 == tool), _tip)
            if tool in PARENT_TOOL:
                key = f"{key}, {next(k for t0, _n, k, _t in TOOLS if t0 == tool)}"
            tab = (name, TOOL_ICONS.get(shown, "pawn"))
            self._head(lay, name, f"Tool · {key}" if key else "Picture tool",
                       [(None, "Done  (Esc)", TEAL, lambda: self.pick_tool("select"))])
            page = self._opt_pages.get(tool)
            if page is not None and shown in TOOL_OPTS:
                bl = self._roll(lay, "opts_" + shown, TOOL_OPTS[shown], TEAL2)
                if bl is not None:
                    bl.addWidget(self._opts); self._opts.show()
            bl = self._roll(lay, "how", "HOW IT WORKS", TEXT2, shown not in TOOL_OPTS)
            if bl is not None:
                bl.addWidget(_h(tip + ("." if tip and not tip.endswith(".") else ""), TEXT2, FS_SMALL))
        sel = self._inspect_selection(lay, divider=tool != "select")
        if tool == "select" and not sel:
            self._inspect_nothing(lay)
        lay.addStretch(1)
        self._inspector_host.setWidget(w)
        self._side.setTabText(0, tab[0])
        self._side.setTabIcon(0, _icons.icon(tab[1], _icons.scaled(17)))

    def _inspect_selection(self, lay, divider=False):
        pieces = self._selected("piece")
        areas = self._selected("area")
        stairs = self._selected("stairs")
        edges = [i for k, i in self.sel if k == "edge" and i in self.map()["edges"][self.fid()]]
        lines = self._selected("line")
        lights = self._selected("light")
        props = self._selected("prop")
        marks = self._selected("mark")
        twinkles = self._selected("twinkle")
        count = (len(pieces) + len(areas) + len(stairs) + len(edges) + len(lines) + len(lights) + len(props)
                 + len(marks) + len(twinkles))
        if not count and not self._region:
            return False
        if divider:
            d = QLabel("  SELECTED"); d.setFixedHeight(28)
            d.setStyleSheet(f"background:{SURF};color:{TEXT3};font-size:{FS_SMALL}px;font-weight:800;"
                            f"border-top:1px solid {BORDER};")
            lay.addWidget(d)
        if count == 1 and props:
            self._inspect_prop(lay, props[0])
        elif count == 1 and lights:
            self._inspect_light(lay, lights[0])
        elif count == 1 and lines:
            self._inspect_line(lay, lines[0])
        elif count == 1 and pieces:
            self._inspect_piece(lay, pieces[0])
        elif count == 1 and areas:
            self._inspect_area(lay, areas[0])
        elif count == 1 and stairs:
            self._inspect_stairs(lay, stairs[0])
        elif count == 1 and marks:
            self._inspect_mark(lay, marks[0])
        elif count == 1 and twinkles:
            self._inspect_twinkle(lay, twinkles[0])
        elif count and len(edges) == count:
            self._inspect_edges(lay, edges)
        else:
            self._inspect_many(lay, pieces, count)
        return True

    def _inspect_nothing(self, lay):
        self._head(lay, "Nothing selected", "Click something on the map")
        bl = self._roll(lay, "nothing", "WHAT YOU CAN DO", TEAL2)
        if bl is not None:
            for text in ("Pick a tool along the top to build or dress the map; its settings show here.",
                         "Click a creature, a shape, a light or a mark to change it here. Ctrl+click picks more; "
                         "drag a box round things to pick them all.",
                         "Drag the party and monsters on from Turn order. How you and the players see the map "
                         "is on the ribbon's View tab; the floor's light and the picture under it, its Map tab."):
                bl.addWidget(_h(text, TEXT2, FS_SMALL))
        r = QHBoxLayout(); r.setContentsMargins(12, 8, 12, 12); r.setSpacing(6)
        for text, fn in (("Turn order", lambda: self._side.setCurrentIndex(1)),
                         ("View", lambda: self.show_ribbon_tab("View"))):
            b = _btn(text, TEAL, variant="chip", height=32, min_height0=True, font_size=FS_SMALL)
            b.clicked.connect(lambda _c=False, fn=fn: fn()); r.addWidget(b)
        r.addStretch(1)
        lay.addLayout(r)

    def _fill_map_tab(self):
        self._sync_ribbon()

    def _refill(self):
        self._fill_inspector()
        self._fill_map_tab()

    # the pieces of the panel
    def _head(self, lay, title, sub="", buttons=()):
        """The name, what it is, and icon buttons: (icon, tip, colour, fn)."""
        r = QHBoxLayout(); r.setContentsMargins(12, 12, 12, 10); r.setSpacing(6)
        col = QVBoxLayout(); col.setSpacing(0)
        t = _h(title, GOLD2, FS_HEAD, True, wrap=False)
        t.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        col.addWidget(t)
        if sub:
            s = _h(sub, TEXT2, FS_SMALL, wrap=False); s.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            col.addWidget(s)
        r.addLayout(col, 1)
        for icon, tip, colour, fn in buttons:
            if icon is None:        # a word: "Done"
                b = _btn(tip.split("  ")[0], colour, variant="chip", height=32, min_height0=True, font_size=FS_SMALL)
            else:
                b = _btn("", colour, variant="ghost", width=32, height=32, min_height0=True, border_alpha=0x55)
                _icons.set_button_icon(b, icon, 16)
            b.setToolTip(tip); b.setAccessibleName(tip)
            b.clicked.connect(fn)
            r.addWidget(b, 0, Qt.AlignTop)
        lay.addLayout(r)

    def _roll(self, lay, key, title, colour, start_open=True):
        """A section that folds away; its body layout, or None when shut."""
        opened = self._rolls.get(key, start_open)
        hdr = QPushButton(f"  {title}"); hdr.setObjectName(f"dmRoll_{key}")
        hdr.setCursor(Qt.PointingHandCursor)
        hdr.setAccessibleName(f"{title.capitalize()}, {'open' if opened else 'shut'}")
        hdr.setStyleSheet(f"QPushButton{{background:{SURF2};border:none;border-top:1px solid {BORDER};"
                          f"border-radius:0;color:{colour};font-size:{FS_SMALL}px;font-weight:800;"
                          f"text-align:left;padding:0 10px;min-height:32px;max-height:32px;}}"
                          f"QPushButton:hover{{background:{SURF3};}}")
        _icons.set_button_icon(hdr, "chevron_down" if opened else "chevron_right", 14)
        hdr.clicked.connect(lambda: (self._rolls.__setitem__(key, not opened), self._refill()))
        lay.addWidget(hdr)
        if not opened:
            return None
        body = QWidget()
        bl = QVBoxLayout(body); bl.setContentsMargins(12, 8, 12, 12); bl.setSpacing(8)
        lay.addWidget(body)
        return bl

    def _help(self, lay, *texts):
        bl = self._roll(lay, "help", "HELP", TEXT2, False)
        if bl is not None:
            for t in texts:
                bl.addWidget(_h(t, TEXT2, FS_SMALL))

    def _status(self, lay, text, colour=None):
        r = QHBoxLayout(); r.setContentsMargins(12, 10, 12, 10)
        r.addWidget(_h("● " + text, colour or TEXT2, FS_SMALL))
        lay.addLayout(r)

    def _grid2(self, bl, items):
        """Fields two to a row, each with its label above it."""
        g = QGridLayout(); g.setHorizontalSpacing(8); g.setVerticalSpacing(6)
        for n, (label, widget) in enumerate(items):
            # (the two share the width, whatever their own size would be)
            widget.setSizePolicy(QSizePolicy.Ignored, widget.sizePolicy().verticalPolicy())
            widget.setMinimumWidth(0)
            box = QVBoxLayout(); box.setSpacing(2)
            box.addWidget(_h(label, TEXT2, FS_SMALL, wrap=False)); box.addWidget(widget)
            g.addLayout(box, n // 2, n % 2)
        bl.addLayout(g)

    def _swatches(self, bl, colours, current, fn):
        sw = QHBoxLayout(); sw.setSpacing(4)
        for c in colours:
            b = QPushButton(); b.setFixedSize(22, 22); b.setCursor(Qt.PointingHandCursor)
            b.setToolTip("Colour"); b.setAccessibleName(f"Colour {c}")
            b.setStyleSheet(f"QPushButton{{background:{c};border:2px solid {'#ffffff' if c == current else '#00000055'};"
                            f"border-radius:11px;min-height:0;max-height:22px;padding:0;}}")
            b.clicked.connect(lambda _c=False, c=c: fn(c))
            sw.addWidget(b)
        sw.addStretch(1)
        bl.addLayout(sw)

    def _spin(self, lo, hi, step, suffix, value, name, fn, decimals=0):
        from PySide6.QtWidgets import QDoubleSpinBox
        sb = QDoubleSpinBox() if decimals else QSpinBox()
        if decimals:
            sb.setDecimals(decimals)
        sb.setRange(lo, hi); sb.setSingleStep(step); sb.setSuffix(suffix); sb.setValue(value)
        sb.setAccessibleName(name)
        sb.editingFinished.connect(lambda w=sb: fn(w.value()))
        return sb

    def _remove_btn(self, tip="Remove  (Delete)"):
        return ("trash", tip, CRIMSON, self.delete_selection)

    def _rename(self, obj, default):
        from dnd_app.ui_desktop.popups import Ask
        t, ok = Ask.getText(self, "Rename", "Its name", text=obj.get("name") or default)
        if ok and t.strip():
            self._set_key(obj, "name", t.strip())

    def _combo(self, items, current, fn, name=""):
        box = QComboBox()
        box.setAccessibleName(name)
        for label, data in items:
            box.addItem(label, data)
        i = box.findData(current)
        if i >= 0:
            box.setCurrentIndex(i)
        box.activated.connect(lambda _i: fn(box.currentData()))
        box.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        box.setMinimumContentsLength(6)
        return box

    def _row(self, lay, label, widget):
        r = QHBoxLayout(); r.setSpacing(6)
        lbl = _h(label, TEXT2, FS_SMALL, wrap=False); lbl.setFixedWidth(64)
        r.addWidget(lbl); r.addWidget(widget, 1)
        lay.addLayout(r)

    def _action(self, lay, text, colour, fn, variant="chip", height=40):
        b = _btn(text, colour, variant=variant, height=height, min_height0=True,
                 font_size=FS_BODY if height >= 40 else FS_SMALL)
        b.clicked.connect(fn)
        lay.addWidget(b)
        return b

    def _lit_switch(self, bl, o, dark=False):
        """The same switch on every light: put it out, light it again."""
        return self._switch(bl, "Darkness" if dark else "Light", o.get("lit", True) is not False,
                            lambda v, o=o: self._set_key(o, "lit", bool(v)),
                            "Turn the darkness off and on" if dark else "Put it out, or light it again")

    def _switch(self, bl, label, on, fn, tip=""):
        """A labelled on/off switch, in a row of its own."""
        sw = OnOff(on, label, tip)
        sw.toggled.connect(fn)
        r = QHBoxLayout(); r.setSpacing(6)
        lbl = _h(label, TEXT2, FS_SMALL, wrap=False); lbl.setFixedWidth(64)
        r.addWidget(lbl); r.addWidget(sw); r.addStretch(1)
        bl.addLayout(r)
        return sw

    def _check(self, bl, text, on, fn, tip=""):
        cb = QCheckBox(text); cb.setChecked(bool(on))
        if tip:
            cb.setToolTip(tip)
        cb.toggled.connect(fn)
        bl.addWidget(cb)
        return cb

    # what's selected
    def _inspect_piece(self, lay, pc):
        from dnd_app.ui_desktop.dm_screen import HpBar
        from dnd_app.core import dm_vision as V
        rec, mx, name = self.record(pc)
        e = self.entry(pc.get("entry")) if pc.get("entry") else None
        sub = "Player character" if pc.get("pc") else (
            ("Ally" if e and e.get("kind") == "ally" else "Enemy") + (f" · {e['creature']}" if e and e.get("creature") else ""))
        buttons = [("eye", "Through its eyes (or right-click it)", TEAL,
                    lambda i=pc["id"]: self.set_eyes(None if self.eyes_id == i else i))]
        way = M.stairs_for(self.map(), pc)
        if way:
            buttons.append(("arrow_up" if way[2] == "up" else "arrow_down",
                            f"{'Up' if way[2] == 'up' else 'Down'} the stairs to {M.floor_name(self.map(), way[1])}",
                            GOLD, lambda i=pc["id"]: self.take_stairs(i)))
        if e is not None and e.get("creature"):
            buttons.append(("info", "Its stat block (on the Party tab)", TEAL, lambda e=e: self.screen.show_creature(e)))
        buttons.append(self._remove_btn("Take off the map" if pc.get("pc") else "Remove from the fight"))
        self._head(lay, name, sub, buttons)
        if rec is not None:
            box = QVBoxLayout(); box.setContentsMargins(12, 0, 12, 12); box.setSpacing(8)
            bar = HpBar(24); bar.set(rec.get("hp", 0), mx, rec.get("temp", 0))
            bar.clicked.connect(lambda i=pc["id"]: self.hp_popup_for(i))
            box.addWidget(bar)
            box.addLayout(self.screen._conditions_row(rec, lambda i=pc["id"]: self.conds_popup_for(i),
                                                      pc.get("pc") or (e["id"] if e is not None else None)))
            lay.addLayout(box)
        bl = self._roll(lay, "piece", "ON THE MAP", TEAL2)
        if bl is not None:
            items = [("Size", self._combo([(z, z) for z in M.SIZES], pc.get("size", "Medium"),
                                          lambda z, i=pc["id"]: self.set_size([i], z), "Size"))]
            if e is not None:
                from dnd_app.ui_desktop.dm_screen import PIECES
                items.append(("Piece", self._combo([(f"{g}  {n}", k) for k, n, g in PIECES], e.get("piece", "pawn"),
                                                   lambda k, e=e: self._set_entry(e, "piece", k), "Chess piece")))
            self._grid2(bl, items)
            self._row(bl, "Carries", self._combo([("No light", None)] + [(n, n) for n, _b, _d in V.LIGHTS]
                                                 + [(n, n) for n, _r, _k in V.DARKS],
                                                 pc.get("light"), lambda v, pc=pc: self._set_key(pc, "light", v),
                                                 "Carries a light"))
            if pc.get("light"):
                self._lit_switch(bl, pc, bool(V.dark_preset(pc["light"])))
            if e is not None:
                self._check(bl, "On the party's side (green)", e.get("kind") == "ally",
                            lambda on, e=e: self._set_entry(e, "kind", "ally" if on else "monster"))
                self._check(bl, "Hidden from the players", pc.get("hidden"),
                            lambda on, pc=pc: self._set_key(pc, "hidden", bool(on)),
                            "They don't see it even when it's in sight (hiding, behind an illusion)")
        self._help(lay, "Click the hit points to damage or heal. Size: Enlarge or Reduce, a Large form.",
                   "Drag it to move it; double-click it for hit points.")
        inside = [a["name"] for a in self.map()["areas"] if a.get("floor") == pc.get("floor")
                  and M.piece_cells(pc) & self.canvas.board.area_cells(self.map(), a)]
        where = f"{M.floor_name(self.map(), pc.get('floor'))}, square {pc['x'] + 1}, {pc['y'] + 1}"
        self._status(lay, ("In " + ", ".join(inside) + " · " if inside else "") + where, PURP2 if inside else None)

    def _set_entry(self, e, key, value):
        self.push_undo()
        e[key] = value
        self.changed(everything=True)

    def _inspect_area(self, lay, a):
        self._head(lay, a.get("name") or "Area", f"Spell area · {M.floor_name(self.map(), a.get('floor'))}",
                   [("pencil", "Rename", TEAL, lambda a=a: self._rename(a, "Area")), self._remove_btn()])
        bl = self._roll(lay, "shape", "SHAPE", TEAL2)
        if bl is not None:
            wall = a.get("name") in M.WALL_SPELLS
            shapes = M.WALL_SHAPES if wall else M.SHAPES       # (a wall of fire: a wall, or a ring)
            ring = a["shape"] == "ring"
            items = [("Shape", self._combo([(M.SHAPE_NAMES[s], s) for s in shapes], a["shape"],
                                           lambda v, a=a: self._set_area_shape(a, v), "Shape")),
                     ("Across" if ring else "Size",
                      self._spin(5, M.RING_MAX_FT if ring else (60 if wall else 300), 5, " ft", a["size"], "Size",
                                 lambda v, a=a: self._set_area(a, "size", v)))]
            if a["shape"] == "line":
                thin = a.get("name") in M.WALL_SPELLS          # (a wall of fire: a foot thick)
                items.append(("Width" if not thin else "Thickness",
                              self._spin(1 if thin else 5, 60, 1 if thin else 5, " ft", a.get("width", 5), "Width",
                                         lambda v, a=a: self._set_area(a, "width", v))))
            if a["shape"] not in ("sphere", "cylinder", "ring"):
                ang = self._spin(0, 359, 5, "°", int(a.get("angle", 0)), "Aim", lambda v, a=a: self._set_area(a, "angle", v))
                ang.setWrapping(True)
                items.append(("Aim", ang))
            if wall and a["shape"] in M.WALL_SHAPES:
                sides = [(f"{M.hot_side_names(dict(a, hot=h))[0].capitalize()}" + ("" if ring else " side"), h)
                         for h in (1, -1)]
                items.append(("Hot side", self._combo(sides, -1 if a.get("hot", 1) < 0 else 1,
                                                      lambda v, a=a: self._set_area(a, "hot", v), "Hot side")))
            if a["shape"] == "cube":
                # (its point of origin can be anywhere on the face it starts from)
                most = int(a["size"] // 2 // 5 * 5)
                items.append(("Along its face", self._spin(-most, most, 5, " ft", int(a.get("shift", 0)),
                                                           "Slide the cube along the face its point of origin is on",
                                                           lambda v, a=a: self._set_area(a, "shift", v))))
            self._grid2(bl, items)
            if wall and a["shape"] == "line":
                self._switch(bl, "Follow the grid", a.get("grid", True),
                             lambda on, a=a: self._set_area(a, "grid", bool(on)),
                             "On: the wall runs along the grid lines from corner to corner, stepping round "
                             "where it goes slantwise, a square deep. Off: a straight line")
            caster = next((p for p in self.map()["pieces"] if p["id"] == a.get("from")), None)
            if caster is not None:
                who = self.record(caster)[2]
                self._check(bl, f"Moves with {who}", a.get("follows"),
                            lambda on, a=a: self._set_area(a, "follows", bool(on)),
                            "It goes where its caster goes (Spirit Guardians)")
        bl = self._roll(lay, "look", "LOOK", PURP2)
        if bl is not None:
            self._swatches(bl, M.AREA_COLOURS, a.get("colour"), lambda c, a=a: self._set_area(a, "colour", c))
            if a.get("name") in M.WALL_SPELLS:
                self._switch(bl, "Gives light", a.get("light") is not False,
                             lambda on, a=a: self._set_area(a, "light", bool(on)),
                             f"Bright light {M.WALL_LIGHT[0]} ft from the wall and dim light {M.WALL_LIGHT[1]} ft "
                             "beyond: it lights the map at dusk and night, and what the players see")
                self._switch(bl, "Through walls", bool(a.get("through")),
                             lambda on, a=a: self._set_area(a, "through", bool(on)),
                             "Off: it stops at the first wall, closed door or window in its way. On: it's put "
                             "down through them, its whole length")
            else:
                self._check(bl, "Walls stop it", not a.get("through"),
                            lambda on, a=a: self._set_area(a, "through", not on),
                            "On for a spell that spreads from a point (Fireball); off for one that fills a "
                            "space where the caster chooses (Web, Moonbeam)")
            self._check(bl, "Blocks sight", M.area_opaque(a), lambda on, a=a: self._set_area(a, "opaque", bool(on)),
                        "Nobody sees through it (a wall of fire is opaque): on both maps, and for the players' fog")
            self._switch(bl, "Players", not a.get("hidden"), lambda on, a=a: self._set_area(a, "hidden", not on),
                         "On: the players see it, once you Show players")
        cells = self.canvas.board.area_cells(self.map(), a)
        caught = M.pieces_in(self.map(), cells, a.get("floor"))
        bl = self._roll(lay, "inside", f"IN IT ({len(caught)})", CRIM2)
        if bl is not None:
            if caught:
                bl.addWidget(_h(", ".join(self.record(p)[2] for p in caught), TEXT, FS_SMALL))
                r = QHBoxLayout(); r.setSpacing(6)
                b = _btn("Saves and damage…", CRIMSON, variant="chip", height=32, min_height0=True, font_size=FS_SMALL)
                b.setObjectName("dmAreaSaves")
                b.setToolTip("Each one's save (rolled, or typed from the table) against your DC, then the damage")
                b.clicked.connect(lambda _c=False, a=a, c=caught: self.saves_for(a, c)); r.addWidget(b)
                b = _btn("Damage or heal…", AMBER, variant="chip", height=32, min_height0=True, font_size=FS_SMALL)
                b.clicked.connect(lambda _c=False, c=caught: self._hp_many(c)); r.addWidget(b)
                b = _btn("Select them", TEAL, variant="chip", height=32, min_height0=True, font_size=FS_SMALL)
                b.clicked.connect(lambda _c=False, c=caught: self.set_selection({("piece", p["id"]) for p in c}))
                r.addWidget(b)
                bl.addLayout(r)
            else:
                bl.addWidget(_h("No one is in it.", TEXT2, FS_SMALL))
            hot = self.canvas.board.hot_cells(self.map(), a)
            if hot:
                near = [p for p in M.pieces_in(self.map(), hot, a.get("floor")) if p not in caught]
                side = M.hot_side_names(a)[0]
                bl.addWidget(_h(f"Within {M.HOT_FT} ft of the hot ({side}) side, burnt at the end of their turn: "
                                + (", ".join(self.record(p)[2] for p in near) if near else "no one"),
                                TEXT2, FS_SMALL))
        self._caster_path(lay, a)
        self._help(lay, "Drag its dot to move it. R turns it.")
        self._status(lay, f"{len(cells)} squares")

    def _turn_piece(self):
        turn = self.ctx()["turn"]
        if turn is None:
            return None
        key = "pc" if turn[0] == "pc" else "entry"
        return next((p for p in self.map()["pieces"] if p.get(key) == turn[1]), None)

    def _caster_path(self, lay, a):
        """For a spell put where its caster chooses (a wall, a web): can the
        one whose turn it is reach where it goes? Total cover in the way
        means no (the DM's call round corners, so it only says)."""
        if not a.get("through") and a.get("name") not in M.WALL_SPELLS:
            return
        pc = self._turn_piece()
        if pc is None or pc.get("floor") != a.get("floor"):
            return
        who = self.record(pc)[2]
        cx, cy = M.piece_centre(pc)
        paths = M.paths_to_area(self.map(), a, cx, cy)
        blocked = [ft for clear, ft in paths if not clear]
        if len(paths) == 1:
            to = "where it goes"
        elif len(blocked) == 2:
            to = "either end"
        else:
            to = f"the end {blocked[0] if blocked else 0} ft away"
        if blocked:
            self._status(lay, f"No clear path from {who} (whose turn it is) to {to}: a wall or a closed door "
                              "is in the way.", AMBER)
        else:
            feet = " and ".join(str(ft) for _c, ft in paths)
            self._status(lay, f"{who} (whose turn it is) has a clear path to "
                              f"{'both ends' if len(paths) == 2 else 'it'} ({feet} ft away).", TEAL2)

    def _set_area_shape(self, a, shape):
        """A spell area's shape; a wall of fire made a ring goes round where the wall's middle was."""
        if a.get("shape") == shape:
            return
        if a.get("name") in M.WALL_SPELLS and shape == "ring":
            (ax, ay), (bx, by) = M.area_points(a)
            self.push_undo()
            a.update(shape="ring", x=round((ax + bx) / 2), y=round((ay + by) / 2), size=M.RING_MAX_FT)
            self.changed()
            return
        if a.get("name") in M.WALL_SPELLS and a.get("shape") == "ring":
            self.push_undo()
            r = a["size"] / M.SQUARE_FT / 2
            a.update(shape="line", x=a["x"] - r, size=a.get("full", 60) if a.get("full", 60) > 20 else 60)
            a["full"] = a["size"]
            self.changed()
            return
        self._set_area(a, "shape", shape)

    def _set_area(self, a, key, value):
        if a.get(key) == value:
            return
        self.push_undo()
        a[key] = value
        if key in ("through", "width"):
            a[key + "_set"] = True
        if key == "size":
            a["full"] = value                       # (the length it's meant to be, walls or not)
        M.wall_clipped(self.map(), a)             # (a wall of fire stops at a wall in its way)
        caster = next((p for p in self.map()["pieces"] if p["id"] == a.get("from")), None)
        if caster is not None and key in ("angle", "shape") and a.get("from_at") == [caster["x"], caster["y"], caster.get("floor")]:
            # (still where it was cast from: it starts from the caster's edge that way)
            a["x"], a["y"] = M.caster_origin(caster, a["shape"], a.get("angle", 0))
        self.changed()

    def _inspect_stairs(self, lay, s):
        m = self.map()
        self._head(lay, "Stairs" if s.get("kind") == "stairs" else "Slope",
                   f"{s['w'] * 5} × {s['h'] * 5} ft · {M.floor_name(m, s.get('floor'))}", [self._remove_btn()])
        bl = self._roll(lay, "stairs", "WHERE IT GOES", TEAL2)
        if bl is not None:
            floors = [("Nowhere (a ramp)", None)] + [(f["name"], f["id"]) for f in m["floors"]
                                                     if f["id"] != s.get("floor")]
            self._grid2(bl, [("Kind", self._combo([("Stairs", "stairs"), ("Slope", "slope")], s.get("kind"),
                                                  lambda v, s=s: self._set_stairs(s, "kind", v), "Kind")),
                             ("Up is", self._combo([(n.capitalize(), i) for i, n in enumerate(M.DIR_NAMES)], s["dir"],
                                                   lambda v, s=s: self._set_stairs(s, "dir", v), "Way up"))])
            self._row(bl, "Leads to", self._combo(floors, s.get("to"), lambda v, s=s: self._set_stairs(s, "to", v),
                                                  "Leads to"))
        self._help(lay, "Shaded dark at the bottom, light at the top. R turns it.")

    def _set_stairs(self, s, key, value):
        self.push_undo()
        s[key] = value
        self.changed()

    def _inspect_edges(self, lay, keys):
        edges = self.map()["edges"][self.fid()]
        kinds = {edges[k] for k in keys}
        self._head(lay, f"{len(keys)} wall sections" if len(keys) > 1 else
                   {"wall": "Wall", "door": "Door", "open": "Door", "window": "Window"}[edges[keys[0]]],
                   "" if len(keys) > 1 else {"door": "Closed", "open": "Open"}.get(edges[keys[0]], ""),
                   [self._remove_btn()])
        cur = kinds.pop() if len(kinds) == 1 else None

        def set_kind(v):
            self.push_undo()
            for k in keys:
                edges[k] = v
            self.changed()
        bl = self._roll(lay, "edge", "MAKE IT", TEAL2)
        if bl is not None:
            bl.addWidget(self._combo([("Wall", "wall"), ("Door, closed", "door"), ("Door, open", "open"),
                                      ("Window", "window")], cur, set_kind, "Make it"))
        self._help(lay, "Double-click a door to open or close it.")

    def _inspect_many(self, lay, pieces, count):
        self._head(lay, f"{count} selected" if count else "A box of ground",
                   "With the ground and walls in the box" if self._region else "",
                   [("package", "Duplicate  (Ctrl+D)", TEAL, self.duplicate), self._remove_btn()])
        box = getattr(self, "_box", None)
        if count and (box or self._region):
            r = QHBoxLayout(); r.setContentsMargins(10, 4, 10, 4)
            take = _btn("Leave the ground" if self._region else "Take the ground and walls too", TEAL,
                        variant="chip", height=32, min_height0=True, font_size=FS_SMALL)
            take.setToolTip("Whether moving, copying or removing these also takes the ground and walls in the box")

            def flip(_c=False):
                if self._region:
                    self._box, self._region = self._region, None
                else:
                    self._region, self._box = box, None
                self._fill_inspector(); self.canvas.update()
            take.clicked.connect(flip)
            r.addWidget(take); r.addStretch(1); lay.addLayout(r)
        if pieces:
            bl = self._roll(lay, "many", f"THE {len(pieces)} CREATURES", CRIM2)
            if bl is not None:
                r = QHBoxLayout(); r.setSpacing(6)
                b = _btn("Damage or heal…", AMBER, variant="chip", height=32, min_height0=True, font_size=FS_SMALL)
                b.clicked.connect(lambda: self._hp_many(pieces)); r.addWidget(b)
                b = _btn("Condition…", PURPLE, variant="chip", height=32, min_height0=True, font_size=FS_SMALL)
                b.clicked.connect(lambda: self._cond_many(pieces)); r.addWidget(b)
                bl.addLayout(r)
                self._row(bl, "Size", self._combo([("—", None)] + [(z, z) for z in M.SIZES], None,
                                                  lambda z: z and self.set_size([p["id"] for p in pieces], z), "Size"))
        self._help(lay, "Ctrl+C copies, Ctrl+V pastes where the pointer is, Ctrl+D duplicates. "
                        "Drag to move it all; the arrow keys nudge.")

    def _inspect_model(self, lay, pr):
        """A ready-made model: it keeps its own shape and colours, so it's
        sized as a whole and turned, nothing more."""
        from dnd_app.core import dm_decor
        it = dm_decor.item(pr.get("model")) or {}
        holder = QWidget(); hl = QHBoxLayout(holder); hl.setContentsMargins(10, 10, 10, 0)
        pic = QLabel(); pix = _model_pix(dm_decor.thumb_bytes(pr.get("model")), pr.get("model"), pr.get("tint"))
        if not pix.isNull():
            pic.setPixmap(pix.scaled(128, 128, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        pic.setAccessibleName(it.get("name", "Model"))
        hl.addStretch(1); hl.addWidget(pic); hl.addStretch(1)
        lay.addWidget(holder)
        self._head(lay, pr.get("name") or it.get("name", "Model"),
                   f"{it.get('group', 'Scenery')} · {M.floor_name(self.map(), pr.get('floor'))}",
                   [("pencil", "Rename", TEAL, lambda pr=pr: self._rename(pr, it.get("name", "Model"))),
                    ("package", "Duplicate  (Ctrl+D)", TEAL, self.duplicate), self._remove_btn()])
        bl = self._roll(lay, "size", "SIZE AND TURN", TEAL2)
        if bl is not None:
            size = self._spin(10, 800, 10, " %", int(round(pr.get("scale", 1.0) * 100)), "Size",
                              lambda v, pr=pr: self._set_scale(pr, v / 100))
            ang = self._spin(0, 359, 15, "°", int(pr.get("angle", 0)) % 360, "Turned",
                             lambda v, pr=pr: self._set_key(pr, "angle", v))
            ang.setWrapping(True)
            self._grid2(bl, [("Size", size), ("Turned", ang)])
            bl.addWidget(_h(f"{pr['w']:g} × {pr['d']:g} ft, {pr['h']:g} ft tall", TEXT2, FS_SMALL))
        tones = dm_decor.tones(pr.get("model"))
        if tones or dm_decor.can_tint(pr.get("model")):
            bl = self._roll(lay, "colour", "COLOUR", TEAL2)
        if bl is not None and tones:
            r = QHBoxLayout(); r.setSpacing(6)
            for name, key in tones:
                on = key == pr.get("model")
                b = _btn(name, TEAL if on else TEXT2, variant="chip", height=28, min_height0=True, font_size=FS_SMALL)
                b.setCheckable(True); b.setChecked(on); b.setAccessibleName(f"Colour {name}")
                b.clicked.connect(lambda _c=False, key=key, pr=pr: self._set_model(pr, key))
                r.addWidget(b)
            r.addStretch(1); bl.addLayout(r)
            bl.addWidget(_h("The colours its maker made it in.", TEXT2, FS_SMALL))
        elif bl is not None and dm_decor.can_tint(pr.get("model")):
            self._swatches(bl, MODEL_COLOURS, pr.get("tint"), lambda c, pr=pr: self._set_tint(pr, c))
            r = QHBoxLayout(); r.setSpacing(6)
            other = _btn("Other…", TEAL, variant="chip", height=28, min_height0=True, font_size=FS_SMALL)
            other.setToolTip("Pick any colour"); other.clicked.connect(lambda _c=False, pr=pr: self._pick_tint(pr))
            own = _btn("Its own colour", TEXT2, variant="chip", height=28, min_height0=True, font_size=FS_SMALL)
            own.setToolTip("Back to the colour its maker gave it"); own.setEnabled(bool(pr.get("tint")))
            own.clicked.connect(lambda _c=False, pr=pr: self._set_tint(pr, None))
            r.addWidget(other); r.addWidget(own); r.addStretch(1); bl.addLayout(r)
            bl.addWidget(_h("Its main colour changes; its light and dark stay, and other parts "
                            "(grass, lava) keep theirs.", TEXT2, FS_SMALL))
        if pr.get("light"):
            bl = self._roll(lay, "light", "LIGHT", GOLD2)
            if bl is not None:
                self._lit_switch(bl, pr)
                bl.addWidget(_h(f"It gives light as a {pr['light'].lower()} does. Off, its middle "
                                "turns charcoal.", TEXT2, FS_SMALL))
        self._help(lay, "Drag it on the map to move it; R turns it; Ctrl+D makes another.")
        clear = M.prop_sides(pr)[0] == "clear"
        tall = pr.get("h", 0) >= M.SIGHT_FT and not clear
        self._status(lay, f"Blocks sight: it's {M.SIGHT_FT} ft or taller" if tall else
                     "See-through: it stops moving, not seeing" if clear else
                     "Cover: low enough to see and cast over", AMBER if tall else None)

    def _set_model(self, pr, key):
        """Swap a model for the same one in another of its maker's colours."""
        from dnd_app.core import dm_decor
        it = dm_decor.item(key)
        if not it or key == pr.get("model"):
            return
        self.push_undo()
        pr["model"], pr["colour"] = key, it["colour"]
        sc = pr.get("scale", 1.0)
        pr["w"], pr["h"], pr["d"] = (round(v * sc, 1) for v in it["feet"])
        self.changed()

    def _set_tint(self, pr, colour):
        from dnd_app.core import dm_decor
        if colour == pr.get("tint"):
            return
        self.push_undo()
        if colour:
            pr["tint"] = pr["colour"] = colour
        else:
            pr.pop("tint", None)
            pr["colour"] = (dm_decor.item(pr.get("model")) or {}).get("colour", pr.get("colour"))
        self.changed()

    def _pick_tint(self, pr):
        from PySide6.QtWidgets import QColorDialog
        c = QColorDialog.getColor(QColor(pr.get("tint") or pr.get("colour") or "#808080"), self, "Its colour")
        if c.isValid():
            self._set_tint(pr, c.name())

    def _set_scale(self, pr, scale):
        from dnd_app.core import dm_decor
        it = dm_decor.item(pr.get("model"))
        if not it or abs(pr.get("scale", 1.0) - scale) < 1e-6:
            return
        self.push_undo()
        pr["scale"] = round(scale, 3)
        pr["w"], pr["h"], pr["d"] = (round(v * scale, 1) for v in it["feet"])
        self.changed()

    def _inspect_prop(self, lay, pr):
        if M.is_model(pr):
            self._inspect_model(lay, pr)
            return
        # the block in 3D at the top: turn it, click its sides and top
        from dnd_app.ui_desktop.map_picture import PropCube
        holder = QWidget(); hl = QVBoxLayout(holder); hl.setContentsMargins(10, 10, 10, 0)
        cube = PropCube(pr); cube.setObjectName("dmPropCube")
        cube.yaw = getattr(self, "_cube_yaw", 30.0)
        cube.face_changed.connect(lambda face, st, pr=pr: self._set_face(pr, face, st))
        hl.addWidget(cube)
        lay.addWidget(holder)
        shape = M.prop_shape(pr)
        what = M.PROP_SHAPE_NAMES[shape].split(",")[0]
        self._head(lay, pr.get("name") or what, f"{what} · {M.floor_name(self.map(), pr.get('floor'))}",
                   [("pencil", "Rename", TEAL, lambda pr=pr: self._rename(pr, what)),
                    ("package", "Duplicate  (Ctrl+D)", TEAL, self.duplicate), self._remove_btn()])
        bl = self._roll(lay, "size", "SHAPE AND SIZE", TEAL2)
        if bl is not None:
            self._row(bl, "Shape", self._combo([(M.PROP_SHAPE_NAMES[k], k) for k in M.PROP_SHAPES], shape,
                                               lambda v, pr=pr: self._set_shape(pr, v), "Shape"))

            def size(key, label, hi):
                return (label, self._spin(0.5, hi, 2.5, " ft", float(pr.get(key, 5)), label,
                                          lambda v, pr=pr, key=key: self._set_size(pr, key, round(v, 1)), 1))
            if M.is_round(pr):
                self._grid2(bl, [size("w", "Across", 200), size("h", "Height", 100)])
            else:
                ang = self._spin(0, 359, 15, "°", int(pr.get("angle", 0)), "Turned",
                                 lambda v, pr=pr: self._set_key(pr, "angle", v))
                ang.setWrapping(True)
                self._grid2(bl, [size("w", "Width", 200), size("d", "Depth", 200), size("h", "Height", 100),
                                 ("Turned", ang)])
        bl = self._roll(lay, "form", "FORM AND COLOUR" if shape in ("box", "cylinder") else "COLOUR", PURP2)
        if bl is not None:
            if shape in ("box", "cylinder"):
                forms = [k for k in M.PROP_FORMS
                         if shape == "box" or len(set(M.PROP_FORMS[k][0])) == 1]   # a cylinder's all the same
                bl.addWidget(self._combo([(M.PROP_FORM_NAMES[k], k) for k in forms] + [("Its own", "")],
                                         M.prop_form(pr), lambda v, pr=pr: v and self._set_form(pr, v), "Form"))
            self._swatches(bl, M.PROP_COLOURS, pr.get("colour"), lambda c, pr=pr: self._set_key(pr, "colour", c))
        self._help(lay, "On the shape above: drag to turn it, click a side or the top to make it solid, "
                        "see-through (glass, bars, a fence) or open." if shape in ("box", "cylinder") else
                   "Drag the shape above to turn it. Click it to make it solid, see-through or open all over.",
                   "A dome is a squashed sphere: make it wider than it's tall. Drag it on the map to move it; "
                   "R turns it; Ctrl+D makes another.")
        tall = pr.get("h", 0) >= M.SIGHT_FT and "solid" in M.prop_sides(pr)
        self._status(lay, f"Blocks sight: its solid sides are {M.SIGHT_FT} ft or taller" if tall else
                     "Cover: low enough to see and cast over" if pr.get("h", 0) < M.SIGHT_FT else
                     "Nothing solid: it hides nothing", AMBER if tall else None)

    def _set_shape(self, pr, shape):
        if M.prop_shape(pr) == shape:
            return
        self.push_undo()
        pr["shape"] = shape
        if M.is_round(pr):
            pr["d"] = pr["w"] = max(pr["w"], pr["d"])
            pr["sides"] = [M.prop_sides(pr)[0] if shape == "cylinder" else "solid"] * 4
        if shape in ("sphere", "cone", "pyramid"):
            pr["top"] = "solid"
        self.changed()

    def _set_size(self, pr, key, v):
        if pr.get(key) == v:
            return
        self.push_undo()
        pr[key] = v
        if key == "w" and M.is_round(pr):
            pr["d"] = v
        self.changed()

    def _set_form(self, pr, form):
        sides, top = M.PROP_FORMS[form]
        self.push_undo()
        pr["sides"], pr["top"] = list(sides), top
        self.changed()

    def _set_face(self, pr, face, state):
        shape = M.prop_shape(pr)
        if shape in ("sphere", "cone", "pyramid"):
            # one surface all over: it's all one state
            self.push_undo()
            pr["sides"], pr["top"] = [state] * 4, state
            self.changed()
        elif face == 4:
            self._set_key(pr, "top", state)
        elif shape == "cylinder":
            self._set_key(pr, "sides", [state] * 4)
        else:
            sides = M.prop_sides(pr)
            sides[face] = state
            self._set_key(pr, "sides", sides)

    def _inspect_light(self, lay, lt):
        from dnd_app.core import dm_vision as V
        dark = lt.get("dark")
        self._head(lay, lt.get("name") or ("Darkness" if dark else "Light"),
                   f"{'Darkness' if dark else 'Light'} · {M.floor_name(self.map(), lt.get('floor'))}",
                   [("package", "Duplicate  (Ctrl+D)", TEAL, self.duplicate), self._remove_btn()])

        def preset(name, lt=lt):
            pre, dk = V.light_preset(name), V.dark_preset(name)
            if pre or dk:
                self.push_undo()
                if dk:
                    lt["name"], lt["bright"], lt["dim"], lt["dark"] = dk[0], dk[1], 0, dk[2]
                else:
                    lt["name"], lt["bright"], lt["dim"] = pre
                    lt.pop("dark", None)
                self.changed()
        bl = self._roll(lay, "light", "DARKNESS" if dark else "LIGHT", PURP2 if dark else GOLD2)
        if bl is not None:
            box = self._combo([(n, n) for n, _b, _d in V.LIGHTS] + [(n, n) for n, _r, _k in V.DARKS],
                              lt.get("name"), preset, "It is")
            box.insertSeparator(len(V.LIGHTS))
            bl.addWidget(box)
            self._lit_switch(bl, lt, bool(dark))
            if dark:
                self._row(bl, "Reach", self._spin(5, 300, 5, " ft", int(lt.get("bright", 15)), "Reach",
                                                  lambda v, lt=lt: self._set_key(lt, "bright", v)))
            else:
                self._grid2(bl, [(label, self._spin(0, 300, 5, " ft", int(lt.get(key, 20)), label,
                                                    lambda v, lt=lt, key=key: self._set_key(lt, key, v)))
                                 for key, label in (("bright", "Bright"), ("dim", "Dim beyond"))])
        if dark == "magic":
            self._help(lay, "No light gets into it and darkvision can't see into it; nobody sees through it. "
                            "Walls stop it spreading.")
            self._status(lay, "Blocks all sight, even darkvision", PURP2)
        elif dark:
            self._help(lay, "It's dark in there: darkvision sees it in grey, a light carried in lights it. "
                            "Sight passes through it.")
        else:
            self._help(lay, "Bright light out to the first ring, dim light out to the second. Walls stop it. "
                            "It only matters on a floor that's dim or dark.")

    def _inspect_mark(self, lay, mk):
        kind, name, colour, _sign = M.mark_style(mk.get("kind"))
        n = len(mk.get("cells", []))
        self._head(lay, name, f"Mark · {n} square{'s' if n != 1 else ''}", [self._remove_btn()])
        bl = self._roll(lay, "mark", "MARK", colour)
        if bl is not None:
            self._row(bl, "It is", self._combo([(nm, k) for k, nm, _c, _s in M.MARKS], kind,
                                               lambda v, mk=mk: self._set_key(mk, "kind", v), "It is"))
            self._row(bl, "Who", self._combo([("Only you see it", "dm"), ("The players see it too", "all")],
                                             mk.get("who", "dm"), lambda v, mk=mk: self._set_key(mk, "who", v),
                                             "Who sees it"))
            note = QLineEdit(mk.get("note", "")); note.setPlaceholderText("A note (what's there, the DC)")
            note.setAccessibleName("Note"); note.setMaxLength(80)
            note.editingFinished.connect(lambda w=note, mk=mk: self._set_key(mk, "note", w.text().strip()))
            bl.addWidget(note)
        self._help(lay, "Drag it to move it. Paint more squares with the Mark tool (M); rub some out with "
                        "\"Rub marks out\".")
        self._status(lay, "The players see it once you Show players" if mk.get("who") == "all"
                     else "Only on your map", PURP2 if mk.get("who") == "all" else None)

    def _inspect_twinkle(self, lay, tw):
        self._head(lay, "Twinkle", f"Hint · {M.floor_name(self.map(), tw.get('floor'))}",
                   [("package", "Duplicate  (Ctrl+D)", TEAL, self.duplicate), self._remove_btn()])
        bl = self._roll(lay, "twinkle", "COLOUR", GOLD2)
        if bl is not None:
            self._swatches(bl, M.TWINKLE_COLOURS, tw.get("colour"), lambda c, tw=tw: self._set_key(tw, "colour", c))
        self._help(lay, "It sparkles on the players' map, even in the fog. Drag it to move it; take it away "
                        "when they've found what it marks.")
        self._status(lay, "The players see it once you Show players", PURP2)

    def _inspect_line(self, lay, ln):
        kind = ln.get("kind", "wall")
        title = ("Tree" if ln.get("tree") else {"wall": "Traced wall", "cliff": "Cliff or ledge",
                                                 "foliage": "Trees and bushes"}[kind])
        self._head(lay, title, f"{len(ln['pts']) - 1} stretch{'es' if len(ln['pts']) > 2 else ''}"
                   + (", closed" if ln.get("closed") else ""), [self._remove_btn()])
        bl = self._roll(lay, "line", "IT IS", TEAL2)
        if bl is not None:
            bl.addWidget(self._combo([(M.LINE_NAMES[k], k) for k in M.LINE_KINDS], kind,
                                     lambda v, ln=ln: self._set_key(ln, "kind", v), "It is"))
        self._help(lay, "Drag it to move it; the arrow keys nudge.")
        self._status(lay, {"wall": "Stops moving, seeing and spells", "cliff": "Stops moving; see and cast over it",
                           "foliage": "Hides what's behind it; walk through it"}[kind])

    def _set_key(self, ln, key, value):
        if ln.get(key) == value:
            return
        self.push_undo()
        ln[key] = value
        self.changed()

    def _set_grid(self, on):
        self.push_undo()
        self.map()["grid"] = bool(on)
        self.changed()

    def _hp_many(self, pieces):
        from PySide6.QtGui import QIntValidator
        from dnd_app.ui_desktop.popups import Popup
        names = [self.record(p)[2] for p in pieces]
        d = Popup(self, f"{len(pieces)} creatures", ", ".join(names))
        edit = QLineEdit(); edit.setValidator(QIntValidator(0, 9999, edit)); edit.setAlignment(Qt.AlignCenter)
        edit.setPlaceholderText("How much each?")
        edit.setStyleSheet(f"QLineEdit{{{d.field_style()}font-size:{FS_HEAD}px;font-weight:800;}}")
        d.extra.addWidget(edit)
        half = QCheckBox("Half for those who saved (pick them after)")
        d.extra.addWidget(half)
        picked = {"how": None}

        def go(how):
            picked["how"] = how; d.accept()
        d.add_button("Cancel", "back", d.reject)
        d.add_button("Heal", "ok", lambda: go("heal"))
        d.add_button("Damage", "danger", lambda: go("damage")).setDefault(True)
        edit.returnPressed.connect(lambda: go("damage"))
        edit.setFocus()
        if d.run() != QDialog.Accepted or not edit.text().strip():
            return
        n = int(edit.text())
        saved = set()
        if half.isChecked() and picked["how"] == "damage":
            saved = self._pick_saved(pieces)
            if saved is None:
                return
        for p in pieces:
            rec, mx, _n = self.record(p)
            if rec is None:
                continue
            if picked["how"] == "damage":
                self.screen.hurt(rec, n // 2 if p["id"] in saved else n)
            else:
                dm.heal(rec, n, mx)
        self.changed(everything=True)

    def _pick_saved(self, pieces):
        from dnd_app.ui_desktop.popups import Popup
        d = Popup(self, "Who saved?", "They take half.")
        boxes = []
        for p in pieces:
            b = QCheckBox(self.record(p)[2]); d.extra.addWidget(b); boxes.append((p, b))
        d.add_button("Cancel", "back", d.reject)
        d.add_button("Apply", "ok", d.accept).setDefault(True)
        if d.run() != QDialog.Accepted:
            return None
        return {p["id"] for p, b in boxes if b.isChecked()}

    def _cond_many(self, pieces):
        from dnd_app.data.conditions import CONDITIONS
        from dnd_app.ui_desktop.popups import Ask
        names = [c for c in CONDITIONS if c != "Exhaustion"]
        c, ok = Ask.getItem(self, "Condition on all", "Which condition? (Those who have it already keep it.)",
                            names, 0, False)
        if not ok:
            return
        for p in pieces:
            rec = self.record(p)[0]
            if rec is not None and c not in rec.setdefault("conds", []):
                rec["conds"].append(c)
        self.changed(everything=True)
