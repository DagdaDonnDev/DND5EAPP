"""The DM screen's Tools: things made up by rolling on the reference tables
(loot, encounters, names, shops, taverns, weather, adventure hooks) and
things worked out (travel, falling and jumping, carrying, coins, dice).
Every roller takes rng (random.Random) so it can be tested."""
import math
import random
import re

from dnd_app.core import dm_browse as B

# ── rolling on the tables ───────────────────────────────────────────────────
_RANGE = re.compile(r"^\s*(\d+)\s*(?:[–\-—]\s*(\d+))?\s*$")
_DICE = re.compile(r"(\d*)d(\d+)\s*(?:([+\-−])\s*(\d+))?")


def plain(s) -> str:
    return re.sub(r"[*_]", "", s or "").strip()


def tables_in(md) -> list:
    """Every markdown table in md: [(header cells, [row cells])], the cells as written."""
    out, cur = [], []
    for line in (md or "").split("\n") + [""]:
        s = line.strip()
        if s.startswith("|"):
            cells = [c.strip() for c in s.strip("|").split("|")]
            if not all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
                cur.append(cells)
        elif cur:
            out.append((cur[0], cur[1:])); cur = []
    return out


def _in(cell, n) -> bool:
    m = _RANGE.match(plain(cell))
    if not m:
        return False
    lo, hi = int(m.group(1)), int(m.group(2) or m.group(1))
    return (lo or 100) <= n <= (hi or 100)


def table(name):
    return B.find("table", name)


def rows_of(name) -> tuple:
    """(die size, rows) of a table, with its '(more)' part joined on."""
    t = table(name)
    if not t:
        return 0, []
    head, rows = (tables_in(t["md"]) or [([], [])])[0]
    more = table(f"{name} (more)")
    if more:
        rows = rows + (tables_in(more["md"]) or [([], [])])[0][1]
    die = int(t["die"][1:]) if t.get("die") else 0
    return die, rows


def roll_on(name, rng=random):
    """(the number rolled, the row's cells as written) on a table, or None."""
    die, rows = rows_of(name)
    if not die or not rows:
        return None
    n = rng.randint(1, die)
    row = next((r for r in rows if r and _in(r[0], n)), None)
    return (n, row) if row else None


def roll_dice(expr, rng=random):
    """(total, [each die], flat) for '2d6 + 3', '1d4', '3'."""
    expr = (expr or "").replace("−", "-").replace(" ", "")
    total, faces, flat = 0, [], 0
    for sign, n, die, sign2, k in re.findall(r"([+\-]?)(\d*)d(\d+)|([+\-]?)(\d+)", expr):
        if die:
            got = [rng.randint(1, int(die)) for _ in range(int(n or 1))]
            faces += got
            total += -sum(got) if sign == "-" else sum(got)
        elif k:
            v = -int(k) if sign2 == "-" else int(k)
            flat += v; total += v
    return total, faces, flat


def average(expr) -> float:
    expr = (expr or "").replace("−", "-").replace(" ", "")
    out = 0.0
    for sign, n, die, sign2, k in re.findall(r"([+\-]?)(\d*)d(\d+)|([+\-]?)(\d+)", expr):
        if die:
            v = int(n or 1) * (int(die) + 1) / 2
            out += -v if sign == "-" else v
        elif k:
            out += -int(k) if sign2 == "-" else int(k)
    return out


def roll_amount(cell, rng=random):
    """'2d6 × 100 (700)' rolled: (amount, '2d6 × 100'); '—': (0, '')."""
    s = plain(cell).replace(",", "")
    if not s or s in ("—", "-"):
        return 0, ""
    s = re.sub(r"\(\d+\)", "", s).strip()
    m = re.match(r"^(\d*d\d+(?:\s*[+\-]\s*\d+)?|\d+)\s*(?:[×x*]\s*(\d+))?", s)
    if not m:
        return 0, ""
    total = roll_dice(m.group(1), rng)[0]
    return total * int(m.group(2) or 1), s


# ── loot ────────────────────────────────────────────────────────────────────
BANDS = ("0–4", "5–10", "11–16", "17+")
COINS = ("cp", "sp", "ep", "gp", "pp")
GP = {"cp": 0.01, "sp": 0.1, "ep": 0.5, "gp": 1, "pp": 10}


