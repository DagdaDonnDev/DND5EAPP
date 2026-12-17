"""The DM screen's records (no Qt): one per campaign folder.

A campaign's party is the saved characters in its folder; the players send
their characters as exported .json files, and importing one puts it in the
folder (a newer copy of a character already there replaces it: a level-up).

Everything the DM tracks in play -- hit points, temporary hit points,
conditions, initiative, monsters, notes -- is kept in the DM screen's own
file, Documents/MIMIC/Maps/<campaign>.json (core.save_load.maps_dir),
never in the players' character files.

Encounter difficulty is the 2014 Dungeon Master's Guide's: each
character's XP thresholds added up, against the monsters' XP times the
multiplier for how many there are (one step up for a party of fewer than
three, one step down for six or more).
"""
import copy
import json
import os
import random
import re
import uuid

from .save_load import get_save_dir, list_saved_characters, migrate_character

UNCATEGORIZED = "Uncategorized"

# per character level: Easy, Medium, Hard, Deadly (DMG 2014, p. 82)
XP_THRESHOLDS = {
    1: (25, 50, 75, 100), 2: (50, 100, 150, 200), 3: (75, 150, 225, 400),
    4: (125, 250, 375, 500), 5: (250, 500, 750, 1100), 6: (300, 600, 900, 1400),
    7: (350, 750, 1100, 1700), 8: (450, 900, 1400, 2100), 9: (550, 1100, 1600, 2400),
    10: (600, 1200, 1900, 2800), 11: (800, 1600, 2400, 3600), 12: (1000, 2000, 3000, 4500),
    13: (1100, 2200, 3400, 5100), 14: (1250, 2500, 3800, 5700), 15: (1400, 2800, 4300, 6400),
    16: (1600, 3200, 4800, 7200), 17: (2000, 3900, 5900, 8800), 18: (2100, 4200, 6300, 9500),
    19: (2400, 4900, 7300, 10900), 20: (2800, 5700, 8500, 12700),
}
DIFFICULTIES = ("Easy", "Medium", "Hard", "Deadly")
# the multiplier steps; 1 monster is step 1 (x1), 2 is x1.5, 3-6 x2,
# 7-10 x2.5, 11-14 x3, 15+ x4; the ends (x0.5, x5) are only reached by
# the party-size shift
MULTIPLIERS = (0.5, 1, 1.5, 2, 2.5, 3, 4, 5)

ABILITIES = ("STR", "DEX", "CON", "INT", "WIS", "CHA")


# ── where it's kept ─────────────────────────────────────────────────────────

def dm_dir() -> str:
    """The DM screens' folder: Documents/MIMIC/Maps."""
    from dnd_app.core.save_load import maps_dir
    return maps_dir()


def remember_last(campaign: str):
    """The campaign whose DM screen was opened last (the start screen's
    Run a game button opens it again)."""
    try:
        with open(os.path.join(dm_dir(), "last.txt"), "w", encoding="utf-8") as f:
            f.write(campaign or "")
    except OSError:
        pass


def last_campaign() -> str | None:
    try:
        with open(os.path.join(dm_dir(), "last.txt"), encoding="utf-8") as f:
            return f.read().strip() or UNCATEGORIZED
    except OSError:
        return None


def _safe(name: str) -> str:
    s = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name or UNCATEGORIZED).strip(" .")
    return s or UNCATEGORIZED


def images_dir() -> str:
    """Where pictures put under the maps are kept (copies, so the map still
    has them if the originals move)."""
    return os.path.join(dm_dir(), "images")


def import_image(path: str) -> str:
    """Copy a picture in; its file name in images_dir()."""
    import hashlib
    with open(path, "rb") as f:
        data = f.read()
    ext = os.path.splitext(path)[1].lower() or ".png"
    name = hashlib.sha1(data).hexdigest()[:16] + ext
    os.makedirs(images_dir(), exist_ok=True)
    dest = os.path.join(images_dir(), name)
    if not os.path.exists(dest):
        with open(dest + ".tmp", "wb") as f:
            f.write(data)
        os.replace(dest + ".tmp", dest)
    return name


