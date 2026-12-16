"""Icon artwork shared by the desktop and Android UIs -- plain data, no Qt.

ICON_PATHS maps an icon name to SVG path data on a 24x24 grid, drawn as
round-capped, round-joined strokes of width STROKE in a single colour
(each UI uses its theme's accent: IND2 on desktop, Theme.indigo2 on
Android). ICON_FILLS holds the solid parts of an icon (paw pads, the "i"
dot, a bolt...), filled exactly as drawn (no edge stroke) in that same
colour. Only absolute M/L/Q/C/Z commands are used, so desktop's small
parser (icons.py) and Qt Quick's Canvas (`ctx.path = ...`, see
ui_android/qml/imports/Mimic/MIcon.qml) both read the same strings.
These replace the emoji the UIs used to show.

CHEESE_PIXELS / CHEESE_PALETTE are the pixel-art cheese wedge for the
"type cheese" easter egg: one character per pixel, "." transparent.
"""
import math
import re

STROKE = 1.9


def _n(v):
    return f"{v:.2f}".rstrip("0").rstrip(".")


def _pt(x, y):
    return f"{_n(x)} {_n(y)}"


def line(x1, y1, x2, y2):
    return f"M {_pt(x1, y1)} L {_pt(x2, y2)}"


def poly(*pts, closed=True):
    s = f"M {_pt(*pts[0])} " + " ".join(f"L {_pt(*p)}" for p in pts[1:])
    return s + (" Z" if closed else "")


def arc(cx, cy, rx, ry, a0, a1, move=True):
    """Elliptical arc from angle a0 to a1 (degrees, screen coordinates:
    0 = right, 90 = down) as cubic segments of at most 90 degrees."""
    n = max(1, math.ceil(abs(a1 - a0) / 90))
    step = math.radians(a1 - a0) / n
    k = 4 / 3 * math.tan(step / 4)
    t = math.radians(a0)
    out = [f"M {_pt(cx + rx * math.cos(t), cy + ry * math.sin(t))}"] if move else []
    for _ in range(n):
        t2 = t + step
        c1 = (cx + rx * (math.cos(t) - k * math.sin(t)), cy + ry * (math.sin(t) + k * math.cos(t)))
        c2 = (cx + rx * (math.cos(t2) + k * math.sin(t2)), cy + ry * (math.sin(t2) - k * math.cos(t2)))
        out.append(f"C {_pt(*c1)} {_pt(*c2)} {_pt(cx + rx * math.cos(t2), cy + ry * math.sin(t2))}")
        t = t2
    return " ".join(out)


def ellipse(cx, cy, rx, ry):
    return arc(cx, cy, rx, ry, 0, 360) + " Z"


def circle(cx, cy, r):
    return ellipse(cx, cy, r, r)


def hole(cx, cy, r):
    """A circle wound the other way: inside a filled shape it cuts a hole
    (both renderers fill non-zero), e.g. bubbles in a potion."""
    return arc(cx, cy, r, r, 360, 0) + " Z"


def rrect(x, y, w, h, r):
    return (f"M {_pt(x + r, y)} L {_pt(x + w - r, y)} Q {_pt(x + w, y)} {_pt(x + w, y + r)} "
            f"L {_pt(x + w, y + h - r)} Q {_pt(x + w, y + h)} {_pt(x + w - r, y + h)} "
            f"L {_pt(x + r, y + h)} Q {_pt(x, y + h)} {_pt(x, y + h - r)} "
            f"L {_pt(x, y + r)} Q {_pt(x, y)} {_pt(x + r, y)} Z")


def sparkle(cx, cy, rx, ry):
    """Four-point star with concave sides."""
    return (f"M {_pt(cx, cy - ry)} Q {_pt(cx, cy)} {_pt(cx + rx, cy)} Q {_pt(cx, cy)} {_pt(cx, cy + ry)} "
            f"Q {_pt(cx, cy)} {_pt(cx - rx, cy)} Q {_pt(cx, cy)} {_pt(cx, cy - ry)} Z")


def star(cx, cy, r_out, r_in, points=5):
    pts = []
    for i in range(points * 2):
        r = r_out if i % 2 == 0 else r_in
        a = math.radians(-90 + i * 180 / points)
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return poly(*pts)


def _cog(cx, cy, r_out, r_in, teeth=8):
    pts = []
    for i in range(teeth):
        a = 360 / teeth * i
        for da, r in ((-16, r_in), (-9, r_out), (9, r_out), (16, r_in)):
            t = math.radians(a + da)
            pts.append((cx + r * math.cos(t), cy + r * math.sin(t)))
    return poly(*pts)


def _arrowhead(cx, cy, r, a, size=2.6, clockwise=True):
    """Chevron at the end of an arc of radius r at angle a (degrees)."""
    t = math.radians(a)
    px, py = cx + r * math.cos(t), cy + r * math.sin(t)
    # direction of travel along the arc
    dx, dy = (-math.sin(t), math.cos(t)) if clockwise else (math.sin(t), -math.cos(t))
    bx, by = px - dx * size, py - dy * size          # back along the arc
    nx, ny = -dy, dx                                   # normal
    return poly((bx + nx * size * 0.8, by + ny * size * 0.8), (px, py),
                (bx - nx * size * 0.8, by - ny * size * 0.8), closed=False)


def _tip(x, y, dx, dy, size=3.0, spread=40):
    """Open arrowhead at (x, y) pointing along (dx, dy)."""
    a = math.atan2(dy, dx)
    pts = []
    for s_ in (spread, -spread):
        t = a + math.pi - math.radians(s_)
        pts.append((x + size * math.cos(t), y + size * math.sin(t)))
    return poly(pts[0], (x, y), pts[1], closed=False)


def _capsule(x0, y0, x1, y1, w):
    """Solid bar from (x0, y0) to (x1, y1), half-width w, with round ends
    (for ICON_FILLS -- a handle thicker than the line stroke)."""
    ang = math.degrees(math.atan2(y1 - y0, x1 - x0))
    nx, ny = -math.sin(math.radians(ang)), math.cos(math.radians(ang))
    a_n = ang + 90
    return (f"M {_pt(x0 + nx * w, y0 + ny * w)} L {_pt(x1 + nx * w, y1 + ny * w)} "
            + arc(x1, y1, w, w, a_n, a_n - 180, move=False)
            + f" L {_pt(x0 - nx * w, y0 - ny * w)} "
            + arc(x0, y0, w, w, a_n - 180, a_n - 360, move=False) + " Z")


def _hex_pts(cx, cy, radii):
    return [(cx + r * math.cos(math.radians(-90 + 60 * i)), cy + r * math.sin(math.radians(-90 + 60 * i)))
            for i, r in enumerate(radii)]


def _wrench(cx, cy, r, handle_angle, hx, hy):
    """Open-ended wrench: a ring head with a U-slot facing away from the
    handle, and a handle running to (hx, hy)."""
    slot = handle_angle + 180            # slot points away from the handle
    half, depth = 28, r * 0.42
    a0, a1 = slot + half, slot - half + 360
    pt = lambda ang, rad: (cx + rad * math.cos(math.radians(ang)), cy + rad * math.sin(math.radians(ang)))
    head = arc(cx, cy, r, r, a0, a1)
    inner_a, inner_b = pt(slot - half, depth), pt(slot + half, depth)
    head += f" L {_pt(*inner_a)} L {_pt(*inner_b)} Z"
    return _join(head, line(*pt(handle_angle, r), hx, hy))


def rot_ellipse(cx, cy, rx, ry, angle, n=28):
    a = math.radians(angle)
    pts = []
    for i in range(n):
        t = 2 * math.pi * i / n
        x, y = rx * math.cos(t), ry * math.sin(t)
        pts.append((cx + x * math.cos(a) - y * math.sin(a), cy + x * math.sin(a) + y * math.cos(a)))
    return poly(*pts)


def dashed_arc(cx, cy, rx, ry, a0, a1, dash=26, gap=16):
    out, a = [], a0
    while a < a1:
        out.append(arc(cx, cy, rx, ry, a, min(a + dash, a1)))
        a += dash + gap
    return " ".join(out)


def spiral(cx, cy, r, turns=1.75, start=-90, n=40):
    """Open spiral winding outward from the centre to radius r."""
    pts = []
    for i in range(n + 1):
        f = i / n
        t = math.radians(start + 360 * turns * f)
        pts.append((cx + r * f * math.cos(t), cy + r * f * math.sin(t)))
    return poly(*pts, closed=False)


def capsule(cx, cy, length, width, angle, n=10):
    """Stadium (rounded-end bar) centred on (cx, cy), its long axis at
    `angle` degrees -- a chain link seen face-on or edge-on."""
    a = math.radians(angle)
    ux, uy, vx, vy = math.cos(a), math.sin(a), -math.sin(a), math.cos(a)
    half, r = length / 2 - width / 2, width / 2
    pts = []
    for end, base in ((half, -90), (-half, 90)):
        for i in range(n + 1):
            t = math.radians(base + 180 * i / n)
            x, y = end + r * math.cos(t), r * math.sin(t)
            pts.append((cx + x * ux + y * vx, cy + x * uy + y * vy))
    return poly(*pts)


_BIRD = [  # facing right, about 8 x 7, centred on the origin
    ("M", (-4.0, -1.6)), ("L", (-1.8, -0.4)), ("L", (-1.0, -4.1)), ("L", (0.6, -2.4)),
    ("C", (1.0, -2.7), (1.9, -2.8), (2.4, -2.5)), ("C", (2.9, -2.2), (3.1, -1.6), (3.0, -1.0)),
    ("L", (4.3, -0.5)), ("L", (2.9, 0.1)), ("C", (2.7, 1.8), (1.3, 2.6), (-0.1, 2.6)),
    ("C", (-1.5, 2.6), (-2.3, 1.7), (-2.4, 0.9)), ("L", (-4.0, 0.4)), ("L", (-3.0, -0.5)),
]


def _bird(x, y, s=1.0, flip=False):
    """Little cartoon bird silhouette, wing flapped up -- filled."""
    d = -1 if flip else 1
    out = []
    for op, *pts in _BIRD:
        out.append(op + " " + " ".join(_pt(x + d * px * s, y + py * s) for px, py in pts))
    return " ".join(out) + " Z"


def _xf(pts, cx, cy, angle):
    """Rotate local (x, y) points by `angle` degrees and move to (cx, cy)."""
    a = math.radians(angle)
    return [(cx + x * math.cos(a) - y * math.sin(a), cy + x * math.sin(a) + y * math.cos(a)) for x, y in pts]


def _xf_path(d, cx, cy, angle):
    """_xf() applied to every coordinate pair of an absolute-command path."""
    toks = re.split(r"(-?\d*\.?\d+)", d)
    nums = [float(t) for t in toks if re.fullmatch(r"-?\d*\.?\d+", t or "x")]
    pts = iter(_xf(list(zip(nums[0::2], nums[1::2])), cx, cy, angle))
    out, pending = [], None
    for t in toks:
        if re.fullmatch(r"-?\d*\.?\d+", t or "x"):
            if pending is None:
                pending = next(pts)
                out.append(_n(pending[0]))
            else:
                out.append(_n(pending[1]))
                pending = None
        else:
            out.append(t)
    return "".join(out)


# Lute, drawn along +x (body at the left, neck to the right), then turned
# to lie on the diagonal
_LUTE_BODY = ("M 2.6 -1.4 C -0.4 -4.4 -3.6 -5.6 -6.2 -4.4 C -9 -3 -9 3 -6.2 4.4 "
              "C -3.6 5.6 -0.4 4.4 2.6 1.4 Z")
_LUTE_NECK = "M 2.6 -1.1 L 9.4 -1.1 M 2.6 1.1 L 9.4 1.1"
_LUTE_HEAD = "M 9.4 -1.3 L 12.6 1.6 L 11.4 2.8 L 9.4 1.3"     # pegbox, bent back
_LUTE_STRINGS = "M -7 0 L 9.4 0"
_LUTE_BRIDGE = "M -6.6 -1.6 L -6.6 1.6"


def _outline(d, inset=0.58):
    """A thin solid outline of closed shape `d`: the shape, filled, minus a
    copy shrunk about its centre by `inset` and wound the other way -- for
    small details a full-width stroke would clog (the lantern's flame)."""
    num = re.compile(r"-?\d*\.?\d+")
    segs, cur = [], None
    toks = re.findall(r"[MLCZ]|-?\d*\.?\d+", d)
    i = 0
    while i < len(toks):
        op = toks[i]
        if op == "M":
            cur = (float(toks[i + 1]), float(toks[i + 2])); start = cur; i += 3
        elif op == "L":
            segs.append(("L", [], (float(toks[i + 1]), float(toks[i + 2])))); i += 3
        elif op == "C":
            v = [float(t) for t in toks[i + 1:i + 7]]
            segs.append(("C", [(v[0], v[1]), (v[2], v[3])], (v[4], v[5]))); i += 7
        else:
            i += 1
    xs = [p[0] for _, c, e in segs for p in c + [e]]
    ys = [p[1] for _, c, e in segs for p in c + [e]]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    sc = lambda p: (cx + (p[0] - cx) * inset, cy + (p[1] - cy) * inset)
    # walk the segments backwards: each one runs from its end to the
    # previous segment's end, with its control points swapped
    ends = [start] + [e for _, _, e in segs]
    out = [f"M {_pt(*sc(ends[-1]))}"]
    for k in range(len(segs) - 1, -1, -1):
        op, ctrl, _ = segs[k]
        if op == "C":
            out.append(f"C {_pt(*sc(ctrl[1]))} {_pt(*sc(ctrl[0]))} {_pt(*sc(ends[k]))}")
        else:
            out.append(f"L {_pt(*sc(ends[k]))}")
    return d + " " + " ".join(out) + " Z"


