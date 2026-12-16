"""The DM screen's ready-made scenery (no Qt): trees, rocks, cliffs, camp
things, fences and docks, low-poly models by SimplePolygon (see
data/models/DECOR_CREDITS.txt and the README's Credits). One basic model of
each kind; the DM sizes, turns and colours it.

data/models/decor.json lists them ("items") and the packs they come from
("packs", with their licences); data/models/decor.bin holds, for each, its
triangles and small pictures of it (from above for the 2D map, and from the
front for the picker). Each model is kept as its maker made it, set on the
ground and centred, and only ever sized and turned as a whole.

Colour: a model from a pack that may be changed ("as_is" false: rocks,
cliffs, wooden fences) takes any colour, "tint" on the prop: its main
colour's parts become that colour, keeping their light and dark. The other
packs keep their maker's colours; where the maker made it in several
(trees: green, autumn, gold), those are its colours to pick from, each a
stored model whose "of" is the basic one's key and "tone" the colour's name.

A model on the map is a prop with "shape": "model" and "model": its key,
its "w", "d", "h" in feet being the model's own size times its "scale".
A campfire gives light ("light": a dm_vision.LIGHTS name), as a carried
light does.
"""
import json
import math
import struct
import zlib
from array import array
from pathlib import Path

MODELS = Path(__file__).resolve().parent.parent / "data" / "models"
GROUPS = ("Trees", "Rocks", "Cliffs", "Camp", "Fences", "Docks")
# the ones that give light, and which (a dm_vision.LIGHTS name)
LIT = {"campfire": "Campfire", "campfire_pot": "Campfire"}
_INDEX = None
_BLOB = None
_MESH = {}


def _load():
    global _INDEX, _BLOB
    if _INDEX is None:
        try:
            _INDEX = json.loads((MODELS / "decor.json").read_text())
            _BLOB = (MODELS / "decor.bin").read_bytes()
        except (OSError, ValueError):
            _INDEX, _BLOB = {"packs": {}, "items": []}, b""
        _INDEX["by_key"] = {it["key"]: it for it in _INDEX["items"]}
    return _INDEX


def available() -> bool:
    return bool(_load()["items"])


def items(group=None) -> list:
    """The basic models (not their other colours), of a group or all."""
    return [it for it in _load()["items"] if not it.get("of") and (group is None or it["group"] == group)]


def item(key):
    return _load()["by_key"].get(key)


def tones(key) -> list:
    """[(colour name, key)] its maker made it in: the basic one first; [] if just one."""
    it = item(key)
    if not it:
        return []
    base = it.get("of") or key
    fam = [(x.get("tone", ""), x["key"]) for x in _load()["items"] if x["key"] == base or x.get("of") == base]
    return fam if len(fam) > 1 else []


def can_tint(key) -> bool:
    """May it be given any colour (its pack allows changed versions)?"""
    it = item(key)
    return bool(it) and not _load()["packs"].get(it["pack"], {}).get("as_is", True)


def mesh_id(key, tint=None) -> str:
    """The name its triangles go by on the map: the key, and its colour if given one."""
    return f"{key}{tint}" if tint and can_tint(key) else key


def _rgb(hexs):
    h = hexs.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def tinter(key, tint):
    """A function (r, g, b) -> (r, g, b), 0-255, that gives the model's main
    colour parts the colour tint, each keeping how light or dark it was;
    other parts (a grassy top on a rock, lava, nails) stay. None if no tint."""
    it = item(key)
    if not it or not tint or not can_tint(key):
        return None
    mr, mg, mb = _rgb(it["colour"])
    tr, tg, tb = _rgb(tint)
    msum = max(mr + mg + mb, 1)
    mc = (mr / msum, mg / msum, mb / msum)
    mlum = max(0.2126 * mr + 0.7152 * mg + 0.0722 * mb, 1)
    memo = {}

    def f(r, g, b):
        k = (r, g, b)
        if k in memo:
            return memo[k]
        out = k
        tot = r + g + b
        if tot > 24:
            if max(abs(r / tot - mc[0]), abs(g / tot - mc[1]), abs(b / tot - mc[2])) < 0.07:
                ratio = min((0.2126 * r + 0.7152 * g + 0.0722 * b) / mlum, 2.5)
                out = (min(255, int(tr * ratio)), min(255, int(tg * ratio)), min(255, int(tb * ratio)))
        memo[k] = out
        return out
    return f


def groups() -> list:
    have = {it["group"] for it in _load()["items"]}
    return [g for g in GROUPS if g in have]


def icon_bytes(key) -> bytes:
    """Its picture from above (PNG, see-through round it)."""
    it = item(key)
    if not it:
        return b""
    off, n = it["icon"]
    return _BLOB[off:off + n]


def thumb_bytes(key) -> bytes:
    """Its picture for the picker: from the front, a little above (PNG)."""
    it = item(key)
    if not it or "thumb" not in it:
        return icon_bytes(key)
    off, n = it["thumb"]
    return _BLOB[off:off + n]


