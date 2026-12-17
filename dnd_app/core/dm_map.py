"""The DM screen's battle maps (no Qt): what's on them, and the geometry.

A map is a grid of 5-ft squares, with one or more floors (a building's
storeys, a cellar). On each floor:
  cells   squares with ground in them: "floor", "difficult", a liquid
          ("water", "deep", "mud", "lava", "acid"), "ice" or "pit"
  looks   what a square of dry ground looks like (LOOKS: stone, planks, sand...)
  edges   walls, doors and windows, each one square long, on the lines
          between squares or corner to corner across one (for caves):
          "x,y,h" (x,y)-(x+1,y)    "x,y,v" (x,y)-(x,y+1)
          "x,y,d" (x,y)-(x+1,y+1)  "x,y,a" (x+1,y)-(x,y+1)
Across floors:
  stairs  a rectangle that climbs one way, from the floor it's on to
          another ("stairs" with steps, or a "slope" for a tunnel or cave)
  pieces  the party and the monsters, each tied to its initiative entry
  areas   spell areas: sphere, cylinder, cube, cone, line; they stay on
          the map until removed (a Wall of Fire, a Fog Cloud) and stop at
          walls, as total cover stops a spell's area
  lines   traced lines at any angle, for a map made from a picture:
          {fid: [{"id", "kind", "pts": [[x, y], ...]}]}, kind "wall"
          (stops moving and seeing), "cliff" (a ledge or drop: stops
          moving, not seeing) or "foliage" (trees, bushes: stops seeing,
          not moving)
A floor can have a picture under it ("image": {"file", "x", "y", "w",
"opacity"}, x, y its top-left corner and w its width, in squares), and
the map's "grid" says whether the grid lines are drawn. "lights" are
light sources put down on a floor ({"id", "floor", "x", "y", "name",
"bright", "dim"}), and a floor's "light" is its own: "bright", "dim" or
"dark" (see dm_vision.py, which also keeps the fog of war in m["fog"]).
"props" are blocks standing on a floor, for crates, chests, tables,
carts, pillars (or ready-made models, "shape": "model": see dm_decor.py): {"id", "floor", "name", "x", "y" (its middle, in
squares), "w", "d", "h" (width, depth and height in feet), "angle",
"colour", "sides", "top"}. "sides" are its four sides (back, right,
front, left, as it faces with no turn: back is up the map) and "top" its
top, each "solid", "clear" (see-through: glass, bars, a fence) or "open":
a table is a top on legs, a counter is open at the back, a tunnel at both
ends. The solid sides of one as tall as a person (SIGHT_FT) or taller
block sight and spells as a wall does; a lower one is cover you can see
over.
"marks" are squares the DM has painted to remember something (a trap, a
spot that looks wrong): {"id", "floor", "kind", "who" ("dm": only the DM
sees it, "all": the players too), "note", "cells": ["x,y", ...]}.
"twinkles" are glints the DM puts down to draw the players' eye to a
spot, shown on their map (even in the fog): {"id", "floor", "x", "y",
"colour"}. A light with "dark" is darkness instead: "magic" (the Darkness
spell: no light gets in, darkvision can't see into or through it) or
"plain" (a deep shadow: dark, though a light can still light it), out to
"bright" feet.
Positions are in squares; a piece's x, y is its top-left square.
"""
import copy
import math
import uuid

SQUARE_FT = 5
TERRAIN = ("floor", "difficult", "water", "deep", "mud", "ice", "lava", "acid", "pit")
TERRAIN_NAMES = {"floor": "Floor", "difficult": "Difficult terrain", "water": "Water, shallow",
                 "deep": "Deep water (swim)", "mud": "Mud, swamp", "ice": "Ice (slippery)", "lava": "Lava",
                 "acid": "Acid, slime", "pit": "Pit"}
LIQUIDS = {"water", "deep", "mud", "lava", "acid"}
# what dry ground looks like (floor or difficult terrain): its look, kept apart from how it plays
LOOKS = ("stone", "cobbles", "planks", "dirt", "grass", "sand", "gravel", "snow", "rug")
LOOK_NAMES = {"stone": "Stone slabs", "cobbles": "Cobbles", "planks": "Planks", "dirt": "Dirt", "grass": "Grass",
              "sand": "Sand", "gravel": "Gravel", "snow": "Snow", "rug": "Rug, carpet"}
HAS_LOOK = {"floor", "difficult"}
EDGE_KINDS = ("wall", "door", "open", "window")      # "open": a door standing open
SIZES = ("Tiny", "Small", "Medium", "Large", "Huge", "Gargantuan")
SIZE_SQUARES = {"Tiny": 1, "Small": 1, "Medium": 1, "Large": 2, "Huge": 3, "Gargantuan": 4}
SIZE_DRAW = {"Tiny": 0.5, "Small": 0.8, "Medium": 0.9, "Large": 1.9, "Huge": 2.85, "Gargantuan": 3.8}
SHAPES = ("sphere", "cylinder", "cube", "cone", "line")
SHAPE_NAMES = {"sphere": "Sphere (radius)", "cylinder": "Cylinder (radius)", "cube": "Cube",
               "cone": "Cone", "line": "Line", "ring": "Ring (across)"}
# a wall spell is a wall from point to point, or a ring
WALL_SHAPES = ("line", "ring")
RING_MAX_FT = 20        # a ringed wall of fire: up to 20 ft across

# what the Area tool offers first: (name, shape, size ft, line width ft, colour)
AREA_PRESETS = (
    ("Fireball", "sphere", 20, 5, "#e8590c"),
    ("Burning Hands", "cone", 15, 5, "#f08c00"),
    ("Lightning Bolt", "line", 100, 5, "#4dabf7"),
    ("Thunderwave", "cube", 15, 5, "#748ffc"),
    ("Wall of Fire", "line", 60, 1, "#fa5252"),          # (1 ft thick)
    ("Spirit Guardians", "sphere", 15, 5, "#fcc419"),
    ("Fog Cloud", "sphere", 20, 5, "#adb5bd"),
    ("Darkness", "sphere", 15, 5, "#343a40"),
    ("Web", "cube", 20, 5, "#e9ecef"),
    ("Cloudkill", "sphere", 20, 5, "#94d82d"),
    ("Moonbeam", "cylinder", 5, 5, "#d0bfff"),
    ("Cone of Cold", "cone", 60, 5, "#99e9f2"),
    ("Hunger of Hadar", "sphere", 20, 5, "#5f3dc4"),
    ("Silence", "sphere", 20, 5, "#868e96"),
)
# spells that make a wall or fill a space where the caster puts them,
# rather than spreading out from a point: walls don't cut them short
THROUGH_WALLS = {"Web", "Moonbeam", "Silence", "Darkness", "Hunger of Hadar"}
# walls a caster puts up, from point to point: one stops at the first wall in its way
WALL_SPELLS = {"Wall of Fire"}
# spells nobody sees through once they're up (a wall of fire is opaque)
BLOCKS_SIGHT = {"Wall of Fire"}
# spells cast from the caster's own space ("Self (15-foot cube)"): a cube, a
# cone or a line starts at the edge of their space (so they aren't in it), a
# sphere is round them; and the ones that go where the caster goes
FROM_CASTER = {"Thunderwave", "Burning Hands", "Cone of Cold", "Lightning Bolt", "Spirit Guardians"}
MOVES_WITH_CASTER = {"Spirit Guardians"}
LINE_KINDS = ("wall", "cliff", "foliage")
LINE_NAMES = {"wall": "Wall, rock (stops moving and seeing)",
              "cliff": "Cliff, ledge, fence (stops moving, not seeing)",
              "foliage": "Trees, bushes (stop seeing, not moving)"}
