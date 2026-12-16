"""What the DM screen's browsers show: spells, monsters, items, feats and
rules, each as rows of plain fields to list, filter and read. The rows come
from the app's own data (data/spells.py, data/bestiary.py, data/items.py,
data/magic_items.py, data/feats.py, data/conditions.py); the rules here are
short summaries of the 2014 rules, for looking things up at the table."""
import re
from functools import lru_cache

KINDS = ("spell", "monster", "item", "feat", "rule", "trap", "table", "lore")

# ── spells ──────────────────────────────────────────────────────────────────
SPELL_LEVELS = ("Cantrip", "1", "2", "3", "4", "5", "6", "7", "8", "9")
SPELL_CLASSES = ("Artificer", "Bard", "Cleric", "Druid", "Paladin", "Ranger", "Sorcerer", "Warlock", "Wizard")
SCHOOLS = ("Abjuration", "Conjuration", "Divination", "Enchantment", "Evocation", "Illusion", "Necromancy",
           "Transmutation")
_AREA = re.compile(r"(\d+)-(?:foot|ft)[- ](radius|cone|line|cube|sphere|cylinder|emanation)", re.I)


def spell_area(s):
    """(shape, size ft) of a spell's area from its range ("Self (15-foot
    cone)"), or None."""
    m = _AREA.search(s.get("range", "") + " " + s.get("desc", ""))
    if not m:
        return None
    shape = m.group(2).lower()
    return ({"radius": "sphere", "emanation": "sphere"}.get(shape, shape), int(m.group(1)))


@lru_cache(None)
def spells() -> tuple:
    from dnd_app.data.spells import ALL_SPELLS
    out = []
    for s in ALL_SPELLS:
        lv = s.get("level", 0)
        cast = s.get("cast_time", "")
        tags = (["Concentration"] if s.get("concentration") else []) + (["Ritual"] if s.get("ritual") else []) + \
               (["Reaction"] if "reaction" in cast.lower() else []) + \
               (["Bonus action"] if "bonus" in cast.lower() else []) + (["An area"] if spell_area(s) else [])
        out.append({**s, "kind": "spell", "level_name": "Cantrip" if lv == 0 else str(lv), "tags": tags})
    return tuple(sorted(out, key=lambda r: r["name"]))


def spell_line(s) -> str:
    lv = s.get("level", 0)
    nth = {1: "1st", 2: "2nd", 3: "3rd"}.get(lv, f"{lv}th")
    what = f"{s.get('school', '')} cantrip" if lv == 0 else f"{nth}-level {s.get('school', '').lower()}"
    return f"{what} · {s.get('source', '')} · {', '.join(s.get('classes', []))}"


# ── monsters ────────────────────────────────────────────────────────────────
CR_BANDS = (("CR 0–½", 0, 0.5), ("1–4", 1, 4), ("5–10", 5, 10), ("11–16", 11, 16), ("17+", 17, 99))
SIZES = ("Tiny", "Small", "Medium", "Large", "Huge", "Gargantuan")


def _cr_value(cr) -> float:
    try:
        if "/" in str(cr):
            a, b = str(cr).split("/")
            return int(a) / int(b)
        return float(cr)
    except (TypeError, ValueError, ZeroDivisionError):
        return 0.0


@lru_cache(None)
def monsters() -> tuple:
    from dnd_app.data.bestiary import bestiary
    out = []
    for name, c in bestiary().items():
        v = _cr_value(c.get("cr"))
        band = next((b for b, lo, hi in CR_BANDS if lo <= v <= hi or (b == "CR 0–½" and v < 1)), "17+")
        typ = (c.get("type") or "").split(" or ")[0]
        out.append({"kind": "monster", "name": name, "cr": str(c.get("cr", "")), "cr_value": v, "band": band,
                    "type": typ, "size": c.get("size", ""), "ac": c.get("ac", ""), "hp": c.get("hp", ""),
                    "alignment": c.get("alignment", "")})
    return tuple(sorted(out, key=lambda r: r["name"]))


def monster_types() -> tuple:
    return tuple(sorted({m["type"] for m in monsters() if m["type"]}))


# ── items ───────────────────────────────────────────────────────────────────
RARITY_ORDER = ("Common", "Uncommon", "Rare", "Very Rare", "Legendary", "Artifact", "Varies")
ITEM_KINDS = ("Magic", "Weapon", "Armor", "Gear")


