"""Search everywhere: one box (Ctrl+K on desktop, Search in Android's
menu) that finds anything on the sheet or in the books -- a spell, an
action, an item, a feature or feat, a condition, a creature, or a page
of the sheet -- and says where it lives.

build_index(char) lists everything once (each time the box opens);
search(index, text) picks what matches, best first, grouped by kind.
Each entry is a plain dict, the same on both apps:
    kind   "page" | "spell" | "action" | "item" | "feature" | "feat"
           | "condition" | "creature"
    name   what it's called
    sub    a line about it ("3rd level · Evocation · prepared")
    where  where it lives on the sheet ("Spells › My Spells")
    owned  it's the character's own (a spell they know, an item they
           carry); False for what's only in the books, shown greyed
    to     where Enter goes -- see the UIs' go_to()
    text   the details, for a feature or an action (else "")
"""
import re

KINDS = ("page", "spell", "action", "item", "feature", "feat", "condition", "creature")
HEADINGS = {"page": "PAGES", "spell": "SPELLS", "action": "ACTIONS", "item": "ITEMS",
            "feature": "FEATURES", "feat": "FEATS", "condition": "CONDITIONS", "creature": "CREATURES"}
ICONS = {"page": "home", "spell": "spells", "action": "bolt", "item": "package", "feature": "features",
         "feat": "star", "condition": "effects", "creature": "paw"}
PER_KIND = 6          # most rows of one kind shown
MAX_ROWS = 30

# The sheet's pages and the things on every page, with other words for them
PAGES = [
    ("Overview", "abilities scores saves skills proficiencies senses", "tab:Overview"),
    ("Combat", "hit points hp ac armor class attacks weapons initiative conditions effects", "tab:Combat"),
    ("Inventory", "gear equipment items money coins gold carrying", "tab:Inventory"),
    ("Spells", "spellcasting slots my spells spell browser", "tab:Spells"),
    ("Creatures", "companions familiar mounts summons bestiary wild shape", "tab:Creatures"),
    ("Features", "class features race traits background feats", "tab:Features"),
    ("Notes", "backstory personality traits ideals bonds flaws journal session", "tab:Notes"),
    ("Choices", "level up levelling subclass pending choices", "tab:Choices"),
    ("Rest", "short rest long rest hit dice", "do:rest"),
    ("Dice Roller", "roll dice d20 history", "do:dice"),
    ("Settings", "theme text size options table rules", "do:settings"),
    ("Export", "pdf character sheet text summary print", "do:export"),
    ("Level Up", "level up levelling new level", "do:levelup"),
]

_ORD = {1: "1st", 2: "2nd", 3: "3rd"}


def _level(n: int) -> str:
    return "Cantrip" if n == 0 else f"{_ORD.get(n, f'{n}th')} level"


def _short(text: str, limit: int = 70) -> str:
    text = re.sub(r"<[^>]+>|\*\*|__", "", text or "")
    text = " ".join(text.split())
    first = re.split(r"(?<=[.!?])\s", text, maxsplit=1)[0]
    return first if len(first) <= limit else first[:limit - 1].rstrip(" ,;:") + "…"


def _names(lst) -> list:
    out = []
    for x in lst or []:
        n = x.get("name") if isinstance(x, dict) else x
        if n:
            out.append(str(n))
    return out


def _entry(kind, name, sub, where, owned, to, text=""):
    return {"kind": kind, "name": name, "sub": sub, "where": where, "owned": bool(owned), "to": to,
            "text": text}


# ── The index ────────────────────────────────────────────────────────────
def build_index(char: dict) -> list:
    out = []
    for name, words, to in PAGES:
        e = _entry("page", name, "", "", True, to)
        e["also"] = words
        out.append(e)
    for fn in (_spells, _actions, _items, _features, _feats, _conditions, _creatures):
        try:
            out.extend(fn(char))
        except Exception:      # one broken part never stops the rest
            import logging
            logging.getLogger("dnd_app.search").exception("search index: %s", fn.__name__)
    return out


def _spells(char):
    from dnd_app.data.spells import ALL_SPELLS
    known = set(_names(char.get("spells_known"))) | set(_names(char.get("cantrips"))) \
        | set(_names(char.get("item_granted_spells")))
    prepared = set(_names(char.get("spells_prepared")))
    out = []
    for sp in ALL_SPELLS:
        n = sp["name"]
        mine = n in known or n in prepared
        state = ("prepared" if n in prepared and sp["level"] else "known") if mine else "not learned yet"
        sub = f"{_level(sp['level'])} · {sp['school']} · {state}"
        out.append(_entry("spell", n, sub, "Spells › My Spells" if mine else "Spells › Spell Browser",
                          mine, "spell:mine" if mine else "spell:browser"))
    return out


