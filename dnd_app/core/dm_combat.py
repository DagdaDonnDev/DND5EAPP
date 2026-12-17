"""The DM screen's fight, turn by turn: abilities that recharge (Recharge
5–6) and timers (a spell, a condition, anything that lasts some rounds).

A monster's spent abilities: entry["spent"] = [action name, ...]. At the
start of its turn each is rolled for (a d6, ready again on its number).

Timers: state["timers"] = [{"id", "name", "rounds", "on", "by", "note"}]
- on: who it's on (an initiative entry's id, or a party key), or "" for none
- by: who holds it (their concentration), or ""; it counts down at the
  start of their turn (or, held by nobody, at the start of the turn of
  whoever it's on); at 0 it ends
- note: what's due on its turn ("a Wisdom save at the end of its turn")

start_of_turn(state, entry) does both and says what came up, kept in
state["init"]["notices"] for the turn order to show."""
import random
import re
import uuid

_RECHARGE = re.compile(r"\(Recharge\s+(\d)(?:\s*[–\-—]\s*6)?\)", re.I)
PIECE_RANK = {"pawn": 0, "knight": 1, "bishop": 2, "rook": 3, "queen": 4, "king": 5}


def recharges(creature) -> list:
    """[(action name, the lowest roll that brings it back)] in a creature's stat block."""
    from dnd_app.data.bestiary import get_creature
    c = get_creature(creature) or {}
    out = []
    for sec in c.get("sections", []):
        for ent in sec.get("entries", []):
            m = _RECHARGE.search(ent.get("name", ""))
            if m:
                out.append((ent["name"], int(m.group(1))))
    return out


def short_name(action) -> str:
    """'Fire Breath (Recharge 5–6)' -> 'Fire Breath'."""
    return re.sub(r"\s*\(.*?\)\s*$", "", action).strip()


def use(entry, action):
    spent = entry.setdefault("spent", [])
    if action not in spent:
        spent.append(action)


def ready(entry, action):
    if action in entry.get("spent", []):
        entry["spent"].remove(action)


def roll_recharge(entry, action, low, rng=random) -> tuple:
    """(the roll, ready again?)"""
    n = rng.randint(1, 6)
    if n >= low:
        ready(entry, action)
    return n, n >= low


# ── timers ──────────────────────────────────────────────────────────────────
def timers(state) -> list:
    return state.setdefault("timers", [])


def add_timer(state, name, rounds, on="", by="", note="") -> dict:
    t = {"id": uuid.uuid4().hex[:8], "name": name.strip() or "Timer", "rounds": max(1, int(rounds)),
         "on": on or "", "by": by or "", "note": note.strip()}
    timers(state).append(t)
    return t


def end_timer(state, tid):
    state["timers"] = [t for t in timers(state) if t["id"] != tid]


def timers_on(state, who) -> list:
    return [t for t in timers(state) if t["on"] == who]


def ident(entry) -> str:
    """The id timers use for an initiative entry: a party key, or the entry's own id."""
    return entry.get("key") if entry.get("kind") == "pc" else entry.get("id", "")


def lose_concentration(state, who) -> list:
    """Everything held by who ends (they're down, or failed the save): the names."""
    gone = [t["name"] for t in timers(state) if t["by"] == who]
    state["timers"] = [t for t in timers(state) if t["by"] != who]
    return gone


def concentration_on_damage(state, who, name, amount, hp_after) -> str:
    """Someone holding a spell by concentration took damage: the save it
    calls for (Constitution, DC 10 or half the damage if higher), or the
    spells ending if they're down. "" if they hold nothing."""
    held = [t["name"] for t in timers(state) if who and t["by"] == who]
    if not held or amount <= 0:
        return ""
    spells = ", ".join(held)
    if hp_after <= 0:
        lose_concentration(state, who)
        return f"{name} is down: {spells} ends"
    return f"{name} took {amount}: a Constitution save, DC {max(10, amount // 2)}, to keep {spells}"


def start_of_turn(state, entry, rng=random) -> list:
    """Its turn starts: its spent abilities rolled for, its timers counted
    down, what's due said. [notice text]; kept in state['init']['notices']."""
    out = []
    who = ident(entry)
    state.setdefault("moved", {}).pop(who, None)        # (its movement starts afresh)
    if entry.get("creature"):
        for action, low in recharges(entry["creature"]):
            if action in entry.get("spent", []):
                n, back = roll_recharge(entry, action, low, rng)
                out.append(f"{short_name(action)}: rolled {n}, " + ("ready again" if back else "still spent"))
    for t in list(timers(state)):
        if t["by"] == who or (not t["by"] and t["on"] == who):
            t["rounds"] -= 1
            if t["rounds"] <= 0:
                end_timer(state, t["id"])
                out.append(f"{t['name']} ends")
                continue
        if t["on"] == who and t["note"]:
            out.append(f"{t['name']}: {t['note']}")
    state["init"]["notices"] = out
    return out


def piece_rank(entries) -> int:
    return max((PIECE_RANK.get(e.get("piece", "pawn"), 0) for e in entries), default=0)


def size_for(rank) -> str:
    """How big a creature's card is, by its chess piece: king or queen full,
    rook or bishop half, knight or pawn small."""
    return "full" if rank >= 4 else "half" if rank >= 2 else "small"