# (name, width ft, depth ft, height ft) for the Shape tool
PROPS = (("Crate", 5, 5, 4), ("Chest", 5, 2.5, 3), ("Barrel", 2.5, 2.5, 4), ("Table", 10, 5, 3),
         ("Round table", 5, 5, 3), ("Counter", 10, 5, 4), ("Cart", 5, 10, 5), ("Bookcase", 5, 2.5, 7),
         ("Pillar", 5, 5, 20), ("Round pillar", 5, 5, 20), ("Statue", 5, 5, 8), ("Potted plant", 2.5, 2.5, 4),
         ("Well", 5, 5, 3), ("Tree trunk", 5, 5, 30), ("Huge tree", 15, 15, 60), ("Boulder", 10, 10, 8),
         ("Dome", 20, 20, 10), ("Orb", 2.5, 2.5, 2.5), ("Tent", 10, 10, 7), ("Obelisk", 5, 5, 20),
         ("Spire", 5, 5, 25), ("Haystack", 10, 10, 8), ("Tunnel", 5, 15, 6))
# the shapes, and the presets that aren't a box. A cylinder's, sphere's and
# cone's width is across it (its depth the same); a pyramid stands on a
# rectangle. A sphere's height is its own: a squashed one is a dome.
PROP_SHAPES = ("box", "cylinder", "sphere", "cone", "pyramid")
PROP_SHAPE_NAMES = {"box": "Box", "cylinder": "Cylinder", "sphere": "Sphere, dome", "cone": "Cone",
                    "pyramid": "Pyramid"}
PROP_PRESET_SHAPE = {"Barrel": "cylinder", "Round table": "cylinder", "Round pillar": "cylinder",
                     "Statue": "cylinder", "Potted plant": "cylinder", "Well": "cylinder", "Tree trunk": "cylinder",
                     "Huge tree": "cylinder", "Boulder": "sphere", "Dome": "sphere", "Orb": "sphere",
                     "Tent": "pyramid", "Obelisk": "pyramid", "Spire": "cone", "Haystack": "cone"}
PROP_ROUND = {k for k, v in PROP_PRESET_SHAPE.items() if v in ("cylinder", "sphere", "cone")}
FACE_STATES = ("solid", "clear", "open")
FACE_NAMES = {"solid": "Solid", "clear": "See-through", "open": "Open"}
_S, _O = "solid", "open"
# (sides: back, right, front, left; top)
PROP_FORMS = {"solid": ((_S, _S, _S, _S), _S), "table": ((_O, _O, _O, _O), _S), "counter": ((_O, _S, _S, _S), _S),
              "tunnel": ((_O, _S, _O, _S), _S), "walls": ((_S, _S, _S, _S), _O)}
PROP_FORM_NAMES = {"solid": "Solid", "table": "Table: a top on legs", "counter": "Counter: open at the back",
                   "tunnel": "Tunnel: open at both ends", "walls": "Walls, no top"}
PROP_DEFAULT_FORM = {"Table": "table", "Round table": "table", "Counter": "counter", "Tunnel": "tunnel",
                     "Well": "walls"}
PROP_COLOURS = ("#8d6e4c", "#a8743f", "#6b7280", "#495057", "#7c5c3b", "#5c7cfa", "#2f9e44", "#c92a2a")
SIGHT_FT = 6
# (kind, name, colour, sign) for the squares the DM marks
MARKS = (("trap", "Trap", "#e03131", "!"), ("hazard", "Hazard", "#fab005", "⚠"), ("odd", "Something odd", "#f08c00", "?"),
         ("secret", "Secret", "#ae3ec9", "S"), ("safe", "Safe", "#2f9e44", "✓"), ("note", "Note", "#1c7ed6", "i"))
TWINKLE_COLOURS = ("#fff3bf", "#ffffff", "#a5d8ff", "#b2f2bb", "#eebefa")
AREA_COLOURS = ("#e8590c", "#fa5252", "#f08c00", "#fcc419", "#94d82d", "#40c057",
                "#4dabf7", "#748ffc", "#d0bfff", "#adb5bd", "#343a40")


def new_id() -> str:
    return uuid.uuid4().hex[:8]


def blank_map(name="New map", w=30, h=20) -> dict:
    return {"id": new_id(), "name": name, "w": int(w), "h": int(h),
            "floors": [{"id": "f0", "name": "Ground floor", "level": 0}],
            "cells": {"f0": {}}, "edges": {"f0": {}}, "lines": {"f0": []}, "looks": {"f0": {}},
            "stairs": [], "pieces": [], "areas": [], "lights": [], "props": [], "marks": [], "twinkles": [],
            "grid": True}


def tidy(m: dict) -> dict:
    """Fill in anything an older or hand-edited map is missing."""
    m.setdefault("id", new_id()); m.setdefault("name", "Map")
    m.setdefault("w", 30); m.setdefault("h", 20)
    if not m.get("floors"):
        m["floors"] = [{"id": "f0", "name": "Ground floor", "level": 0}]
    for key in ("cells", "edges", "looks"):
        m.setdefault(key, {})
        for f in m["floors"]:
            m[key].setdefault(f["id"], {})
    m.setdefault("lines", {})
    for f in m["floors"]:
        m["lines"].setdefault(f["id"], [])
    for key in ("stairs", "pieces", "areas", "lights", "props", "marks", "twinkles"):
        m.setdefault(key, [])
    m.setdefault("grid", True)
    for a in m["areas"]:
        # (a Wall of Fire went through walls before 8.0, unless you'd said so)
        if a.get("name") in WALL_SPELLS:
            if a.get("through") and not a.get("through_set"):
                a["through"] = False
            if a.get("width", 5) == 5 and not a.get("width_set"):
                a["width"] = 1          # (a wall of fire is a foot thick: older maps had 5 ft)
            wall_clipped(m, a)
    return m


def looks(m, fid) -> dict:
    """{"x,y": look} for the squares of a floor given a look (dry ground only)."""
    return m.setdefault("looks", {}).setdefault(fid, {})


def set_ground(m, fid, x, y, t, look=None):
    """Lay ground t on a square ("" rubs it out). look: what dry ground
    looks like ("" plain, None leaves it). t "look" changes only the look
    of dry ground already there."""
    key, cells, lk = f"{x},{y}", m["cells"][fid], looks(m, fid)
    if t == "look":
        if cells.get(key) not in HAS_LOOK or look is None:
            return
    elif not t:
        cells.pop(key, None); lk.pop(key, None)
        return
    else:
        cells[key] = t
        if t not in HAS_LOOK:
            lk.pop(key, None)
            return
    if look:
        lk[key] = look
    elif look == "":
        lk.pop(key, None)


MAX_SIZE = 300      # squares across or down, at most


def shift_map(m, dx, dy):
    """Move everything on the map dx, dy squares (whole squares), on every
    floor: the ground, walls, lines, pieces, props, pictures, the fog."""
    if not dx and not dy:
        return

    def ck(k):
        x, y = map(int, k.split(","))
        return f"{x + dx},{y + dy}"
    for key in ("cells", "looks"):
        for fid, d in m.get(key, {}).items():
            m[key][fid] = {ck(k): v for k, v in d.items()}
    for fid, d in m.get("edges", {}).items():
        new = {}
        for k, v in d.items():
            x, y, o = parse_ekey(k)
            new[ekey(x + dx, y + dy, o)] = v
        m["edges"][fid] = new
    for lns in m.get("lines", {}).values():
        for ln in lns:
            ln["pts"] = [[px + dx, py + dy] for px, py in ln["pts"]]
    for key in ("stairs", "pieces", "areas", "lights", "props", "twinkles"):
        for o in m.get(key, []):
            if "x" in o:
                o["x"] += dx; o["y"] += dy
            if isinstance(o.get("from_at"), list) and len(o["from_at"]) >= 2:
                o["from_at"][0] += dx; o["from_at"][1] += dy
    for mk in m.get("marks", []):
        mk["cells"] = [ck(k) for k in mk.get("cells", [])]
    for f in m.get("floors", []):
        img = f.get("image")
        if img:
            img["x"] = img.get("x", 0) + dx; img["y"] = img.get("y", 0) + dy
    fog = m.get("fog") or {}
    for part in ("explored", "revealed"):
        for fid, keys in (fog.get(part) or {}).items():
            fog[part][fid] = [ck(k) for k in keys]


