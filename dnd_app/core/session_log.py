"""Session summary (both apps' Notes pages): what happened since you opened
the character, since the last summary, or since the last long rest, as a
few lines to add under today's heading.

Two halves:
  * a small log of what happens in play, kept with the character
    ("session_log"): damage and healing and dropping to 0 (core/dying.py),
    spells cast (core/action_use.py note_spell_cast) and rests (each app's
    rest). Each entry has a running number "n" and a time "t".
  * snapshots of what you have -- items and how many, coins, XP -- taken
    when the character is opened ("_session_opened", not saved), when a
    summary is added and after a long rest ("session_marks"), to compare
    with now: what you gained, and what got used up or went.
Rolls come from the Dice Roller's history (core/roll_log.py).

    note(char, kind, **data)          log one thing
    mark_opened(char)                 on opening a character
    since_options(char) -> [(key, label)]
    summary(char, since) -> [{"key", "title", "text", "on"}]
    summary_text(sections, keys) -> the lines to add
    add_to_notes(char, page_index, text) -> the page's new text
"""
from __future__ import annotations

from collections import Counter
from datetime import date, datetime

LOG_MAX = 600
_COINS = {"PP": 10, "GP": 1, "EP": 0.5, "SP": 0.1, "CP": 0.01}


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def note(char: dict, kind: str, **data) -> None:
    """Log one thing: kind "damage" (amount, down), "heal" (amount), "spell"
    (name), "rest" (type)."""
    if not isinstance(char, dict):
        return
    log = char.setdefault("session_log", [])
    n = int(char.get("session_seq", 0) or 0) + 1
    char["session_seq"] = n
    log.append({"n": n, "t": _now(), "k": kind, **data})
    del log[:-LOG_MAX]


# ── Snapshots ────────────────────────────────────────────────────────────
def _items(char: dict) -> dict:
    out = Counter()
    for group in ("equipment", "magic_items"):
        for it in char.get(group) or []:
            name = it.get("name") if isinstance(it, dict) else it
            if name:
                out[str(name)] += int(it.get("qty", 1) or 1) if isinstance(it, dict) else 1
    return dict(out)


def _gp(char: dict) -> float:
    purse = char.get("currency") or {}
    return round(sum(float(purse.get(c, 0) or 0) * v for c, v in _COINS.items()), 2)


def snapshot(char: dict) -> dict:
    return {"n": int(char.get("session_seq", 0) or 0), "t": _now(), "items": _items(char),
            "gp": _gp(char), "xp": int(char.get("experience", 0) or 0)}


def mark_opened(char: dict) -> None:
    """The character was just opened: "since you opened it" starts here."""
    if isinstance(char, dict):
        char["_session_opened"] = snapshot(char)


def mark(char: dict, key: str) -> None:
    """A saved starting point: "summary" (one was just added) or
    "long_rest" (one was just taken)."""
    char.setdefault("session_marks", {})[key] = snapshot(char)


def _when(iso: str) -> str:
    try:
        t = datetime.fromisoformat(iso)
    except (TypeError, ValueError):
        return ""
    day = "today" if t.date() == date.today() else f"{t.day} {t.strftime('%b')}"
    return f"{day}, {t.strftime('%H:%M')}"


def since_options(char: dict) -> list:
    """[(key, label)] for the "Since" list, the newest first."""
    if "_session_opened" not in char:
        mark_opened(char)
    who = (char.get("name") or "").strip().split(" ")[0] or "this character"
    opts = [("opened", f"You opened {who} {_when(char['_session_opened']['t'])}",
             char["_session_opened"]["n"])]
    marks = char.get("session_marks") or {}
    if marks.get("summary"):
        opts.append(("summary", f"The last summary, {_when(marks['summary']['t'])}", marks["summary"]["n"]))
    if marks.get("long_rest"):
        opts.append(("long_rest", f"The last long rest, {_when(marks['long_rest']['t'])}",
                     marks["long_rest"]["n"]))
    opts.sort(key=lambda o: -o[2])
    return [(k, label) for k, label, _n in opts]


def _start(char: dict, since: str) -> dict:
    if since == "opened" or not (char.get("session_marks") or {}).get(since):
        if "_session_opened" not in char:
            mark_opened(char)
        return char["_session_opened"]
    return char["session_marks"][since]


# ── The summary ──────────────────────────────────────────────────────────
def _times(n: int) -> str:
    return {1: "once", 2: "twice"}.get(n, f"{n} times")


def _counted(names: list) -> str:
    c = Counter(names)
    return ", ".join(f"{n} ×{k}" if k > 1 else n for n, k in c.items())


def _plural(n, word):
    return f"{n} {word}" + ("" if n == 1 else "s")


