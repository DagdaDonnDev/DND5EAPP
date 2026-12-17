"""What the players can see on a DM screen map (no Qt).

Sight: walls and closed doors block it, as do traced walls, trees and
blocks as tall as a person;
windows, open doors and cliffs don't.
Light: each floor is in daylight ("bright"), "dim" light or "dark", and
light sources (a torch on the wall, a lantern someone carries, a Light
cantrip) add bright light out to one radius and dim light beyond it,
stopped by walls as sight is.
A character sees a square they have a clear line to if it's lit, or if
it's within their darkvision (dim light as if bright, darkness as dim
light, in shades of grey).

Darkness: a light put down with "dark" darkens instead. Magical darkness
(the Darkness spell) lets no light in, and neither darkvision nor anything
else in this file sees into or through it; a plain deep shadow is dark
(darkvision sees it grey) unless a light source lights it.

The result for a floor is {(x, y): level}, level being "bright", "dim" or
"grey" (seen in darkness by darkvision). What the party has seen stays on
the players' map, dimmed ("explored").
"""
import math

from . import dm_map as M

LEVELS = {"grey": 1, "dim": 2, "bright": 3}
AMBIENT = ("bright", "dim", "dark")
AMBIENT_NAMES = {"bright": "Day: bright light", "dim": "Dusk: dim light", "dark": "Night: darkness"}
AMBIENT_SHORT = {"bright": "Day", "dim": "Dusk", "dark": "Night"}

# (name, bright ft, dim ft beyond it), dimmest first
LIGHTS = (
    ("Glowing fungus", 0, 10), ("Dancing Lights", 0, 10), ("Lantern, hood down", 0, 5), ("Candle", 5, 5),
    ("Lamp", 15, 30), ("Torch", 20, 20), ("Campfire", 20, 20), ("Light (cantrip)", 20, 20),
    ("Continual Flame", 20, 20), ("Lantern", 30, 30), ("Bonfire", 40, 40), ("Daylight (spell)", 60, 60),
)
# (name, reach ft, "magic" or "plain")
DARKS = (("Darkness (spell)", 15, "magic"), ("Deep shadow", 10, "plain"))
DARK_NAMES = {"magic": "Magical darkness", "plain": "Deep shadow"}


def lit(o) -> bool:
    """Is a light (or darkness) on? Any of them can be put out and lit
    again: a light put down, one carried, a campfire."""
    return o.get("lit", True) is not False


def light_preset(name):
    return next((l for l in LIGHTS if l[0] == name), None)


def dark_preset(name):
    return next((d for d in DARKS if d[0] == name), None)


def floor_light(m, fid) -> str:
    f = next((f for f in m["floors"] if f["id"] == fid), {})
    return f.get("light", "bright")


def merged_segments(m, fid, kinds=("wall", "door")) -> list:
    """The edges that block, joined into long straight runs (a room's wall
    becomes one segment, not one per square), which makes the lines of
    sight quick to test."""
    runs = {}
    for k, kind in m["edges"].get(fid, {}).items():
        if kind not in kinds:
            continue
        x, y, o = M.parse_ekey(k)
        if o == "h":
            runs.setdefault(("h", y), []).append(x)
        elif o == "v":
            runs.setdefault(("v", x), []).append(y)
        elif o == "d":
            runs.setdefault(("d", x - y), []).append(x)
        else:
            runs.setdefault(("a", x + y), []).append(x)
    segs = []
    for (o, c), starts in runs.items():
        starts.sort()
        i = 0
        while i < len(starts):
            j = i
            while j + 1 < len(starts) and starts[j + 1] == starts[j] + 1:
                j += 1
            a, b = starts[i], starts[j] + 1
            if o == "h":
                segs.append((a, c, b, c))
            elif o == "v":
                segs.append((c, a, c, b))
            elif o == "d":
                segs.append((a, a - c, b, b - c))
            else:
                segs.append((a, c - a + 1, b, c - b + 1))
            i = j + 1
    if "wall" in kinds:
        # traced walls, and trees and bushes, which hide what's behind them
        segs += M.line_segments(m, fid, ("wall", "foliage")) + M.prop_segments(m, fid)
        segs += M.area_sight_segments(m, fid)       # a wall of fire, and the like
    return segs


_SAMPLES = ((0.5, 0.5), (0.15, 0.15), (0.85, 0.15), (0.15, 0.85), (0.85, 0.85))


def _sees_cell(ex, ey, cx, cy, segs, blind=None) -> bool:
    """A clear line to any of five points in the square (its middle and
    near its corners), not through walls nor through `blind` squares."""
    if blind:
        bx = [x for x, _y in blind]; by = [y for _x, y in blind]
        box = (min(bx), min(by), max(bx) + 1, max(by) + 1)
        if max(ex, cx + 1) < box[0] or min(ex, cx) > box[2] or max(ey, cy + 1) < box[1] or min(ey, cy) > box[3]:
            blind = None              # nowhere near it
    for sx, sy in _SAMPLES:
        if M.clear_line(ex, ey, cx + sx, cy + sy, segs) and not (blind and _through(ex, ey, cx + sx, cy + sy, blind)):
            return True
    return False


