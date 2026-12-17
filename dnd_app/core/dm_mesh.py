"""The DM screen's map in 3D (no Qt): one floor of a map turned into
triangles for ui_desktop/map_3d.py to draw.

Simple low-poly forms in flat colours, as on the 2D map. One square is one
unit across (5 ft); up is y, the map's x and y run along x and z. A storey
is STOREY units (10 ft); walls stand a storey high, or LOW_WALL high when
the DM wants to see over them.

build() gives:
  solid    triangles as floats, 10 a corner: x, y, z, the normal, r, g, b, a
  glass    the same, see-through: windows, clear sides, spell areas,
           marked squares, darkness
  pieces   the party (checkers) and the creatures (chess pieces), for the
           view to place: {"id", "kind", "piece", "x", "y", "z", "scale",
           "colour", "rim", "key", "name", "hp", "sel", "turn", "down",
           "dim"}
  twinkles {"x", "y", "z", "colour"}; lights {"x", "y", "z", "colour"}
           (the DM's markers for the lights put down)
  glows    the light the sources give, for the view to light the scene
           with: {"x", "y", "z", "colour", "bright", "reach"} (squares)
  mood     the floor's own light as the view should show it (see mood())
  decor    the ready-made models (trees, rocks...) for the view to place
  picture  the floor's picture: {"file", "x", "z", "w", "y"} or None
  centre, extent  where the floor is, to aim the camera
What's lit and seen can be given (seen: {(x, y): "bright" | "dim" |
"grey"}): squares not seen are drawn dark, those only seen in darkvision
grey; with known (the players' fog), squares they've never seen aren't
drawn at all, nor anything on them.
"""
import math
from array import array

from dnd_app.core import dm_decor
from dnd_app.core import dm_map as M

STOREY = 2.0          # 10 ft
LOW_WALL = 0.6        # 3 ft
WALL_T = 0.12         # a wall's thickness
DOOR_H = 1.4          # 7 ft
SILL, LINTEL = 0.6, 1.4      # a window's
FT = 1 / M.SQUARE_FT

TERRAIN = {"floor": "#3d424b", "difficult": "#6d5a40", "water": "#2a6f9e", "deep": "#16477a",
           "mud": "#5e4a2c", "ice": "#a9d3e6", "lava": "#d9480f", "acid": "#5c940d", "pit": "#0b0c0e"}
# what dry ground looks like (M.LOOKS): its colour, and how a square splits (slabs, boards, stones)
LOOK = {"stone": "#7a7e86", "cobbles": "#6e6860", "planks": "#80573a", "dirt": "#5e4830", "grass": "#4a7a38",
        "sand": "#c2a46c", "gravel": "#827c72", "snow": "#dfe6ee", "rug": "#7a2e33"}
LOOK_SPLIT = {"stone": (2, 2), "cobbles": (3, 3), "planks": (1, 4), "dirt": (2, 2), "grass": (2, 2),
              "sand": (2, 2), "gravel": (3, 3), "snow": (1, 1), "rug": (1, 1)}
LOOK_GAP = {"stone": 0.02, "cobbles": 0.04, "planks": 0.012}
DIP = {"water": -0.12, "deep": -0.2, "mud": -0.08, "lava": -0.15, "acid": -0.12}
PIT = -1.2
BASE = "#2b2f36"
WALL = "#c3c7ce"
DOOR = "#b9783a"
GLASS = "#74c0fc"
CLIFF = "#a87a4c"
HEDGE = "#28512f"
LEAF = ("#24502c", "#2e6136")
TRUNK = "#5a3f27"
ENEMY = "#a3313a"
ENEMY_RIM = "#e03131"
ALLY = "#2f8a4a"
ALLY_RIM = "#51cf66"
SHADE = {"bright": 1.0, "dim": 0.62, "grey": 0.5}
UNSEEN = 0.22          # the DM looking through a piece's eyes: what it can't see
REMEMBERED = 0.4       # the players: what they saw before


def rgba(hex_colour, alpha=1.0, k=1.0, grey=False):
    h = hex_colour.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    if grey:
        r = g = b = 0.3 * r + 0.59 * g + 0.11 * b
    return (r * k, g * k, b * k, alpha)


def rgba_lin(hex_colour, alpha=1.0, k=1.0, grey=False):
    """rgba() for colours that should look as given under the lights (as
    the ready-made models do): the colour turned linear first."""
    r, g, b, a = rgba(hex_colour, alpha, 1.0, grey)
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in (r, g, b)]
    return (lin[0] * k, lin[1] * k, lin[2] * k, a)