def content_bounds(m):
    """The squares what's been built covers, on all floors: (x0, y0, x1, y1),
    or None for an empty map. (Pieces and spell areas don't count: they
    move about on what's there.)"""
    xs, ys = [], []
    for d in m.get("cells", {}).values():
        for k in d:
            x, y = map(int, k.split(","))
            xs += [x, x + 1]; ys += [y, y + 1]
    for d in m.get("edges", {}).values():
        for k in d:
            for x, y in edge_points(k):
                xs.append(x); ys.append(y)
    for lns in m.get("lines", {}).values():
        for ln in lns:
            for x, y in ln["pts"]:
                xs.append(x); ys.append(y)
    for pr in m.get("props", []):
        for x, y in prop_outline(pr):
            xs.append(x); ys.append(y)
    for st in m.get("stairs", []):
        xs += [st["x"], st["x"] + st.get("w", 1)]; ys += [st["y"], st["y"] + st.get("h", 1)]
    for key in ("lights", "twinkles"):
        for o in m.get(key, []):
            xs.append(o["x"]); ys.append(o["y"])
    if not xs:
        return None
    return math.floor(min(xs)), math.floor(min(ys)), math.ceil(max(xs)), math.ceil(max(ys))


def grow_to_fit(m, margin=1):
    """Make the map big enough for what's on it: anything built past its
    right or bottom edge widens it; past its left or top edge, everything
    moves over to make room. It never shrinks. The (dx, dy) everything was
    moved by."""
    b = content_bounds(m)
    if not b:
        return 0, 0
    x0, y0, x1, y1 = b
    dx = margin - x0 if x0 < 0 else 0
    dy = margin - y0 if y0 < 0 else 0
    dx, dy = min(dx, MAX_SIZE), min(dy, MAX_SIZE)
    if dx or dy:
        shift_map(m, dx, dy)
    w = max(m["w"] + dx, x1 + dx + (margin if x1 > m["w"] else 0))
    h = max(m["h"] + dy, y1 + dy + (margin if y1 > m["h"] else 0))
    m["w"], m["h"] = min(MAX_SIZE, int(w)), min(MAX_SIZE, int(h))
    return dx, dy


def floor_ids(m):
    return [f["id"] for f in m["floors"]]


def floor_name(m, fid):
    return next((f["name"] for f in m["floors"] if f["id"] == fid), fid)


def add_floor(m, name, level) -> str:
    fid = "f" + new_id()[:5]
    m["floors"].append({"id": fid, "name": name, "level": int(level)})
    m["floors"].sort(key=lambda f: f["level"])
    m["cells"][fid] = {}; m["edges"][fid] = {}; m.setdefault("lines", {})[fid] = []
    m.setdefault("looks", {})[fid] = {}
    return fid


def remove_floor(m, fid):
    if len(m["floors"]) <= 1:
        return
    m["floors"] = [f for f in m["floors"] if f["id"] != fid]
    m["cells"].pop(fid, None); m["edges"].pop(fid, None); m.get("lines", {}).pop(fid, None)
    m.get("looks", {}).pop(fid, None)
    for key in ("stairs", "pieces", "areas", "lights", "props", "marks", "twinkles"):
        m[key] = [o for o in m.get(key, []) if o.get("floor") != fid]
    for s in m["stairs"]:
        if s.get("to") == fid:
            s["to"] = None


# ── edges ───────────────────────────────────────────────────────────────────

def ekey(x, y, o) -> str:
    return f"{x},{y},{o}"


def parse_ekey(k):
    x, y, o = k.split(",")
    return int(x), int(y), o


def edge_points(k):
    x, y, o = parse_ekey(k) if isinstance(k, str) else k
    if o == "h":
        return (x, y), (x + 1, y)
    if o == "v":
        return (x, y), (x, y + 1)
    if o == "d":
        return (x, y), (x + 1, y + 1)
    return (x + 1, y), (x, y + 1)


def snap_line(ax, ay, bx, by):
    """The end point moved so the line runs across, down, or at 45°."""
    dx, dy = bx - ax, by - ay
    if abs(dx) > 2 * abs(dy):
        return bx, ay
    if abs(dy) > 2 * abs(dx):
        return ax, by
    n = max(abs(dx), abs(dy))
    return ax + n * (1 if dx >= 0 else -1), ay + n * (1 if dy >= 0 else -1)


def line_edges(ax, ay, bx, by) -> list:
    """The one-square edges along a line between two corners (after
    snap_line)."""
    bx, by = snap_line(ax, ay, bx, by)
    out = []
    sx = (bx > ax) - (bx < ax)
    sy = (by > ay) - (by < ay)
    x, y = ax, ay
    while (x, y) != (bx, by):
        nx, ny = x + sx, y + sy
        if sy == 0:
            out.append(ekey(min(x, nx), y, "h"))
        elif sx == 0:
            out.append(ekey(x, min(y, ny), "v"))
        elif sx == sy:
            out.append(ekey(min(x, nx), min(y, ny), "d"))
        else:
            out.append(ekey(min(x, nx), min(y, ny), "a"))
        x, y = nx, ny
    return out


def rect_outline(x0, y0, x1, y1) -> list:
    """The edges round the squares x0..x1-1, y0..y1-1."""
    out = []
    for x in range(x0, x1):
        out += [ekey(x, y0, "h"), ekey(x, y1, "h")]
    for y in range(y0, y1):
        out += [ekey(x0, y, "v"), ekey(x1, y, "v")]
    return out


def nearest_edge(px, py):
    """The square-long edge (across or down) nearest a point, and how far."""
    best = None
    fx, fy = math.floor(px), math.floor(py)
    for k in (ekey(fx, fy, "h"), ekey(fx, fy + 1, "h"), ekey(fx, fy, "v"), ekey(fx + 1, fy, "v"),
              ekey(fx, fy, "d"), ekey(fx, fy, "a")):
        (ax, ay), (bx, by) = edge_points(k)
        d = _point_seg_dist(px, py, ax, ay, bx, by)
        if k.endswith("d") or k.endswith("a"):
            d += 0.08            # the square's own sides win a near tie
        if best is None or d < best[1]:
            best = (k, d)
    return best


def nearest_wall(m, fid, px, py, reach=1.0):
    """The wall (or door, or window) nearest a point, within reach squares,
    and how far: where a door goes. None when there's no wall that near."""
    have = m["edges"].get(fid, {})
    best = None
    fx, fy = math.floor(px), math.floor(py)
    for x in range(fx - 1, fx + 2):
        for y in range(fy - 1, fy + 2):
            for o in ("h", "v", "d", "a"):
                k = ekey(x, y, o)
                if k not in have:
                    continue
                (ax, ay), (bx, by) = edge_points(k)
                d = _point_seg_dist(px, py, ax, ay, bx, by) + (0.08 if o in "da" else 0.0)
                if d <= reach and (best is None or d < best[1]):
                    best = (k, d)
    return best


def door_spot(m, fid, px, py):
    """Where the door tool puts a door: on the nearest wall, if there's one
    within a square; else on the edge right under the pointer."""
    near = nearest_wall(m, fid, px, py)
    if near:
        return near
    near = nearest_edge(px, py)
    return near if near and near[1] < 0.3 else None


def _point_seg_dist(px, py, ax, ay, bx, by):
    vx, vy = bx - ax, by - ay
    L = vx * vx + vy * vy
    t = 0 if L == 0 else max(0, min(1, ((px - ax) * vx + (py - ay) * vy) / L))
    cx, cy = ax + t * vx, ay + t * vy
    return math.hypot(px - cx, py - cy)