_SMALL_FLAME = ("M 11 9.4 C 12 10.8 14.4 12.4 14.4 14.4 C 14.4 15.9 13.3 16.9 12 16.9 "
                "C 10.7 16.9 9.6 15.9 9.6 14.6 C 9.6 13.5 10.3 12.8 10.7 12.1 C 11.1 11.4 11.2 10.6 11 9.4 Z")


_HEART = ("M 12 20.4 C 5 15.4 2.8 11.6 2.8 8.4 C 2.8 5.6 5 3.6 7.6 3.6 C 9.6 3.6 11.1 4.8 12 6.6 "
          "C 12.9 4.8 14.4 3.6 16.4 3.6 C 19 3.6 21.2 5.6 21.2 8.4 C 21.2 11.6 19 15.4 12 20.4 Z")


def heart(cx, cy, scale, tilt=0):
    """_HEART shrunk by `scale` about its middle, moved to (cx, cy), tilted."""
    a = math.radians(tilt)
    def xf(m):
        x, y = (float(m.group(1)) - 12) * scale, (float(m.group(2)) - 12) * scale
        return f"{_n(cx + x * math.cos(a) - y * math.sin(a))} {_n(cy + x * math.sin(a) + y * math.cos(a))}"
    return re.sub(r"(-?\d*\.?\d+) (-?\d*\.?\d+)", xf, _HEART)


def _join(*parts):
    return " ".join(parts)


_HEX = [(12, 3), (19.8, 7.5), (19.8, 16.5), (12, 21), (4.2, 16.5), (4.2, 7.5)]
_D20 = _join(poly(*_HEX), poly((12, 8), (16.3, 15.2), (7.7, 15.2)),
             line(12, 3, 12, 8), line(4.2, 16.5, 7.7, 15.2), line(19.8, 16.5, 16.3, 15.2))
_SWORDS = _join(line(4.5, 4.5, 14.6, 14.6), line(12.4, 16.8, 16.8, 12.4), line(14.6, 14.6, 19, 19),
                line(19.5, 4.5, 9.4, 14.6), line(7.2, 12.4, 11.6, 16.8), line(9.4, 14.6, 5, 19))
_SPARKLES = _join(sparkle(10.5, 13.5, 6.8, 7.5), sparkle(18, 5.5, 2.6, 2.8))
_FLASK = _join(line(9.4, 3.5, 14.6, 3.5),
               "M 10.4 3.5 L 10.4 9.2 L 4.9 18.6 Q 4.1 20.5 6.2 20.5 L 17.8 20.5 Q 19.9 20.5 19.1 18.6 "
               "L 13.6 9.2 L 13.6 3.5", line(7.3, 15, 16.7, 15))
_BOOK = _join("M 12 6.8 Q 8.4 4.6 3.8 5.2 L 3.8 18.6 Q 8.4 18 12 20.2",
              "M 12 6.8 Q 15.6 4.6 20.2 5.2 L 20.2 18.6 Q 15.6 18 12 20.2", line(12, 6.8, 12, 20.2))
_PAGE = _join(poly((6, 3.5), (14, 3.5), (18.5, 8), (18.5, 20.5), (6, 20.5)),
              poly((14, 3.5), (14, 8), (18.5, 8), closed=False),
              line(8.8, 12, 15.7, 12), line(8.8, 15, 15.7, 15), line(8.8, 18, 12.8, 18))


def _moon_solid():
    return _moon(r1=9.3, c2=(16.4, 8.1), r2=7.3)


def _moon(r1=8.5, c2=(16.0, 8.5), r2=7.2):
    # Crescent: the outer circle's arc, then back along an inner circle's
    # arc between their two intersection points.
    c1 = (12.0, 12.0)
    d = math.dist(c1, c2)
    a = (r1 * r1 - r2 * r2 + d * d) / (2 * d)
    h = math.sqrt(r1 * r1 - a * a)
    mx, my = c1[0] + a * (c2[0] - c1[0]) / d, c1[1] + a * (c2[1] - c1[1]) / d
    p1 = (mx + h * (c2[1] - c1[1]) / d, my - h * (c2[0] - c1[0]) / d)
    p2 = (mx - h * (c2[1] - c1[1]) / d, my + h * (c2[0] - c1[0]) / d)
    ang = lambda c, p: math.degrees(math.atan2(p[1] - c[1], p[0] - c[0]))
    a1s, a1e = ang(c1, p1), ang(c1, p2)
    if a1e < a1s:
        a1e += 360
    # outer arc goes the long way round (away from the inner circle)
    if a1e - a1s < 180:
        a1s, a1e = a1e, a1s + 360
    outer = arc(*c1, r1, r1, a1s, a1e)
    end = (c1[0] + r1 * math.cos(math.radians(a1e)), c1[1] + r1 * math.sin(math.radians(a1e)))
    start = (c1[0] + r1 * math.cos(math.radians(a1s)), c1[1] + r1 * math.sin(math.radians(a1s)))
    b0, b1 = ang(c2, end), ang(c2, start)
    # inner arc: the short way, bulging toward c1
    if (b1 - b0) % 360 > 180:
        b1 = b0 - ((b0 - b1) % 360)
    else:
        b1 = b0 + ((b1 - b0) % 360)
    inner = arc(*c2, r2, r2, b0, b1, move=False)
    return outer + " " + inner + " Z"