def light_levels(m, fid, lights, segs=None) -> dict:
    """{(x, y): "bright" | "dim"} from the light sources alone. lights:
    [(x, y, bright ft, dim ft)] in squares."""
    if segs is None:
        segs = merged_segments(m, fid)
    out = {}
    for lx, ly, bright, dim in lights:
        rb, rd = bright / M.SQUARE_FT, (bright + dim) / M.SQUARE_FT
        if rd <= 0:
            continue
        for cx in range(max(0, math.floor(lx - rd - 1)), min(m["w"], math.ceil(lx + rd + 1))):
            for cy in range(max(0, math.floor(ly - rd - 1)), min(m["h"], math.ceil(ly + rd + 1))):
                d = math.hypot(cx + 0.5 - lx, cy + 0.5 - ly)
                if d > rd + 0.35:
                    continue
                level = "bright" if d <= rb + 0.35 else "dim"
                if LEVELS[level] <= LEVELS.get(out.get((cx, cy)), 0):
                    continue
                if _sees_cell(lx, ly, cx, cy, segs):
                    out[(cx, cy)] = level
    return out


def reach_outline(x, y, r, segs, steps=120) -> list:
    """The outline of what a light (or anything spreading from a point)
    reaches out to r squares, cut short where walls stop it: [(x, y), ...]
    round the point, in order. Rays go out evenly and either side of
    every wall end, so the shadow edges are sharp."""
    if r <= 0:
        return []
    near = [sg for sg in segs
            if min(sg[0], sg[2]) <= x + r and max(sg[0], sg[2]) >= x - r
            and min(sg[1], sg[3]) <= y + r and max(sg[1], sg[3]) >= y - r]
    angles = [i * 2 * math.pi / steps for i in range(steps)]
    for sx0, sy0, sx1, sy1 in near:
        for ex, ey in ((sx0, sy0), (sx1, sy1)):
            if math.hypot(ex - x, ey - y) <= r + 1e-9:
                a = math.atan2(ey - y, ex - x)
                angles += [a - 1e-4, a + 1e-4]
    angles = sorted(a % (2 * math.pi) for a in angles)
    out = []
    for a in angles:
        dx, dy = math.cos(a), math.sin(a)
        t = r
        for cx, cy, ex, ey in near:
            qx, qy = ex - cx, ey - cy
            den = dx * qy - dy * qx
            if abs(den) < 1e-12:
                continue
            tt = ((cx - x) * qy - (cy - y) * qx) / den
            u = ((cx - x) * dy - (cy - y) * dx) / den
            if 1e-9 < tt < t and -1e-9 <= u <= 1 + 1e-9:
                t = tt
        out.append((x + dx * t, y + dy * t))
    return out


def map_lights(m, fid) -> list:
    """Every light on the floor: those placed on it, those carried, and
    the scenery that burns (a campfire)."""
    out = [(l["x"], l["y"], l.get("bright", 20), l.get("dim", 20))
           for l in m.get("lights", []) if l.get("floor") == fid and not l.get("dark") and lit(l)]
    for p in m["pieces"]:
        if p.get("floor") == fid and p.get("light") and lit(p):
            pre = light_preset(p["light"])
            if pre:
                cx, cy = M.piece_centre(p)
                out.append((cx, cy, pre[1], pre[2]))
    for pr in m.get("props", []):              # a campfire put down, while it's lit
        if pr.get("floor") == fid and pr.get("light") and lit(pr):
            pre = light_preset(pr["light"])
            if pre:
                out.append((pr["x"], pr["y"], pre[1], pre[2]))
    return out + M.wall_lights(m, fid)              # (a wall of fire burns bright)


def dark_sources(m, fid) -> list:
    """[(x, y, reach ft, "magic" | "plain")]: darkness put down, and carried
    (Darkness cast on something someone holds)."""
    out = [(l["x"], l["y"], l.get("bright", 15), l["dark"])
           for l in m.get("lights", []) if l.get("floor") == fid and l.get("dark") and lit(l)]
    for p in m["pieces"]:
        if p.get("floor") == fid and p.get("light") and lit(p):
            pre = dark_preset(p["light"])
            if pre:
                cx, cy = M.piece_centre(p)
                out.append((cx, cy, pre[1], pre[2]))
    return out


def dark_cells(m, fid, segs=None) -> dict:
    """{(x, y): "magic" | "plain"}: the squares in darkness (walls stop it
    spreading, as they stop light); magic wins where they overlap."""
    srcs = dark_sources(m, fid)
    if not srcs:
        return {}
    if segs is None:
        segs = merged_segments(m, fid)
    out = {}
    for lx, ly, reach, kind in srcs:
        r = reach / M.SQUARE_FT
        for cx in range(max(0, math.floor(lx - r - 1)), min(m["w"], math.ceil(lx + r + 1))):
            for cy in range(max(0, math.floor(ly - r - 1)), min(m["h"], math.ceil(ly + r + 1))):
                if math.hypot(cx + 0.5 - lx, cy + 0.5 - ly) > r + 0.35 or out.get((cx, cy)) == "magic":
                    continue
                if _sees_cell(lx, ly, cx, cy, segs):
                    out[(cx, cy)] = kind
    return out