def image_path(name: str) -> str:
    return os.path.join(images_dir(), os.path.basename(name or ""))


MAP_EXT = ".mimicmap"


def export_map(m: dict, path: str):
    """A map to a file, for another campaign or another DM: its floors,
    walls, ground, scenery, lights and marks, and the pictures under it.
    Not the creatures on it, the spells cast or what the players have seen."""
    import base64
    from dnd_app.core import dm_map as M
    out = M.clone(m)
    out["pieces"], out["areas"] = [], []
    out.pop("fog", None)
    pictures = {}
    for f in out["floors"]:
        name = (f.get("image") or {}).get("file")
        if name and os.path.exists(image_path(name)):
            with open(image_path(name), "rb") as fh:
                pictures[name] = base64.b64encode(fh.read()).decode("ascii")
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump({"mimic_map": 1, "map": out, "pictures": pictures}, fh, ensure_ascii=False)
    os.replace(tmp, path)


def import_map(path: str) -> dict:
    """A map from a file export_map wrote, as a new map (its pictures copied in)."""
    import base64
    import hashlib
    from dnd_app.core import dm_map as M
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict) or "mimic_map" not in data or not isinstance(data.get("map"), dict):
        raise ValueError("That isn't a map saved from a DM screen.")
    m = M.tidy(data["map"])
    m["id"] = M.new_id()
    m["pieces"], m["areas"] = [], []
    m.pop("fog", None)
    names = {}
    for name, b64 in (data.get("pictures") or {}).items():
        raw = base64.b64decode(b64)
        new = hashlib.sha1(raw).hexdigest()[:16] + (os.path.splitext(name)[1].lower() or ".png")
        os.makedirs(images_dir(), exist_ok=True)
        dest = image_path(new)
        if not os.path.exists(dest):
            with open(dest + ".tmp", "wb") as fh:
                fh.write(raw)
            os.replace(dest + ".tmp", dest)
        names[name] = new
    for f in m["floors"]:
        img = f.get("image")
        if img and img.get("file") in names:
            img["file"] = names[img["file"]]
    return m


def state_path(campaign: str) -> str:
    return os.path.join(dm_dir(), _safe(campaign) + ".json")


def blank_state(campaign: str) -> dict:
    return {"campaign": campaign, "session": 1, "party": {},
            "init": {"round": 0, "turn": 0, "order": []}, "notes": ""}


def load_state(campaign: str) -> dict:
    state = blank_state(campaign)
    try:
        with open(state_path(campaign), "r", encoding="utf-8") as f:
            saved = json.load(f)
        if isinstance(saved, dict):
            state.update(saved)
            state["init"] = {**blank_state(campaign)["init"], **(saved.get("init") or {})}
    except (OSError, ValueError):
        pass
    state["campaign"] = campaign
    return state


def save_state(state: dict) -> None:
    path = state_path(state.get("campaign", ""))
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2, ensure_ascii=False)
    os.replace(tmp, path)


# ── the party ───────────────────────────────────────────────────────────────

def folder_of(campaign: str) -> str:
    """The `folder` field the campaign's characters carry ("" for the
    characters in no folder)."""
    return "" if campaign == UNCATEGORIZED else campaign


def party_entries(campaign: str) -> list:
    """The start menu's rows for the campaign's characters (only those
    with a class: a character still being made isn't in the party)."""
    folder = folder_of(campaign)
    rows = [r for r in list_saved_characters()
            if (r.get("folder") or "") == folder and r.get("classes")]
    return sorted(rows, key=lambda r: r["name"].lower())


def key_of(filepath: str) -> str:
    """A character's key in the DM screen's records: its file's name."""
    return os.path.basename(filepath)


def read_character(filepath: str) -> dict:
    """The character from its file, with its numbers worked out, without
    marking it opened or writing anything back."""
    from .calculator import update_all
    with open(filepath, "r", encoding="utf-8") as f:
        char = migrate_character(json.load(f))
    try:
        update_all(char)
    except Exception:
        pass
    return char