def _corners(name):
    """Its corners as stored: (x, y, z in feet, nx, ny, nz, r, g, b 0-255), three a triangle."""
    it = item(name)
    if not it:
        return []
    off, n = it["mesh"]
    raw = zlib.decompress(_BLOB[off:off + n])
    sx, sy, sz = (s * it["ft"] for s in it["size"])
    lo_x, lo_z = -sx / 2, -sz / 2
    return [((q[0] + 32768) / 65535 * sx + lo_x, (q[1] + 32768) / 65535 * sy, (q[2] + 32768) / 65535 * sz + lo_z,
             q[3] / 127, q[4] / 127, q[5] / 127, q[6], q[7], q[8]) for q in struct.iter_unpack("<3h3b3B", raw)]


def mesh(key) -> array:
    """Its triangles as floats, 10 a corner (x, y, z, normal, r, g, b, a),
    in feet: its base at 0 and centred on x, z. key may be a mesh_id (a key
    with a colour after it)."""
    if key in _MESH:
        return _MESH[key]
    name, _, tint = key.partition("#")
    tf = tinter(name, "#" + tint) if tint else None
    out = array("f")
    for x, y, z, nx, ny, nz, r, g, b in _corners(name):
        if tf:
            r, g, b = tf(r, g, b)
        out.extend((x, y, z, nx, ny, nz, _lin(r), _lin(g), _lin(b), 1.0))
    _MESH[key] = out
    return out


_TREE = {}


def tree_shape(key):
    """A tree's trunk and where its crown starts, at its own size, in feet:
    {"r": the trunk's radius, "x", "z": the trunk's middle, "crown": the
    height its branches start at}, or None if it isn't a tree."""
    if key in _TREE:
        return _TREE[key]
    it = item(key)
    out = None
    if it and it["group"] == "Trees":
        cs = _corners(key)
        h = it["feet"][1]
        low = [c for c in cs if c[1] < 0.06 * h] or [min(cs, key=lambda c: c[1])]
        tx = sum(c[0] for c in low) / len(low); tz = sum(c[2] for c in low) / len(low)
        r = max(0.4, max(math.hypot(c[0] - tx, c[2] - tz) for c in low))
        wide = [c[1] for c in cs if math.hypot(c[0] - tx, c[2] - tz) > r * 2.2 + 0.5]
        out = {"r": round(r, 2), "x": round(tx, 2), "z": round(tz, 2), "crown": round(min(wide, default=h), 2)}
    _TREE[key] = out
    return out


def trunk_only(pr) -> bool:
    """Is it a tall tree, whose crown is above head height: on the map it's
    just its trunk (in the way, and hiding what's behind it); the crown
    shows faintly. A short tree, or a bush, is all of it."""
    from dnd_app.core.dm_map import SIGHT_FT
    t = tree_shape(pr.get("model"))
    return bool(t) and t["crown"] * pr.get("scale", 1.0) >= SIGHT_FT


_LIN = [((c / 255 + 0.055) / 1.055) ** 2.4 if c / 255 > 0.04045 else c / 255 / 12.92 for c in range(256)]


def _lin(c):
    """A stored colour (sRGB, 0-255) as light works with it (linear), so
    the model shows the colours its maker gave it."""
    return _LIN[c]


def new_prop(fid, key, x, y, scale=1.0, angle=0) -> dict:
    """A model put down on a floor, its middle at x, y (squares)."""
    from dnd_app.core import dm_map as M
    it = item(key) or {"name": key, "feet": [5, 5, 5], "colour": "#808080", "blocks": "solid"}
    w, h, d = (round(v * scale, 1) for v in it["feet"])
    side = {"foliage": "solid", "clear": "clear"}.get(it.get("blocks"), "solid")
    return {"id": M.new_id(), "floor": fid, "name": it["name"], "x": x, "y": y, "w": w, "d": d, "h": h,
            "angle": angle, "colour": it["colour"], "sides": [side] * 4, "top": "solid", "shape": "model",
            "model": key, "scale": round(scale, 3), **({"light": LIT[key]} if key in LIT else {})}


def outline(pr, whole=False) -> list:
    """A model's outline seen from above, in squares, turned with it: a tall
    tree's trunk (see trunk_only), unless whole."""
    if not whole and trunk_only(pr):
        t = tree_shape(pr["model"])
        sc = pr.get("scale", 1.0) / 5
        a = math.radians(pr.get("angle", 0))
        ca, sa = math.cos(a), math.sin(a)
        cx = pr["x"] + t["x"] * sc * ca - t["z"] * sc * sa
        cy = pr["y"] + t["x"] * sc * sa + t["z"] * sc * ca
        r = t["r"] * sc
        return [(cx + r * math.cos(2 * math.pi * (i + 0.5) / 10), cy + r * math.sin(2 * math.pi * (i + 0.5) / 10))
                for i in range(10)]
    it = item(pr.get("model"))
    pts = it["outline"] if it else [[-0.5, -0.5], [0.5, -0.5], [0.5, 0.5], [-0.5, 0.5]]
    a = math.radians(pr.get("angle", 0))
    ca, sa = math.cos(a), math.sin(a)
    w, d = pr["w"] / 5, pr["d"] / 5
    return [(pr["x"] + px * w * ca - pz * d * sa, pr["y"] + px * w * sa + pz * d * ca) for px, pz in pts]


def credits() -> list:
    """[(pack title, url, licence, licence url, as is)] for the packs in use."""
    return [(p["title"], p["url"], p["licence"], p["licence_url"], p["as_is"])
            for p in _load()["packs"].values()]