def wall_snap(m, fid, px, py, r_end=0.2, r_line=0.1):
    """Where a traced point should land, pulled gently onto what's already
    drawn: an end or corner of a wall, door, window or traced line within
    r_end squares, else a point on one of their lines within r_line.
    ((x, y), "end" | "line"), or None when nothing is that close."""
    segs = [(*edge_points(k)[0], *edge_points(k)[1]) for k in m["edges"].get(fid, {})
            if abs(edge_points(k)[0][0] - px) <= 1.5 and abs(edge_points(k)[0][1] - py) <= 1.5]
    pts = [(ax, ay) for ax, ay, _bx, _by in segs] + [(bx, by) for _ax, _ay, bx, by in segs]
    for ln in m.get("lines", {}).get(fid, []):
        p = ln["pts"]
        for (ax, ay), (bx, by) in zip(p, p[1:]):
            segs.append((ax, ay, bx, by))
        pts.extend((x, y) for x, y in p)
    best = min(pts, key=lambda q: math.hypot(q[0] - px, q[1] - py), default=None)
    if best is not None and math.hypot(best[0] - px, best[1] - py) <= r_end:
        return (float(best[0]), float(best[1])), "end"
    near, nd = None, r_line
    for ax, ay, bx, by in segs:
        vx, vy = bx - ax, by - ay
        L = vx * vx + vy * vy
        if not L:
            continue
        t = max(0.0, min(1.0, ((px - ax) * vx + (py - ay) * vy) / L))
        cx, cy = ax + t * vx, ay + t * vy
        d = math.hypot(px - cx, py - cy)
        if d <= nd:
            near, nd = (round(cx, 3), round(cy, 3)), d
    return (near, "line") if near else None


def blocking_segments(m, fid, kinds=("wall", "door", "window")) -> list:
    """What stops a spell's area: walls, closed doors and windows, and the
    traced walls (not cliffs or trees)."""
    return [(*edge_points(k)[0], *edge_points(k)[1])
            for k, kind in m["edges"].get(fid, {}).items() if kind in kinds] + \
        (line_segments(m, fid, ("wall",)) + prop_segments(m, fid) if "wall" in kinds else [])


def new_prop(fid, name, x, y, w, d, h, angle=0, colour=None, form=None, shape=None) -> dict:
    sides, top = PROP_FORMS[form or PROP_DEFAULT_FORM.get(name, "solid")]
    shape = shape or PROP_PRESET_SHAPE.get(name, "box")
    if shape in ("cylinder", "sphere", "cone"):
        d = w
        # a round one has the one side, all the way round
        sides = ((sides[0] if shape == "cylinder" else "solid"),) * 4
    if shape in ("sphere", "cone", "pyramid"):
        top = "solid"            # (they've no top of their own)
    return {"id": new_id(), "floor": fid, "name": name, "x": x, "y": y, "w": w, "d": d, "h": h,
            "angle": angle, "colour": colour or PROP_COLOURS[0], "sides": list(sides), "top": top,
            "shape": shape}


def prop_shape(pr) -> str:
    """"box", "cylinder", "sphere", "cone", "pyramid", or "model" (a
    ready-made one: see dm_decor.py)."""
    s = pr.get("shape")
    return s if s in PROP_SHAPES or (s == "model" and pr.get("model")) else "box"


def is_model(pr) -> bool:
    return prop_shape(pr) == "model"


def is_round(pr) -> bool:
    return prop_shape(pr) in ("cylinder", "sphere", "cone")


ROUND_SIDES = 16


def prop_outline(pr) -> list:
    """Its outline seen from above, in squares: the four corners of a block,
    or a ring of points round a cylinder."""
    if is_model(pr):
        from dnd_app.core import dm_decor
        return dm_decor.outline(pr)
    if not is_round(pr):
        return prop_corners(pr)
    r = pr["w"] / SQUARE_FT / 2
    return [(pr["x"] + r * math.cos(2 * math.pi * (i + 0.5) / ROUND_SIDES),
             pr["y"] + r * math.sin(2 * math.pi * (i + 0.5) / ROUND_SIDES)) for i in range(ROUND_SIDES)]


def face_state(v) -> str:
    """A side or top as "solid", "clear" or "open" (older maps: True/False)."""
    if isinstance(v, str) and v in FACE_STATES:
        return v
    return "solid" if v else "open"


def prop_sides(pr) -> list:
    return [face_state(v) for v in (pr.get("sides") or (1, 1, 1, 1))]


def prop_top(pr) -> str:
    return face_state(pr.get("top", True))


def prop_form(pr) -> str:
    """Which of PROP_FORMS the block is, or "" for one of its own."""
    now = (tuple(prop_sides(pr)), prop_top(pr))
    return next((k for k, v in PROP_FORMS.items() if v == now), "")


def prop_corners(pr) -> list:
    """The block's four corners in squares, turned by its angle."""
    a = math.radians(pr.get("angle", 0))
    hw, hd = pr["w"] / SQUARE_FT / 2, pr["d"] / SQUARE_FT / 2
    ux, uy, vx, vy = math.cos(a), math.sin(a), -math.sin(a), math.cos(a)
    return [(pr["x"] + sx * hw * ux + sy * hd * vx, pr["y"] + sx * hw * uy + sy * hd * vy)
            for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]


def pick_outline(pr) -> list:
    """Where clicking picks it: a tall tree by its crown too, not just its trunk."""
    if is_model(pr):
        from dnd_app.core import dm_decor
        return dm_decor.outline(pr, whole=True)
    return prop_outline(pr)


def prop_segments(m, fid, tall_only=True) -> list:
    """The sides of the blocks (only those tall enough to hide behind)."""
    out = []
    for pr in m.get("props", []):
        if pr.get("floor") == fid and (not tall_only or pr.get("h", 0) >= SIGHT_FT):
            c = prop_outline(pr)
            sides = prop_sides(pr)
            n = len(c)
            out += [(*c[i], *c[(i + 1) % n]) for i in range(n) if sides[0 if n != 4 else i] == "solid"]
    return out


def prop_at(m, fid, x, y):
    for pr in reversed(m.get("props", [])):
        if pr.get("floor") == fid and _in_poly(x, y, pick_outline(pr)):
            return pr
    return None


def line_segments(m, fid, kinds=LINE_KINDS) -> list:
    """The traced lines of those kinds, as (ax, ay, bx, by) segments."""
    out = []
    for ln in m.get("lines", {}).get(fid, []):
        if ln.get("kind", "wall") in kinds:
            pts = ln["pts"]
            out += [(*pts[i], *pts[i + 1]) for i in range(len(pts) - 1)]
    return out


def nearest_line(m, fid, x, y):
    """(the traced line nearest the point, how far) or None."""
    best = None
    for ln in m.get("lines", {}).get(fid, []):
        pts = ln["pts"]
        for i in range(len(pts) - 1):
            d = _point_seg_dist(x, y, *pts[i], *pts[i + 1])
            if best is None or d < best[1]:
                best = (ln, d)
    return best


def _crosses(ax, ay, bx, by, s, eps=1e-6):
    cx, cy, dx, dy = s
    rx, ry = bx - ax, by - ay
    qx, qy = dx - cx, dy - cy
    den = rx * qy - ry * qx
    if abs(den) < 1e-12:
        return False
    t = ((cx - ax) * qy - (cy - ay) * qx) / den
    u = ((cx - ax) * ry - (cy - ay) * rx) / den
    return eps < t < 1 - eps and -eps <= u <= 1 + eps