def _safe_call(fn, *a, default=None):
    try:
        return fn(*a)
    except Exception:
        return default


def card_stats(char: dict) -> dict:
    """What a party card shows."""
    from . import calculator as c
    from .character import total_level, ability_mod
    speeds = _safe_call(c.get_effective_speed, char, default={}) or {}
    senses = _safe_call(c.get_character_senses, char, default={}) or {}
    saves = _safe_call(c.all_saving_throw_bonuses, char, default={}) or {}
    classes = char.get("classes") or []
    caster = any((cl.get("class") in ("Bard", "Cleric", "Druid", "Paladin", "Ranger", "Sorcerer",
                                      "Warlock", "Wizard", "Artificer")
                  or cl.get("subclass") in ("Eldritch Knight", "Arcane Trickster"))
                 for cl in classes if isinstance(cl, dict))
    return {
        "name": char.get("name", "Unnamed"),
        "classes": " / ".join(f"{cl.get('class', '?')} {cl.get('level', 1)}"
                              for cl in classes if isinstance(cl, dict)),
        "first_class": (classes[0].get("class", "") if classes and isinstance(classes[0], dict) else ""),
        "level": _safe_call(total_level, char, default=1) or 1,
        "race": char.get("species") or char.get("race", "") or "",
        "max_hp": max(1, int(char.get("max_hp") or _safe_call(c.compute_max_hp, char, default=1) or 1)),
        "ac": _safe_call(c.get_ac, char, default=10),
        "init": _safe_call(c.get_initiative, char, default=0) or 0,
        "speed": {k: v for k, v in speeds.items() if v} or {"walk": char.get("speed", 30)},
        "pp": _safe_call(c.get_passive_perception, char, default=10),
        "pins": _safe_call(c.get_passive_insight, char, default=10),
        "pinv": _safe_call(c.get_passive_investigation, char, default=10),
        "saves": {ab: saves.get(ab, 0) for ab in ABILITIES},
        # proficient: more than the ability's own modifier
        "save_profs": {ab for ab in ABILITIES
                       if saves.get(ab, 0) > (_safe_call(ability_mod, char, ab, default=0) or 0)},
        "spell_dc": _safe_call(c.get_spell_save_dc, char, default=None) if caster else None,
        "languages": _safe_call(c.known_languages, char, default=[]) or [],
        "darkvision": int(senses.get("darkvision") or 0),
        "senses": {k: v for k, v in senses.items() if isinstance(v, int) and v},
    }


def party_record(state: dict, key: str, max_hp: int) -> dict:
    """The DM's own record of a character: hit points (full until the DM
    says otherwise), temporary hit points, conditions."""
    rec = state["party"].setdefault(key, {"hp": max_hp, "temp": 0, "conds": []})
    rec.setdefault("temp", 0); rec.setdefault("conds", [])
    if rec.get("max") != max_hp:
        # a level-up (or a newly imported character): keep the damage taken
        lost = max(0, (rec.get("max") or max_hp) - rec.get("hp", max_hp))
        rec["hp"] = max(0, max_hp - lost) if rec.get("max") else max_hp
        rec["max"] = max_hp
    return rec


def import_character(path: str, campaign: str) -> tuple:
    """Put a player's exported character into the campaign. Returns
    (name, replaced): replaced when a character of that name was already
    in the campaign (its file is overwritten with the newer one)."""
    from .save_load import save_character, validate_character, character_filename
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (ValueError, UnicodeDecodeError):
        raise ValueError("That file isn't a character.")
    if not isinstance(data, dict):
        raise ValueError("That file isn't a character.")
    char = migrate_character(data)
    ok, errors = validate_character(char)
    if not ok:
        raise ValueError("That file isn't a character: " + "; ".join(errors[:3]))
    folder = folder_of(campaign)
    char["folder"] = folder
    name = char.get("name", "").strip()
    target, replaced = None, False
    for row in list_saved_characters():
        if (row.get("folder") or "") == folder and row["name"].strip().lower() == name.lower():
            target, replaced = row["filepath"], True
            break
    if target is None:
        target = character_filename(char)
        if os.path.exists(target):
            # someone of the same name in another campaign: keep both
            root = target[:-5]
            target = f"{root}_{_safe(campaign).replace(' ', '_')}.json"
            n = 2
            while os.path.exists(target):
                target = f"{root}_{_safe(campaign).replace(' ', '_')}_{n}.json"; n += 1
    save_character(char, target)
    return name, replaced