ICON_PATHS = {
    # ── Character sheet tabs ────────────────────────────────────────────
    # Abilities & Saves: a six-point radar chart -- one spoke per ability score
    "abilities": poly(*_hex_pts(12, 12.4, [8.6] * 6)),
    # Skills & Proficiencies: proficiency bubbles beside skill lines, as on a paper sheet
    "skills": _join(circle(5.6, 6, 1.9), line(10, 6, 20, 6),
                    circle(5.6, 12, 1.9), line(10, 12, 17, 12),
                    circle(5.6, 18, 1.9), line(10, 18, 19, 18)),
    "combat": _SWORDS,
    "gear": _join(rrect(5, 7, 14, 14, 3.2),
                  "M 9.2 7 L 9.2 5.4 Q 9.2 3.8 10.8 3.8 L 13.2 3.8 Q 14.8 3.8 14.8 5.4 L 14.8 7",
                  rrect(8.3, 13.2, 7.4, 4.8, 1.4), line(5, 11, 19, 11)),
    # Spells: a wand throwing a spark
    "spells": _join(line(4.2, 19.8, 13.4, 10.6), line(11.6, 9.9, 14.1, 12.4)),
    # Infusions (Artificer): an anvil throwing magic sparks
    "infusions": "M 3.2 8.6 L 19.8 8.6 L 19.8 11.3 Q 16.5 11.7 15.5 14 L 16.6 16.8 L 17.8 16.8 L 17.8 19.8 "
                 "L 6.6 19.8 L 6.6 16.8 L 7.8 16.8 L 8.9 14 Q 7.9 11.7 5.3 11.3 Q 3.6 10.9 3.2 8.6 Z",
    # Choices: a path that forks two ways
    "choices": _join(line(12, 20.5, 12, 13.6), "M 12 13.6 Q 12 10.6 6.6 6.4", "M 12 13.6 Q 12 10.6 17.4 6.4",
                     _tip(6.6, 6.4, -1, -0.78), _tip(17.4, 6.4, 1, -0.78)),
    "features": _BOOK,
    # A document (recent files, scrolls)
    "file": _PAGE,
    # Traits & Notes: a quill writing on a line
    "notes": _join("M 19.8 3.6 C 13.2 4.4 8.6 9.4 7.6 16 L 9.3 14.3 C 15.4 13.4 18.8 8.6 19.8 3.6 Z",
                   line(16.2, 7.2, 4.4, 19.6), line(11, 20.4, 19.6, 20.4)),
    # ── Actions & combat ────────────────────────────────────────────────
    "dice": _D20,
    # Advantage / disadvantage: a d20 outline with an A or a D inside
    # (each UI colours them green / red rather than the accent)
    "adv": _join(poly(*_HEX), poly((8.9, 16.2), (12, 7.4), (15.1, 16.2), closed=False), line(10.1, 13.2, 13.9, 13.2)),
    "disadv": _join(poly(*_HEX), "M 9.6 7.6 L 9.6 16.4 L 11.8 16.4 Q 15.4 16.4 15.4 12 Q 15.4 7.6 11.8 7.6 Z"),
    # Magic items: sparkles
    "magic": _SPARKLES,
    # Potions: a flask, partly full
    "potion": _FLASK,
    "bonus": _join(circle(12, 12, 8.5), line(12, 8, 12, 16), line(8, 12, 16, 12)),
    "bolt": "",
    # "Other" (passive features): more, in a circle
    "passive": circle(12, 12, 8.6),
    # Active effects: an aura ringing a core
    "effects": _join(*[arc(12, 12, 8, 8, a, a + 34) for a in range(-80, 280, 60)]),
    # Ammunition: an arrow with fletching
    "ammo": _join(line(4.6, 19.4, 16.4, 7.6),
                  *[_join(line(x, y, x - 2.9, y), line(x, y, x, y + 2.9)) for x, y in ((6.6, 17.4), (8.9, 15.1))]),
    "dagger": _join(poly((12, 3), (14.2, 6), (14.2, 14), (9.8, 14), (9.8, 6)),
                    line(7, 14, 17, 14), line(12, 14, 12, 18.6)),
    "shield": "M 12 3.5 L 19 6 L 19 11.5 Q 19 17.5 12 20.5 Q 5 17.5 5 11.5 L 5 6 Z",
    "skull": _join("M 12 3.5 C 7 3.5 4.5 7 4.5 10.5 C 4.5 13.5 6 15 7.5 15.6 L 7.5 19 Q 7.5 20.2 8.7 20.2 "
                   "L 15.3 20.2 Q 16.5 20.2 16.5 19 L 16.5 15.6 C 18 15 19.5 13.5 19.5 10.5 "
                   "C 19.5 7 17 3.5 12 3.5 Z",
                   line(10.6, 17, 10.6, 20.2), line(13.4, 17, 13.4, 20.2)),

    # ── Conditions ──────────────────────────────────────────────────────
    "cond_blinded": _join("M 2.6 12 Q 12 3.8 21.4 12 Q 12 20.2 2.6 12 Z", line(4.2, 19.8, 19.8, 4.2)),
    "cond_charmed": "",
    "cond_deafened": _join("M 9.2 20.2 C 9.2 17.4 7.6 16.2 7.1 14.2 C 6.6 12.2 6.6 9.4 7.6 7.6 "
                           "C 8.8 5.2 11 4 13.3 4 C 16.6 4 19 6.6 19 9.9 C 19 12.4 17.6 13.6 16.4 14.6 "
                           "C 15.2 15.6 14.6 16.8 14.6 18 Q 14.6 20.6 11.9 20.6",
                           "M 10.6 10 C 10.6 8.1 11.9 7 13.4 7 C 15 7 16.2 8.3 16 10", line(3.6, 3.6, 20.4, 20.4)),
    # Frightened: solid -- see ICON_FILLS / ICON_CUTS
    "cond_frightened": "",
    # Surprised: eyes gone wide, pupils shrunk to pinpricks, brows shot up
    "cond_surprised": _join(ellipse(8, 13.6, 4, 5.2), ellipse(16, 13.6, 4, 5.2),
                             "M 4.6 5.8 Q 7.4 3.4 10.4 4.8", "M 13.6 4.8 Q 16.6 3.4 19.4 5.8"),

    # Gagged: a mouth, struck through (like blinded's eye, deafened's ear)
    "cond_gagged": _join("M 2.6 12.4 Q 6 7.2 9.4 7.8 Q 11 8.2 12 9.6 Q 13 8.2 14.6 7.8 Q 18 7.2 21.4 12.4 "
                         "Q 17 18.4 12 18.4 Q 7 18.4 2.6 12.4 Z",
                         "M 2.6 12.4 Q 12 14.6 21.4 12.4", line(4.2, 19.8, 19.8, 4.2)),
    # Grappled: a hand clamped round a forearm -- knuckles on top, fingers
    # curling down over the arm, the grabber's wrist coming in from above
    "cond_grappled": _join(line(2.2, 10.4, 3.6, 10.4), line(2.2, 16.2, 7.2, 16.2),
                           line(17, 10.4, 21.6, 10.4), line(17, 16.2, 21.6, 16.2),
                           "M 8.8 2.6 L 7.6 8 Q 4.2 8.6 4.4 11.6 Q 4.6 13.8 7.2 13.6 L 7.2 17.4 "
                           "Q 7.2 19.4 8.4 19.4 Q 9.6 19.4 9.6 17.4 Q 9.6 19.4 10.8 19.4 Q 12 19.4 12 17.4 "
                           "Q 12 19.4 13.2 19.4 Q 14.4 19.4 14.4 17.4 Q 14.4 19.4 15.6 19.4 Q 17 19.4 17 17.4 "
                           "L 17 9.2 L 15.4 2.6",
                           line(9.6, 13.8, 9.6, 17.4), line(12, 13.8, 12, 17.4), line(14.4, 13.8, 14.4, 17.4)),
    # Incapacitated: dazed -- swirls for eyes, a wobbly mouth
    "cond_incapacitated": _join(circle(12, 12, 9), spiral(8.4, 10.2, 3.1, turns=1.3, start=-120),
                                spiral(15.6, 10.2, 3.1, turns=1.3, start=-60),
                                "M 8.4 16.2 Q 10.2 14.6 12 16.2 Q 13.8 17.8 15.6 16.2"),
    # Unconscious: out cold -- Zzz
    "cond_unconscious": _join(poly((4, 11), (10, 11), (4, 18.6), (10, 18.6), closed=False),
                              poly((12.6, 6.6), (16.6, 6.6), (12.6, 11.8), (16.6, 11.8), closed=False),
                              poly((18.2, 3), (20.6, 3), (18.2, 6.2), (20.6, 6.2), closed=False)),
    "cond_invisible": "",
    # Paralyzed: an empty wheelchair
    "cond_paralyzed": _join(circle(9.6, 16.6, 4.9), "M 4.4 3.2 Q 6.6 3.2 6.6 5.4 L 6.6 7.6 Q 6.6 9.2 8.2 9.2 L 14 9.2 "
                            "Q 15.4 9.2 15.8 10.6 L 17.4 16.4 Q 17.6 17 18.2 17 L 20.8 17", circle(18.6, 21.2, 1.2)),
    # Petrified: turned into a statue on its plinth
    "cond_petrified": _join(circle(12, 4.2, 2.3),
                            poly((8.4, 7.8), (15.6, 7.8), (15.6, 13.2), (14.2, 13.2), (14.2, 17.4),
                                 (9.8, 17.4), (9.8, 13.2), (8.4, 13.2)),
                            poly((9.4, 17.4), (14.6, 17.4), (16.4, 20.2), (7.6, 20.2))),
    "cond_poisoned": "M 12 3.4 C 12 3.4 5.4 11 5.4 14.6 C 5.4 18.2 8.4 21 12 21 C 15.6 21 18.6 18.2 18.6 14.6 "
                     "C 18.6 11 12 3.4 12 3.4 Z",
    # Prone: the Family Guy fall -- a solid silhouette traced from the
    # pose, with the arm, hands, collar, belt and shoes carved out (ICON_CUTS)
    "cond_prone": "",
    # Restrained: a length of chain -- face-on links threaded on an
    # edge-on one (solid, see ICON_FILLS)
    "cond_restrained": _join(*[capsule(12 + t * 0.7071, 12 - t * 0.7071, 8.4, 5.4, -45) for t in (-8.4, 2.8)]),
    # Stunned: little birds circling the head


    "cond_stunned": _join("M 4.6 22 Q 4.6 16.8 12 16.8 Q 19.4 16.8 19.4 22",
                          arc(12, 8.8, 9.4, 3.6, 96, 186), arc(12, 8.8, 9.4, 3.6, 276, 366)),
    # Exhaustion: heavy-lidded eyes with bags under them
    "cond_exhaustion": _join(*[_join(line(x - 4.3, 9.4, x + 4.3, 9.4), arc(x, 9.4, 3.5, 3.2, 0, 180),
                                     f"M {x - 3.6} 15.6 Q {x} 18.8 {x + 3.6} 15.6")
                               for x in (6.6, 17.4)]),
    # Quick-spell pin: a star (outline = unpinned, solid = pinned)
    "star": star(12, 12.6, 9.2, 4.0),
    "star_solid": "",
    # Hit points: a heart outline
    "heart": "M 12 20.4 C 5 15.4 2.8 11.6 2.8 8.4 C 2.8 5.6 5 3.6 7.6 3.6 C 9.6 3.6 11.1 4.8 12 6.6 "
             "C 12.9 4.8 14.4 3.6 16.4 3.6 C 19 3.6 21.2 5.6 21.2 8.4 C 21.2 11.6 19 15.4 12 20.4 Z",
    # ── Rests & status ──────────────────────────────────────────────────
    "short_rest": _join(line(6.5, 3.5, 17.5, 3.5), line(6.5, 20.5, 17.5, 20.5),
                        "M 7.8 3.5 Q 7.8 9 12 12 Q 16.2 9 16.2 3.5",
                        "M 7.8 20.5 Q 7.8 15 12 12 Q 16.2 15 16.2 20.5", line(10, 18.2, 14, 18.2)),
    "long_rest": "",
    # Inspiration: a lightbulb with a spark inside
    "inspiration": _join("M 9.2 15.6 C 6.8 14.2 5.6 12 5.6 9.8 C 5.6 6.3 8.5 3.5 12 3.5 C 15.5 3.5 18.4 6.3 18.4 9.8 "
                         "C 18.4 12 17.2 14.2 14.8 15.6 L 14.8 17.2 L 9.2 17.2 Z",
                         line(9.6, 19.4, 14.4, 19.4), line(10.6, 21.3, 13.4, 21.3)),
    # Experience: a medal on a ribbon
    "experience": _join(poly((7.6, 3.4), (10.4, 10.4), closed=False), poly((16.4, 3.4), (13.6, 10.4), closed=False),
                        line(7.6, 3.4, 16.4, 3.4), circle(12, 15.3, 5.3)),
    # Identity: an ID card
    "identity": _join(rrect(3.4, 5.4, 17.2, 13.2, 2.2),
                      "M 5.9 16 Q 5.9 13.1 8.5 13.1 Q 11.1 13.1 11.1 16",
                      line(13.6, 10, 17.8, 10), line(13.6, 13.4, 16.4, 13.4)),
    "orb": _join(circle(12, 10.5, 6.6), line(7.4, 20.5, 16.6, 20.5), line(9, 16.6, 7.4, 20.5),
                 line(15, 16.6, 16.6, 20.5), arc(12, 10.5, 3.8, 3.8, 200, 250)),
    # ── Items ───────────────────────────────────────────────────────────
    "package": _join(poly((4, 8), (12, 4), (20, 8), (20, 16.5), (12, 20.5), (4, 16.5)),
                     poly((4, 8), (12, 12), (20, 8), closed=False), line(12, 12, 12, 20.5)),
    "coins": _join(ellipse(12, 7, 7, 2.6), line(5, 7, 5, 17), line(19, 7, 19, 17),
                   "M 5 10.5 C 5 13.9 19 13.9 19 10.5", "M 5 14 C 5 17.4 19 17.4 19 14",
                   "M 5 17 C 5 20.4 19 20.4 19 17"),
    # Vehicles: a wagon
    "wagon": _join("M 5 9.6 L 5 7.4 Q 5 3 12 3 Q 19 3 19 7.4 L 19 9.6", line(9.4, 3.5, 9.4, 9.6),
                   line(14.6, 3.5, 14.6, 9.6), poly((3.4, 9.6), (20.6, 9.6), (19.4, 14.6), (4.6, 14.6)),
                   circle(8, 18, 2.6), circle(16, 18, 2.6)),
    "paw": "",
    # Items you use rather than just carry:
    # tool kits, artisan's tools, thieves' tools -- a toolbox
    "toolkit": _join(rrect(2.8, 9.4, 18.4, 10.8, 1.8), line(2.8, 13.6, 21.2, 13.6),
                     "M 8.6 9.4 L 8.6 6.8 Q 8.6 5.2 10.2 5.2 L 13.8 5.2 Q 15.4 5.2 15.4 6.8 L 15.4 9.4"),
    # healer's kit: a satchel with a cross
    "medkit": _join(rrect(3, 7.6, 18, 12.8, 2.4),
                    "M 9 7.6 L 9 5.8 Q 9 4.4 10.4 4.4 L 13.6 4.4 Q 15 4.4 15 5.8 L 15 7.6"),
    # musical instruments: a lute
    "instrument": _join(*[_xf_path(d, 11.2, 12.8, -45) for d in (_LUTE_BODY, _LUTE_NECK, _LUTE_HEAD,
                                                                  _LUTE_STRINGS, _LUTE_BRIDGE)]),
    # tinderbox, torch, candle, alchemist's fire: a flame
    "flame": "M 12.6 2.4 C 13.4 6.2 19 8.6 18.8 14.6 C 18.6 18.6 15.6 21.6 12 21.6 C 8.4 21.6 5.2 18.8 5.2 14.8 "
             "C 5.2 11.6 7 9.6 8.2 8.2 C 8.4 10.2 9.2 11.6 10.4 12.2 C 9.8 8.6 10.8 5 12.6 2.4 Z",
    # lamps and lanterns
    "lantern": _join(circle(12, 3, 1.2), poly((6.8, 7.4), (8.8, 5), (15.2, 5), (17.2, 7.4)),
                     rrect(6.6, 7.4, 10.8, 10.8, 1.6), poly((5.6, 21), (6.6, 18.2), (17.4, 18.2), (18.4, 21))),
    # flasks you throw or apply (acid, holy water, oil, poison)
    "vial": _join(line(9.4, 3, 14.6, 3), "M 10.4 3 L 10.4 8.2 Q 4.6 9.8 4.6 14.6 Q 4.6 21 12 21 "
                  "Q 19.4 21 19.4 14.6 Q 19.4 9.8 13.6 8.2 L 13.6 3"),
    # ── App chrome ──────────────────────────────────────────────────────
    "settings": _join(_cog(12, 12, 9.3, 7.1), circle(12, 12, 2.9)),
    "save": _join(rrect(4, 4, 16, 16, 2), poly((8, 4), (8, 8.6), (15.5, 8.6), (15.5, 4), closed=False),
                  poly((7.5, 20), (7.5, 13.6), (16.5, 13.6), (16.5, 20), closed=False)),
    "folder": "M 3.5 7 Q 3.5 5.5 5 5.5 L 9.5 5.5 L 11.5 7.5 L 19 7.5 Q 20.5 7.5 20.5 9 L 20.5 17.5 "
              "Q 20.5 19 19 19 L 5 19 Q 3.5 19 3.5 17.5 Z",
    "trash": _join(line(4.5, 6.5, 19.5, 6.5), poly((9.5, 6.5), (9.5, 4.2), (14.5, 4.2), (14.5, 6.5), closed=False),
                   poly((6.5, 6.5), (7.5, 20), (16.5, 20), (17.5, 6.5), closed=False),
                   line(10.2, 10, 10.2, 16.5), line(13.8, 10, 13.8, 16.5)),
    "refresh": _join(arc(12, 12, 7.5, 7.5, 200, 330), _arrowhead(12, 12, 7.5, 330),
                     arc(12, 12, 7.5, 7.5, 20, 150), _arrowhead(12, 12, 7.5, 150)),
    # Undo: an arrow back to the left, its tail curling round from below
    "undo": _join(poly((9, 5), (5, 9), (9, 13), closed=False), "M 5 9 L 14 9",
                  arc(14, 14, 5, 5, -90, 90, move=False), "L 9.5 19"),
    # Rounds left: an hourglass
    "hourglass": _join(line(6, 4, 18, 4), line(6, 20, 18, 20),
                       poly((7.5, 4), (16.5, 4), (12, 12), (16.5, 20), (7.5, 20), (12, 12))),
    "home": _join(poly((3.5, 11.5), (12, 4), (20.5, 11.5), closed=False),
                  poly((6, 10), (6, 20), (18, 20), (18, 10), closed=False),
                  poly((10, 20), (10, 15), (14, 15), (14, 20), closed=False)),
    "pencil": _join("M 4.5 19.5 L 5.4 15.1 L 15.4 5.1 Q 16.8 3.7 18.2 5.1 L 18.9 5.8 Q 20.3 7.2 18.9 8.6 "
                    "L 8.9 18.6 Z", line(13.8, 6.7, 17.3, 10.2)),
    # View / search: a lens with a glint (like the orb's); the solid handle
    # is in ICON_FILLS, the band round it in ICON_CUTS
    "search": _join(circle(10, 10, 6.3), arc(10, 10, 3.8, 3.8, 195, 255)),
    "info": _join(circle(12, 12, 9), line(12, 10.8, 12, 16.8)),
    # Filters: a funnel -- an open rim on top, the cone narrowing into a
    # short spout that's cut off at a slant
    "filter": _join(ellipse(12, 5.4, 8.2, 2.2),
                    "M 3.8 5.4 Q 4 6.8 10 12.6 L 10 20.2 L 14 18.2 L 14 12.6 Q 20 6.8 20.2 5.4"),
    "credits": _join(circle(12, 12, 9), arc(12, 12, 4.3, 4.3, 45, 315)),
    "arrow_left": _join(line(19, 12, 5, 12), poly((10.5, 6.5), (5, 12), (10.5, 17.5), closed=False)),
    "arrow_right": _join(line(5, 12, 19, 12), poly((13.5, 6.5), (19, 12), (13.5, 17.5), closed=False)),
    "arrow_up": _join(line(12, 19.5, 12, 5), poly((6.5, 10.5), (12, 5), (17.5, 10.5), closed=False)),
    "arrow_down": _join(line(12, 4.5, 12, 19), poly((6.5, 13.5), (12, 19), (17.5, 13.5), closed=False)),
    "chevron_right": poly((9, 5.5), (15.5, 12), (9, 18.5), closed=False),
    "chevron_down": poly((5.5, 9), (12, 15.5), (18.5, 9), closed=False),
    "plus": _join(line(12, 5, 12, 19), line(5, 12, 19, 12)),
    "check": poly((5, 12.5), (10, 17.5), (19, 7), closed=False),
    # ── The DM screen's map ─────────────────────────────────────────────
    "map": _join(poly((3, 6), (9, 3.5), (15, 6), (21, 3.5), (21, 18), (15, 20.5), (9, 18), (3, 20.5)),
                 line(9, 3.5, 9, 18), line(15, 6, 15, 20.5)),
    "layers": _join(poly((12, 3), (21, 8), (12, 13), (3, 8)), poly((3, 12.5), (12, 17.5), (21, 12.5), closed=False),
                    poly((3, 16.5), (12, 21.5), (21, 16.5), closed=False)),
    "pawn": _join(circle(12, 6.5, 2.8), line(9, 11, 15, 11), line(10.2, 11, 9, 18), line(13.8, 11, 15, 18),
                  poly((6.5, 21), (17.5, 21), (17, 18), (7, 18))),
    "screen": _join(rrect(3, 4, 18, 12, 1.5), line(8, 20, 16, 20), line(12, 16, 12, 20)),
    "eye": _join("M 2 12 C 5 6.5 8.5 5 12 5 C 15.5 5 19 6.5 22 12 C 19 17.5 15.5 19 12 19 C 8.5 19 5 17.5 2 12 Z",
                 circle(12, 12, 3)),
    "sliders": _join(line(4, 7, 6.7, 7), line(11.3, 7, 20, 7), circle(9, 7, 2.3),
                     line(4, 17, 12.7, 17), line(17.3, 17, 20, 17), circle(15, 17, 2.3)),
    "fit": _join(poly((4, 9), (4, 4), (9, 4), closed=False), poly((15, 4), (20, 4), (20, 9), closed=False),
                 poly((20, 15), (20, 20), (15, 20), closed=False), poly((9, 20), (4, 20), (4, 15), closed=False)),
    "picture": _join(rrect(3, 4.5, 18, 15, 1.5), poly((3, 16), (9, 11), (14, 15.5), (17, 13), (21, 16), closed=False),
                     circle(16, 9, 1.6)),
    "map_select": poly((6, 3), (6, 19), (10, 15), (13, 21), (15.5, 20), (12.5, 14), (18, 14)),
    "map_room": poly((10, 20), (4, 20), (4, 4), (20, 4), (20, 20), (14, 20), closed=False),
    "map_ground": _join(rrect(4, 4, 16, 16, 1.5), line(4, 12, 12, 4), line(4, 20, 20, 4), line(12, 20, 20, 12)),
    "map_wall": _join(rrect(3, 5, 18, 14, 1), line(3, 12, 21, 12), line(12, 5, 12, 12), line(7.5, 12, 7.5, 19),
                      line(16.5, 12, 16.5, 19)),
    "map_trace": _join(poly((4, 19), (8.5, 10), (14, 14.5), (20, 5), closed=False), circle(4, 19, 1.6),
                       circle(8.5, 10, 1.6), circle(14, 14.5, 1.6)),
    "map_door": _join(poly((6, 21), (6, 3), (18, 3), (18, 21), closed=False), line(3, 21, 21, 21),
                      circle(14.5, 12.5, 1)),
    "map_stairs": poly((3, 20), (8, 20), (8, 15), (13, 15), (13, 10), (18, 10), (18, 5), (21, 5), closed=False),
    "map_tree": _join(poly((12, 3), (18.5, 15), (5.5, 15)), line(12, 15, 12, 21)),
    "map_block": _join(poly((12, 3), (20, 7.5), (20, 16.5), (12, 21), (4, 16.5), (4, 7.5)),
                       poly((4, 7.5), (12, 12), (20, 7.5), closed=False), line(12, 12, 12, 21)),
    "map_area": _join(dashed_arc(12, 12, 8.5, 8.5, 0, 360, dash=30, gap=15), circle(12, 12, 3)),
    "map_light": _join("M 12 3 C 8.2 3 6 5.8 6 9 C 6 12 9 13.5 9 16 L 15 16 C 15 13.5 18 12 18 9 C 18 5.8 15.8 3 12 3 Z",
                       line(9.5, 19, 14.5, 19), line(10.5, 21.5, 13.5, 21.5)),
    "map_fog": _join("M 7 17 L 17 17 C 19.8 17 21.5 15 21.5 12.8 C 21.5 10.5 19.6 8.8 17.4 9 C 16.8 6.1 14.5 4 "
                     "11.6 4 C 8.4 4 6 6.4 6 9.4 C 3.9 9.7 2.5 11.4 2.5 13.3 C 2.5 15.4 4.3 17 7 17 Z",
                     line(6, 20.5, 18, 20.5)),
    "map_mark": _join(line(5.5, 21, 5.5, 3), poly((5.5, 4), (18.5, 4), (15.5, 8), (18.5, 12), (5.5, 12), closed=False)),
    "map_twinkle": _join(sparkle(10.5, 13.5, 6.5, 7.5), sparkle(18.5, 5.5, 2.6, 3)),
    "map_erase": _join(poly((14.5, 4.5), (20, 10), (11, 19), (5.5, 19), (3, 16.5)), line(9.5, 9.5, 15, 15),
                       line(11, 19, 21, 19)),
}