def _band_name(band) -> str:
    return band.replace("–", "—")


def _coins(cells, rng):
    out = {}
    for coin, cell in zip(COINS, cells):
        amt, how = roll_amount(cell, rng)
        if amt:
            out[coin] = (amt, how)
    return out


def coins_gp(coins) -> float:
    return sum(GP[c] * (v[0] if isinstance(v, tuple) else v) for c, v in coins.items())


def individual(band, rng=random) -> dict:
    """One creature's treasure (or a few): {'roll', 'coins': {coin: (amount, dice)}}."""
    got = roll_on(f"Individual Treasure: Challenge {_band_name(band)}", rng)
    if not got:
        return {"roll": 0, "coins": {}}
    n, row = got
    return {"roll": n, "coins": _coins(row[1:], rng)}


def _pick_variant(base):
    """The first of a table and its numbered copies that's rolled on."""
    for name in (base, f"{base} (2)", f"{base} (3)"):
        t = table(name)
        if t and t.get("die"):
            return name
    return None


def valuables(text, rng=random) -> dict | None:
    """'3d6 (10) 50 gp gems' rolled: {'count', 'each', 'kind', 'items': [names]}."""
    s = plain(text).replace(",", "")
    m = re.match(r"^(\d*d\d+|\d+)\s*(?:\(\d+\))?\s*(\d+)\s*gp\s+(gems?|art objects?)", s)
    if not m:
        return None
    count = roll_dice(m.group(1), rng)[0]
    each = int(m.group(2))
    kind = "gems" if m.group(3).startswith("gem") else "art"
    name = _pick_variant(f"{each:,} gp {'Gemstones' if kind == 'gems' else 'Art Objects'}")
    items = []
    for _ in range(count):
        got = roll_on(name, rng) if name else None
        items.append(plain(got[1][1]) if got and len(got[1]) > 1 else ("A gem" if kind == "gems" else "An art object"))
    return {"count": count, "each": each, "kind": kind, "items": items, "how": m.group(1)}


_MAGIC = re.compile(r"(once|twice|\d+d\d+\s+times|\d+\s+times)\s+on\s+Magic Item Table\s+([A-I])", re.I)


def magic_items(text, rng=random) -> list:
    """'Roll 1d4 times on Magic Item Table F and once on ... G.' rolled: [(table, how, [items])]."""
    out = []
    for how, letter in _MAGIC.findall(plain(text)):
        h = how.lower()
        n = 1 if h == "once" else 2 if h == "twice" else roll_dice(h.split()[0], rng)[0]
        items = []
        for _ in range(n):
            got = roll_on(f"Magic Item Table {letter.upper()}", rng)
            if got and len(got[1]) > 1:
                items.append(plain(got[1][1]))
        out.append((letter.upper(), f"{how} → {n}" if "d" in h else how, items))
    return out


def hoard(band, rng=random) -> dict:
    """A hoard: {'roll', 'coins', 'valuables', 'magic': [(table, how, items)]}."""
    t = table(f"Treasure Hoard: Challenge {_band_name(band)}")
    if not t:
        return {"roll": 0, "coins": {}, "valuables": None, "magic": []}
    tabs = tables_in(t["md"])
    coins = {}
    if tabs and tabs[0][1]:
        coins = _coins(tabs[0][1][0][1:], rng)
    roll, val, magic = 0, None, []
    if len(tabs) > 1:
        roll = rng.randint(1, 100)
        row = next((r for r in tabs[1][1] if r and _in(r[0], roll)), None)
        if row:
            val = valuables(row[1], rng) if len(row) > 1 else None
            magic = magic_items(row[2], rng) if len(row) > 2 else []
    return {"roll": roll, "coins": coins, "valuables": val, "magic": magic}


def loot_value(res) -> float:
    v = coins_gp(res.get("coins", {}))
    val = res.get("valuables")
    if val:
        v += val["count"] * val["each"]
    return v