_BUCKET_TAB = {"Action": "Action", "Bonus Action": "Bonus Action", "Reaction": "Reaction", "Passive": "Other"}


def _actions(char):
    from dnd_app.core.actions import build_action_abilities
    out, seen = [], set()
    for bucket, rows in build_action_abilities(char).items():
        tab = _BUCKET_TAB.get(bucket, bucket)
        for row in rows:
            name, desc = row[0], row[1] if len(row) > 1 else ""
            name = re.sub(r"\s*\(passive\)$", "", str(name))
            if (name, tab) in seen:
                continue
            seen.add((name, tab))
            what = {"Passive": "Always on"}.get(bucket, bucket)
            sub = what + (f" · {_short(desc, 60)}" if desc else "")
            out.append(_entry("action", name, sub, f"Combat › {tab}", True, f"action:{tab}", desc or ""))
    return out


def _items(char):
    from dnd_app.data import items as I
    from dnd_app.data.magic_items import ALL_MAGIC_ITEMS
    out, mine = [], set()
    for it in char.get("equipment") or []:
        n = it.get("name") if isinstance(it, dict) else it
        if not n or n in mine:
            continue
        mine.add(n)
        qty = it.get("qty", 1) if isinstance(it, dict) else 1
        out.append(_entry("item", n, f"In your inventory · {qty}", "Inventory", True, "item:mine"))
    for it in char.get("magic_items") or []:
        n = it.get("name") if isinstance(it, dict) else it
        if not n or n in mine:
            continue
        mine.add(n)
        flags = [f for f, on in (("equipped", isinstance(it, dict) and it.get("equipped")),
                                 ("attuned", n in (char.get("attuned_items") or []))) if on]
        out.append(_entry("item", n, "Magic item · in your inventory" + (" · " + ", ".join(flags) if flags else ""),
                          "Inventory", True, "item:mine"))
    gear = ([w[0] for w in I.ALL_WEAPONS] + I.ARMOR_NAMES + I.GEAR_NAMES + I.ARTISAN_TOOLS + I.GAMING_SETS
            + I.INSTRUMENT_TOOLS + I.OTHER_TOOLS)
    for n in dict.fromkeys(gear):
        if n not in mine:
            out.append(_entry("item", n, "Equipment · not owned", "Inventory › Equipment", False, "item:equipment"))
    for mi in ALL_MAGIC_ITEMS:
        n = mi["name"]
        if n not in mine:
            out.append(_entry("item", n, f"Magic item · {mi.get('rarity', '').lower()} · not owned",
                              "Inventory › Magic Items", False, "item:magic"))
    return out


def _features(char):
    from dnd_app.core.feature_page import feature_page
    out, seen = [], set()
    for sec in feature_page(char):
        cards = list(sec.get("cards") or [])
        for row in sec.get("levels") or []:
            cards.extend(row.get("cards") or [])
        for c in cards:
            if c.get("future") or c["name"] in seen:
                continue
            seen.add(c["name"])
            text = c.get("text") or c.get("summary") or ""
            out.append(_entry("feature", c["name"], _short(c.get("summary") or text, 70) or sec.get("title", ""),
                              "Features", True, "feature", text))
    return out


def _feats(char):
    from dnd_app.data.feats import ALL_FEATS, feat_summary
    mine = set(_names(char.get("feats")))
    out = []
    for f in ALL_FEATS:
        n = f["name"]
        sub = ("Your feat · " if n in mine else "") + (_short(feat_summary(f), 60) or f.get("source", ""))
        out.append(_entry("feat", n, sub, "Features" if n in mine else "Features › Feats", n in mine,
                          "feature" if n in mine else "feat"))
    return out


def _conditions(char):
    from dnd_app.data.conditions import CONDITIONS
    on = set(_names(char.get("conditions")))
    out = []
    for n, c in CONDITIONS.items():
        sub = ("On you · " if n in on else "") + _short(c.get("summary", ""), 60)
        out.append(_entry("condition", n, sub, "Combat › Conditions", n in on, "condition"))
    return out


def _creatures(char):
    from dnd_app.data.bestiary_data import BESTIARY
    mine = set()
    for group in ("owned_mounts", "owned_vehicles", "owned_summons", "active_summoned_companions"):
        for c in char.get(group) or []:
            n = c.get("name") if isinstance(c, dict) else c
            if n:
                mine.add(str(n))
    out = []
    for n in sorted(mine):
        out.append(_entry("creature", n, "One of your creatures", "Creatures", True, "creature:mine"))
    for n, sb in BESTIARY.items():
        if n in mine:
            continue
        kind = sb.get("type", "") or ""
        cr = sb.get("cr")
        out.append(_entry("creature", n, f"{kind} · CR {cr}" if cr not in (None, "") else kind,
                          "Creatures › Bestiary", False, "creature:bestiary"))
    return out