@lru_cache(None)
def items() -> tuple:
    from dnd_app.data import items as I
    from dnd_app.data.magic_items import ALL_MAGIC_ITEMS
    out = []
    for m in ALL_MAGIC_ITEMS:
        rar = (m.get("rarity") or "").title().replace("Very Rare", "Very Rare")
        att = m.get("attunement")
        out.append({"kind": "item", "name": m["name"], "group": "Magic", "type": m.get("type", ""), "rarity": rar,
                    "attune": bool(att), "attune_req": m.get("attune_req", ""), "desc": m.get("desc", ""),
                    "source": m.get("source", ""), "cost": ""})
    def gp(c):
        return "" if not isinstance(c, (int, float)) else f"{c:g} gp" if c >= 1 else f"{c * 10:g} sp" if c >= 0.1 \
            else f"{c * 100:g} cp"
    for name, cat, dmg, dtype, weight, cost, props in I.ALL_WEAPONS:
        out.append({"kind": "item", "name": name, "group": "Weapon", "type": cat, "rarity": "", "attune": False,
                    "desc": f"{dmg} {dtype}." + (f" {', '.join(props)}." if props else ""),
                    "source": "", "cost": gp(cost), "weight": weight})
    for row in I.ARMOR:
        name, kind, ac = row[0], row[1], row[2]
        if kind == "none":
            continue
        dex = {"light": " + Dex", "medium": " + Dex (most 2)"}.get(kind, "")
        stealth = " Disadvantage on Stealth." if len(row) > 4 and row[4] else ""
        out.append({"kind": "item", "name": name, "group": "Armor", "type": f"{kind.title()} armor", "rarity": "",
                    "attune": False, "desc": f"AC {ac}{dex}.{stealth}", "source": "",
                    "cost": gp(row[7]) if len(row) > 7 else ""})
    for name, weight, cost, note in I.ADVENTURING_GEAR:
        out.append({"kind": "item", "name": name, "group": "Gear", "type": "Adventuring gear", "rarity": "",
                    "attune": False, "desc": note or "", "source": "",
                    "cost": gp(cost)})
    return tuple(sorted(out, key=lambda r: r["name"]))


# ── feats ───────────────────────────────────────────────────────────────────
@lru_cache(None)
def feats() -> tuple:
    from dnd_app.data.feats import ALL_FEATS
    out = []
    for f in ALL_FEATS:
        asi = f.get("asi") or {}
        flex = f.get("asi_flex") or []
        inc = ", ".join(f"{k} +{v}" for k, v in asi.items()) or (f"+1 to one of {', '.join(flex)}" if flex else "")
        out.append({"kind": "feat", "name": f["name"], "source": f.get("source", ""), "prereq": f.get("prereq", ""),
                    "increase": inc, "desc": f.get("special", ""),
                    "tags": (["Raises an ability"] if inc else []) + (["Has a prerequisite"] if f.get("prereq") else
                                                                       ["No prerequisite"])})
    return tuple(sorted(out, key=lambda r: r["name"]))


# ── rules ───────────────────────────────────────────────────────────────────
RULE_GROUPS = ("Conditions", "Actions", "Combat", "Cover and vision", "Resting and health", "Hazards",
               "Variant rules", "House rules")