# ── hit points and conditions ───────────────────────────────────────────────

def damage(rec: dict, amount: int) -> None:
    """Temporary hit points go first."""
    amount = max(0, int(amount))
    temp = rec.get("temp", 0)
    used = min(temp, amount)
    rec["temp"] = temp - used
    rec["hp"] = max(0, rec.get("hp", 0) - (amount - used))


def heal(rec: dict, amount: int, max_hp: int) -> None:
    rec["hp"] = min(max_hp, rec.get("hp", 0) + max(0, int(amount)))


def set_hp(rec: dict, now: int, most: int) -> None:
    """A monster's hit points set outright: now, and at most (its maximum)."""
    rec["max"] = max(1, int(most))
    rec["hp"] = max(0, min(rec["max"], int(now)))


def set_temp(rec: dict, amount: int) -> None:
    """Temporary hit points don't stack: the higher stays."""
    rec["temp"] = max(rec.get("temp", 0), max(0, int(amount)))


def hp_state(hp: int, max_hp: int) -> str:
    if hp <= 0:
        return "Down"
    if hp <= max_hp // 2:
        return "Bloodied"
    return ""


def toggle_condition(rec: dict, cond: str) -> None:
    conds = rec.setdefault("conds", [])
    if cond.startswith("Exhaustion"):
        conds[:] = [c for c in conds if not c.startswith("Exhaustion")]
        if cond != "Exhaustion 0":
            conds.append(cond)
        return
    if cond in conds:
        conds.remove(cond)
    else:
        conds.append(cond)


# ── initiative ──────────────────────────────────────────────────────────────

def _new_id() -> str:
    return uuid.uuid4().hex[:8]


def add_pc(state: dict, key: str, name: str, init_bonus: int) -> dict:
    order = state["init"]["order"]
    for e in order:
        if e.get("kind") == "pc" and e.get("key") == key:
            return e
    e = {"id": _new_id(), "kind": "pc", "key": key, "name": name, "init": None, "bonus": init_bonus}
    order.append(e)
    return e


def add_monsters(state: dict, creature: str, count: int = 1, roll_hp: bool = False,
                 ally: bool = False) -> list:
    """Bestiary creatures, numbered after any of the same kind already in."""
    from dnd_app.data.bestiary import get_creature
    c = get_creature(creature) or {}
    order = state["init"]["order"]
    same = [e for e in order if e.get("creature") == creature]
    numbers = [int(m.group(1)) for e in same if (m := re.search(r" (\d+)$", e.get("name", "")))]
    start = max(numbers, default=len(same)) + 1
    added = []
    for i in range(max(1, int(count))):
        hp = roll_dice(c.get("hp_dice", "")) if roll_hp and c.get("hp_dice") else int(c.get("hp") or 1)
        e = {"id": _new_id(), "kind": "ally" if ally else "monster", "creature": creature,
             "name": f"{creature} {start + i}", "init": None, "bonus": int(c.get("initiative") or 0),
             "hp": max(1, hp), "max": max(1, hp), "temp": 0, "ac": int(c.get("ac") or 10),
             "xp": int(c.get("xp") or 0), "cr": str(c.get("cr", "")), "conds": [], "piece": "pawn",
             "dex": int((c.get("abilities") or {}).get("DEX", 10))}
        order.append(e)
        added.append(e)
    return added