# ── Finding ──────────────────────────────────────────────────────────────
def _score(entry: dict, words: list, phrase: str):
    """Lower is better; None when it doesn't match. Every word typed must
    be in the name (a page's other words count too)."""
    name = entry["name"].casefold()
    hay = name + " " + entry.get("also", "")
    if not all(w in hay for w in words):
        return None
    if name == phrase:
        s = 0
    elif name.startswith(phrase):
        s = 1
    elif re.search(r"\b" + re.escape(phrase), name):
        s = 2
    elif phrase in name:
        s = 3
    else:
        s = 4
    return s + (0 if entry["owned"] else 5)


def search(index: list, text: str) -> list:
    """What matches `text`: [(kind, [entries])], kinds in KINDS order,
    each best first (yours before what's only in the books), at most
    PER_KIND each and MAX_ROWS in all. Nothing for under 2 letters."""
    phrase = " ".join((text or "").casefold().split())
    if len(phrase) < 2:
        return []
    words = phrase.split()
    found = {}
    for e in index:
        s = _score(e, words, phrase)
        if s is not None:
            found.setdefault(e["kind"], []).append((s, len(e["name"]), e["name"].casefold(), e))
    out, total = [], 0
    for kind in KINDS:
        rows = sorted(found.get(kind, []), key=lambda r: r[:3])
        if not rows or total >= MAX_ROWS:
            continue
        rows = [r[3] for r in rows[:min(PER_KIND, MAX_ROWS - total)]]
        total += len(rows)
        out.append((kind, rows))
    # what matches best leads: its group goes first
    best = {k: min(_score(e, words, phrase) for e in rows) for k, rows in out}
    out.sort(key=lambda kr: (best[kr[0]], KINDS.index(kr[0])))
    return out


def count(results: list) -> int:
    return sum(len(rows) for _k, rows in results)


# ── Details (Android's details page; desktop opens each kind's own) ─────
def details(char: dict, entry: dict) -> dict:
    """What a result's details page says: {name, subtitle, facts: [str],
    desc}, or {name, subtitle, html} for a creature's stat block."""
    kind, name = entry.get("kind", ""), entry.get("name", "")
    out = {"name": name, "subtitle": "", "facts": [], "desc": "", "html": ""}
    try:
        if kind == "spell":
            from dnd_app.data.spells import get_spell
            sp = get_spell(name) or {}
            tags = [t for t, on in (("Concentration", sp.get("concentration")), ("Ritual", sp.get("ritual"))) if on]
            out["subtitle"] = f"{_level(sp.get('level', 0))} · {sp.get('school', '')}" \
                + (" · " + " · ".join(tags) if tags else "")
            out["facts"] = [f"{k}: {sp[f]}" for k, f in (("Casting time", "cast_time"), ("Range", "range"),
                                                       ("Duration", "duration"), ("Components", "components"))
                            if sp.get(f)]
            out["desc"] = sp.get("desc", "")
            if sp.get("source"):
                out["facts"].append(f"Source: {sp['source']}")
        elif kind == "item":
            from dnd_app.core.item_details import item_detail
            d = item_detail(char, name) or {}
            sub = d.get("subtitle", "")
            if d.get("rarity"):
                sub = f"{d['rarity']} {sub.lower()}".strip()
            out.update(subtitle=sub, facts=list(d.get("facts") or []), desc=d.get("desc", ""))
        elif kind == "condition":
            from dnd_app.data.conditions import CONDITIONS
            c = CONDITIONS.get(name, {})
            out["subtitle"] = c.get("summary", "")
            out["desc"] = "\n\n".join("• " + e for e in c.get("effects") or [])
            if c.get("source"):
                out["facts"] = [f"Source: {c['source']}"]
        elif kind == "creature":
            from dnd_app.core.bestiary import creature_html
            out["html"] = creature_html(name)
            out["subtitle"] = entry.get("sub", "")
            if not out["html"]:
                out["desc"] = entry.get("sub", "")
        elif kind == "feat":
            from dnd_app.data.feats import get_feat
            f = get_feat(name) or {}
            out["subtitle"] = "Feat" + (f" · {f['source']}" if f.get("source") else "")
            if f.get("prereq"):
                out["facts"] = [f"Prerequisite: {f['prereq']}"]
            out["desc"] = f.get("special", "")
        else:     # an action, a feature or a page: its own words
            out["subtitle"] = entry.get("where", "")
            out["desc"] = entry.get("text") or entry.get("sub", "")
    except Exception:
        import logging
        logging.getLogger("dnd_app.search").exception("search details: %s", name)
        out["desc"] = out["desc"] or entry.get("sub", "")
    return out