_RULES = (
    ("Actions", "Attack", "Make one weapon or unarmed attack (more with Extra Attack)."),
    ("Actions", "Cast a Spell", "Cast a spell whose casting time is 1 action."),
    ("Actions", "Dash", "Gain extra movement equal to your speed this turn."),
    ("Actions", "Disengage", "Your movement doesn't provoke opportunity attacks for the rest of the turn."),
    ("Actions", "Dodge", "Until your next turn, attacks against you have disadvantage if you can see the attacker, "
                         "and you make Dexterity saves with advantage. Lost if incapacitated or your speed drops to 0."),
    ("Actions", "Help", "Give an ally advantage on their next ability check for a task you help with, or on their "
                        "next attack against a creature within 5 ft of you, before your next turn."),
    ("Actions", "Hide", "Make a Dexterity (Stealth) check to hide, where you can't be seen clearly."),
    ("Actions", "Ready", "Choose a trigger and a response (an action, or moving); when it happens, use your reaction "
                         "to do it. A readied spell needs concentration until then."),
    ("Actions", "Search", "Look for something: a Wisdom (Perception) or Intelligence (Investigation) check."),
    ("Actions", "Use an Object", "Interact with a second object, or one that needs your action."),
    ("Combat", "Opportunity attack", "When a creature you can see leaves your reach, you can use your reaction to "
                                     "make one melee attack against it."),
    ("Combat", "Two-weapon fighting", "After attacking with a light melee weapon, use a bonus action to attack with "
                                      "another light melee weapon in the other hand; no ability modifier to its "
                                      "damage unless it's negative."),
    ("Combat", "Grapple", "Instead of one attack: Strength (Athletics) against the target's Athletics or Acrobatics. "
                          "It's grappled (speed 0). It can only be up to one size larger than you."),
    ("Combat", "Shove", "Instead of one attack: Strength (Athletics) against Athletics or Acrobatics, to knock it "
                        "prone or push it 5 ft away. Up to one size larger than you."),
    ("Combat", "Surprise", "Anyone who didn't notice a threat is surprised: no move or action on their first turn, "
                           "and no reaction until that turn ends."),
    ("Combat", "Concentration", "Taking damage: a Constitution save, DC 10 or half the damage, whichever is higher, "
                                "or the spell ends. It also ends on casting another concentration spell or being "
                                "incapacitated."),
    ("Combat", "Critical hit", "A 20 on the attack roll hits; roll the attack's damage dice twice."),
    ("Combat", "Unseen attackers", "Attacking a target you can't see: disadvantage. Attacking one who can't see "
                                   "you: advantage. Attacking gives away where you are."),
    ("Combat", "Underwater", "Melee weapon attacks have disadvantage unless the weapon is a dagger, javelin, "
                             "shortsword, spear or trident. Ranged weapon attacks beyond normal range miss; within "
                             "it, disadvantage unless a crossbow, net or thrown weapon."),
    ("Cover and vision", "Half cover", "+2 to AC and Dexterity saves: a low wall, furniture, another creature."),
    ("Cover and vision", "Three-quarters cover", "+5 to AC and Dexterity saves: a portcullis, an arrow slit."),
    ("Cover and vision", "Total cover", "Can't be targeted directly by an attack or a spell."),
    ("Cover and vision", "Lightly obscured", "Dim light, patchy fog, light foliage: disadvantage on Wisdom "
                                             "(Perception) checks that rely on sight."),
    ("Cover and vision", "Heavily obscured", "Darkness, thick fog, dense foliage: you're effectively blinded "
                                             "looking into it."),
    ("Cover and vision", "Darkvision", "See in dim light within range as if bright, and in darkness as if dim "
                                       "(in shades of grey)."),
    ("Cover and vision", "Blindsight and truesight", "Blindsight: perceive without sight, within range. Truesight: "
                                                     "see in darkness, see invisible creatures and through illusions, "
                                                     "within range."),
    ("Resting and health", "Short rest", "At least an hour. Spend Hit Dice: roll each, add Constitution, regain "
                                         "that many hit points."),
    ("Resting and health", "Long rest", "At least 8 hours, no more than 2 of light activity. Regain all hit points "
                                        "and up to half your Hit Dice. One a day."),
    ("Resting and health", "Death saves", "At 0 hit points: roll a d20 each turn. 10 or more succeeds, under 10 "
                                          "fails. Three successes: stable. Three failures: dead. A 1 counts as two "
                                          "failures; a 20 brings you back with 1 hit point."),
    ("Resting and health", "Damage at 0 hit points", "Any damage is a failed death save (a critical hit is two). "
                                                     "Damage of your hit point maximum or more kills outright."),
    ("Resting and health", "Stabilising", "A Wisdom (Medicine) check, DC 10, or a healer's kit: stable at 0 hit "
                                          "points, regaining 1 after 1d4 hours."),
    ("Hazards", "Falling", "1d6 bludgeoning for every 10 ft fallen, up to 20d6; you land prone unless you take "
                           "no damage."),
    ("Hazards", "Suffocating", "Hold your breath for 1 + Constitution modifier minutes (at least 30 seconds). Then "
                               "you last Constitution modifier rounds (at least 1) before dropping to 0 hit points."),
    ("Hazards", "Extreme cold and heat", "Each hour without protection: a Constitution save (DC 10, +1 each hour "
                                         "for heat) or a level of exhaustion."),
    ("Hazards", "Jumping", "Long jump: up to your Strength score in feet with a 10-ft run-up, half standing. High "
                           "jump: 3 + Strength modifier feet with a run-up, half standing."),
    ("Hazards", "Travel pace", "Fast: 4 miles an hour, −5 to passive Perception. Normal: 3 miles. Slow: 2 miles, "
                               "able to use stealth."),
)