class Mesh:
    """Triangles, 10 floats a corner."""

    def __init__(self):
        self.v = array("f")

    def tri(self, a, b, c, col, n=None, out=None):
        """out: a point inside the shape, for the normal to face away from."""
        ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
        vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
        cross = (uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx)
        if n is None:
            ln = math.sqrt(cross[0] ** 2 + cross[1] ** 2 + cross[2] ** 2) or 1.0
            n = (cross[0] / ln, cross[1] / ln, cross[2] / ln)
            if out is not None:
                mx, my, mz = ((a[0] + b[0] + c[0]) / 3 - out[0], (a[1] + b[1] + c[1]) / 3 - out[1],
                              (a[2] + b[2] + c[2]) / 3 - out[2])
                if n[0] * mx + n[1] * my + n[2] * mz < 0:
                    n = (-n[0], -n[1], -n[2])
        # wound anticlockwise as seen from the side the normal faces: Qt takes
        # that side as the front, and shades a back face with its normal turned round
        if cross[0] * n[0] + cross[1] * n[1] + cross[2] * n[2] < 0:
            b, c = c, b
        for p in (a, b, c):
            self.v.extend((p[0], p[1], p[2], n[0], n[1], n[2], *col))

    def quad(self, a, b, c, d, col, n=None, out=None):
        self.tri(a, b, c, col, n, out)
        self.tri(a, c, d, col, n, out)

    def poly(self, pts, col, n=None):
        """A flat, convex polygon (a fan from its first corner)."""
        for i in range(1, len(pts) - 1):
            self.tri(pts[0], pts[i], pts[i + 1], col, n)

    def box(self, x0, x1, y0, y1, z0, z1, col, top=True, bottom=False):
        self.prism([(x0, z0), (x1, z0), (x1, z1), (x0, z1)], y0, y1, col, top=top, bottom=bottom)

    def prism(self, outline, y0, y1, col, sides=None, top=True, bottom=False, top_col=None):
        """A shape outline (x, z), clockwise as seen from above on the map,
        stood up from y0 to y1. sides: a colour (or None: no side) for each
        edge."""
        n = len(outline)
        for i in range(n):
            c = col if sides is None else sides[i]
            if c is None:
                continue
            (ax, az), (bx, bz) = outline[i], outline[(i + 1) % n]
            nx, nz = bz - az, -(bx - ax)          # outward, for a clockwise outline
            ln = math.hypot(nx, nz) or 1.0
            self.quad((ax, y0, az), (ax, y1, az), (bx, y1, bz), (bx, y0, bz), c, (nx / ln, 0.0, nz / ln))
        if top:
            self.poly([(x, y1, z) for x, z in outline], top_col or col, (0.0, 1.0, 0.0))
        if bottom:
            self.poly([(x, y0, z) for x, z in reversed(outline)], col, (0.0, -1.0, 0.0))


def _slab(ax, az, bx, bz, t):
    """The outline of a wall t thick along a line, clockwise."""
    dx, dz = bx - ax, bz - az
    ln = math.hypot(dx, dz) or 1.0
    px, pz = -dz / ln * t / 2, dx / ln * t / 2
    pts = [(ax - px, az - pz), (bx - px, bz - pz), (bx + px, bz + pz), (ax + px, az + pz)]
    return pts if _clockwise(pts) else pts[::-1]


def _clockwise(pts):
    # "clockwise" as the map is seen from above (x right, z down the screen)
    s = sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1]
            for i in range(len(pts)))
    return s > 0


def _wall(mesh, ax, az, bx, bz, y0, y1, col, t=WALL_T):
    if y1 > y0:
        mesh.prism(_slab(ax, az, bx, bz, t), y0, y1, col)


def _ring(cx, cz, rx, rz, n=16, turn=0.0):
    return [(cx + rx * math.cos(turn + 2 * math.pi * i / n), cz + rz * math.sin(turn + 2 * math.pi * i / n))
            for i in range(n)]


def _cone(mesh, cx, y0, cz, r, h, col, n=8, turn=0.0):
    ring = _ring(cx, cz, r, r, n, turn)
    tip = (cx, y0 + h, cz)
    for i in range(n):
        (ax, az), (bx, bz) = ring[i], ring[(i + 1) % n]
        mesh.tri((ax, y0, az), tip, (bx, y0, bz), col, out=(cx, y0 + h * 0.25, cz))
    mesh.poly([(x, y0, z) for x, z in reversed(ring)], col, (0.0, -1.0, 0.0))


def _ellipsoid(mesh, cx, cy, cz, rx, ry, rz, col, lat=6, lon=12, upper_only=False):
    lo = 0 if not upper_only else lat // 2

    def at(i, j):
        t = math.pi * i / lat - math.pi / 2
        f = 2 * math.pi * j / lon
        return (cx + rx * math.cos(t) * math.cos(f), cy + ry * math.sin(t), cz + rz * math.cos(t) * math.sin(f))
    for i in range(lo, lat):
        for j in range(lon):
            a, b, c, d = at(i, j), at(i, j + 1), at(i + 1, j + 1), at(i + 1, j)
            o = (cx, cy, cz)
            if i == 0:
                mesh.tri(a, c, d, col, out=o)
            elif i == lat - 1:
                mesh.tri(a, b, c, col, out=o)
            else:
                mesh.quad(a, b, c, d, col, out=o)


def floor_y(m, fid):
    f = next((f for f in m["floors"] if f["id"] == fid), {"level": 0})
    return f.get("level", 0) * STOREY


# ── the parts ───────────────────────────────────────────────────────────────