def split(gp_total, people) -> dict:
    """An even share, in coins: {'gp', 'sp', 'cp'}."""
    cp = int(round(gp_total * 100)) // max(1, people)
    return {"gp": cp // 100, "sp": (cp % 100) // 10, "cp": cp % 10}


# ── encounters ──────────────────────────────────────────────────────────────
PLACES = ("Arctic", "Coastal", "Desert", "Forest", "Grassland", "Hill", "Mountain", "Swamp", "Underdark",
          "Underwater", "Urban")
_WORDS = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6}


def encounter_table(place, level) -> str | None:
    """The table for a place and the party's level: '<place> Encounters (Levels a—b)'."""
    best = None
    for t in B.tables():
        m = re.match(rf"^{re.escape(place)} Encounters \(Levels (\d+)[—–-](\d+)\)$", t["name"])
        if m and int(m.group(1)) <= level <= int(m.group(2)):
            return t["name"]
        if t["name"] == f"{place} Encounters":
            best = t["name"]
    return best


def _creature(name):
    """The Bestiary's creature for a name as a table gives it ('vine blights', 'wolves')."""
    from dnd_app.data.bestiary import bestiary
    best = bestiary()
    n = plain(name).strip()
    tries = [n]
    for a, b in (("ies", "y"), ("ves", "f"), ("ves", "fe"), ("es", ""), ("s", ""), ("men", "man")):
        if n.endswith(a):
            tries.append(n[: -len(a)] + b)
    for t in tries:
        for cand in (t, t.title(), t[:1].upper() + t[1:]):
            if cand in best:
                return cand
    low = {k.lower(): k for k in best}
    for t in tries:
        if t.lower() in low:
            return low[t.lower()]
    return None


def encounter(place, level, night=False, rng=random) -> dict:
    """An encounter: {'table', 'roll', 'text', 'creatures': [(name, count, how)]}."""
    name = encounter_table(place, level)
    got = roll_on(name, rng) if name else None
    if not got:
        return {"table": name, "roll": 0, "text": "", "creatures": []}
    n, row = got
    raw = row[1] if len(row) > 1 else ""
    # "x (day) or y (night)": the part for the time of day
    parts = re.split(r"\s+or\s+(?=[^)]*\((?:day|night)\))", raw)
    if len(parts) > 1:
        pick = next((p for p in parts if ("(night)" in p) == night), parts[0])
    else:
        pick = raw
    creatures = []
    for how, nm in re.findall(r"(\d+d\d+(?:\s*[+\-−]\s*\d+)?|\d+|an?|one|two|three|four|five|six)?\s*\*\*([^*]+)\*\*",
                              pick, re.I):
        key = _creature(nm)
        if not key:
            continue
        h = (how or "1").lower()
        count = _WORDS.get(h) or (roll_dice(h, rng)[0] if "d" in h else int(h))
        creatures.append((key, max(1, count), how or ""))
    return {"table": name, "roll": n, "text": plain(raw), "picked": plain(pick), "creatures": creatures}


# ── names ───────────────────────────────────────────────────────────────────
def name_tables() -> dict:
    """{people: {part: table name}} from the '<People> Names – <part>' tables."""
    out = {}
    for t in B.tables():
        m = re.match(r"^(.+?) Names? [–-] (.+)$", t["name"])
        if m and t.get("die") and not m.group(2).endswith("(more)"):
            out.setdefault(m.group(1), {})[m.group(2)] = t["name"]
    return out


def peoples() -> list:
    order = ("Human", "Dwarf", "Elf", "Halfling", "Gnome", "Half-Orc", "Dragonborn", "Tiefling", "Gith", "Lizardfolk")
    have = name_tables()
    return [p for p in order if p in have] + sorted(p for p in have if p not in order)


def cultures(people) -> list:
    """Human names come by culture (Celtic, Norse...)."""
    parts = name_tables().get(people, {})
    return sorted({p.split(",")[0] for p in parts if "," in p})


def _part(parts, gender, culture=None):
    want = {"Male": ("Male", "Male Adult"), "Female": ("Female", "Female Adult")}[gender]
    for key, name in parts.items():
        base = key.split(",")[-1].strip() if "," in key else key
        if culture and "," in key and key.split(",")[0] != culture:
            continue
        if base in want:
            return name
    return None