def groups(order, kind="monster") -> list:
    """[(creature, [entries])] of one side, the same creatures together: the
    highest chess piece first, then by name."""
    by = {}
    for e in order:
        if e.get("kind") == kind:
            by.setdefault(e.get("creature") or e.get("name"), []).append(e)
    return sorted(by.items(), key=lambda kv: (-piece_rank(kv[1]), kv[0]))


# ── a stat block's actions, short ───────────────────────────────────────────
def action_line(ent) -> str:
    """'+10 to hit, reach 10 ft · 2d10 + 6 piercing plus 1d6 fire', or the start of its words."""
    a = ent.get("attack")
    if a:
        bits = [f"{a.get('to_hit', 0):+d} to hit"]
        if a.get("reach"):
            bits[0] += f", reach {a['reach'].rstrip('.')}"
        if a.get("range"):
            bits[0] += f", range {a['range'].rstrip('.')}"
        dmg = " plus ".join(f"{d['dice']} {d['type']}" for d in a.get("damage", []) if d.get("dice"))
        return " · ".join([bits[0]] + ([dmg] if dmg else []))
    text = re.sub(r"[*_]", "", ent.get("text", "")).split("\n")[0].strip()
    m = re.search(r"DC (\d+) (\w+) saving throw", text)
    dice = re.findall(r"\((\d+d\d+(?: \+ \d+)?)\) (\w+) damage", text)
    if m:
        bits = [f"DC {m.group(1)} {m.group(2)}"]
        if dice:
            bits.append(" plus ".join(f"{d} {t}" for d, t in dice))
        if "half as much" in text:
            bits.append("half on a save")
        return " · ".join(bits)
    return text if len(text) <= 110 else text[:107].rsplit(" ", 1)[0] + "…"


# ── a spell area's saves ────────────────────────────────────────────────────
ABILITY_NAMES = {"STR": "Strength", "DEX": "Dexterity", "CON": "Constitution", "INT": "Intelligence",
                 "WIS": "Wisdom", "CHA": "Charisma"}
DAMAGE_TYPES = ("acid", "bludgeoning", "cold", "fire", "force", "lightning", "necrotic", "piercing", "poison",
                "psychic", "radiant", "slashing", "thunder")


def spell_save(name) -> dict | None:
    """What a spell calls for, from its description: {'ability', 'damage_type', 'half'}, or None."""
    from dnd_app.core import dm_browse as B
    s = B.find("spell", name)
    if not s:
        return None
    d = s.get("desc", "")
    m = re.search(r"\b(STR|DEX|CON|INT|WIS|CHA)\b save", d)
    if not m:
        return None
    t = re.search(r"\d+d\d+\s+(" + "|".join(DAMAGE_TYPES) + r")", d)
    return {"ability": m.group(1), "damage_type": t.group(1) if t else "",
            "half": bool(t) and ("half" in d or m.group(1) == "DEX" or "or " in d)}


def save_bonus(creature=None, stats=None, ability="DEX") -> int:
    """A creature's (or a character's) saving throw bonus."""
    if stats is not None:
        return int((stats.get("saves") or {}).get(ability, 0))
    from dnd_app.data.bestiary import get_creature
    c = get_creature(creature) or {}
    sv = (c.get("saves") or {}).get(ability)
    if sv is not None:
        return int(sv)
    return (int((c.get("abilities") or {}).get(ability, 10)) - 10) // 2


def _has(text, dtype) -> bool:
    """Does a resistance (or immunity) line cover this damage, from a spell (magical)?"""
    for part in re.split(r";", (text or "").lower()):
        if dtype in part and "nonmagical" not in part:
            return True
    return False


def damage_taken(amount, dtype, creature=None) -> tuple:
    """(what it takes, why) after its immunities, resistances and vulnerabilities."""
    if not creature or not dtype:
        return amount, ""
    from dnd_app.data.bestiary import get_creature
    c = get_creature(creature) or {}
    if _has(c.get("immune"), dtype):
        return 0, "immune"
    if _has(c.get("resist"), dtype):
        return amount // 2, "resistant"
    if _has(c.get("vulnerable"), dtype):
        return amount * 2, "vulnerable"
    return amount, ""


# ── walls that burn (Wall of Fire) ──────────────────────────────────────────

def burns_at_end(state, entry, name) -> list:
    """What burns the one whose turn ends: a wall of fire it's inside, or
    within 10 ft of the hot side of, on the map open now. [notice text]"""
    from dnd_app.core import dm_map as M
    maps = state.get("maps") or []
    if not maps:
        return []
    m = maps[max(0, min(int(state.get("map_index", 0) or 0), len(maps) - 1))]
    field, ident = ("pc", entry.get("key")) if entry.get("kind") == "pc" else ("entry", entry.get("id"))
    pc = next((p for p in m.get("pieces", []) if p.get(field) == ident), None)
    if pc is None:
        return []
    out = []
    here = M.piece_cells(pc)
    for a in m.get("areas", []):
        if a.get("floor") != pc.get("floor") or a.get("name") not in M.WALL_SPELLS or a.get("shape") not in M.WALL_SHAPES:
            continue
        wall = M.area_cells(m, a)
        if here & wall:
            out.append(f"{name} ends its turn inside the {a['name']}: 5d8 fire")
        elif here & M.hot_cells(m, a, wall):
            out.append(f"{name} ends its turn within 10 ft of the {a['name']}'s hot side: 5d8 fire")
    return out