def _center_icons():
    """Shift every icon so its artwork (outline and solid parts together)
    is centred on the 24x24 grid -- the shapes above are drawn wherever
    reads naturally, which left many sitting off-centre (sparkles leaning
    top-right, the medal low). Every command here is absolute M/L/Q/C/Z,
    so translating is just offsetting each coordinate pair; the bounding
    box uses the curves' control points, exact for this set's circles
    and arcs and close enough for the rest."""
    num = re.compile(r"-?\d*\.?\d+")
    for name in set(ICON_PATHS) | set(ICON_FILLS):
        parts = [ICON_PATHS.get(name, ""), ICON_FILLS.get(name, "")]   # cuts sit inside these
        coords = [float(v) for d in parts for v in num.findall(d)]
        if not coords:
            continue
        xs, ys = coords[0::2], coords[1::2]
        dx = 12 - (min(xs) + max(xs)) / 2
        dy = 12 - (min(ys) + max(ys)) / 2
        if abs(dx) < 0.05 and abs(dy) < 0.05:
            continue

        def shift(d):
            vals = iter(num.findall(d))
            out, i = [], 0
            for tok in re.split(r"(-?\d*\.?\d+)", d):
                if num.fullmatch(tok or "x"):
                    out.append(_n(float(tok) + (dx if i % 2 == 0 else dy)))
                    i += 1
                else:
                    out.append(tok)
            return "".join(out)
        if ICON_PATHS.get(name):
            ICON_PATHS[name] = shift(ICON_PATHS[name])
        if ICON_FILLS.get(name):
            ICON_FILLS[name] = shift(ICON_FILLS[name])
        if ICON_CUTS.get(name):
            ICON_CUTS[name] = shift(ICON_CUTS[name])


# Pixel-art cheese wedge (30x19): light from the top-left, holes with lit
# lower-right rims, a darker cut end, a dark-brown outline.
CHEESE_PIXELS = [
    "..........................ooo.",
    "........................ootsso",
    ".....................ooottssso",
    "..................oooTTTssssso",
    "...............oootTThhhssssso",
    ".............ootTTThhYYYssDsso",
    "..........oooWTThhhYYYYYsDdsso",
    ".......oooTWThhhYYDYYYYYsDdsso",
    ".....ootTThhhYYYYDddYYYYssssso",
    "...ooTTThhYYYYYYYYhhYYYYssssso",
    "..oTThhhYYYDDDYYYYYYYYYYsssDso",
    ".ohhhYYYYYDDDddYhYYYYYYYssDdso",
    "ohYYYYYYYYDDdddhhYYYYYYYsssdso",
    "oYYYYDDYYYYddddhYYDDDYYYSSSSSo",
    "oYYYDDddhYYYhhhYYYDDdhYYSSSSSo",
    "oYYYDdddhYYYYYYYYYdddhYYSSSSo.",
    "oyyyyddhyyyyyyyyyyyhhyyySSoo..",
    "oyyyyyyyyyDdhyyyyyyyyyyySo....",
    ".oooooooooooooooooooooooo.....",
]
CHEESE_PALETTE = {
    "o": "#4a2c0a",   # outline
    "t": "#ffe07a",   # top face
    "T": "#fff0b0",   # top face, front-edge light
    "W": "#ffffff",   # glint
    "h": "#ffe68e",   # highlight (edges, hole rims)
    "Y": "#f6c440",   # front face
    "y": "#e3aa2a",   # front face, base shadow
    "s": "#e0a127",   # cut end
    "S": "#c98a1a",   # cut end, shadow
    "d": "#b07812",   # hole
    "D": "#7a4e08",   # hole, deep shadow
}


# Prone's silhouette, traced from the classic Family Guy fall (Peter face
# down, rump up, one arm flopped over his back) and smoothed.
_PETER_FALL = (
    "M 15.08 5.29 Q 15.33 5.19 15.99 5.34 Q 16.64 5.49 17.05 5.89 Q 17.45 6.30 17.85 7.05 Q 18.26 7.8"
    "1 18.41 8.57 Q 18.56 9.33 19.97 10.08 Q 21.39 10.84 21.79 11.24 Q 22.19 11.65 22.50 12.30 Q 22.8"
    "0 12.96 22.75 13.31 Q 22.70 13.67 22.50 13.87 Q 22.30 14.07 22.14 14.57 Q 21.99 15.08 21.89 15.0"
    "3 Q 21.79 14.98 21.69 15.08 Q 21.59 15.18 21.69 15.48 Q 21.79 15.79 21.34 15.84 Q 20.88 15.89 20"
    ".63 15.68 Q 20.38 15.48 20.13 15.68 Q 19.87 15.89 19.27 15.89 Q 18.66 15.89 18.66 16.49 Q 18.66 "
    "17.10 18.26 17.50 Q 17.85 17.90 17.35 18.01 Q 16.84 18.11 15.94 18.01 Q 15.03 17.90 14.78 18.01 "
    "Q 14.52 18.11 14.17 18.46 Q 13.82 18.81 13.61 18.81 Q 13.41 18.81 13.36 18.51 Q 13.31 18.21 12.9"
    "1 18.21 Q 12.50 18.21 12.71 17.90 Q 12.91 17.60 12.66 17.60 Q 12.40 17.60 12.25 17.50 Q 12.10 17"
    ".40 12.15 17.20 Q 12.20 17.00 12.66 16.74 Q 13.11 16.49 12.91 16.34 Q 12.71 16.19 11.85 16.29 Q "
    "10.99 16.39 10.18 16.09 Q 9.38 15.79 9.07 16.09 Q 8.77 16.39 8.21 16.69 Q 7.66 17.00 7.31 17.10 "
    "Q 6.95 17.20 6.20 17.20 Q 5.44 17.20 5.14 17.05 Q 4.83 16.90 4.63 16.59 Q 4.43 16.29 4.43 15.63 "
    "Q 4.43 14.98 3.98 15.03 Q 3.52 15.08 3.32 15.28 Q 3.12 15.48 2.71 15.63 Q 2.31 15.79 1.91 15.63 "
    "Q 1.50 15.48 1.35 14.93 Q 1.20 14.37 1.20 13.82 Q 1.20 13.26 1.35 12.50 Q 1.50 11.75 1.70 11.34 "
    "Q 1.91 10.94 3.07 10.79 Q 4.23 10.64 5.09 10.39 Q 5.94 10.13 6.40 9.88 Q 6.85 9.63 7.16 9.22 Q 7"
    ".46 8.82 8.27 8.11 Q 9.07 7.41 9.68 7.16 Q 10.28 6.90 11.24 6.80 Q 12.20 6.70 12.66 6.50 Q 13.11"
    " 6.30 13.56 6.30 Q 14.02 6.30 14.42 5.84 Q 14.83 5.39 15.08 5.29 Z"
)

_FRIGHT = (
    "M 10.69 2.62 Q 11.43 2.47 11.75 2.43 Q 12.06 2.39 12.41 2.43 Q 12.76 2.46 13.25 2.63 Q 13.74 2.7"
    "9 14.21 3.04 Q 14.68 3.28 15.08 3.62 Q 15.47 3.95 15.70 4.45 Q 15.93 4.95 16.07 5.12 Q 16.22 5.2"
    "9 16.86 5.68 Q 17.49 6.07 18.74 6.65 Q 19.99 7.24 20.43 7.50 Q 20.87 7.76 21.64 8.50 Q 22.40 9.2"
    "4 22.54 9.44 Q 22.69 9.64 22.76 9.82 Q 22.83 10.00 22.85 10.57 Q 22.86 11.13 22.77 11.38 Q 22.69"
    " 11.63 22.53 11.87 Q 22.37 12.10 21.70 12.83 Q 21.03 13.57 20.76 13.75 Q 20.49 13.94 19.69 14.33"
    " Q 18.89 14.72 18.70 14.88 Q 18.51 15.03 18.39 15.20 Q 18.26 15.37 18.17 15.62 Q 18.08 15.87 18."
    "00 16.41 Q 17.91 16.94 17.65 17.81 Q 17.39 18.68 17.35 19.42 Q 17.30 20.16 17.21 20.74 Q 17.12 2"
    "1.32 17.03 21.51 Q 16.93 21.69 16.76 21.79 Q 16.60 21.88 15.25 21.98 Q 13.89 22.08 12.51 22.01 Q"
    " 11.12 21.94 9.58 21.93 Q 8.05 21.91 7.83 21.85 Q 7.60 21.78 7.50 21.68 Q 7.39 21.57 7.33 21.43 "
    "Q 7.27 21.30 7.12 20.60 Q 6.98 19.91 6.78 19.25 Q 6.59 18.58 6.43 17.57 Q 6.28 16.56 6.19 16.26 "
    "Q 6.09 15.96 5.88 15.52 Q 5.66 15.08 5.56 14.94 Q 5.45 14.80 5.29 14.68 Q 5.14 14.56 4.49 14.36 "
    "Q 3.84 14.16 3.09 13.68 Q 2.34 13.20 1.98 12.85 Q 1.63 12.51 1.45 12.14 Q 1.27 11.76 1.25 11.38 "
    "Q 1.22 11.01 1.31 10.63 Q 1.40 10.25 1.68 9.79 Q 1.96 9.33 2.32 8.91 Q 2.68 8.49 3.03 8.24 Q 3.3"
    "8 7.98 4.26 7.57 Q 5.15 7.16 6.07 6.57 Q 6.98 5.98 7.20 5.72 Q 7.41 5.46 7.58 5.06 Q 7.75 4.66 7"
    ".89 4.41 Q 8.04 4.17 8.53 3.74 Q 9.01 3.31 9.48 3.04 Q 9.95 2.77 10.69 2.62 Z M 15.46 7.47 Q 15."
    "36 7.51 15.29 7.60 Q 15.22 7.68 14.82 8.54 Q 14.41 9.39 14.38 9.60 Q 14.35 9.80 14.43 9.97 Q 14."
    "52 10.14 14.93 10.32 Q 15.35 10.50 15.57 10.53 Q 15.78 10.57 16.39 10.44 Q 16.99 10.31 17.63 10."
    "25 Q 18.27 10.19 18.38 10.15 Q 18.49 10.11 18.50 10.04 Q 18.50 9.96 18.43 9.85 Q 18.36 9.74 17.7"
    "0 8.97 Q 17.03 8.21 16.57 7.87 Q 16.11 7.53 15.97 7.47 Q 15.83 7.42 15.69 7.42 Q 15.56 7.42 15.4"
    "6 7.47 Z M 8.13 7.83 Q 7.85 7.95 7.27 8.42 Q 6.69 8.90 6.31 9.35 Q 5.93 9.81 5.89 9.92 Q 5.85 10"
    ".04 5.89 10.13 Q 5.92 10.22 6.03 10.28 Q 6.14 10.34 6.31 10.37 Q 6.48 10.40 7.08 10.36 Q 7.68 10"
    ".33 8.10 10.35 Q 8.53 10.38 8.86 10.34 Q 9.19 10.31 9.34 10.22 Q 9.49 10.14 9.56 10.02 Q 9.62 9."
    "90 9.61 9.77 Q 9.61 9.64 9.36 9.00 Q 9.11 8.36 8.96 8.10 Q 8.80 7.85 8.71 7.80 Q 8.62 7.74 8.52 "
    "7.73 Q 8.41 7.72 8.13 7.83 Z M 9.7 10.9 C 10.1 13.8 13.9 13.8 14.3 10.9 L 14.2 10.35 C 13.8 12.9"
    " 10.2 12.9 9.8 10.35 Z"
)