def names(people, gender="Either", count=6, culture=None, rng=random) -> list:
    """count names: a first name, and a family's where the people have them."""
    parts = name_tables().get(people, {})
    if people == "Human" and not culture:
        culture = rng.choice(cultures("Human") or [None])
    family = next((parts[k] for k in ("Clan", "Family") if k in parts), None)
    out = []
    for _ in range(count):
        g = gender if gender in ("Male", "Female") else rng.choice(("Male", "Female"))
        first = _part(parts, g, culture) or next(iter(parts.values()), None)
        got = roll_on(first, rng) if first else None
        nm = plain(got[1][1]) if got and len(got[1]) > 1 else ""
        if family:
            fam = roll_on(family, rng)
            if fam and len(fam[1]) > 1:
                nm = f"{nm} {plain(fam[1][1])}"
        if nm:
            out.append(nm.strip())
    return out


# ── taverns, weather, hooks ─────────────────────────────────────────────────
def tavern_name(rng=random) -> str:
    die, rows = rows_of("Tavern Name Generator")
    if not rows:
        return ""
    a, b = rng.choice(rows), rng.choice(rows)
    return f"{plain(a[1])} {plain(b[2])}".strip() if len(a) > 2 and len(b) > 2 else plain(a[1])


def weather(rng=random) -> list:
    """[(what, the roll's words)]: temperature, wind and precipitation."""
    out = []
    for name in ("Weather", "Wind", "Precipitation"):
        t = table(name)
        out += _weather_part(t, rng) if t else []
    return out


def _weather_part(t, rng):
    out = []
    for head, rows in tables_in(t["md"]):
        m = re.match(r"d(\d+)", plain(head[0]).lower())
        if not m or len(head) < 2:
            continue
        n = rng.randint(1, int(m.group(1)))
        row = next((r for r in rows if r and _in(r[0], n)), None)
        if row:
            text = plain(row[1])
            text = re.sub(r"(\d+d\d+)\s*×\s*(\d+)", lambda mm: str(roll_dice(mm.group(1), rng)[0] * int(mm.group(2))),
                          text)
            out.append((plain(head[1]), text))
    return out


def hook_tables() -> list:
    return sorted(t["name"] for t in B.tables() if ("Adventure Hooks" in t["name"] or "Plots" in t["name"]
                                                   or "Plot Thickens" in t["name"]) and t.get("die"))


def hook(table_name=None, rng=random) -> tuple:
    """(table, roll, the hook) from one table, or any of them."""
    name = table_name or rng.choice(hook_tables())
    got = roll_on(name, rng)
    if not got:
        return name, 0, ""
    return name, got[0], " · ".join(plain(c) for c in got[1][1:] if plain(c))


# ── shops ───────────────────────────────────────────────────────────────────
SHOPS = ("General store", "Blacksmith", "Alchemist", "Magic shop")
TOWNS = (("Village", 6, "Uncommon"), ("Town", 10, "Rare"), ("City", 16, "Very Rare"))
_RANKS = ("Common", "Uncommon", "Rare", "Very Rare", "Legendary")


def magic_price(item, rng=random) -> int:
    """A magic item's asking price by its rarity (consumables half)."""
    r = item.get("rarity", "")
    gp = {"Common": lambda: (rng.randint(1, 6) + 1) * 10, "Uncommon": lambda: rng.randint(1, 6) * 100,
          "Rare": lambda: (rng.randint(1, 10) + rng.randint(1, 10)) * 1000,
          "Very Rare": lambda: (rng.randint(1, 4) + 1) * 10000,
          "Legendary": lambda: (rng.randint(1, 6) + rng.randint(1, 6)) * 25000}.get(r, lambda: 0)()
    name = item["name"].lower()
    if any(w in name for w in ("potion", "scroll", "ammunition", "arrow", "bolt", "dust", "oil", "elixir")):
        gp //= 2
    return gp


def _gp(cost) -> float:
    m = re.match(r"^([\d,.]+)\s*(cp|sp|ep|gp|pp)$", (cost or "").strip())
    return float(m.group(1).replace(",", "")) * GP[m.group(2)] if m else 0