def wall_clipped(m, a) -> bool:
    """A wall spell (Wall of Fire) cut short at the first wall, closed door
    or window between its ends: it can't be put through one. True if it
    was. Its length stays in 5-ft steps, at least 5 ft. The length it was
    put down at is kept ("full"): put through walls, it's that again."""
    if a.get("name") not in WALL_SPELLS:
        return False
    if a.get("shape") == "ring":
        a["size"] = max(5, min(RING_MAX_FT, int(a["size"])))
        return False
    if a.get("shape") != "line":
        return False
    full = a.setdefault("full", a["size"])
    a["size"] = full
    if a.get("grid", True):
        # along the grid: as long as the squares it gets through (its path's work)
        size = len(wall_path(m, a)) * 5
        if size and size < full:
            a["size"] = size
            return True
        return False
    if a.get("through"):
        return False
    (ax, ay), (bx, by) = area_points(a)
    first = 1.0
    for sg in blocking_segments(m, a.get("floor", "f0")):
        cx, cy, dx, dy = sg
        rx, ry, qx, qy = bx - ax, by - ay, dx - cx, dy - cy
        den = rx * qy - ry * qx
        if abs(den) < 1e-12:
            continue
        t = ((cx - ax) * qy - (cy - ay) * qx) / den
        u = ((cx - ax) * ry - (cy - ay) * rx) / den
        if 1e-6 < t < first and -1e-6 <= u <= 1 + 1e-6:
            first = t
    if first >= 1.0:
        return False
    size = max(5, int(first * a["size"] / 5 + 1e-6) * 5)
    if size >= a["size"]:
        return False
    a["size"] = size
    return True


def clear_line(ax, ay, bx, by, segs) -> bool:
    """Nothing in `segs` between the two points."""
    lo_x, hi_x = min(ax, bx) - 1e-9, max(ax, bx) + 1e-9
    lo_y, hi_y = min(ay, by) - 1e-9, max(ay, by) + 1e-9
    for s in segs:
        if max(s[0], s[2]) < lo_x or min(s[0], s[2]) > hi_x or max(s[1], s[3]) < lo_y or min(s[1], s[3]) > hi_y:
            continue
        if _crosses(ax, ay, bx, by, s):
            return False
    return True


# ── spell areas ─────────────────────────────────────────────────────────────

def area_from_preset(name, fid, x, y, angle=0.0) -> dict:
    p = next((p for p in AREA_PRESETS if p[0] == name), None) or ("Area", "sphere", 20, 5, "#e8590c")
    return {"id": new_id(), "floor": fid, "name": p[0], "shape": p[1], "size": p[2], "width": p[3],
            "colour": p[4], "x": x, "y": y, "angle": angle, "through": p[0] in THROUGH_WALLS,
            "opaque": p[0] in BLOCKS_SIGHT}


def area_opaque(a) -> bool:
    """Nobody sees through it (an older map's Wall of Fire, from its name)."""
    return a.get("opaque", a.get("name") in BLOCKS_SIGHT)


def area_sight_segments(m, fid) -> list:
    """What the opaque spell areas on a floor block sight with: a line's
    middle (a wall of fire), or the rim of anything else (a ring of fire)."""
    segs = []
    for a in m.get("areas", []):
        if a.get("floor") != fid or not area_opaque(a):
            continue
        if a.get("name") in WALL_SPELLS and a["shape"] in WALL_SHAPES:
            segs += [p[:4] for p in wall_path(m, a)]
        elif a["shape"] == "line":
            (ax, ay), (bx, by) = area_points(a)
            segs.append((ax, ay, bx, by))
        else:
            poly = area_outline(a)
            segs += [(*poly[i], *poly[(i + 1) % len(poly)]) for i in range(len(poly))]
    return segs


def area_points(a) -> list:
    """Where the caster puts it: both ends of a line (a wall's ends), else
    its point of origin."""
    if a["shape"] != "line":
        return [(a["x"], a["y"])]
    s = a["size"] / SQUARE_FT
    ang = math.radians(a.get("angle", 0))
    return [(a["x"], a["y"]), (a["x"] + s * math.cos(ang), a["y"] + s * math.sin(ang))]


HOT_FT = 10        # a wall of fire burns within 10 ft of the side the caster picks
_COMPASS = ("east", "south-east", "south", "south-west", "west", "north-west", "north", "north-east")


def compass(dx, dy) -> str:
    """The way (dx, dy) points on the map, as a compass point (north up)."""
    return _COMPASS[round(math.degrees(math.atan2(dy, dx)) / 45) % 8]


def hot_normal(a):
    """The way a wall spell's hot side faces: a unit (dx, dy)."""
    ang = math.radians(a.get("angle", 0))
    h = -1 if a.get("hot", 1) < 0 else 1
    return -math.sin(ang) * h, math.cos(ang) * h


def hot_side_names(a) -> tuple:
    """(the hot side's name, the other side's): compass points, or inside
    and outside for a ring."""
    if a.get("shape") == "ring":
        return ("inside", "outside") if a.get("hot", 1) >= 0 else ("outside", "inside")
    nx, ny = hot_normal(a)
    return compass(nx, ny), compass(-nx, -ny)


def _staircase(x0, y0, x1, y1, most):
    """Grid corners from (x0, y0) to (x1, y1), a square's side at a time,
    keeping as close to the straight line as the grid lets; at most `most` sides."""
    pts = [(x0, y0)]
    x, y = x0, y0
    lx, ly = x1 - x0, y1 - y0
    ln = math.hypot(lx, ly) or 1.0
    sx, sy = (1 if lx > 0 else -1), (1 if ly > 0 else -1)
    while (x, y) != (x1, y1) and len(pts) <= most:
        opts = []
        if x != x1:
            opts.append((x + sx, y))
        if y != y1:
            opts.append((x, y + sy))
        x, y = min(opts, key=lambda q: abs((q[0] - x0) * ly - (q[1] - y0) * lx) / ln)
        pts.append((x, y))
    return pts


