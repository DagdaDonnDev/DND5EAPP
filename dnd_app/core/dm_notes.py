"""The DM screen's notes: sections (Sessions, NPCs, Places... and the DM's
own), each holding notes. Kept in the DM screen's state:

state["notebook"] = {
    "sections": [{"id", "name", "icon"}],             in the order shown
    "notes": [{"id", "section", "title", "body", "session", "made", "changed",
               "star": bool, "links": [{"kind", "key", "name"}],
               a quest's "stage" (open, active, done, failed) and "reward"}],
}

A link ("mention") points at a party character (kind "pc", key: its party
key), a monster in the Bestiary ("monster", key: its name), a map ("map",
key: its id), another note ("note", key: its id), or a spell, item, feat or
rule in the browsers (key: its name).

A campaign from before sections had one block of text, state["notes"]: it
becomes a note in Loose ends the first time the notebook is opened.
"""
import time
import uuid

DEFAULT_SECTIONS = (("sessions", "Sessions", "hourglass"), ("npcs", "NPCs", "identity"),
                    ("enemies", "Enemies", "skull"), ("places", "Places", "map"),
                    ("quests", "Quests", "star"), ("loot", "Loot", "coins"),
                    ("rules", "House rules", "shield"), ("loose", "Loose ends", "notes"))
OWN_ICON = "folder"
QUEST_STAGES = (("open", "Open"), ("active", "Active"), ("done", "Done"), ("failed", "Failed"))
LINK_KINDS = ("pc", "monster", "map", "note", "spell", "item", "feat", "rule", "trap", "table", "lore")


def _id() -> str:
    return uuid.uuid4().hex[:8]


def notebook(state: dict) -> dict:
    """The notebook, made (with the usual sections) the first time; the old
    single block of notes moved into it."""
    nb = state.get("notebook")
    if not isinstance(nb, dict):
        nb = {"sections": [{"id": i, "name": n, "icon": ic} for i, n, ic in DEFAULT_SECTIONS], "notes": []}
        state["notebook"] = nb
        old = (state.get("notes") or "").strip()
        if old:
            note = new_note(state, "loose", "Campaign notes")
            note["body"] = old
        state["notes"] = ""
    nb.setdefault("sections", []); nb.setdefault("notes", [])
    if not nb["sections"]:
        nb["sections"].append({"id": "loose", "name": "Loose ends", "icon": "notes"})
    for n in nb["notes"]:
        n.setdefault("links", []); n.setdefault("star", False); n.setdefault("body", "")
        if n.get("section") not in {s["id"] for s in nb["sections"]}:
            n["section"] = nb["sections"][-1]["id"]
    return nb


def section(state, sid):
    return next((s for s in notebook(state)["sections"] if s["id"] == sid), None)


def note(state, nid):
    return next((n for n in notebook(state)["notes"] if n["id"] == nid), None)


def notes_in(state, sid) -> list:
    """A section's notes: starred first, then the newest changed."""
    ns = [n for n in notebook(state)["notes"] if n["section"] == sid]
    return sorted(ns, key=lambda n: (not n.get("star"), -n.get("changed", 0)))


def search(state, text) -> list:
    """Every note with all the words of text in its title, body or links."""
    words = [w for w in (text or "").lower().split() if w]
    if not words:
        return []
    out = []
    for n in notebook(state)["notes"]:
        hay = " ".join([n.get("title", ""), n.get("body", "")] + [l.get("name", "") for l in n["links"]]).lower()
        if all(w in hay for w in words):
            out.append(n)
    return sorted(out, key=lambda n: (not n.get("star"), -n.get("changed", 0)))


def new_note(state, sid, title="") -> dict:
    """A note at the top of a section. In Sessions it's named for this session."""
    nb = state.get("notebook") if isinstance(state.get("notebook"), dict) else notebook(state)
    session = int(state.get("session", 1) or 1)
    if not title and sid == "sessions":
        title = f"Session {session}"
    now = time.time()
    n = {"id": _id(), "section": sid, "title": title or "New note", "body": "", "session": session,
         "made": now, "changed": now, "star": False, "links": []}
    nb["notes"].append(n)
    return n


def edit_note(n, **changes) -> bool:
    """Change a note's title, body or star; True if anything changed."""
    hit = False
    for k, v in changes.items():
        if n.get(k) != v:
            n[k] = v
            hit = True
    if hit:
        n["changed"] = time.time()
    return hit


def delete_note(state, nid):
    nb = notebook(state)
    nb["notes"] = [n for n in nb["notes"] if n["id"] != nid]
    for n in nb["notes"]:               # (and the links to it)
        n["links"] = [l for l in n["links"] if not (l["kind"] == "note" and l["key"] == nid)]


def add_link(n, kind, key, name) -> bool:
    if kind not in LINK_KINDS or any(l["kind"] == kind and l["key"] == key for l in n["links"]):
        return False
    n["links"].append({"kind": kind, "key": key, "name": name})
    n["changed"] = time.time()
    return True


def remove_link(n, kind, key):
    n["links"] = [l for l in n["links"] if not (l["kind"] == kind and l["key"] == key)]


def add_section(state, name) -> dict:
    s = {"id": _id(), "name": name.strip() or "New section", "icon": OWN_ICON}
    notebook(state)["sections"].append(s)
    return s


def rename_section(state, sid, name):
    s = section(state, sid)
    if s is not None and name.strip():
        s["name"] = name.strip()


def move_section(state, sid, step):
    secs = notebook(state)["sections"]
    i = next((k for k, s in enumerate(secs) if s["id"] == sid), None)
    if i is None:
        return
    j = max(0, min(len(secs) - 1, i + step))
    secs.insert(j, secs.pop(i))


def remove_section(state, sid) -> str | None:
    """Take a section away; its notes go to the next one up (or down). The
    section they went to, or None if it's the only one (it stays)."""
    nb = notebook(state)
    secs = nb["sections"]
    i = next((k for k, s in enumerate(secs) if s["id"] == sid), None)
    if i is None or len(secs) == 1:
        return None
    into = secs[i - 1 if i else 1]["id"]
    for n in nb["notes"]:
        if n["section"] == sid:
            n["section"] = into
    secs.pop(i)
    return into


def when(ts, now=None) -> str:
    """'today', 'yesterday', '3 days ago', 'last week', '2 weeks ago'... for a time."""
    if not ts:
        return ""
    now = now or time.time()
    days = int((time.mktime(time.localtime(now)[:3] + (0, 0, 0, 0, 0, -1))
                - time.mktime(time.localtime(ts)[:3] + (0, 0, 0, 0, 0, -1))) // 86400)
    if days <= 0:
        return "today"
    if days == 1:
        return "yesterday"
    if days < 7:
        return f"{days} days ago"
    if days < 14:
        return "last week"
    if days < 60:
        return f"{days // 7} weeks ago"
    return time.strftime("%d %b %Y", time.localtime(ts)).lstrip("0")