def roll_dice(expr: str) -> int:
    """'2d6+1' rolled."""
    total = 0
    m_all = re.findall(r"([+-]?)\s*(\d*)d(\d+)|([+-]?)\s*(\d+)(?!\s*d)", expr.replace(" ", ""))
    for sign, n, die, sign2, flat in m_all:
        if die:
            v = sum(random.randint(1, int(die)) for _ in range(int(n or 1)))
            total += -v if sign == "-" else v
        elif flat:
            total += -int(flat) if sign2 == "-" else int(flat)
    return total


def roll_initiative(state: dict, which=("monster", "ally")) -> None:
    for e in state["init"]["order"]:
        if e.get("kind") in which:
            e["init"] = random.randint(1, 20) + int(e.get("bonus") or 0)
    sort_order(state)


def sort_order(state: dict) -> None:
    """Highest first; a tie goes to the higher bonus. The one whose turn
    it is stays the one whose turn it is."""
    init = state["init"]
    order = init["order"]
    current = order[init["turn"]]["id"] if order and 0 <= init["turn"] < len(order) else None
    order.sort(key=lambda e: (e.get("init") is None, -(e.get("init") or 0),
                              -(e.get("bonus") or 0), e.get("name", "")))
    if current:
        init["turn"] = next((i for i, e in enumerate(order) if e["id"] == current), 0)


def next_turn(state: dict) -> None:
    init = state["init"]
    if not init["order"]:
        return
    if init["round"] == 0:
        init["round"], init["turn"] = 1, 0
        return
    init["turn"] += 1
    if init["turn"] >= len(init["order"]):
        init["turn"] = 0
        init["round"] += 1


def previous_turn(state: dict) -> None:
    init = state["init"]
    if not init["order"] or init["round"] == 0:
        return
    init["turn"] -= 1
    if init["turn"] < 0:
        if init["round"] <= 1:
            init["turn"] = 0
        else:
            init["round"] -= 1
            init["turn"] = len(init["order"]) - 1


def remove_entry(state: dict, entry_id: str) -> None:
    init = state["init"]
    idx = next((i for i, e in enumerate(init["order"]) if e["id"] == entry_id), None)
    if idx is None:
        return
    del init["order"][idx]
    if idx < init["turn"] or init["turn"] >= len(init["order"]):
        init["turn"] = max(0, init["turn"] - 1) if init["order"] else 0


def end_combat(state: dict, keep_monsters: bool = False) -> None:
    init = state["init"]
    init["round"], init["turn"] = 0, 0
    state.pop("moved", None)                    # (how far each walked this turn)
    if not keep_monsters:
        init["order"] = [e for e in init["order"] if e.get("kind") == "pc"]
    for e in init["order"]:
        e["init"] = None


# ── encounter difficulty ────────────────────────────────────────────────────

def multiplier(monsters: int, party_size: int) -> float:
    if monsters <= 0:
        return 1
    step = 1 if monsters == 1 else 2 if monsters == 2 else 3 if monsters <= 6 else \
        4 if monsters <= 10 else 5 if monsters <= 14 else 6
    if party_size and party_size < 3:
        step += 1
    elif party_size >= 6:
        step -= 1
    return MULTIPLIERS[max(0, min(len(MULTIPLIERS) - 1, step))]


def difficulty(levels: list, monster_xp: list) -> dict:
    """levels: each character's level. monster_xp: each hostile
    creature's XP. Returns the thresholds, the adjusted XP and the
    rating ("Trivial" below Easy)."""
    thresholds = [0, 0, 0, 0]
    for lv in levels:
        row = XP_THRESHOLDS.get(max(1, min(20, int(lv or 1))))
        thresholds = [a + b for a, b in zip(thresholds, row)]
    base = sum(monster_xp)
    mult = multiplier(len(monster_xp), len(levels))
    adjusted = int(base * mult)
    rating = "Trivial"
    for name, t in zip(DIFFICULTIES, thresholds):
        if adjusted >= t:
            rating = name
    return {"thresholds": dict(zip(DIFFICULTIES, thresholds)), "base": base,
            "multiplier": mult, "adjusted": adjusted, "rating": rating,
            "per_character": (base // len(levels)) if levels else base}