def wall_path(m, a) -> list:
    """A wall spell's wall as pieces [(x0, y0, x1, y1, nx, ny)], each with the
    way its hot side faces. A line goes straight from end to end, or along
    the grid lines (corner to corner, stopping at a wall in its way unless
    it's put through walls); a ring goes round its middle."""
    h = -1 if a.get("hot", 1) < 0 else 1
    if a.get("shape") == "ring":
        r = a["size"] / SQUARE_FT / 2
        cx, cy = a["x"], a["y"]
        out = []
        for i in range(32):
            t0, t1 = 2 * math.pi * i / 32, 2 * math.pi * (i + 1) / 32
            x0, y0, x1, y1 = cx + r * math.cos(t0), cy + r * math.sin(t0), cx + r * math.cos(t1), cy + r * math.sin(t1)
            mx, my = (x0 + x1) / 2 - cx, (y0 + y1) / 2 - cy
            d = math.hypot(mx, my) or 1.0
            out.append((x0, y0, x1, y1, -mx / d * h, -my / d * h))      # hot 1: inside
        return out
    (ax, ay), (bx, by) = area_points(dict(a, size=a.get("full", a["size"])) if a.get("grid", True) else a)
    if not a.get("grid", True):
        ln = math.hypot(bx - ax, by - ay) or 1.0
        return [(ax, ay, bx, by, -(by - ay) / ln * h, (bx - ax) / ln * h)]
    x0, y0, x1, y1 = round(ax), round(ay), round(bx), round(by)
    pts = _staircase(x0, y0, x1, y1, int(a.get("full", a["size"]) // 5))
    segs = [] if a.get("through") else blocking_segments(m, a.get("floor", "f0"))
    out, last = [], None
    for (px, py), (qx, qy) in zip(pts, pts[1:]):
        ex, ey = qx - px, qy - py
        nx, ny = -ey * h, ex * h
        sq = (math.floor((px + qx) / 2 + nx * 0.5), math.floor((py + qy) / 2 + ny * 0.5))
        if last is not None and segs and not clear_line(last[0] + .5, last[1] + .5, sq[0] + .5, sq[1] + .5, segs):
            break                                   # (a wall in its way: it stops there)
        out.append((px, py, qx, qy, nx, ny))
        last = sq
    return out


def _along(piece, step=0.05):
    x0, y0, x1, y1, nx, ny = piece
    ln = math.hypot(x1 - x0, y1 - y0)
    n = max(1, int(ln / step))
    for i in range(n):
        t = (i + 0.5) / n
        yield x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, nx, ny


WALL_LIGHT = (10, 10)      # a wall of fire's own light (bright ft, dim ft beyond): it burns


def wall_lights(m, fid) -> list:
    """The light the walls of fire on a floor give, while lit (their "Gives
    light" switch): [(x, y, bright ft, dim ft)], every square along each,
    a little to either side (so it lights both sides; the wall blocks sight)."""
    out = []
    for a in m.get("areas", []):
        if (a.get("floor") != fid or a.get("name") not in WALL_SPELLS or a.get("shape") not in WALL_SHAPES
                or a.get("light") is False):
            continue
        for piece in wall_path(m, a):
            for px, py, nx, ny in _along(piece, 1.0):
                out.append((px + nx * 0.06, py + ny * 0.06) + WALL_LIGHT)
                out.append((px - nx * 0.06, py - ny * 0.06) + WALL_LIGHT)
    return out


def wall_squares(m, a) -> set:
    """The squares a wall spell (a foot thick) stands in: one square deep
    all along it -- along a grid line, the squares on its hot side."""
    segs = [] if a.get("through") else blocking_segments(m, a.get("floor", "f0"))
    out = set()
    for piece in wall_path(m, a):
        for px, py, nx, ny in _along(piece):
            c = (math.floor(px + 0.02 * nx), math.floor(py + 0.02 * ny))
            if c in out or not (0 <= c[0] < m["w"] and 0 <= c[1] < m["h"]):
                continue
            if not segs or clear_line(px, py, c[0] + 0.5, c[1] + 0.5, segs):
                out.add(c)
    return out


def hot_cells(m, a, wall=None) -> set:
    """A wall spell's hot side: the square beyond the wall's own on that
    side, all along it, in a clear line from it (the wall's square and that
    one are the 10 ft)."""
    if a.get("shape") not in WALL_SHAPES or a.get("name") not in WALL_SPELLS:
        return set()
    wall = area_cells(m, a) if wall is None else wall
    if not wall:
        return set()
    segs = blocking_segments(m, a.get("floor", "f0"))
    out = set()
    reach = HOT_FT // SQUARE_FT - 1            # (the wall's own square is the first 5 ft)
    for piece in wall_path(m, a):
        for px, py, nx, ny in _along(piece, 0.25):
            base = (math.floor(px + 0.02 * nx), math.floor(py + 0.02 * ny))
            if base not in wall:
                continue
            for k in range(1, reach + 1):
                c = (math.floor(px + nx * (k + 0.02)), math.floor(py + ny * (k + 0.02)))
                if c in wall or c in out or not (0 <= c[0] < m["w"] and 0 <= c[1] < m["h"]):
                    continue
                if clear_line(base[0] + .5, base[1] + .5, c[0] + .5, c[1] + .5, segs):
                    out.add(c)
    return out


def paths_to_area(m, a, x, y) -> list:
    """From (x, y) (a caster's square's middle), for each of area_points():
    (clear, feet away). Not clear: total cover in the way (a wall, a closed
    door, a window), so the caster can't put it there."""
    segs = blocking_segments(m, a.get("floor", "f0"))
    return [(clear_line(x, y, px, py, segs), int(round(math.hypot(px - x, py - y) * SQUARE_FT / 5)) * 5)
            for px, py in area_points(a)]


def caster_origin(pc, shape, angle):
    """Where an area cast from a creature starts: the middle of its space
    for a sphere or a cylinder, else the point on the edge of its space the
    area goes out from (a corner, for a cone aimed corner-ways)."""
    cx, cy = piece_centre(pc)
    if shape in ("sphere", "cylinder"):
        return cx, cy
    n = SIZE_SQUARES.get(pc.get("size", "Medium"), 1)
    ux, uy = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    t = (n / 2) / max(abs(ux), abs(uy))
    return round(cx + ux * t, 6), round(cy + uy * t, 6)


def piece_at(m, fid, x, y):
    """The piece whose space a point is in, on a floor."""
    return next((pc for pc in reversed(m["pieces"]) if pc.get("floor") == fid and
                 (math.floor(x), math.floor(y)) in piece_cells(pc)), None)


def follow_casters(m) -> bool:
    """Areas that go with their caster (Spirit Guardians) move as far as
    the caster has since they were last looked at. True if any moved."""
    moved = False
    for a in m.get("areas", []):
        if not (a.get("from") and a.get("follows")):
            continue
        pc = next((p for p in m["pieces"] if p["id"] == a["from"]), None)
        if pc is None:
            continue
        now = [pc["x"], pc["y"], pc.get("floor")]
        was = a.get("from_at")
        if was and was != now:
            a["x"] += now[0] - was[0]; a["y"] += now[1] - was[1]; a["floor"] = now[2]
            moved = True
        a["from_at"] = now
    return moved


def cube_shift(a) -> float:
    """How far a cube is slid along the face its point of origin is on, in
    squares (the origin can be anywhere on that face)."""
    if a["shape"] != "cube":
        return 0.0
    half = a["size"] / SQUARE_FT / 2
    return max(-half, min(half, a.get("shift", 0) / SQUARE_FT))


def area_outline(a) -> list:
    """The template's corners in squares (a circle is a many-sided polygon)."""
    x, y = a["x"], a["y"]
    s = a["size"] / SQUARE_FT
    ang = math.radians(a.get("angle", 0))
    ux, uy = math.cos(ang), math.sin(ang)          # along
    vx, vy = -uy, ux                               # across
    shape = a["shape"]
    if shape in ("sphere", "cylinder", "ring"):
        if shape == "ring":
            s /= 2                                  # (a ring's size is across it)
        return [(x + s * math.cos(t * math.pi / 24), y + s * math.sin(t * math.pi / 24)) for t in range(48)]
    if shape == "cone":
        return [(x, y), (x + s * ux + s / 2 * vx, y + s * uy + s / 2 * vy),
                (x + s * ux - s / 2 * vx, y + s * uy - s / 2 * vy)]
    if shape == "line":
        hw = a.get("width", 5) / SQUARE_FT / 2
        return [(x + hw * vx, y + hw * vy), (x + s * ux + hw * vx, y + s * uy + hw * vy),
                (x + s * ux - hw * vx, y + s * uy - hw * vy), (x - hw * vx, y - hw * vy)]
    # cube: the origin on one face (its middle, or slid along it), the cube out from it
    sh = cube_shift(a)
    x, y = x + sh * vx, y + sh * vy
    return [(x + s / 2 * vx, y + s / 2 * vy), (x + s * ux + s / 2 * vx, y + s * uy + s / 2 * vy),
            (x + s * ux - s / 2 * vx, y + s * uy - s / 2 * vy), (x - s / 2 * vx, y - s / 2 * vy)]


def _in_poly(px, py, poly):
    inside = False
    n = len(poly)
    j = n - 1
    for i in range(n):
        xi, yi = poly[i]; xj, yj = poly[j]
        if (yi > py) != (yj > py) and px < (xj - xi) * (py - yi) / (yj - yi + 1e-12) + xi:
            inside = not inside
        j = i
    return inside


def area_cells(m, a) -> set:
    """The squares the area touches: those whose centre is inside the
    template and in a clear line from its origin (walls, closed doors and
    windows stop it). A line's or a cube's origin is its own edge, so the
    line from the origin is taken from the nearest point of that edge."""
    if a["shape"] in WALL_SHAPES and a.get("name") in WALL_SPELLS:
        return wall_squares(m, a)
    poly = area_outline(a)
    xs = [p[0] for p in poly]; ys = [p[1] for p in poly]
    segs = blocking_segments(m, a.get("floor", "f0"))
    shape = a["shape"]
    ang = math.radians(a.get("angle", 0))
    out = set()
    for cx in range(max(0, math.floor(min(xs))), min(m["w"], math.ceil(max(xs)) + 1)):
        for cy in range(max(0, math.floor(min(ys))), min(m["h"], math.ceil(max(ys)) + 1)):
            px, py = cx + 0.5, cy + 0.5
            if shape in ("sphere", "cylinder"):
                if math.hypot(px - a["x"], py - a["y"]) > a["size"] / SQUARE_FT + 1e-9:
                    continue
            else:
                # a square at least half covered counts (a cone, narrow near
                # its point, a little less)
                hits = sum(_in_poly(cx + (i + .5) / 4, cy + (j + .5) / 4, poly) for i in range(4) for j in range(4))
                if hits < (6 if shape == "cone" else 8):
                    continue
            ox, oy = a["x"], a["y"]
            if shape == "line" and a.get("name") in WALL_SPELLS:
                # a wall is all there at once: each square is reached from
                # the wall's own middle line beside it (cut short at a wall already)
                length = a["size"] / SQUARE_FT
                ux, uy = math.cos(ang), math.sin(ang)
                along = max(0.0, min(length, (px - ox) * ux + (py - oy) * uy))
                ox, oy = ox + along * ux, oy + along * uy
            elif shape in ("line", "cube"):
                # from the point on the origin's face level with this square
                vx, vy = -math.sin(ang), math.cos(ang)
                along = (px - ox) * vx + (py - oy) * vy
                half = (a.get("width", 5) if shape == "line" else a["size"]) / SQUARE_FT / 2
                sh = cube_shift(a)
                along = max(-half + sh, min(half + sh, along))
                ox, oy = ox + along * vx - 0.01 * math.cos(ang), oy + along * vy - 0.01 * math.sin(ang)
            if a.get("through") or clear_line(ox, oy, px, py, segs):
                out.add((cx, cy))
    return out


# ── pieces ──────────────────────────────────────────────────────────────────

SLOW_GROUND = {"difficult", "water", "deep", "mud", "ice"}      # (each square costs 10 ft)


def _side(m, p, sides):
    """"party" (a character, or a creature on their side) or "foes"."""
    if p.get("pc"):
        return "party"
    return "party" if sides.get(p.get("entry")) == "ally" else "foes"


def walk_path(m, pc, dest, most=40, sides=None):
    """The shortest way for a piece to walk to dest (its top-left square
    there), round walls, closed doors, windows and cliffs, the scenery and
    shapes standing in the way, and the other side's creatures: ([(x, y),
    ...] from where it stands, feet), or None if it can't get there. A
    diagonal step is 5 ft; a square of difficult ground, water, mud or ice
    10. It passes its own side (and a creature two sizes from its own) but
    doesn't end on anyone. most: how many squares out to look. sides: {entry
    id: its kind ("monster" | "ally")} from the turn order."""
    import heapq
    fid = pc.get("floor", "f0")
    cells = m["cells"].get(fid, {})
    n = SIZE_SQUARES.get(pc.get("size", "Medium"), 1)
    start, dest = (pc["x"], pc["y"]), (int(dest[0]), int(dest[1]))
    if dest == start:
        return None

    def fits(x, y):
        return all(f"{x + i},{y + j}" in cells for i in range(n) for j in range(n))
    if not fits(*dest):
        return None
    others = {c for p in m["pieces"] if p is not pc and p.get("floor") == fid for c in piece_cells(p)}
    if any((dest[0] + i, dest[1] + j) in others for i in range(n) for j in range(n)):
        return None
    sides = sides or {}
    mine = _side(m, pc, sides)
    size = SIZES.index(pc.get("size", "Medium")) if pc.get("size", "Medium") in SIZES else 2
    # (a foe's space: in the way unless one of them is two sizes or more bigger)
    foes = {c for p in m["pieces"] if p is not pc and p.get("floor") == fid and _side(m, p, sides) != mine
            and abs((SIZES.index(p.get("size", "Medium")) if p.get("size", "Medium") in SIZES else 2) - size) < 2
            for c in piece_cells(p)}
    # (scenery and shapes stand in the way where they meet the ground: a tree at its trunk)
    stuff = [prop_outline(pr) for pr in m.get("props", []) if pr.get("floor") == fid and pr.get("h", 5) >= 1]
    blocked = set(foes)
    for poly in stuff:
        xs = [q[0] for q in poly]; ys = [q[1] for q in poly]
        for x in range(math.floor(min(xs)), math.ceil(max(xs)) + 1):
            for y in range(math.floor(min(ys)), math.ceil(max(ys)) + 1):
                if _in_poly(x + .5, y + .5, poly):
                    blocked.add((x, y))
    if any((dest[0] + i, dest[1] + j) in blocked for i in range(n) for j in range(n)):
        return None
    segs = blocking_segments(m, fid) + line_segments(m, fid, ("cliff",))
    h = n / 2

    def clear(a, b):
        return clear_line(a[0] + h, a[1] + h, b[0] + h, b[1] + h, segs)
    cost = {start: 0}
    prev = {}
    todo = [(0, start)]
    while todo:
        c, at = heapq.heappop(todo)
        if at == dest:
            break
        if c > cost.get(at, 1e9) or max(abs(at[0] - start[0]), abs(at[1] - start[1])) > most:
            continue
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                nxt = (at[0] + dx, at[1] + dy)
                if nxt == at or not fits(*nxt) or not clear(at, nxt):
                    continue
                if any((nxt[0] + i, nxt[1] + j) in blocked for i in range(n) for j in range(n)):
                    continue
                if dx and dy and not (clear(at, (nxt[0], at[1])) and clear(at, (at[0], nxt[1]))):
                    continue                    # (no squeezing past a corner)
                slow = any(cells.get(f"{nxt[0] + i},{nxt[1] + j}") in SLOW_GROUND for i in range(n) for j in range(n))
                nc = c + (10 if slow else 5) + (0.01 if dx and dy else 0)      # (straight first, at equal cost)
                if nc < cost.get(nxt, 1e9):
                    cost[nxt] = nc; prev[nxt] = at
                    heapq.heappush(todo, (nc, nxt))
    if dest not in prev:
        return None
    path = [dest]
    while path[-1] != start:
        path.append(prev[path[-1]])
    path.reverse()
    return path, int(round(cost[dest]))


def piece_cells(p) -> set:
    n = SIZE_SQUARES.get(p.get("size", "Medium"), 1)
    return {(p["x"] + i, p["y"] + j) for i in range(n) for j in range(n)}


def piece_centre(p):
    n = SIZE_SQUARES.get(p.get("size", "Medium"), 1)
    return p["x"] + n / 2, p["y"] + n / 2


def size_of_creature(creature: dict) -> str:
    s = (creature or {}).get("size", "Medium") or "Medium"
    return next((z for z in SIZES if s.startswith(z)), "Medium")


def pieces_in(m, cells, fid) -> list:
    return [p for p in m["pieces"] if p.get("floor") == fid and piece_cells(p) & cells]


def free_spot(m, fid, x, y, size="Medium"):
    """The nearest place to (x, y) where a piece of that size fits without
    covering another."""
    taken = set()
    for p in m["pieces"]:
        if p.get("floor") == fid:
            taken |= piece_cells(p)
    n = SIZE_SQUARES.get(size, 1)
    for r in range(0, max(m["w"], m["h"])):
        for dx in range(-r, r + 1):
            for dy in range(-r, r + 1):
                if max(abs(dx), abs(dy)) != r:
                    continue
                px, py = x + dx, y + dy
                if 0 <= px <= m["w"] - n and 0 <= py <= m["h"] - n:
                    cells = {(px + i, py + j) for i in range(n) for j in range(n)}
                    if not cells & taken:
                        return px, py
    return x, y


def distance_ft(ax, ay, bx, by) -> int:
    """Squares moved, diagonals counting as one (the Player's Handbook's
    grid rule), in feet."""
    return int(max(abs(bx - ax), abs(by - ay)) * SQUARE_FT)


# ── stairs ──────────────────────────────────────────────────────────────────

DIRS = ((0, -1), (1, 0), (0, 1), (-1, 0))         # the way up: north, east, south, west
DIR_NAMES = ("north", "east", "south", "west")


def new_stairs(fid, x, y, w, h, d, kind="stairs", to=None) -> dict:
    return {"id": new_id(), "floor": fid, "x": x, "y": y, "w": max(1, w), "h": max(1, h),
            "dir": d % 4, "kind": kind, "to": to}


def stairs_on(m, fid) -> list:
    """Stairs that start on this floor or arrive at it."""
    return [s for s in m["stairs"] if s.get("floor") == fid or s.get("to") == fid]


def stairs_cells(st) -> set:
    return {(x, y) for x in range(st["x"], st["x"] + st["w"]) for y in range(st["y"], st["y"] + st["h"])}


def stairs_top(st) -> set:
    """The top step: the row (or column) at the end the stairs climb towards."""
    dx, dy = DIRS[st.get("dir", 0) % 4]
    cells = stairs_cells(st)
    if dy:
        y = st["y"] if dy < 0 else st["y"] + st["h"] - 1
        return {c for c in cells if c[1] == y}
    x = st["x"] if dx < 0 else st["x"] + st["w"] - 1
    return {c for c in cells if c[0] == x}


def stairs_for(m, pc):
    """(stairs, the floor they take it to, 'up' or 'down') for a piece standing on stairs, or None."""
    cells = piece_cells(pc)
    for st in m.get("stairs", []):
        if not st.get("to") or not cells & stairs_cells(st):
            continue
        if st.get("floor") == pc.get("floor"):
            return st, st["to"], "up" if _level(m, st["to"]) > _level(m, st["floor"]) else "down"
        if st.get("to") == pc.get("floor"):
            return st, st["floor"], "up" if _level(m, st["floor"]) > _level(m, st["to"]) else "down"
    return None


def _level(m, fid) -> int:
    return next((f.get("level", 0) for f in m["floors"] if f["id"] == fid), 0)


def climbs(m, pc, was) -> tuple | None:
    """A piece moved from was (x, y) onto the top step of stairs it wasn't on:
    (the floor it's taken to, 'up' or 'down'), else None."""
    hit = stairs_for(m, pc)
    if not hit:
        return None
    st, dest, way = hit
    before = piece_cells({**pc, "x": was[0], "y": was[1]})
    top = stairs_top(st)
    if piece_cells(pc) & top and not before & top:
        return dest, way
    return None


# ── marked squares and twinkles ─────────────────────────────────────────────

def mark_style(kind):
    return next((k for k in MARKS if k[0] == kind), MARKS[-1])


def mark_cells(mk) -> list:
    return [tuple(map(int, c.split(","))) for c in mk.get("cells", [])]


def mark_at(m, fid, x, y):
    """The marked squares (the newest first) that take in a point."""
    key = f"{math.floor(x)},{math.floor(y)}"
    return next((mk for mk in reversed(m.get("marks", [])) if mk.get("floor") == fid and key in mk["cells"]), None)


def mark(m, fid, cells, kind, who, into=None) -> dict:
    """Mark squares: added to `into` (a mark being painted), else to a mark
    of the same kind, for the same eyes, that they touch, else a new one."""
    cells = {(x, y) for x, y in cells if 0 <= x < m["w"] and 0 <= y < m["h"]}
    if into is None:
        near = {(x + dx, y + dy) for x, y in cells for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
        into = next((mk for mk in m.get("marks", []) if mk.get("floor") == fid and mk.get("kind") == kind
                     and mk.get("who") == who and near & set(mark_cells(mk))), None)
    if into is None:
        into = {"id": new_id(), "floor": fid, "kind": kind, "who": who, "note": "", "cells": []}
        m.setdefault("marks", []).append(into)
    have = set(into["cells"])
    into["cells"] = into["cells"] + sorted(f"{x},{y}" for x, y in cells if f"{x},{y}" not in have)
    return into


def unmark(m, fid, cells):
    """Rub marks off squares; a mark with none left goes."""
    keys = {f"{x},{y}" for x, y in cells}
    for mk in m.get("marks", []):
        if mk.get("floor") == fid:
            mk["cells"] = [c for c in mk["cells"] if c not in keys]
    m["marks"] = [mk for mk in m.get("marks", []) if mk["cells"]]


def new_twinkle(fid, x, y, colour=None) -> dict:
    return {"id": new_id(), "floor": fid, "x": x, "y": y, "colour": colour or TWINKLE_COLOURS[0]}


# ── copying and moving ──────────────────────────────────────────────────────

def region_contents(m, fid, rect) -> dict:
    """The ground and edges inside a rectangle (x0, y0, x1, y1 in squares),
    relative to its corner."""
    x0, y0, x1, y1 = rect
    cells = {f"{x - x0},{y - y0}": t for k, t in m["cells"][fid].items()
             for x, y in [map(int, k.split(","))] if x0 <= x < x1 and y0 <= y < y1}
    edges = {}
    for k, kind in m["edges"][fid].items():
        (ax, ay), (bx, by) = edge_points(k)
        if x0 <= min(ax, bx) and max(ax, bx) <= x1 and y0 <= min(ay, by) and max(ay, by) <= y1:
            x, y, o = parse_ekey(k)
            edges[ekey(x - x0, y - y0, o)] = kind
    lines = [{**clone(ln), "pts": [[px - x0, py - y0] for px, py in ln["pts"]]}
             for ln in m.get("lines", {}).get(fid, []) if _line_in(ln, rect)]
    marks = []
    for mk in m.get("marks", []):
        inside = [(x - x0, y - y0) for x, y in mark_cells(mk) if x0 <= x < x1 and y0 <= y < y1]
        if mk.get("floor") == fid and inside:
            marks.append({**clone(mk), "cells": [f"{x},{y}" for x, y in inside]})
    lk = {f"{x - x0},{y - y0}": v for k, v in looks(m, fid).items()
          for x, y in [map(int, k.split(","))] if x0 <= x < x1 and y0 <= y < y1}
    return {"cells": cells, "edges": edges, "lines": lines, "marks": marks, "looks": lk,
            "w": x1 - x0, "h": y1 - y0}


def _line_in(ln, rect):
    x0, y0, x1, y1 = rect
    return all(x0 <= px <= x1 and y0 <= py <= y1 for px, py in ln["pts"])


def clear_region(m, fid, rect):
    x0, y0, x1, y1 = rect
    for k in list(m["cells"][fid]):
        x, y = map(int, k.split(","))
        if x0 <= x < x1 and y0 <= y < y1:
            del m["cells"][fid][k]
            looks(m, fid).pop(k, None)
    for k in list(m["edges"][fid]):
        (ax, ay), (bx, by) = edge_points(k)
        if x0 <= min(ax, bx) and max(ax, bx) <= x1 and y0 <= min(ay, by) and max(ay, by) <= y1:
            del m["edges"][fid][k]
    if fid in m.get("lines", {}):
        m["lines"][fid] = [ln for ln in m["lines"][fid] if not _line_in(ln, rect)]
    unmark(m, fid, {(x, y) for x in range(x0, x1) for y in range(y0, y1)})


def paste_region(m, fid, region, x, y):
    for k, t in region["cells"].items():
        cx, cy = map(int, k.split(","))
        if 0 <= cx + x < m["w"] and 0 <= cy + y < m["h"]:
            m["cells"][fid][f"{cx + x},{cy + y}"] = t
    for k, v in region.get("looks", {}).items():
        cx, cy = map(int, k.split(","))
        if 0 <= cx + x < m["w"] and 0 <= cy + y < m["h"]:
            looks(m, fid)[f"{cx + x},{cy + y}"] = v
    for k, kind in region["edges"].items():
        ex, ey, o = parse_ekey(k)
        m["edges"][fid][ekey(ex + x, ey + y, o)] = kind
    for ln in region.get("lines", []):
        m.setdefault("lines", {}).setdefault(fid, []).append(
            {**clone(ln), "id": new_id(), "pts": [[px + x, py + y] for px, py in ln["pts"]]})
    for mk in region.get("marks", []):
        cells = [(cx + x, cy + y) for cx, cy in mark_cells(mk)]
        cells = [f"{a},{b}" for a, b in cells if 0 <= a < m["w"] and 0 <= b < m["h"]]
        if cells:
            m.setdefault("marks", []).append({**clone(mk), "id": new_id(), "floor": fid, "cells": cells})


def clone(obj):
    return copy.deepcopy(obj)