def _through(ex, ey, tx, ty, cells) -> bool:
    """Whether a line of sight passes through any of the squares."""
    n = max(1, int(math.hypot(tx - ex, ty - ey) * 4))
    for i in range(1, n):
        t = i / n
        if (math.floor(ex + (tx - ex) * t), math.floor(ey + (ty - ey) * t)) in cells:
            return True
    return False


def visible(m, fid, viewers) -> dict:
    """What the viewers see on the floor. viewers: [(x, y, darkvision ft)],
    x, y their eyes (a piece's centre), in squares."""
    if not viewers:
        return {}
    segs = merged_segments(m, fid)
    ambient = floor_light(m, fid)
    dark = dark_cells(m, fid, segs)
    magic = {c for c, k in dark.items() if k == "magic"}
    lit = light_levels(m, fid, map_lights(m, fid), segs) if (ambient != "bright" or dark) else {}
    out = {}
    for ex, ey, dv in viewers:
        rdv = dv / M.SQUARE_FT
        if (math.floor(ex), math.floor(ey)) in magic:
            continue                    # in magical darkness: blind
        for cx in range(m["w"]):
            for cy in range(m["h"]):
                if (cx, cy) in magic:
                    continue
                shade = (cx, cy) in dark                 # a deep shadow: only what lights it
                light = "bright" if ambient == "bright" and not shade else max(
                    ("dim" if ambient == "dim" and not shade else ""), lit.get((cx, cy), ""),
                    key=lambda v: LEVELS.get(v, 0))
                d = math.hypot(cx + 0.5 - ex, cy + 0.5 - ey)
                level = light if light else None
                if rdv and d <= rdv + 0.35:
                    level = "bright" if light in ("bright", "dim") else "grey"
                if level is None:
                    continue
                if LEVELS[level] <= LEVELS.get(out.get((cx, cy)), 0):
                    continue
                own = int(ex) == cx and int(ey) == cy
                if own or _sees_cell(ex, ey, cx, cy, segs, magic):
                    out[(cx, cy)] = level
    return out


def known_edges(m, fid, cells) -> dict:
    """The walls, doors and windows next to squares the players know."""
    out = {}
    for k, kind in m["edges"].get(fid, {}).items():
        x, y, o = M.parse_ekey(k)
        if o == "h":
            near = ((x, y - 1), (x, y))
        elif o == "v":
            near = ((x - 1, y), (x, y))
        else:
            near = ((x, y),)
        if any(n in cells for n in near):
            out[k] = kind
    return out


# ── fog of war ──────────────────────────────────────────────────────────────
# m["fog"] = {"on": bool, "explored": {fid: ["x,y", ...]},
#             "revealed": {fid: [...]}}: what the party has seen before,
# and what the DM has shown them by hand (a map they found, a room lit up).

def fog(m) -> dict:
    f = m.setdefault("fog", {})
    f.setdefault("on", True)
    f.setdefault("explored", {}); f.setdefault("revealed", {})
    return f


def _cells(lst):
    return {tuple(map(int, k.split(","))) for k in lst}


def _keys(cells):
    return sorted(f"{x},{y}" for x, y in cells)


def explored(m, fid) -> set:
    return _cells(fog(m)["explored"].get(fid, []))


def revealed(m, fid) -> set:
    return _cells(fog(m)["revealed"].get(fid, []))


def remember(m, fid, cells):
    """The party has seen these now: they stay on the players' map."""
    f = fog(m)
    f["explored"][fid] = _keys(explored(m, fid) | set(cells))


def reveal(m, fid, cells, show=True):
    """The DM shows (or hides again) squares by hand."""
    f = fog(m)
    cells = set(cells)
    if show:
        f["revealed"][fid] = _keys(revealed(m, fid) | cells)
    else:
        f["revealed"][fid] = _keys(revealed(m, fid) - cells)
        f["explored"][fid] = _keys(explored(m, fid) - cells)


def reveal_all(m, fid):
    reveal(m, fid, {(x, y) for x in range(m["w"]) for y in range(m["h"])})


def reset_fog(m, fid):
    f = fog(m)
    f["explored"].pop(fid, None); f["revealed"].pop(fid, None)


def players_view(m, fid, viewers) -> dict:
    """What the players' map shows of a floor: {"seen": {(x, y): level}
    (what they see now), "known": set (seen before, or shown by the DM)}.
    With the fog off they know the whole floor and see all of it lit as it
    is. Remembers what they see now."""
    if not fog(m)["on"]:
        everything = {(x, y) for x in range(m["w"]) for y in range(m["h"])}
        return {"seen": {c: "bright" for c in everything}, "known": everything}
    seen = visible(m, fid, viewers)
    remember(m, fid, seen)
    return {"seen": seen, "known": explored(m, fid) | revealed(m, fid)}