def _wobble(x, z, i, j, spread):
    """A steady small change of shade for one part of a square."""
    h = (x * 73856093 ^ z * 19349663 ^ i * 83492791 ^ j * 2654435761) & 0xffff
    return 1.0 - spread + 2 * spread * h / 0xffff


def _look_top(solid, x, z, top, g, look, k):
    """A square of dry ground with a look: its slabs, boards or stones,
    each a little lighter or darker, with dark joints between."""
    nx, nz = LOOK_SPLIT.get(look, (1, 1))
    gap = LOOK_GAP.get(look, 0.0)
    col = LOOK.get(look, TERRAIN["floor"])
    spread = 0.1 if look in ("stone", "planks", "cobbles") else 0.06
    if gap:
        solid.quad((x + g, top - 0.008, z + g), (x + 1 - g, top - 0.008, z + g), (x + 1 - g, top - 0.008, z + 1 - g),
                   (x + g, top - 0.008, z + 1 - g), rgba_lin(col, k=k[0] * 0.5, grey=k[1]), (0.0, 1.0, 0.0))
    w, d = (1 - 2 * g) / nx, (1 - 2 * g) / nz
    for i in range(nx):
        for j in range(nz):
            off = 0.5 if look == "stone" and j % 2 and nx > 1 else 0.0     # slabs laid in courses
            x0 = x + g + (i + off) * w
            x1 = min(x + 1 - g, x0 + w)
            x0 = max(x + g, x0)
            z0, z1 = z + g + j * d, z + g + (j + 1) * d
            c = rgba_lin(col, k=k[0] * _wobble(x, z, i, j, spread), grey=k[1])
            solid.quad((x0 + gap, top, z0 + gap), (x1 - gap, top, z0 + gap), (x1 - gap, top, z1 - gap),
                       (x0 + gap, top, z1 - gap), c, (0.0, 1.0, 0.0))
            if off and i == 0:      # the half slab at the start of an offset course
                solid.quad((x + g + gap, top, z0 + gap), (x0 - gap, top, z0 + gap), (x0 - gap, top, z1 - gap),
                           (x + g + gap, top, z1 - gap), rgba_lin(col, k=k[0] * _wobble(x, z, 9, j, spread),
                                                              grey=k[1]), (0.0, 1.0, 0.0))


def _ground(solid, m, fid, shade):
    cells = m["cells"].get(fid, {})
    looks = m.get("looks", {}).get(fid, {})
    have = {}
    for k, t in cells.items():
        x, y = map(int, k.split(","))
        have[(x, y)] = t
    for (x, z), t in have.items():
        k = shade(x, z)
        if k is None:
            continue
        top = DIP.get(t, 0.0) if t != "pit" else PIT
        look = looks.get(f"{x},{z}") if t in M.HAS_LOOK else None
        hexc = LOOK.get(look) if look else TERRAIN.get(t, TERRAIN["floor"])
        edge = (rgba_lin if look else rgba)(hexc, k=k[0] * 0.55, grey=k[1])
        # the square's top, a hair in from its edges so the grid shows
        g = 0.025 if m.get("grid", True) else 0.0
        if look:
            _look_top(solid, x, z, top, g, look, k)
            if t == "difficult":        # rough ground: a few low lumps
                for i in range(3):
                    cx, cz = x + 0.2 + 0.3 * i, z + 0.25 + 0.5 * ((x + z + i) % 2)
                    solid.quad((cx - 0.06, top + 0.03, cz - 0.06), (cx + 0.06, top + 0.03, cz - 0.06),
                               (cx + 0.06, top + 0.03, cz + 0.06), (cx - 0.06, top + 0.03, cz + 0.06),
                               rgba_lin(hexc, k=k[0] * 0.7, grey=k[1]), (0.0, 1.0, 0.0))
        else:
            col = rgba(hexc, k=k[0], grey=k[1])
            solid.quad((x + g, top, z + g), (x + 1 - g, top, z + g), (x + 1 - g, top, z + 1 - g),
                       (x + g, top, z + 1 - g), col, (0.0, 1.0, 0.0))
        if g:
            solid.quad((x, top - 0.01, z), (x + 1, top - 0.01, z), (x + 1, top - 0.01, z + 1),
                       (x, top - 0.01, z + 1), rgba(BASE, k=k[0]), (0.0, 1.0, 0.0))
        # its sides where the ground next to it is higher, or there's none
        for dx, dz, a, b in ((0, -1, (x, z), (x + 1, z)), (1, 0, (x + 1, z), (x + 1, z + 1)),
                             (0, 1, (x + 1, z + 1), (x, z + 1)), (-1, 0, (x, z + 1), (x, z))):
            other = have.get((x + dx, z + dz))
            if other is None:
                lo, hi, n = -0.3, top, (dx, 0.0, dz)          # the edge of the ground: its slab
                if top < 0:
                    lo, hi = -0.3, 0.0
            else:
                o_top = DIP.get(other, 0.0) if other != "pit" else PIT
                if o_top <= top:
                    continue
                lo, hi, n = top, o_top, (-dx, 0.0, -dz)       # the bank of a dip, seen from inside it
                a, b = b, a
            if hi > lo:
                solid.quad((a[0], lo, a[1]), (a[0], hi, a[1]), (b[0], hi, b[1]), (b[0], lo, b[1]), edge, n)