# Solid parts, filled (and edged with the stroke) in the same colour.
_SPARKLE_SMALL = sparkle(18, 5.5, 2.6, 2.8)
ICON_FILLS = {
    "star_solid": star(12, 12.6, 10.1, 4.6),
    "cond_blinded": circle(12, 12, 2.9),
    # Charmed: hearts floating up, big to small
    "cond_charmed": _join(heart(8.66, 15.05, 0.693, -12), heart(17.83, 7.44, 0.425, 14), heart(19.84, 18.63, 0.246, 20)),
    # Frightened: someone clutching their head and screaming -- outline
    # hand-drawn over a photo, the gaps between arms and head kept open
    "cond_frightened": _FRIGHT,
    "cond_surprised": _join(circle(8.4, 13.6, 0.85), circle(15.6, 13.6, 0.85)),
    "cond_paralyzed": circle(9.6, 16.6, 1.7),
    "cond_prone": _PETER_FALL,
    "cond_petrified": rrect(5, 20.2, 14, 2.2, 0.4),
    "cond_poisoned": _join(circle(10, 15.6, 1.7), circle(14.2, 12.4, 1.1), circle(13.6, 17.6, 0.9)),

    "cond_stunned": _join(_bird(15.6, 11.6, 1.0), _bird(8.6, 5.6, 0.85, flip=True)),
    "cond_restrained": _join(*[capsule(12 + t * 0.7071, 12 - t * 0.7071, 8.4, 2.5, -45) for t in (-2.8, 8.4)]),
    # a figure traced in dots -- there, but not quite
    "cond_invisible": _join(*[circle(12 + 3.7 * math.cos(math.radians(a)), 7.6 + 3.7 * math.sin(math.radians(a)), 0.95)
                              for a in range(-90, 270, 45)],
                            *[circle(12 + 7.4 * math.cos(math.radians(a)), 20.6 + 6.8 * math.sin(math.radians(a)), 0.95)
                              for a in range(180, 361, 30)]),
    # pupils peeking out from under the drooping lids
    "cond_exhaustion": _join(*[arc(x, 9.4, 1.8, 1.8, 0, 180) + " Z" for x in (6.6, 17.4)]),
    # filled radar polygon: this character's (illustrative) scores
    "abilities": poly(*_hex_pts(12, 12.4, [6.4, 5.8, 3.6, 5.2, 3.7, 6.1])),
    # proficient, not, proficient
    "skills": _join(circle(5.6, 6, 2.3), circle(5.6, 18, 2.3)),
    "spells": sparkle(17.4, 6.6, 4.2, 4.5),
    "infusions": _join(sparkle(13.6, 3.7, 2.7, 3.0), sparkle(7.6, 4.4, 1.7, 1.9), sparkle(19.4, 4.6, 1.5, 1.7)),
    "magic": sparkle(18, 5.5, 3.3, 3.6),
    # the liquid, with bubbles in it (holes) and one rising above
    "potion": _join("M 7.3 15 L 16.7 15 L 19.1 18.6 Q 19.9 20.5 17.8 20.5 L 6.2 20.5 Q 4.1 20.5 4.9 18.6 Z",
                    hole(9.6, 18, 0.95), hole(13.4, 17.4, 0.75), hole(15.4, 19.2, 0.6), circle(12.4, 12.2, 0.85)),
    "paw": _join(ellipse(12, 16.4, 4.05, 3.45), ellipse(5.9, 10.9, 1.9, 2.3), ellipse(9.4, 7, 1.9, 2.35),
                 ellipse(14.6, 7, 1.9, 2.35), ellipse(18.1, 10.9, 1.9, 2.3)),
    "info": circle(12, 7.3, 1.4),
    "search": _capsule(15.4, 15.4, 20.3, 20.3, 1.75),
    "skull": _join(circle(9, 10.8, 2.3), circle(15, 10.8, 2.3)),
    "bolt": poly((13.9, 2.4), (5.6, 14), (11.2, 14), (10.1, 21.6), (18.4, 10), (12.8, 10)),
    "passive": _join(circle(8, 12, 1.45), circle(12, 12, 1.45), circle(16, 12, 1.45)),
    "effects": circle(12, 12, 3.7),
    "wagon": _join(circle(8, 18, 1.2), circle(16, 18, 1.2)),
    "dagger": circle(12, 20.2, 2.1),
    "ammo": poly((19.8, 4.2), (17.9, 11.2), (12.8, 6.1)),
    "long_rest": _moon_solid(),
    "inspiration": sparkle(12, 10, 3.0, 3.5),
    "experience": star(12, 15.3, 3.5, 1.6),
    "identity": circle(8.5, 9.9, 2.2),
    "toolkit": rrect(10.4, 12.2, 3.2, 3, 0.7),
    # a small candle flame in the glass, as a thin outline (see _outline)
    "lantern": _outline(_SMALL_FLAME),
    "medkit": poly((10.6, 9.6), (13.4, 9.6), (13.4, 12.6), (16.4, 12.6), (16.4, 15.4), (13.4, 15.4),
                   (13.4, 18.4), (10.6, 18.4), (10.6, 15.4), (7.6, 15.4), (7.6, 12.6), (10.6, 12.6)),
    "instrument": _xf_path(circle(-2.8, 0, 1.7), 11.2, 12.8, -45),
    "flame": "M 12.2 11.4 C 13.8 13.4 15.4 14.8 15.2 17.2 C 15 19.2 13.6 20.2 12 20.2 C 10.2 20.2 8.8 19 8.8 17.2 "
             "C 8.8 15.8 9.8 15 10.6 14.2 C 10.8 15.2 11.2 15.8 11.8 16 C 11.4 14.4 11.6 12.8 12.2 11.4 Z",

    "vial": "M 6.5 14.2 Q 9.2 12.8 12 14.2 Q 14.8 15.6 17.5 14.2 Q 17.6 19.1 12 19.1 Q 6.4 19.1 6.5 14.2 Z",
}


# Lines carved OUT of an icon after it's drawn (erased, CUT_WIDTH wide) --
# the detail inside a solid silhouette.
CUT_WIDTH = 0.8
CUT_WIDTHS = {"cond_frightened": 0.5}      # per-icon overrides: fainter lines
ICON_CUTS = {
    # faint lines (hand-drawn over the photo): the hands' edges, the elbow
    # creases and the sleeve hems; the neck is a crescent cut out of _FRIGHT
    "cond_frightened": _join("M 9.09 7.66 Q 9.44 5.10 9.41 4.71 Q 9.38 4.31 9.30 4.15 Q 9.22 3.99 9.25 3.88 Q 9.28 3.77 9.49 3.63 Q 9.69 3.49 9.79 3.02",
                             "M 13.48 3.05 Q 13.36 3.17 13.37 3.28 Q 13.39 3.39 13.71 3.52 Q 14.02 3.65 14.02 4.06 Q 14.02 4.47 14.12 4.91 Q 14.21 5.35 14.32 5.57 Q 14.43 5.79 14.78 6.28 Q 15.13 6.77 15.51 6.96",
                             "M 5.37 10.22 Q 5.05 10.94 4.85 11.19 Q 4.64 11.45 4.26 11.64",
                             "M 20.87 11.67  Q 20.21 11.54 19.48 10.78",
                             "M 4.39 14.19 Q 5.27 14.10 5.81 13.58 Q 6.35 13.06 6.47 12.49 Q 6.60 11.92 6.19 11.16",
                             "M 5.53 10.50  Q 5.65 10.75 6.13 11.13",
                             "M 19.39 14.26 Q 19.01 14.19 18.66 13.85 Q 18.32 13.50 17.95 12.90 Q 17.59 12.30 17.64 11.92 Q 17.68 11.54 17.78 11.37 Q 17.87 11.19 18.21 10.82 Q 18.54 10.44 18.88 10.41",
                             "M 19.04 10.25 L 19.33 10.66"),
    "cond_prone": _join(
        "M 14.73 5.89 Q 15.13 5.69 15.53 5.74 Q 15.94 5.79 16.29 6.04 Q 16.64 6.30 16.79 6.65 Q 16.95 7.00 16.84 7.61 Q 16.74 8.21 15.89 8.92 Q 15.03 9.63 15.18 9.93 Q 15.33 10.23 15.28 10.44 Q 15.23 10.64 14.88 10.54 Q 14.52 10.44 14.17 10.89 Q 13.82 11.34 13.61 11.39 Q 13.41 11.44 13.31 11.14 Q 13.21 10.84 12.86 10.94 Q 12.50 11.04 12.40 10.94 Q 12.30 10.84 12.35 10.64 Q 12.40 10.44 12.10 10.33 Q 11.80 10.23 11.80 10.08 Q 11.80 9.93 12.15 9.68 Q 12.50 9.43 12.61 9.12 Q 12.71 8.82 12.96 8.62 Q 13.21 8.42 14.02 6.50",
        "M 12.71 15.99 Q 12.81 15.68 13.56 15.79 Q 14.32 15.89 15.03 15.58 Q 15.73 15.28 16.39 15.28 Q 17.05 15.28 17.55 15.73 Q 18.06 16.19 18.06 16.74 Q 18.06 17.30 17.85 17.50",
        "M 18.46 15.68 Q 17.15 14.17 17.15 13.67 Q 17.15 13.16 17.45 12.15 Q 17.75 11.14 18.66 9.73",
        "M 11.80 7.00 Q 10.69 7.51 10.28 7.91 Q 9.88 8.32 9.68 8.62 Q 9.48 8.92 9.68 9.02 Q 9.88 9.12 9.83 9.33 Q 9.78 9.53 9.53 9.58 Q 9.27 9.63 9.12 9.83 Q 8.97 10.03 8.82 10.64 Q 8.67 11.24 8.67 11.95 Q 8.67 12.66 8.82 12.76 Q 8.97 12.86 8.97 13.16 Q 8.97 13.46 8.87 13.51 Q 8.77 13.56 8.87 13.82 Q 8.97 14.07 8.21 13.87 Q 7.46 13.67 7.00 13.72 Q 6.55 13.77 5.79 14.07 Q 5.04 14.37 4.73 14.78",
        "M 4.73 14.78 Q 5.94 13.97 6.80 13.87 Q 7.66 13.77 8.32 13.92 Q 8.97 14.07 9.17 14.42 Q 9.38 14.78 9.48 15.58",
        "M 3.42 14.88  Q 2.61 12.86 2.71 11.04"),
    # the band where the magnifying glass's handle meets the lens
    "search": line(16.9, 15.5, 15.5, 16.9),
}