@lru_cache(None)
def _rules() -> tuple:
    from dnd_app.data.conditions import CONDITIONS
    out = [{"kind": "rule", "name": name, "group": "Conditions", "desc": c.get("summary", ""),
            "points": list(c.get("effects", [])), "source": c.get("source", "")} for name, c in CONDITIONS.items()]
    out += [{"kind": "rule", "name": n, "group": g, "desc": d, "points": [], "source": ""} for g, n, d in _RULES]
    out += [{"kind": "rule", "name": e["name"], "group": "Variant rules", "desc": "", "points": [], "source": "",
             "md": e["text"], "line": e.get("kind", "")} for e in _ref("variantrules")]
    return tuple(out)


# ── the reference files (data/dm_reference.py): traps, tables, lore ──────────
def _ref(key) -> list:
    from dnd_app.data.dm_reference import reference
    return reference().get(key, [])


TRAP_GROUPS = ("Traps and hazards", "Objects")
TABLE_DICE = ("d4", "d6", "d8", "d10", "d12", "d20", "d100", "Not rolled")
LORE_GROUPS = ("Cults and boons", "Deities")
DOMAINS = ("Arcana", "Death", "Forge", "Grave", "Knowledge", "Life", "Light", "Nature", "Order", "Peace", "Tempest",
           "Trickery", "Twilight", "War")


@lru_cache(None)
def traps() -> tuple:
    out = [{"kind": "trap", "name": e["name"], "group": g, "line": e.get("kind", ""),
            "type": _trap_type(e.get("kind", "")), "md": e["text"]}
           for key, g in (("trapshazards", "Traps and hazards"), ("objects", "Objects")) for e in _ref(key)]
    return tuple(sorted(out, key=lambda r: r["name"]))


def _trap_type(kind) -> str:
    k = kind.lower()
    for word, name in (("trap", "Trap"), ("hazard", "Hazard"), ("weather", "Weather"), ("storm", "Weather"),
                       ("object", "Object")):
        if word in k:
            return name
    return "Other"


@lru_cache(None)
def tables() -> tuple:
    out = [{"kind": "table", "name": e["name"], "die": e.get("die") or "", "dice": e.get("die") or "Not rolled",
            "rolls": e.get("rolls", []), "md": e["text"], "line": e.get("die") and f"Roll a {e['die']}" or "A table"}
           for e in _ref("tables")]
    return tuple(sorted(out, key=lambda r: r["name"]))


def roll(table, rng=None):
    """(the number rolled, its result) on a table with a die, or None."""
    import random
    if not table.get("die"):
        return None
    n = (rng or random).randint(1, int(table["die"][1:]))
    hit = next((res for lo, hi, res in table["rolls"] if lo <= n <= hi), "")
    return n, hit


@lru_cache(None)
def lore() -> tuple:
    out = []
    for e in _ref("cultsboons"):
        out.append({"kind": "lore", "name": e["name"], "group": "Cults and boons", "line": e.get("kind", ""),
                    "md": e["text"], "pantheon": "", "domains": []})
    for e in _ref("deities"):
        out.append({"kind": "lore", "name": e["name"], "group": "Deities", "line": e.get("kind", ""),
                    "md": e["text"], "pantheon": e.get("pantheon", ""), "alignment": e.get("alignment", ""),
                    "domains": [d.strip() for d in e.get("domains", "").split(",") if d.strip()],
                    "symbol": e.get("symbol", ""), "category": e.get("category", "")})
    return tuple(sorted(out, key=lambda r: r["name"]))


def pantheons(n=14) -> tuple:
    from collections import Counter
    return tuple(p for p, _c in Counter(r["pantheon"] for r in lore() if r["pantheon"]).most_common(n))


def rules(state=None) -> tuple:
    """The rules, and the DM's own house rules (the notes in House rules)."""
    out = list(_rules())
    if state is not None:
        from dnd_app.core import dm_notes as N
        for n in N.notes_in(state, "rules"):
            out.append({"kind": "rule", "name": n["title"], "group": "House rules", "desc": n.get("body", ""),
                        "points": [], "source": "Your house rules", "note": n["id"]})
    return tuple(sorted(out, key=lambda r: (RULE_GROUPS.index(r["group"]) if r["group"] in RULE_GROUPS else 99,
                                            r["name"])))


# ── finding ────────────────────────────────────────────────────────────────
def matches(row, text, fields=("name",)) -> bool:
    words = [w for w in (text or "").lower().split() if w]
    hay = " ".join(str(row.get(f, "")) for f in fields).lower()
    return all(w in hay for w in words)


def rows(kind, state=None) -> tuple:
    return {"spell": spells, "monster": monsters, "item": items, "feat": feats, "trap": traps, "table": tables,
            "lore": lore}.get(kind, lambda: rules(state))()


def find(kind, name, state=None):
    return next((r for r in rows(kind, state) if r["name"] == name), None)