def _edges(solid, glass, m, fid, wall_h, keep):
    for k, kind in m["edges"].get(fid, {}).items():
        (ax, az), (bx, bz) = M.edge_points(k)
        if not keep(ax, az, bx, bz):
            continue
        if kind == "wall":
            _wall(solid, ax, az, bx, bz, 0, wall_h, rgba(WALL))
        elif kind == "window":
            _wall(solid, ax, az, bx, bz, 0, min(SILL, wall_h), rgba(WALL))
            if wall_h > SILL:
                _wall(glass, ax, az, bx, bz, SILL, min(LINTEL, wall_h), rgba(GLASS, 0.35), WALL_T * 0.5)
            _wall(solid, ax, az, bx, bz, LINTEL, wall_h, rgba(WALL))
        else:
            # a door: its frame, the lintel over it, and the door shut or
            # standing open (swung in from one end)
            dh = min(DOOR_H, wall_h)
            _wall(solid, ax, az, bx, bz, DOOR_H, wall_h, rgba(WALL))
            for px, pz in ((ax, az), (bx, bz)):
                ux, uz = (bx - ax), (bz - az)
                ln = math.hypot(ux, uz) or 1.0
                ux, uz = ux / ln * 0.06, uz / ln * 0.06
                sx, sz = (px + ux, pz + uz) if (px, pz) == (ax, az) else (px - ux, pz - uz)
                _wall(solid, px, pz, sx, sz, 0, dh, rgba(WALL), WALL_T * 1.3)
            if kind == "door":
                _wall(solid, ax, az, bx, bz, 0, dh * 0.98, rgba(DOOR), WALL_T * 0.6)
            else:
                ux, uz = bx - ax, bz - az
                _wall(solid, ax, az, ax - uz * 0.9, az + ux * 0.9, 0, dh * 0.98, rgba(DOOR), WALL_T * 0.6)


def _lines(solid, m, fid, wall_h, keep=None):
    for ln in m.get("lines", {}).get(fid, []):
        if keep is not None and not any(keep(ax, az, bx, bz) for (ax, az), (bx, bz) in zip(ln["pts"], ln["pts"][1:] or ln["pts"])):
            continue
        pts = ln["pts"] + ([ln["pts"][0]] if ln.get("closed") else [])
        kind = ln.get("kind", "wall")
        if ln.get("tree"):
            xs = [p[0] for p in ln["pts"]]; zs = [p[1] for p in ln["pts"]]
            cx, cz = (min(xs) + max(xs)) / 2, (min(zs) + max(zs)) / 2
            r = max(max(xs) - min(xs), max(zs) - min(zs)) / 2
            _tree(solid, cx, cz, r)
            continue
        for (ax, az), (bx, bz) in zip(pts, pts[1:]):
            if kind == "wall":
                _wall(solid, ax, az, bx, bz, 0, wall_h, rgba(WALL), WALL_T * 1.5)
            elif kind == "cliff":
                _wall(solid, ax, az, bx, bz, 0, 0.5, rgba(CLIFF), 0.3)
            else:
                _wall(solid, ax, az, bx, bz, 0, 1.2, rgba(HEDGE), 0.45)


def _tree(solid, cx, cz, r):
    """A low-poly tree r squares across its crown (a bush when small)."""
    if r <= 0.6:
        _ellipsoid(solid, cx, r * 0.7, cz, r, r * 0.8, r, rgba(LEAF[1]), 4, 7)
        return
    trunk = max(0.08, r * 0.14)
    solid.prism(_ring(cx, cz, trunk, trunk, 6)[::-1] if not _clockwise(_ring(cx, cz, trunk, trunk, 6))
                else _ring(cx, cz, trunk, trunk, 6), 0, r * 1.2, rgba(TRUNK))
    _cone(solid, cx, r * 0.8, cz, r, r * 1.6, rgba(LEAF[0]), 7)
    _cone(solid, cx, r * 1.55, cz, r * 0.72, r * 1.35, rgba(LEAF[1]), 7, 0.4)


def _decor(m, fid, sel, known=None, seen=None) -> list:
    """The ready-made models on a floor, for the view to place: {"id",
    "key", "x", "z", "yaw", "scale" (feet to squares), "sel", "dim" (out
    of sight of the eyes looking)}."""
    out = []
    for pr in m.get("props", []):
        if pr.get("floor") != fid or not M.is_model(pr):
            continue
        if known is not None and (math.floor(pr["x"]), math.floor(pr["y"])) not in known:
            continue
        out.append({"id": pr["id"], "key": dm_decor.mesh_id(pr["model"], pr.get("tint")), "x": pr["x"], "z": pr["y"],
                    "yaw": -pr.get("angle", 0), "scale": pr.get("scale", 1.0) * FT,
                    "sel": ("prop", pr["id"]) in sel,
                    "dim": seen is not None and known is None
                    and (math.floor(pr["x"]), math.floor(pr["y"])) not in seen})
    return out