def shop(kind, town="Town", rng=random) -> dict:
    """A shop's stock: {'kind', 'what' (a rolled kind's name), 'stock': [(name, price, note)]}."""
    what = kind
    if kind == "Roll one":
        got = roll_on("Shop", rng)
        what = plain(got[1][1]) if got else "General store"
        low = what.lower()
        kind = ("Blacksmith" if any(w in low for w in ("weapon", "armor", "smith")) else
                "Alchemist" if any(w in low for w in ("herb", "incense", "alchem", "potion")) else "General store")
    n, top = next(((c, r) for t, c, r in TOWNS if t == town), (10, "Rare"))
    rows = B.items()
    if kind == "Magic shop":
        ok = set(_RANKS[: _RANKS.index(top) + 1])
        pool = [r for r in rows if r["group"] == "Magic" and r["rarity"] in ok]
    elif kind == "Alchemist":
        pool = [r for r in rows if (r["group"] == "Magic" and "potion" in r["name"].lower()
                                    and r["rarity"] in ("Common", "Uncommon"))
                or (r["group"] == "Gear" and any(w in r["name"].lower() for w in
                                                 ("acid", "alchemist", "antitoxin", "healer", "perfume", "oil",
                                                  "poison", "vial", "flask", "holy water", "soap")))]
    elif kind == "Blacksmith":
        pool = [r for r in rows if r["group"] in ("Weapon", "Armor")]
    else:
        pool = [r for r in rows if r["group"] == "Gear" and 0 < _gp(r.get("cost")) <= 200]
    pick = rng.sample(pool, min(n, len(pool)))
    stock = []
    for r in sorted(pick, key=lambda r: r["name"]):
        if r["group"] == "Magic":
            stock.append((r["name"], f"{magic_price(r, rng):,} gp", r["rarity"].lower()))
        else:
            stock.append((r["name"], r.get("cost") or "", r.get("type", "")))
    return {"kind": kind, "what": what, "town": town, "stock": stock}


# ── working things out ──────────────────────────────────────────────────────
PACES = {"Slow": 2, "Normal": 3, "Fast": 4}           # miles an hour, on foot or riding
CRAFT = {"On foot or riding": None, "Rowboat": 1.5, "Keelboat": 1, "Sailing ship": 2, "Longship": 3,
         "Warship": 2.5, "Galley": 4}


def travel(miles, pace="Normal", hours=8, way="On foot or riding") -> dict:
    """How long a journey takes: {'mph', 'hours', 'days', 'note'}."""
    mph = CRAFT.get(way) or PACES.get(pace, 3)
    total = miles / mph if mph else 0
    per_day = 24 if CRAFT.get(way) and hours >= 24 else hours
    days = total / per_day if per_day else 0
    note = []
    if not CRAFT.get(way):
        note.append({"Slow": "able to use stealth", "Fast": "−5 to passive Perception"}.get(pace, ""))
        if hours > 8:
            note.append("past 8 hours a day: a Constitution save each hour (DC 10 + 1 an hour) or exhaustion")
    return {"mph": mph, "hours": total, "days": days, "note": "; ".join(n for n in note if n)}


def falling(feet) -> dict:
    n = min(20, int(feet) // 10)
    return {"dice": f"{n}d6" if n else "", "average": n * 3.5}


def jumping(strength, run_up=True) -> dict:
    mod = (strength - 10) // 2
    long_ = strength if run_up else strength // 2
    high = max(0, 3 + mod) if run_up else max(0, 3 + mod) // 2
    return {"long": long_, "high": high}


SIZES = {"Tiny": 0.5, "Small": 1, "Medium": 1, "Large": 2, "Huge": 4, "Gargantuan": 8}


def carrying(strength, size="Medium") -> dict:
    cap = strength * 15 * SIZES.get(size, 1)
    return {"carry": cap, "push": cap * 2}


def coins(amounts: dict, people=1) -> dict:
    total = sum(GP[c] * v for c, v in amounts.items())
    return {"gp": total, "each": split(total, people)}


def roll_text(expr, rng=random) -> dict:
    total, faces, flat = roll_dice(expr, rng)
    return {"total": total, "faces": faces, "flat": flat, "average": average(expr)}