def summary(char: dict, since: str = "opened") -> list:
    """What happened since `since` ("opened", "summary", "long_rest"), as
    sections: [{"key", "title", "text", "on"}], only those with something
    in them. "on" is whether it's ticked to begin with (Rolls isn't)."""
    start = _start(char, since)
    events = [e for e in char.get("session_log") or [] if e.get("n", 0) > start.get("n", 0)]
    out = []

    def add(key, title, text, on=True):
        if text:
            out.append({"key": key, "title": title, "text": text, "on": on})

    # hit points
    took = sum(int(e.get("amount", 0) or 0) for e in events if e["k"] == "damage")
    healed = sum(int(e.get("amount", 0) or 0) for e in events if e["k"] == "heal")
    downs = sum(1 for e in events if e["k"] == "damage" and e.get("down"))
    bits = []
    if took:
        bits.append(f"took {took} damage")
    if healed:
        bits.append(f"healed {healed}")
    hp = ", ".join(bits)
    if downs:
        hp = (hp + ". " if hp else "") + f"Dropped to 0 {_times(downs)}"
    add("hp", "Hit points", (hp[:1].upper() + hp[1:] + ".") if hp else "")

    # spells
    cast = [e.get("name", "") for e in events if e["k"] == "spell" and e.get("name")]
    add("spells", "Spells", _counted(cast) + "." if cast else "")

    # what you have: gone, and gained
    then, now = start.get("items") or {}, _items(char)
    gone = [(n, q - now.get(n, 0)) for n, q in then.items() if now.get(n, 0) < q]
    got = [(n, q - then.get(n, 0)) for n, q in now.items() if q > then.get(n, 0)]
    fmt = lambda pairs: ", ".join(f"{n} ×{k}" if k > 1 else n for n, k in pairs)
    add("used", "Items used or gone", fmt(gone) + "." if gone else "")
    gains = []
    xp = int(char.get("experience", 0) or 0) - int(start.get("xp", 0) or 0)
    if xp > 0:
        gains.append(f"{xp:,} XP")
    if got:
        gains.append(fmt(got))
    gp = round(_gp(char) - float(start.get("gp", 0) or 0), 2)
    if gp > 0:
        gains.append(f"{gp:g} gp")
    add("gained", "Gained", ", ".join(gains) + "." if gains else "")
    if gp < 0:
        add("spent", "Spent", f"{-gp:g} gp.")

    # rests
    rests = Counter(e.get("type", "") for e in events if e["k"] == "rest")
    parts = [_plural(rests[t], f"{t} rest") for t in ("short", "long") if rests.get(t)]
    add("rests", "Rests", ", ".join(parts) + "." if parts else "")

    # rolls, from the Dice Roller's history (off unless ticked)
    t0 = start.get("t", "")
    rolls = [r for r in char.get("roll_history") or [] if str(r.get("time", "")) > t0]
    if rolls:
        n20 = sum(1 for r in rolls if r.get("nat") == 20)
        n1 = sum(1 for r in rolls if r.get("nat") == 1)
        extra = [x for x in (f"{_plural(n20, 'natural 20')}" if n20 else "",
                             f"{_plural(n1, 'natural 1')}" if n1 else "") if x]
        add("rolls", "Rolls", _plural(len(rolls), "roll") + (": " + ", ".join(extra) if extra else "") + ".",
            on=False)
    return out


def summary_text(sections: list, keys) -> str:
    """The lines to add: a heading, then one bullet per ticked section."""
    keys = set(keys)
    lines = [f"• {s['title']}: {s['text'][:1].lower() + s['text'][1:] if s['key'] == 'hp' else s['text']}"
             for s in sections if s["key"] in keys]
    return "Session summary\n" + "\n".join(lines) if lines else ""


def add_to_notes(char: dict, index: int, text: str, today: date | None = None) -> str:
    """Put `text` under today's heading on notes page `index` (a new
    heading first when the page's top one isn't today's), and start the
    next summary from here. Returns the page's new text."""
    from dnd_app.core import notes as N
    pages = N._pages(char)
    if not (0 <= index < len(pages)) or not text:
        return ""
    page = pages[index]
    d = today or date.today()
    when = f"{d.day} {d.strftime('%b %Y')}"
    body = page.get("text", "")
    first = body.split("\n", 1)[0].strip()
    if not first.endswith(when):
        body = N.new_entry(char, index, d)
        first = body.split("\n", 1)[0]
    rest = body[len(first):].lstrip("\n")
    page["text"] = f"{first}\n\n{text}\n\n{rest}" if rest.strip() else f"{first}\n\n{text}\n"
    mark(char, "summary")
    return page["text"]