def _props(solid, glass, m, fid, known=None):
    for pr in m.get("props", []):
        if pr.get("floor") != fid or (known is not None and (math.floor(pr["x"]), math.floor(pr["y"])) not in known):
            continue
        shape = M.prop_shape(pr)
        if shape == "model":
            continue                    # (the view places those: see _decor)
        h = pr.get("h", 5) * FT
        col = rgba(pr.get("colour") or M.PROP_COLOURS[0])
        see = rgba(pr.get("colour") or M.PROP_COLOURS[0], 0.3)
        sides = M.prop_sides(pr)
        top = M.prop_top(pr)

        def face(state):
            return col if state == "solid" else see if state == "clear" else None
        if shape == "sphere":
            mesh = solid if sides[0] != "clear" else glass
            if sides[0] != "open":
                _ellipsoid(mesh, pr["x"], h / 2, pr["y"], pr["w"] * FT / 2, h / 2, pr["d"] * FT / 2,
                           col if sides[0] == "solid" else see)
            continue
        if shape in ("cone", "pyramid"):
            state = sides[0]
            if state == "open":
                continue
            mesh = solid if state == "solid" else glass
            c = col if state == "solid" else see
            if shape == "cone":
                _cone(mesh, pr["x"], 0, pr["y"], pr["w"] * FT / 2, h, c, M.ROUND_SIDES)
            else:
                cs = M.prop_corners(pr)
                tip = (pr["x"], h, pr["y"])
                for i in range(4):
                    (ax, az), (bx, bz) = cs[i], cs[(i + 1) % 4]
                    mesh.tri((ax, 0, az), tip, (bx, 0, bz), c, out=(pr["x"], h * 0.25, pr["y"]))
            continue
        outline = M.prop_outline(pr)
        if not _clockwise(outline):
            outline = outline[::-1]
            sides = sides[::-1] if len(outline) == 4 else sides
        n = len(outline)
        states = [sides[0 if n != 4 else i] for i in range(n)]
        if all(s == "open" for s in states) and top != "open":
            # a table: a top on four legs
            t = min(0.12, h * 0.15)
            solid.prism(outline, h - t, h, col) if top == "solid" else glass.prism(outline, h - t, h, see)
            if shape == "box":
                legs = outline
            else:
                legs = [outline[0], outline[n // 4], outline[n // 2], outline[3 * n // 4]]
            for lx, lz in legs:
                ix, iz = lx + (pr["x"] - lx) * 0.12, lz + (pr["y"] - lz) * 0.12
                solid.box(ix - 0.05, ix + 0.05, 0, h - t, iz - 0.05, iz + 0.05, col)
            continue
        solid.prism(outline, 0, h, col, sides=[face(s) if s == "solid" else None for s in states],
                    top=top == "solid")
        if any(s == "clear" for s in states) or top == "clear":
            glass.prism(outline, 0, h, see, sides=[see if s == "clear" else None for s in states],
                        top=top == "clear")


def _stairs(solid, m, fid, base, known=None):
    levels = {f["id"]: f.get("level", 0) * STOREY for f in m["floors"]}
    for st in M.stairs_on(m, fid):
        if known is not None and not any((st["x"] + i, st["y"] + j) in known
                                         for i in range(st["w"]) for j in range(st["h"])):
            continue
        here = levels.get(st.get("floor"), 0)
        there = levels.get(st.get("to"), here + STOREY)
        lo, hi = sorted((here - base, there - base))
        if hi - lo < 0.01:
            hi = lo + STOREY
        dx, dz = M.DIRS[st.get("dir", 0)]
        x0, z0, w, d = st["x"], st["y"], st["w"], st["h"]
        length = w if dx else d
        col = rgba("#8e949e")
        if st.get("kind", "stairs") == "slope":
            # a wedge, low at the bottom end
            def at(t):     # 0 at the bottom, 1 at the top, along the way up
                return t if (dx > 0 or dz > 0) else 1 - t
            corners = [(x0, z0), (x0 + w, z0), (x0 + w, z0 + d), (x0, z0 + d)]
            ys = []
            for cx, cz in corners:
                f = ((cx - x0) / w if dx else (cz - z0) / d)
                ys.append(lo + (hi - lo) * at(f))
            top = [(cx, y, cz) for (cx, cz), y in zip(corners, ys)]
            solid.quad(*top, rgba("#7c828c"))
            for i in range(4):
                (ax, ay, az), (bx, by, bz) = top[i], top[(i + 1) % 4]
                if max(ay, by) - lo > 0.01:
                    solid.quad((ax, lo, az), (ax, ay, az), (bx, by, bz), (bx, lo, bz), rgba("#5c626b"))
            continue
        n = max(3, round(length * 3))
        for i in range(n):
            f0, f1 = i / n, (i + 1) / n
            y1 = lo + (hi - lo) * (i + 1) / n
            if dx:
                a, b = (x0 + w * f0, x0 + w * f1) if dx > 0 else (x0 + w * (1 - f1), x0 + w * (1 - f0))
                solid.box(a, b, lo, y1, z0, z0 + d, col if i % 2 else rgba("#a5abb4"))
            else:
                a, b = (z0 + d * f0, z0 + d * f1) if dz > 0 else (z0 + d * (1 - f1), z0 + d * (1 - f0))
                solid.box(x0, x0 + w, lo, y1, a, b, col if i % 2 else rgba("#a5abb4"))


def _area_volume(glass, a, cells_y=0.0):
    # (one nobody sees through, a wall of fire, looks it)
    col = rgba(a.get("colour") or "#e8590c", 0.5 if M.area_opaque(a) else 0.22)
    s = a["size"] * FT
    shape = a["shape"]
    ang = math.radians(a.get("angle", 0))
    if shape == "sphere":
        _ellipsoid(glass, a["x"], 0, a["y"], s, s, s, col, 8, 20, upper_only=True)
    elif shape == "cylinder":
        ring = _ring(a["x"], a["y"], s, s, 24)
        glass.prism(ring if _clockwise(ring) else ring[::-1], 0, max(2.0, min(s, 8.0)), col)
    elif shape == "cone":
        # its point at the origin, eye high, opening along its aim
        ux, uz = math.cos(ang), math.sin(ang)
        vx, vz = -uz, ux
        tip = (a["x"], 1.0, a["y"])
        k = 14
        ring = []
        for i in range(k):
            t = 2 * math.pi * i / k
            ring.append((a["x"] + s * ux + s / 2 * math.cos(t) * vx, 1.0 + s / 2 * math.sin(t),
                         a["y"] + s * uz + s / 2 * math.cos(t) * vz))
        mid = (a["x"] + s * ux / 2, 1.0, a["y"] + s * uz / 2)
        for i in range(k):
            glass.tri(tip, ring[i], ring[(i + 1) % k], col, out=mid)
        cx, cy, cz = a["x"] + s * ux, 1.0, a["y"] + s * uz
        for i in range(k):
            glass.tri((cx, cy, cz), ring[(i + 1) % k], ring[i], col, out=mid)
    else:
        outline = M.area_outline(a)
        if not _clockwise(outline):
            outline = outline[::-1]
        height = s if shape == "cube" else (4.0 if "wall" in a.get("name", "").lower() else 1.0)
        glass.prism(outline, 0, height, col, bottom=False)


def _wall_volume(glass, m, a):
    """A wall of fire: a sheet a foot thick and 20 ft high along its path."""
    col = rgba(a.get("colour") or "#e8590c", 0.5 if M.area_opaque(a) else 0.22)
    t = 0.5 * FT                                    # (half a foot each side)
    height = 20 * FT
    for x0, y0, x1, y1, _nx, _ny in M.wall_path(m, a):
        ln = math.hypot(x1 - x0, y1 - y0) or 1.0
        vx, vy = -(y1 - y0) / ln * t, (x1 - x0) / ln * t
        rect = [(x0 + vx, y0 + vy), (x1 + vx, y1 + vy), (x1 - vx, y1 - vy), (x0 - vx, y0 - vy)]
        glass.prism(rect if _clockwise(rect) else rect[::-1], 0, height, col, bottom=False)


def _tiles(glass, cells, colour, alpha, y=0.03):
    col = rgba(colour, alpha)
    for x, z in cells:
        glass.quad((x, y, z), (x + 1, y, z), (x + 1, y, z + 1), (x, y, z + 1), col, (0.0, 1.0, 0.0))


# ── the whole floor ─────────────────────────────────────────────────────────

# a light's colour by what it is: flames warm, magic white, fungus green
FLAME = "#ffb066"
LIGHT_COLOURS = {"Glowing fungus": "#8ce99a", "Dancing Lights": "#ffe8a3", "Light (cantrip)": "#f1f3ff",
                 "Continual Flame": "#fff4e0", "Daylight (spell)": "#f8f9ff", "Candle": "#ffc078"}
MAX_GLOWS = 12          # Quick 3D lights a model with 15 at most; two are the sun and its fill
# (sun brightness, sun colour, ambient (r, g, b), fill brightness)
MOODS = {"bright": (0.85, "#ffffff", (0.28, 0.29, 0.33), 0.3),
         "dim": (0.38, "#c5cdf0", (0.15, 0.16, 0.21), 0.12),
         "dark": (0.15, "#8fa3d6", (0.08, 0.09, 0.12), 0.05),          # the DM: dark, still seen
         "dark_dv": (0.24, "#9aa6d8", (0.12, 0.13, 0.18), 0.08),       # seen in darkvision: grey and cool
         "dark_eyes": (0.0, "#000000", (0.012, 0.012, 0.016), 0.0)}    # nobody can see in it


def mood(ambient, darkvision=None) -> dict:
    """How the floor's own light ("bright", "dim", "dark") is shown: the
    DM (darkvision None) still sees a dark floor, dimly; eyes that see in
    the dark see it cool and dim, others see only what's lit."""
    key = ambient if ambient in ("bright", "dim") else (
        "dark" if darkvision is None else "dark_dv" if darkvision > 0 else "dark_eyes")
    sun, colour, amb, fill = MOODS[key]
    # a torch hardly shows in daylight; at night it's all there is
    glow = {"bright": 0.45, "dim": 0.9}.get(ambient, 1.25)
    return {"light": ambient, "sun": sun, "sun_colour": colour, "ambient": amb, "fill": fill, "glow": glow}


def glows(m, fid) -> list:
    """The light the sources on a floor give: those put down and those
    carried, the biggest first (only MAX_GLOWS are lit)."""
    from dnd_app.core import dm_vision as V
    out = []
    for lt in m.get("lights", []):
        if lt.get("floor") == fid and not lt.get("dark") and V.lit(lt):
            out.append((lt["x"], lt["y"], 1.0, lt.get("name", ""), lt.get("bright", 20), lt.get("dim", 20)))
    for p in m["pieces"]:
        if p.get("floor") == fid and p.get("light") and V.lit(p):
            pre = V.light_preset(p["light"])
            if pre:
                cx, cy = M.piece_centre(p)
                out.append((cx, cy, 0.9, pre[0], pre[1], pre[2]))
    for pr in m.get("props", []):
        if pr.get("floor") == fid and pr.get("light") and V.lit(pr):
            pre = V.light_preset(pr["light"])
            if pre:
                out.append((pr["x"], pr["y"], 0.6, pre[0], pre[1], pre[2]))
    res = []
    for x, z, y, name, bright, dim in out:
        reach = (bright + dim) * FT
        if reach <= 0:
            continue
        res.append({"x": x, "y": y, "z": z, "colour": LIGHT_COLOURS.get(name, FLAME),
                    "bright": max(bright * FT, reach * 0.35), "reach": reach})
    res.sort(key=lambda g: -g["reach"])
    return res[:MAX_GLOWS]


def build(m, fid, *, area_cells=None, seen=None, known=None, shown=None, low_walls=False, dm=True,
          sel=frozenset(), turn=None, record=None, entry=None, stats=None, darkness=None, darkvision=None):
    """The floor in 3D. area_cells(a) gives a spell area's squares; seen /
    known what's lit and seen (see the top); shown the pieces the players
    may see (None: all); record(pc) -> (hp record, max, name), entry(id),
    stats(key) as the 2D map has them; darkness {(x, y): "magic" |
    "plain"}; darkvision the most the eyes looking have, in ft (None: the
    DM's own view, which sees a dark floor dimly)."""
    solid, glass = Mesh(), Mesh()
    wall_h = LOW_WALL if low_walls else STOREY
    base = floor_y(m, fid)

    def shade(x, z):
        """(brightness, grey) for a square, or None: not drawn."""
        if seen is None:
            return (1.0, False)
        lvl = seen.get((x, z))
        if lvl is not None:
            return (SHADE.get(lvl, 1.0), lvl == "grey")
        if known is not None:
            return (REMEMBERED, True) if (x, z) in known else None
        return (UNSEEN, False)

    def keep(ax, az, bx, bz):
        """A wall shows if a square either side of it does."""
        if known is None:
            return True
        mx, mz = (ax + bx) / 2, (az + bz) / 2
        for dx, dz in ((-0.3, -0.3), (0.3, 0.3), (0.3, -0.3), (-0.3, 0.3)):
            if (math.floor(mx + dx), math.floor(mz + dz)) in known:
                return True
        return False

    _ground(solid, m, fid, shade)
    _edges(solid, glass, m, fid, wall_h, keep)
    _lines(solid, m, fid, wall_h, keep if known is not None else None)
    _props(solid, glass, m, fid, known)
    _stairs(solid, m, fid, base, known)
    for a in m.get("areas", []):
        if a.get("floor") != fid or (not dm and a.get("hidden")):
            continue
        cells = area_cells(a) if area_cells else set()
        if known is not None:
            cells = {c for c in cells if c in known}
            if not cells:
                continue                    # (all of it where they've never been)
        _tiles(glass, cells, a.get("colour") or "#e8590c", 0.35, 0.02)
        hot = M.hot_cells(m, a, area_cells(a) if area_cells else None)    # (a wall of fire's hot side)
        if known is not None:
            hot = {c for c in hot if c in known}
        _tiles(glass, hot, a.get("colour") or "#e8590c", 0.16, 0.02)
        if a.get("name") in M.WALL_SPELLS and a["shape"] in M.WALL_SHAPES:
            _wall_volume(glass, m, a)
        else:
            _area_volume(glass, a)
    for mk in m.get("marks", []):
        if mk.get("floor") != fid or (not dm and mk.get("who") != "all"):
            continue
        _tiles(glass, M.mark_cells(mk), M.mark_style(mk.get("kind"))[2], 0.45, 0.035)
    if darkness:
        _tiles(glass, [c for c, k in darkness.items() if k == "magic"], "#000000", 0.8, 0.05)
    for lt in m.get("lights", []):
        if known is not None and (math.floor(lt["x"]), math.floor(lt["y"])) not in known:
            continue
        if lt.get("floor") == fid and lt.get("dark") == "magic" and lt.get("lit", True) is not False:
            r = lt.get("bright", 15) * FT
            _ellipsoid(glass, lt["x"], 0, lt["y"], r, r, r, (0.02, 0.02, 0.03, 0.7), 8, 20, upper_only=True)

    pieces = []
    for pc in m["pieces"]:
        if pc.get("floor") != fid or (shown is not None and pc["id"] not in shown):
            continue
        cx, cz = M.piece_centre(pc)
        rec, mx, name = record(pc) if record else (None, 0, "")
        down = rec is not None and rec.get("hp", 1) <= 0
        is_turn = turn is not None and ((pc.get("entry") and turn == ("entry", pc["entry"]))
                                         or (pc.get("pc") and turn == ("pc", pc["pc"])))
        hp = f"{rec.get('hp', mx)}/{mx}" if dm and rec is not None and mx else ""
        item = {"id": pc["id"], "x": cx, "y": 0.0, "z": cz, "name": name, "hp": hp, "down": down,
                "sel": ("piece", pc["id"]) in sel, "turn": bool(is_turn),
                "scale": M.SIZE_DRAW.get(pc.get("size", "Medium"), 0.9),
                "dim": seen is not None and known is None and not (M.piece_cells(pc) & set(seen))}
        if pc.get("pc"):
            from dnd_app.data.class_colors import class_color
            st = (stats(pc["pc"]) if stats else None) or {}
            item.update(kind="checker", piece="", key=pc["pc"],
                        colour=class_color(st.get("first_class", "")) or "#868e96", rim="#e9ecef")
        else:
            e = (entry(pc.get("entry")) if entry else None) or {}
            ally = e.get("kind") == "ally"
            item.update(kind="chess", piece=e.get("piece", "pawn"), key="",
                        colour=ALLY if ally else ENEMY, rim=ALLY_RIM if ally else ENEMY_RIM)
        pieces.append(item)
    # (a twinkle shows even in the fog: that's what it's for)
    twinkles = [{"x": tw["x"], "y": 0.8, "z": tw["y"], "colour": tw.get("colour") or M.TWINKLE_COLOURS[0]}
                for tw in m.get("twinkles", []) if tw.get("floor") == fid]
    lights = [{"x": lt["x"], "y": 1.0, "z": lt["y"],
               "colour": LIGHT_COLOURS.get(lt.get("name", ""), FLAME) if lt.get("lit", True) is not False else "#2a2a2a"}
              for lt in m.get("lights", []) if dm and lt.get("floor") == fid and not lt.get("dark")]
    for a in m.get("areas", []):           # a wall of fire: a glow at its middle
        if (dm and a.get("floor") == fid and a.get("name") in M.WALL_SPELLS and a.get("shape") in M.WALL_SHAPES
                and a.get("light") is not False):
            pts = [(p[0] + p[2]) / 2 for p in M.wall_path(m, a)], [(p[1] + p[3]) / 2 for p in M.wall_path(m, a)]
            if pts[0]:
                lights.append({"x": sum(pts[0]) / len(pts[0]), "y": 1.0, "z": sum(pts[1]) / len(pts[1]), "colour": FLAME})
    img = next((f.get("image") for f in m["floors"] if f["id"] == fid), None)
    centre, extent = (m["w"] / 2, 0.0, m["h"] / 2), max(m["w"], m["h"])
    # the camera frames what's there: what the players have seen, or for the
    # DM the ground built on this floor (not the empty rest of the grid)
    # (a floor made over a picture: the whole picture is the map)
    frame = known if known else ({tuple(map(int, k.split(","))) for k in m["cells"].get(fid, {})}
                                 if known is None and not img else None)
    if frame:
        xs = [c[0] for c in frame]
        zs = [c[1] for c in frame]
        x0, x1, z0, z1 = min(xs), max(xs) + 1, min(zs), max(zs) + 1
        centre, extent = ((x0 + x1) / 2, 0.0, (z0 + z1) / 2), max(x1 - x0, z1 - z0, 8)
    # the table under it: just below the ground's slab, or the bottom of its deepest pit
    low = min([PIT if t == "pit" else DIP.get(t, 0.0) for t in m["cells"].get(fid, {}).values()] + [0.0])
    ground_y = min(-0.3, low) - 0.01
    from dnd_app.core import dm_vision as V
    return {"solid": solid.v, "glass": glass.v, "pieces": pieces, "twinkles": twinkles, "lights": lights,
            "glows": glows(m, fid), "mood": mood(V.floor_light(m, fid), darkvision),
            "decor": _decor(m, fid, sel, known, seen),
            "picture": img, "centre": centre, "extent": extent, "ground_y": ground_y}


def bounds(v):
    """(min, max) corners of a mesh's floats."""
    if not v:
        return (0, 0, 0), (1, 1, 1)
    xs, ys, zs = v[0::10], v[1::10], v[2::10]
    return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))