# ── Class emblems ───────────────────────────────────────────────────────
# One solid emblem per class, shown on a disc in the class's colour where
# a character has no picture of their own (core/portrait.py). From
# game-icons.net, by Lorc and Delapouite, under CC BY 3.0 -- credited in
# the README's Credits, which both apps' Credits screens show. Converted
# from the 512-unit originals to this 24 grid with arcs as cubic curves,
# so they read like every other icon here (absolute M/L/C/Z, filled).
CLASS_EMBLEMS = {
    "Artificer": ("class_artificer", "lorc/gear-hammer"),
    "Barbarian": ("class_barbarian", "lorc/battle-axe"),
    "Bard": ("class_bard", "lorc/lyre"),
    "Blood Hunter": ("class_blood_hunter", "lorc/bloody-sword"),
    "Cleric": ("class_cleric", "lorc/holy-symbol"),
    "Druid": ("class_druid", "delapouite/oak-leaf"),
    "Fighter": ("class_fighter", "lorc/crossed-swords"),
    "Monk": ("class_monk", "lorc/fist"),
    "Paladin": ("class_paladin", "lorc/winged-sword"),
    "Ranger": ("class_ranger", "delapouite/bow-arrow"),
    "Rogue": ("class_rogue", "lorc/daggers"),
    "Sorcerer": ("class_sorcerer", "lorc/magic-swirl"),
    "Warlock": ("class_warlock", "delapouite/warlock-eye"),
    "Wizard": ("class_wizard", "lorc/pointy-hat"),
}
_EMBLEM_ART = {
    "class_artificer":
        "M 12.44 0.82 L 12.24 2.01 C 11.4 2 10.57 2.1 9.78 2.3 L 9.34 1.13 L 6.75 2.1 L 7.22 3.33 C 6.51 3.73 5.86 4.22 5.27 4.78 L 4.22 3.92 L 2.47 6.05 L 3.55 6.94 C 3.15 7.61 2.83 8.35 2.59 9.12 L 1.18 8.89 L 0.73 11.61 L 2.16 11.85 C 2.14 12.65 2.22 13.45 2.39 14.21 L 1.03 14.72 L 2 17.31 L 3.35 16.8 C 3.72 17.5 4.19 18.16 4.72 18.76 L 3.83 19.84 L 5.96 21.59 L 6.82 20.54 C 7.5 20.97 8.23 21.32 9.01 21.58 L 8.8 22.87 L 11.52 23.32 L 11.73 22.09 C 12.57 22.13 13.4 22.06 14.2 21.9 L 14.63 23.01 L 17.21 22.04 L 16.81 20.98 C 17.56 20.59 18.27 20.1 18.9 19.54 L 19.74 20.23 L 21.49 18.09 L 20.69 17.43 C 21.14 16.71 21.51 15.92 21.78 15.09 L 22.78 15.25 L 23.23 12.53 L 22.24 12.36 C 22.27 11.48 22.18 10.62 21.99 9.78 L 22.92 9.43 L 21.94 6.85 L 21 7.21 C 20.58 6.45 20.07 5.75 19.48 5.13 L 20.14 4.32 L 18.01 2.56 L 17.32 3.41 C 16.59 2.98 15.81 2.64 14.98 2.4 L 15.16 1.27 L 12.44 0.82 Z M 12.06 3.07 C 12.58 3.06 13.11 3.1 13.65 3.19 C 18.52 3.99 21.83 8.61 21.02 13.48 C 20.22 18.36 15.6 21.66 10.73 20.86 C 5.86 20.05 2.55 15.44 3.35 10.56 C 4.06 6.3 7.68 3.23 11.84 3.07 C 11.91 3.07 11.99 3.07 12.06 3.07 Z M 12.07 3.94 C 12 3.94 11.94 3.95 11.87 3.95 C 8.11 4.09 4.85 6.85 4.22 10.71 C 3.49 15.11 6.47 19.27 10.87 19.99 C 15.28 20.72 19.43 17.74 20.16 13.34 C 20.89 8.93 17.91 4.78 13.5 4.05 C 13.02 3.97 12.54 3.94 12.07 3.94 Z M 12.09 4.79 C 12.51 4.79 12.94 4.82 13.37 4.89 C 17.31 5.54 19.97 9.25 19.32 13.2 C 18.67 17.14 14.96 19.8 11.02 19.15 C 9.81 18.95 8.72 18.46 7.81 17.77 L 12.95 11.5 L 15.43 13.54 L 18.17 10.2 L 13.1 6.04 L 8.32 7.7 L 11.65 10.43 L 6.6 16.59 C 5.33 15.04 4.72 12.98 5.07 10.84 C 5.64 7.39 8.55 4.93 11.91 4.8 C 11.97 4.8 12.03 4.8 12.09 4.79 Z",
    "class_barbarian":
        "M 11.25 0.92 C 8.6 0.94 6.06 2.28 4.15 4.31 C 1.64 6.97 0.31 10.77 1.29 14.16 C 2.05 13.75 2.82 13.41 3.58 13.16 C 3.28 7.38 7.76 3.27 12.96 3.3 C 13.16 2.67 13.44 2.02 13.81 1.33 C 13.04 1.08 12.27 0.94 11.51 0.92 C 11.43 0.92 11.34 0.92 11.25 0.92 Z M 12.72 4.17 C 8.14 4.25 4.28 7.78 4.45 12.9 C 4.96 12.78 5.47 12.69 5.96 12.65 C 6.65 12.59 7.31 12.63 7.92 12.76 L 13.05 7.64 C 12.8 7.07 12.65 6.46 12.61 5.82 C 12.57 5.29 12.61 4.74 12.73 4.17 C 12.73 4.17 12.72 4.17 12.72 4.17 Z M 15.57 7.02 L 14.78 7.81 L 16.21 9.23 L 17 8.45 L 15.57 7.02 Z M 13.83 8.09 L 8.23 13.69 L 10.32 15.78 L 15.92 10.19 L 13.83 8.09 Z M 22.73 10.26 C 22.05 10.62 21.4 10.9 20.78 11.1 C 20.81 16.31 16.69 20.8 10.9 20.49 C 10.65 21.25 10.31 22.01 9.9 22.77 C 13.29 23.75 17.09 22.42 19.75 19.91 C 22.43 17.4 23.9 13.79 22.73 10.26 Z M 16.35 10.99 L 11.28 16.06 C 11.43 16.7 11.47 17.38 11.42 18.1 C 11.38 18.59 11.29 19.1 11.16 19.62 C 16.29 19.8 19.83 15.92 19.9 11.33 C 19.32 11.45 18.77 11.49 18.24 11.46 C 17.57 11.42 16.94 11.25 16.35 10.99 Z M 7.95 14.64 L 0.94 21.64 L 0.94 23.16 L 2.29 23.16 L 9.37 16.07 L 7.95 14.64 Z",
    "class_bard":
        "M 5.09 1.64 C 4.39 1.65 3.53 1.9 2.89 2.38 C 2.39 2.77 2.01 3.29 1.9 4 C 1.91 3.99 1.92 3.99 1.93 3.98 C 1.89 4.11 1.87 4.25 1.87 4.4 C 1.87 5.2 2.52 5.85 3.32 5.85 C 3.99 5.85 4.55 5.39 4.72 4.78 C 4.72 4.77 4.72 4.76 4.72 4.76 C 4.74 4.66 4.76 4.57 4.76 4.49 C 4.76 4.47 4.76 4.45 4.77 4.44 C 4.77 4.43 4.77 4.43 4.77 4.42 C 4.77 4.41 4.77 4.41 4.77 4.4 C 4.77 4.33 4.76 4.26 4.75 4.19 C 4.69 3.81 4.43 3.62 4.16 3.54 C 3.76 3.44 3.27 3.57 3.05 4.39 L 3.03 4.39 C 2.91 3.47 3.38 2.99 3.93 2.85 C 4.05 2.82 4.17 2.8 4.29 2.8 C 4.72 2.81 5.16 3.03 5.44 3.61 C 5.45 3.61 5.45 3.62 5.46 3.63 C 5.7 4.35 5.56 5.66 5.3 6.33 C 4.96 7.21 4.25 8.23 3.06 9.4 C 0.33 12.11 0.19 15.46 1.87 18.23 C 3.56 20.99 7.13 23.14 11.93 23.14 C 16.72 23.14 20.29 20.99 21.98 18.23 C 23.66 15.47 23.52 12.12 20.81 9.42 L 20.79 9.4 L 20.79 9.4 C 19.6 8.23 18.89 7.21 18.55 6.33 C 18.31 5.56 18.13 4.32 18.43 3.63 C 18.43 3.63 18.43 3.62 18.44 3.61 C 18.44 3.61 18.44 3.61 18.44 3.61 C 18.73 3.03 19.17 2.81 19.59 2.8 C 19.71 2.8 19.83 2.82 19.95 2.85 C 20.5 2.99 20.97 3.47 20.86 4.39 L 20.84 4.39 C 20.62 3.57 20.12 3.44 19.72 3.54 C 19.52 3.6 19.32 3.72 19.21 3.94 C 19.21 3.95 19.21 3.95 19.21 3.95 C 19.16 4.09 19.14 4.24 19.14 4.4 C 19.14 5.2 19.79 5.85 20.59 5.85 C 21.39 5.85 22.04 5.2 22.04 4.4 C 22.04 4.19 21.99 4 21.92 3.82 C 21.78 3.2 21.42 2.74 20.96 2.38 C 20.28 1.86 19.35 1.62 18.62 1.64 C 17.99 1.67 17.45 1.84 17.06 2.14 C 16.9 2.26 16.76 2.41 16.65 2.58 C 13.39 4.24 10.14 4.39 6.88 2.21 C 6.85 2.19 6.82 2.16 6.79 2.14 C 6.4 1.84 5.86 1.67 5.23 1.64 C 5.19 1.64 5.14 1.64 5.09 1.64 Z M 7.57 4.13 C 7.86 4.26 8.16 4.37 8.46 4.46 L 8.46 19.14 C 7.02 18.75 5.74 18.11 4.83 17.2 C 4.03 16.41 3.51 15.39 3.48 14.22 C 3.44 13.05 3.86 11.75 4.83 10.35 C 6.77 7.55 7.51 5.49 7.57 4.13 Z M 16.29 4.2 C 16.36 5.56 17.11 7.59 19.02 10.35 C 19.99 11.75 20.41 13.05 20.38 14.22 C 20.34 15.39 19.82 16.41 19.02 17.2 C 18.13 18.09 16.89 18.72 15.5 19.11 L 15.5 4.45 C 15.76 4.37 16.02 4.29 16.29 4.2 Z M 14.62 4.67 L 14.62 19.32 C 14.23 19.39 13.84 19.45 13.44 19.5 L 13.44 4.88 C 13.83 4.83 14.23 4.76 14.62 4.67 Z M 9.33 4.71 C 9.73 4.8 10.13 4.87 10.52 4.91 L 10.52 19.51 C 10.12 19.47 9.72 19.41 9.33 19.34 L 9.33 4.71 Z M 12.57 4.97 L 12.57 19.56 C 12.35 19.57 12.14 19.58 11.93 19.58 C 11.75 19.58 11.57 19.57 11.4 19.57 L 11.4 4.98 C 11.79 5 12.18 4.99 12.57 4.97 Z",
    "class_blood_hunter":
        "M 1.65 1.68 C 1.38 1.67 1.11 1.81 0.96 2.06 C 0.75 2.43 0.88 2.9 1.25 3.11 C 1.47 3.24 1.74 3.24 1.95 3.14 L 5.17 4.99 L 3.77 7.42 L 5.11 8.19 C 5.41 5.88 6.42 3.97 8.33 2.58 L 6.99 1.8 L 5.6 4.23 L 2.39 2.38 C 2.37 2.14 2.24 1.91 2.01 1.78 C 1.9 1.71 1.77 1.68 1.65 1.68 Z M 8.82 5.04 L 7.05 5.07 L 18.84 11.85 L 18.4 12.61 L 6.52 5.77 L 7.45 7.42 C 7.63 7.51 8.85 8.09 10.25 9.01 C 11.69 9.94 13.25 11.12 13.74 12.51 C 13.95 12.61 15.22 13.23 17 13.81 C 18.78 14.38 20.94 14.82 22.62 14.54 C 22.01 12.88 20.53 11.25 19.13 10.04 C 17.83 8.92 16.69 8.18 16.36 7.98 C 14.91 8.26 13.12 7.48 11.59 6.69 C 10.1 5.92 8.99 5.15 8.82 5.04 Z M 7.56 8.45 C 7.82 9.27 8.04 10.31 8.24 11.48 L 8.24 15.1 L 9.11 15.1 L 9.11 13.13 C 9.8 11.79 11.03 12.98 11.49 15.64 L 11.49 23.19 L 12.37 23.19 L 12.37 15.74 C 12.96 15.13 13.68 15.92 14.19 17.26 L 14.19 18.9 L 15.07 18.9 L 15.07 17.7 C 15.87 16.73 17.25 17.43 17.88 20 L 17.88 23.14 L 18.76 23.14 L 18.76 19.99 C 19.58 17.27 21.06 16.04 22.24 15.48 C 20.43 15.65 18.41 15.18 16.73 14.64 C 14.72 13.99 13.18 13.22 13.18 13.22 L 13.01 13.13 L 12.96 12.94 C 12.7 11.98 11.23 10.69 9.77 9.74 C 8.92 9.18 8.09 8.73 7.56 8.45 Z M 8.68 16.96 C 8.13 16.96 7.69 17.4 7.69 17.95 C 7.69 18.49 8.13 18.94 8.68 18.94 C 9.22 18.94 9.66 18.49 9.66 17.95 C 9.66 17.4 9.22 16.96 8.68 16.96 Z M 21.98 17.31 C 21.98 17.31 20.99 19.78 20.99 20.33 C 20.99 20.87 21.43 21.32 21.98 21.32 C 22.52 21.32 22.97 20.87 22.97 20.33 C 22.97 19.78 21.98 17.31 21.98 17.31 Z M 14.63 19.97 C 14.09 19.97 13.64 20.42 13.64 20.96 C 13.64 21.51 14.09 21.95 14.63 21.95 C 15.18 21.95 15.62 21.51 15.62 20.96 C 15.62 20.42 15.18 19.97 14.63 19.97 Z",
    "class_cleric":
        "M 12.07 1.1 C 8.96 1.1 6.44 3.6 6.44 6.69 C 6.44 7.57 6.64 8.41 7.01 9.15 L 7.01 9.15 L 7.1 9.32 C 7.11 9.34 7.12 9.36 7.13 9.38 L 9.25 13.32 L 5.06 11.09 L 5.06 21.15 L 7.93 19.62 L 11.56 12.02 C 10.76 10.48 9.28 7.51 9.28 6.4 C 9.28 4.87 10.53 3.63 12.07 3.63 C 13.61 3.63 14.85 4.87 14.85 6.4 C 14.85 7.83 12.42 12.33 12.13 12.87 L 9.23 18.93 L 9.25 18.92 L 9.12 19.17 L 7.25 23.08 L 17.13 23.08 L 14.88 18.92 L 19.08 21.15 L 19.08 11.09 L 16.19 12.63 L 11.66 20.44 L 13.63 20.44 L 13.63 21.32 L 10.14 21.32 L 10.52 20.66 L 16.28 10.74 L 17.02 9.36 L 17.13 9.15 L 17.13 9.15 C 17.49 8.41 17.7 7.57 17.7 6.69 C 17.7 3.6 15.18 1.1 12.07 1.1 Z M 12.07 4.51 C 11.03 4.51 10.2 5.34 10.2 6.36 C 10.2 7.39 11.03 8.22 12.07 8.22 C 13.11 8.22 13.94 7.39 13.94 6.36 C 13.94 5.34 13.11 4.51 12.07 4.51 Z",
    "class_druid":
        "M 4.32 1.24 C 4.1 1.24 3.88 1.28 3.65 1.35 C 2.72 1.66 1.7 4.14 3.3 6.65 C 3.73 7.33 1.38 8.49 1.81 9.79 C 2.39 11.54 6.47 10.73 7.07 11.77 C 7.37 12.3 3.33 14.08 4.74 15.6 C 6.52 17.51 8.3 16.26 11.23 16.71 C 12.39 16.89 10 19.68 11.75 20.77 C 13.62 21.93 17.32 20.86 19.29 19.82 C 18.82 19.25 18.35 18.69 17.88 18.13 C 16.31 18.61 14.51 18.87 12.9 18.77 C 14.6 18.46 15.96 18.1 17.35 17.5 C 16.34 16.3 15.32 15.1 14.28 13.92 C 12.56 14.26 9.42 14.78 6.47 14.57 C 6.88 14.51 11.66 13.87 13.73 13.28 C 13.35 12.85 12.97 12.43 12.59 12 C 12.15 11.45 11.72 10.89 11.28 10.34 C 11.04 10.04 10.8 9.73 10.56 9.43 L 10.55 9.46 C 9.09 9.55 6.32 9.61 3.85 8.96 C 4.2 8.96 8.21 9.04 10.04 8.79 C 9.26 7.82 8.51 6.9 7.86 6.13 C 7.53 5.74 7.23 5.39 6.97 5.09 L 6.97 5.09 C 8.16 6.18 9.32 7.31 10.46 8.48 C 11.19 7.35 12 5.83 12.41 4.7 C 12.48 6.08 11.66 7.83 11.12 9.17 C 12.17 10.28 13.2 11.41 14.22 12.56 C 15.16 11.44 16.28 9.73 16.79 8.64 C 16.6 9.86 15.3 11.79 14.68 13.09 C 15.86 14.43 17.02 15.79 18.16 17.16 C 18.8 16.34 19.49 15.27 19.84 14.47 C 19.9 15.49 19.16 16.78 18.68 17.77 L 18.67 17.77 C 19.12 18.3 19.57 18.84 20.02 19.38 C 20.16 19.28 20.28 19.18 20.38 19.09 C 21.85 17.66 22.08 15.36 21.21 13.63 C 20.63 12.46 17.93 13.23 17.59 12.51 C 17.17 11.61 20.01 8.94 18.91 7.6 C 18.14 6.65 15.39 7.69 14.91 6.84 C 14.15 5.48 16.23 3.33 13.89 2.19 C 12.65 1.58 11.72 2.44 9.75 4.25 C 8.76 5.17 6.84 1.29 4.42 1.24 C 4.39 1.24 4.36 1.24 4.32 1.24 Z M 20.51 20.1 L 19.86 20.63 L 21.59 22.76 L 22.24 22.23 L 20.51 20.1 Z",
    "class_fighter":
        "M 0.93 0.68 C 3.72 5.94 7.61 10.16 11.81 14.4 L 11.98 14.57 L 11.99 14.57 C 13.01 15.6 14.05 16.63 15.1 17.68 C 14.22 18.37 13.27 19 12.29 19.57 L 13.63 20.9 L 16.85 17.68 C 18.83 18.98 20.42 20.67 21.73 22.64 L 23.04 21.33 C 21.05 20.04 19.31 18.5 18.07 16.46 L 21.3 13.23 L 19.97 11.89 C 19.45 12.91 18.82 13.86 18.12 14.73 C 16.06 12.68 14.06 10.71 12.02 8.85 C 12.01 8.84 12 8.83 11.99 8.82 C 8.61 5.75 5.09 3 0.93 0.68 Z M 23.04 0.68 C 19.15 2.85 15.82 5.4 12.64 8.23 L 13.71 9.24 L 16.37 6.58 L 16.99 7.2 L 14.35 9.84 L 15.5 10.93 C 18.4 7.79 21.01 4.51 23.04 0.68 Z M 7.6 6.58 L 17 15.98 C 16.8 16.19 16.59 16.39 16.37 16.59 L 6.98 7.2 L 7.6 6.58 Z M 4 11.89 L 2.67 13.23 L 5.9 16.46 C 4.67 18.5 2.92 20.04 0.93 21.33 L 2.24 22.64 C 3.55 20.67 5.14 18.98 7.12 17.68 L 10.34 20.9 L 11.68 19.57 C 10.7 19 9.76 18.37 8.87 17.68 C 9.71 16.84 10.54 16.02 11.36 15.19 L 10.2 13.99 L 7.6 16.59 C 7.39 16.39 7.18 16.19 6.97 15.98 L 9.59 13.36 L 8.44 12.17 C 7.58 13.01 6.72 13.86 5.85 14.73 C 5.15 13.86 4.52 12.91 4 11.89 Z",
    "class_monk":
        "M 10.65 1.02 C 10.56 1.02 10.48 1.02 10.39 1.03 C 9.67 1.07 8.95 1.28 8.54 1.54 L 8.54 4.97 C 8.67 4.96 8.81 4.96 8.95 4.96 C 10.04 4.96 11.15 5.11 12.15 5.41 L 12.16 1.3 C 11.83 1.14 11.26 1.02 10.65 1.02 Z M 14.44 1.45 C 13.88 1.46 13.35 1.56 13.03 1.71 L 13.03 5.35 L 13.03 5.71 C 14.83 6.44 16.07 7.7 15.78 9.4 L 15.74 9.67 L 15.48 9.75 C 14.66 9.99 13.84 10.2 13.03 10.37 L 13.03 11.56 C 14.23 11.52 15.44 11.43 16.65 11.27 L 16.65 1.99 C 16.26 1.73 15.55 1.51 14.83 1.46 C 14.7 1.45 14.56 1.45 14.44 1.45 Z M 6.71 2.17 C 6.66 2.17 6.6 2.17 6.55 2.17 C 6.35 2.18 6.15 2.19 5.94 2.22 C 5.21 2.34 4.47 2.63 4.05 2.95 L 4.05 6.37 C 4.93 5.63 6.24 5.19 7.66 5.03 L 7.66 2.31 C 7.44 2.23 7.1 2.18 6.71 2.17 Z M 18.83 2.33 C 18.32 2.34 17.85 2.42 17.56 2.55 L 17.56 11.14 C 18.73 10.95 19.91 10.7 21.08 10.37 L 21.17 2.94 C 20.78 2.67 20.06 2.43 19.34 2.35 C 19.17 2.34 18.99 2.33 18.83 2.33 Z M 8.38 5.81 C 5.87 5.84 3.63 6.77 3.79 8.93 C 4.54 8.75 5.24 8.66 5.9 8.65 C 7.53 8.62 8.91 9.1 9.99 9.94 C 11.62 9.79 13.27 9.47 14.94 8.99 C 14.94 7.05 11.46 5.77 8.38 5.81 Z M 6.09 9.5 C 6.03 9.5 5.97 9.5 5.91 9.5 C 5.1 9.52 4.2 9.69 3.21 10.02 C 3.48 12.54 4.44 15 5.95 16.74 C 6.24 17.07 6.55 17.38 6.88 17.66 C 8.26 18.09 10.13 18.26 12.07 18.22 C 12.24 15.61 11.66 13.15 10.37 11.53 C 9.37 10.29 7.97 9.5 6.09 9.5 Z M 12.15 10.54 C 11.72 10.62 11.28 10.68 10.84 10.74 C 10.91 10.82 10.98 10.9 11.05 10.99 C 11.2 11.17 11.34 11.36 11.47 11.56 C 11.93 11.57 12.4 11.57 12.87 11.56 L 12.15 11.56 L 12.15 10.54 Z M 21.15 11.26 C 18.08 12.1 14.98 12.45 11.97 12.45 C 12.76 14.09 13.08 16.11 12.95 18.19 C 14.94 18.1 16.94 17.81 18.49 17.45 C 19.74 15.91 20.71 13.83 21.15 11.26 Z M 18.77 18.28 C 16.98 18.71 14.65 19.03 12.36 19.09 C 10.12 19.16 7.94 18.99 6.29 18.38 L 6.29 22.08 C 7.56 22.67 9.87 23.03 12.26 23.03 C 14.66 23.04 17.14 22.69 18.77 22.06 L 18.77 18.28 Z",
    "class_paladin":
        "M 11.57 0.87 L 11.57 5.62 C 11.94 5.63 12.32 5.63 12.69 5.62 L 12.69 0.87 L 11.57 0.87 Z M 8.19 6.05 L 8.19 7.49 L 16.08 7.49 L 16.08 6.05 C 13.46 6.65 10.77 6.64 8.19 6.05 Z M 1.14 7.69 L 1.58 9.46 L 7.78 9.83 L 8.22 9.86 L 8.19 10.3 C 8.06 12.09 8.43 13.99 9.38 15.57 L 9.74 8.71 L 1.14 7.69 Z M 22.85 7.69 L 14.52 8.68 L 14.85 15.14 C 15.62 13.65 15.92 11.93 15.81 10.3 L 15.78 9.86 L 16.22 9.83 L 22.42 9.46 L 22.85 7.69 Z M 10.64 8.37 L 10.14 17.96 L 10.14 20.03 L 12.22 23.15 L 14.23 20.09 L 13.62 8.37 L 12.57 8.37 L 12.57 20.13 L 11.69 20.13 L 11.69 8.37 L 10.64 8.37 Z M 1.79 10.35 C 1.95 10.87 2.17 11.43 2.42 11.98 L 7.31 11.58 C 7.3 11.28 7.29 10.98 7.3 10.68 L 1.79 10.35 Z M 22.2 10.35 L 16.69 10.68 C 16.7 10.98 16.7 11.28 16.68 11.58 L 21.58 11.98 C 21.83 11.43 22.04 10.87 22.2 10.35 Z M 7.4 12.46 L 2.82 12.83 C 3.07 13.34 3.35 13.84 3.65 14.32 L 7.59 13.46 C 7.51 13.13 7.45 12.79 7.4 12.46 Z M 16.6 12.46 C 16.55 12.79 16.48 13.13 16.4 13.46 L 20.34 14.32 C 20.64 13.84 20.92 13.34 21.18 12.83 L 16.6 12.46 Z M 7.84 14.31 L 4.16 15.11 C 4.47 15.57 4.8 16 5.13 16.4 L 8.18 15.16 C 8.05 14.88 7.94 14.6 7.84 14.31 Z M 16.16 14.31 C 16.06 14.6 15.95 14.88 15.82 15.16 L 18.86 16.4 C 19.19 16 19.52 15.57 19.83 15.11 L 16.16 14.31 Z",
    "class_ranger":
        "M 15.55 0.96 C 15.52 0.96 15.49 0.96 15.47 0.97 C 14.17 1.51 13.25 3.67 14.06 4.57 C 15.64 6.39 17.48 7.17 18.29 10.59 C 18.41 11.53 18.35 12.47 18.29 13.41 C 17.48 16.83 15.64 17.61 14.06 19.43 C 13.25 20.33 14.17 22.49 15.47 23.03 C 15.89 23.2 16.78 21.8 16.49 21.84 C 15.72 21.96 14.71 20.86 15.15 20.49 C 16.96 18.96 20.1 15.8 19.86 14.13 C 19.75 13.43 19.42 12.71 19.12 12 C 19.42 11.29 19.75 10.57 19.86 9.87 C 20.1 8.2 16.96 5.04 15.15 3.51 C 14.71 3.14 15.72 2.04 16.49 2.16 C 16.76 2.2 16 0.97 15.55 0.96 Z M 7.12 1.14 L 6.12 3.65 L 7.12 4.65 L 8.13 3.65 Z M 6.7 5.42 L 6.7 19.33 L 7.12 18.9 L 7.55 19.33 L 7.55 5.42 L 7.42 5.55 L 7.12 5.85 Z M 14.2 5.89 L 14.2 18.11 L 15.05 17.29 L 15.05 6.71 Z M 7.12 20.1 L 6.05 21.17 L 6.05 22.98 L 7.12 21.9 L 8.2 22.98 L 8.2 21.17 Z",
    "class_rogue":
        "M 11.99 0.9 C 11.53 0.9 11.06 1.01 10.61 1.22 L 10.61 1.88 L 13.37 1.88 L 13.37 1.22 C 12.93 1 12.46 0.89 11.99 0.9 Z M 3.05 1.56 C 2.29 1.57 1.57 1.83 0.98 2.33 L 1.15 2.98 L 3.82 2.26 L 3.64 1.62 C 3.44 1.59 3.25 1.56 3.05 1.56 Z M 20.94 1.56 C 20.74 1.56 20.54 1.59 20.35 1.62 L 20.17 2.26 L 22.84 2.98 L 23.01 2.33 C 22.42 1.83 21.7 1.57 20.94 1.56 Z M 11.28 2.68 L 11.28 7.33 C 11.26 7.38 11.24 7.44 11.22 7.49 L 12.73 7.49 C 12.72 7.47 12.71 7.44 12.7 7.42 L 12.7 2.68 L 11.28 2.68 Z M 3.37 3.21 L 2.01 3.57 L 3.23 8.15 C 3.23 8.18 3.23 8.2 3.23 8.23 L 4.68 7.83 C 4.65 7.79 4.61 7.74 4.58 7.7 L 3.37 3.21 Z M 20.61 3.21 L 19.41 7.7 C 19.38 7.74 19.34 7.79 19.31 7.84 L 20.76 8.23 C 20.76 8.2 20.76 8.18 20.75 8.15 L 21.98 3.57 L 20.61 3.21 Z M 10.76 8.37 C 10.42 8.99 9.73 9.41 8.91 9.57 L 8.91 10.08 C 9.52 9.99 10.13 9.93 10.74 9.89 C 10.94 9.39 11.43 9.04 11.99 9.04 C 12.56 9.04 13.05 9.4 13.24 9.9 C 13.85 9.94 14.46 10 15.07 10.08 L 15.07 9.57 C 14.26 9.41 13.56 8.99 13.22 8.37 L 10.76 8.37 Z M 5.35 8.56 L 2.97 9.2 C 2.81 9.89 2.25 10.48 1.5 10.84 L 1.63 11.33 C 2.2 11.1 2.77 10.88 3.35 10.69 C 3.41 10.15 3.79 9.67 4.34 9.53 C 4.42 9.5 4.51 9.49 4.6 9.48 C 5.06 9.46 5.5 9.67 5.76 10.03 C 6.36 9.91 6.97 9.81 7.58 9.74 L 7.45 9.25 C 6.62 9.31 5.84 9.08 5.35 8.56 Z M 18.64 8.56 C 18.15 9.08 17.37 9.31 16.54 9.25 L 16.41 9.74 C 17.02 9.81 17.63 9.91 18.23 10.03 C 18.49 9.67 18.93 9.46 19.39 9.48 C 19.48 9.49 19.57 9.5 19.65 9.53 C 20.2 9.67 20.58 10.15 20.64 10.69 C 21.22 10.88 21.79 11.1 22.36 11.33 L 22.49 10.84 C 21.74 10.48 21.18 9.89 21.02 9.2 L 18.64 8.56 Z M 11.99 9.91 C 11.73 9.91 11.53 10.11 11.53 10.37 C 11.53 10.63 11.73 10.83 11.99 10.83 C 12.25 10.83 12.45 10.63 12.45 10.37 C 12.45 10.11 12.25 9.91 11.99 9.91 Z M 4.7 10.36 C 4.69 10.36 4.67 10.36 4.66 10.36 C 4.63 10.36 4.59 10.37 4.56 10.37 C 4.31 10.44 4.17 10.69 4.24 10.94 C 4.3 11.19 4.55 11.33 4.8 11.26 C 5.05 11.2 5.19 10.95 5.13 10.7 C 5.08 10.51 4.93 10.38 4.75 10.36 C 4.73 10.36 4.72 10.36 4.7 10.36 Z M 19.29 10.36 C 19.27 10.36 19.26 10.36 19.24 10.36 C 19.06 10.38 18.91 10.51 18.86 10.7 C 18.8 10.95 18.94 11.2 19.19 11.26 C 19.44 11.33 19.68 11.19 19.75 10.94 C 19.82 10.69 19.68 10.44 19.43 10.37 C 19.38 10.36 19.33 10.36 19.29 10.36 Z M 10.71 10.77 C 10.55 10.78 10.39 10.79 10.23 10.8 C 9.43 14.97 10.01 19.6 11.98 23.11 C 13.96 19.1 14.57 14.87 13.74 10.81 C 13.58 10.8 13.42 10.79 13.26 10.78 C 13.14 11.18 12.82 11.5 12.43 11.63 L 12.43 19.23 L 11.55 19.23 L 11.55 11.63 C 11.16 11.49 10.84 11.17 10.71 10.77 Z M 6.49 10.78 C 6.33 10.81 6.17 10.84 6.02 10.87 C 6 11.29 5.78 11.69 5.43 11.92 L 7.4 19.26 L 6.55 19.49 L 4.58 12.15 C 4.17 12.12 3.78 11.89 3.56 11.54 C 3.4 11.59 3.25 11.64 3.1 11.7 C 3.35 15.83 5.04 19.76 7.99 23.12 C 8.98 19.22 8.35 14.6 6.49 10.78 Z M 17.5 10.78 C 15.64 14.6 15 19.22 16 23.12 C 18.95 19.76 20.63 15.83 20.89 11.7 C 20.73 11.64 20.58 11.59 20.43 11.54 C 20.2 11.89 19.82 12.12 19.4 12.15 L 17.44 19.49 L 16.59 19.26 L 18.56 11.92 C 18.21 11.69 17.99 11.29 17.97 10.87 C 17.81 10.84 17.66 10.81 17.5 10.78 Z",
    "class_sorcerer":
        "M 11.62 0.88 C 6.47 0.82 0.93 4.54 0.92 11.46 L 1.93 9.05 C 1.48 12.44 1.56 15.95 3.75 18.55 L 1.79 17.69 C 3.63 20.96 7.71 21.95 11.21 22.02 C 5.82 20.15 3.18 16.04 3 11.55 C 2.68 1.63 15.21 1.35 18.97 8 C 18.81 7.09 18.57 6.2 18.24 5.37 C 21.87 9.55 21.02 15.44 17.24 17.23 C 16.1 17.42 14.95 17.8 14.38 18.12 C 11.64 19.71 14.09 24.06 16.88 22.45 C 17.32 22.19 17.97 21.63 18.59 20.98 C 21.61 18.19 23.19 15.43 22.95 12.12 C 22.65 13.48 22.05 14.83 21.28 16.09 C 24.24 9.21 21.66 3.72 14.49 1.96 C 15.06 2.24 15.6 2.6 16.08 3.06 C 13.39 1.94 9.93 2 7.32 3.22 C 8.64 1.99 10.36 1.17 12.11 0.9 C 11.95 0.89 11.78 0.88 11.62 0.88 Z M 10.69 8.39 L 9.76 13.1 C 9.62 13.28 9.5 13.42 9.34 13.57 L 8.13 11.27 L 7.07 11.83 L 8.54 14.68 C 8.75 15.22 9.01 15.65 9.25 16.02 C 10.56 18.03 12.27 17.67 13.72 16.47 L 17.81 14.2 L 17.21 13.14 L 14.11 14.87 C 14.04 14.73 13.96 14.57 13.87 14.43 L 17.05 11.38 L 16.23 10.51 L 13.12 13.49 C 13.01 13.39 12.92 13.28 12.8 13.19 L 14.91 9.53 L 13.85 8.91 L 11.7 12.58 C 11.52 12.52 11.33 12.48 11.15 12.45 L 11.89 8.62 L 10.69 8.39 Z",
    "class_warlock":
        "M 12 0.75 L 10.5 6 L 12 7.5 L 13.5 6 L 12 0.75 Z M 3 4.5 L 4.5 8.25 L 7.5 9 L 3 4.5 Z M 21 4.5 L 16.5 9 L 19.5 8.25 L 21 4.5 Z M 12 8.25 L 9 10.5 L 3 12 C 6.75 12.75 9 16.5 12 18 C 15 16.5 17.27 12.83 21 12 L 15 10.67 L 12 8.25 Z M 10.15 10.72 L 11.48 11.13 L 11.13 12.12 L 12 14.57 L 12.87 12.12 L 12.52 11.13 L 13.85 10.72 C 14.55 11.23 15 12.03 15 12.94 C 15 14.5 13.66 15.75 12 15.75 C 10.34 15.75 9 14.5 9 12.94 C 9 12.03 9.45 11.23 10.15 10.72 Z M 4.5 15.75 L 1.5 18 L 0.75 21 L 2.25 19.5 L 5.25 17.25 C 5.25 17.25 4.5 15.96 4.5 15.75 Z M 19.5 15.75 L 18.75 17.25 L 21.75 19.5 L 23.25 21 L 22.5 18 L 19.5 15.75 Z M 6.75 18.75 L 6 21.75 L 8.25 19.5 L 6.75 18.75 Z M 12 18.75 L 9.75 19.5 L 12 23.25 L 14.25 19.5 L 12 18.75 Z M 17.25 18.75 L 15.75 19.5 L 18 21.75 L 17.25 18.75 Z",
    "class_wizard":
        "M 19.51 1.99 C 16.81 2.01 14.59 3.2 12.72 5.03 C 10.75 6.95 9.2 9.6 8.03 12.32 C 8.07 12.53 8.17 12.74 8.36 12.96 C 8.6 13.24 8.98 13.53 9.45 13.78 C 10.39 14.3 11.69 14.7 12.99 14.93 C 14.29 15.16 15.59 15.22 16.51 15.09 C 16.97 15.03 17.33 14.91 17.53 14.78 C 17.73 14.66 17.76 14.6 17.76 14.47 L 17.79 14.47 C 17.63 12.46 17.51 10.31 17.8 8.29 C 17.93 7.35 18.16 6.44 18.51 5.59 C 17.03 7.06 15.56 8.65 14.44 10.03 C 16.1 6.73 18.48 4.34 21.06 2.11 C 20.52 2.02 20 1.98 19.51 1.99 Z M 7.28 11.2 C 7.18 11.2 7.09 11.2 6.99 11.2 C 6.88 11.2 6.76 11.21 6.65 11.21 C 5.57 11.24 4.58 11.35 3.75 11.55 C 2.65 11.81 1.85 12.24 1.46 12.77 C 1.07 13.29 0.99 13.92 1.42 14.9 C 2.96 18.43 6.91 21.01 11.16 21.87 C 15.41 22.72 19.88 21.87 22.52 18.74 C 23.15 17.98 23.23 17.36 22.98 16.71 C 22.73 16.06 22.07 15.36 21.07 14.71 C 20.38 14.25 19.54 13.83 18.6 13.44 C 18.67 14.5 18.77 15.54 18.84 16.53 L 18.84 16.54 C 18.87 17.08 18.58 17.55 18.17 17.85 C 17.75 18.15 17.22 18.32 16.6 18.43 C 15.37 18.65 13.79 18.59 12.22 18.33 C 10.66 18.07 9.13 17.61 7.99 16.96 C 7.43 16.63 6.95 16.26 6.64 15.81 C 6.32 15.36 6.18 14.8 6.33 14.25 L 6.33 14.23 L 6.34 14.21 C 6.7 13.22 7.1 12.2 7.56 11.21 C 7.47 11.2 7.37 11.2 7.28 11.2 Z M 7.59 13.39 C 7.44 13.76 7.3 14.12 7.17 14.48 C 7.1 14.78 7.15 15.02 7.36 15.31 C 7.56 15.6 7.93 15.91 8.43 16.2 C 9.42 16.76 10.88 17.22 12.37 17.47 C 13.85 17.72 15.37 17.76 16.45 17.57 C 16.99 17.48 17.41 17.32 17.66 17.14 C 17.9 16.96 17.98 16.82 17.96 16.59 C 17.94 16.26 17.91 15.93 17.89 15.59 C 17.54 15.78 17.11 15.89 16.63 15.96 C 15.57 16.11 14.21 16.04 12.84 15.79 C 11.46 15.55 10.09 15.13 9.03 14.55 C 8.5 14.26 8.04 13.93 7.7 13.53 C 7.66 13.48 7.62 13.44 7.59 13.39 Z",
}
ICON_FILLS.update(_EMBLEM_ART)
ICON_PATHS.update({name: "" for name in _EMBLEM_ART})   # solid only: no outline


_center_icons()


# ── Android export ──────────────────────────────────────────────────────
# The Android UI reads the same artwork from a generated QML JavaScript
# library (QML can't import Python modules). Regenerated by
# packaging/android/clean_build_android.sh before every build, and by
# hand with:  python3 -m dnd_app.data.icon_data
QML_JS_PATH = "dnd_app/ui_android/qml/imports/Mimic/IconData.js"


def qml_js() -> str:
    import json
    return (
        "// GENERATED from dnd_app/data/icon_data.py -- do not edit by hand.\n"
        "// Regenerate: python3 -m dnd_app.data.icon_data\n"
        ".pragma library\n\n"
        f"var stroke = {STROKE};\n"
        f"var paths = {json.dumps(ICON_PATHS, indent=1, sort_keys=True)};\n"
        f"var fills = {json.dumps(ICON_FILLS, indent=1, sort_keys=True)};\n"
        f"var cutWidth = {CUT_WIDTH};\n"
        f"var cutWidths = {json.dumps(CUT_WIDTHS, sort_keys=True)};\n"
        f"var cuts = {json.dumps(ICON_CUTS, indent=1, sort_keys=True)};\n"
        f"var cheese = {json.dumps(CHEESE_PIXELS, indent=1)};\n"
        f"var cheesePalette = {json.dumps(CHEESE_PALETTE, indent=1, sort_keys=True)};\n"
    )


if __name__ == "__main__":
    import os
    import sys
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    out = os.path.join(root, QML_JS_PATH)
    new = qml_js()
    old = open(out, encoding="utf-8").read() if os.path.exists(out) else None
    if old != new:
        with open(out, "w", encoding="utf-8") as fh:
            fh.write(new)
        print(f"wrote {QML_JS_PATH}")
    else:
        print(f"{QML_JS_PATH} up to date")
    sys.exit(0)
