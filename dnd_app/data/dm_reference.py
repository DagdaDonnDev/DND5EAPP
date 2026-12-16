"""What the DM screen's reference browsers read: variant rules, traps and
hazards, objects, cults and boons, deities and roll tables. Made by
`python -m dnd_app.data.dm_reference` from docs/reference/*-sublist.md into
dm_reference_data.py (the docs don't ship with the app); change those and
rebuild rather than editing the data file.

Each entry: {"name", "group", "kind" (its line under the name, "Wilderness
Hazard"), "text" (the rest, in the files' markdown)}; a deity has its
"alignment", "pantheon", "domains", "symbol", "category"; a table its "die"
("d8", or "" if it isn't rolled on) and "rolls" [[low, high, result]]."""
import os
import re

_HERE = os.path.dirname(os.path.abspath(__file__))
_DATA = os.path.join(_HERE, "dm_reference_data.py")
FILES = (("variantrules", "Variant rules"), ("trapshazards", "Traps and hazards"), ("objects", "Objects"),
         ("cultsboons", "Cults and boons"), ("deities", "Deities"), ("tables", "Tables"))
_DIE = re.compile(r"^d(\d+)$")
_RANGE = re.compile(r"^\s*(\d+)\s*(?:[–\-—]\s*(\d+))?\s*$")
_FIELD = re.compile(r"^\*\*(Alignment|Category|Domains|Pantheon|Province|Symbol):\*\*\s*(.*)$", re.M)


def _blocks(text):
    return [b.strip("\n") for b in re.split(r"\n---\n", "\n" + text + "\n") if b.strip()]


def _plain(s):
    return re.sub(r"[*_`]", "", s).strip()


def _table(text):
    """The first markdown table in text: (header cells, [row cells])."""
    rows = []
    for line in text.split("\n"):
        line = line.strip()
        if line.startswith("|"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
                continue
            rows.append(cells)
        elif rows:
            break
    return (rows[0], rows[1:]) if rows else ([], [])


def _rolls(text):
    """(die, [[low, high, result]]) for a table rolled on, else ("", [])."""
    head, rows = _table(text)
    if not head or not rows:
        return "", []
    first = _plain(head[0]).lower()
    m = _DIE.match(first)
    out = []
    for r in rows:
        rm = _RANGE.match(_plain(r[0]).replace("00", "100") if _plain(r[0]) == "00" else _plain(r[0]))
        if not rm:
            continue
        lo = int(rm.group(1)); hi = int(rm.group(2) or lo)
        if lo == 0 and m and m.group(1) == "100":
            lo = 100
        if hi == 0 and m and m.group(1) == "100":
            hi = 100
        out.append([lo, hi, " · ".join(_plain(c) for c in r[1:] if _plain(c))])
    if not out:
        return "", []
    if m:
        return f"d{m.group(1)}", out
    if first in ("🎲", "", "roll", "d") and out:
        return f"d{max(h for _l, h, _r in out)}", out
    return "", []


def read(key, group, text) -> list:
    out = []
    last = ""
    for b in _blocks(text):
        lines = b.split("\n")
        name = ""
        if key == "tables":
            h5 = re.search(r"^#####\s+(.+)$", b, re.M)
            h2 = re.search(r"^##\s+(.+)$", b, re.M)
            name = (h5 or h2).group(1).strip() if (h5 or h2) else ""
            if h2 and not h5:
                name = h2.group(1).split(";")[-1].strip()
            body = "\n".join(l for l in lines if not re.match(r"^#{2}\s", l))
            body = re.sub(r"^#####\s+.+$", "", body, count=1, flags=re.M).strip("\n")
            if not name:
                name = f"{last} (more)" if last else "Table"
            else:
                last = name
            die, rolls = _rolls(body)
            out.append({"name": _plain(name), "group": group, "kind": die or "Table", "text": body,
                        "die": die, "rolls": rolls})
            continue
        if not lines[0].startswith("## "):
            continue
        name = lines[0][3:].strip()
        body = "\n".join(lines[1:]).strip("\n")
        kind = ""
        m = re.match(r"^\*([^*].*?)\*\s*$", body.split("\n", 1)[0] if body else "")
        if m:
            kind = m.group(1).strip()
            body = body.split("\n", 1)[1].strip("\n") if "\n" in body else ""
        e = {"name": _plain(name), "group": group, "kind": kind, "text": body}
        if key == "deities":
            fields = {k.lower(): v.strip() for k, v in _FIELD.findall(body)}
            e.update({k: fields.get(k, "") for k in ("alignment", "pantheon", "domains", "symbol", "category")})
            e["kind"] = " · ".join(x for x in (fields.get("pantheon"), fields.get("alignment")) if x)
            e["text"] = _FIELD.sub("", body).strip("\n")
            e["text"] = re.sub(r"\n{3,}", "\n\n", e["text"])
        out.append(e)
    return out


def build(ref_dir=None) -> dict:
    ref_dir = ref_dir or os.path.join(_HERE, "..", "..", "docs", "reference")
    data = {}
    for key, group in FILES:
        path = os.path.join(ref_dir, f"{key}-sublist.md")
        if not os.path.exists(path):
            continue
        with open(path, encoding="utf-8") as fh:
            rows = read(key, group, fh.read())
        # the same entry twice: once; the same name with other words: numbered
        seen, names, uniq = set(), {}, []
        for e in rows:
            sig = (e["name"], e["text"].strip())
            if sig in seen:
                continue
            seen.add(sig)
            n = names.get(e["name"], 0) + 1
            names[e["name"]] = n
            if n > 1:
                e["name"] = f"{e['name']} ({n})"
            uniq.append(e)
        data[key] = uniq
    return data


def write(data) -> None:
    with open(_DATA, "w", encoding="utf-8") as fh:
        fh.write('"""The DM screen\'s reference: variant rules, traps and hazards, objects,\n'
                 'cults and boons, deities, roll tables. Made by `python -m dnd_app.data.dm_reference`\n'
                 'from docs/reference/*-sublist.md; change those and rebuild rather than editing\n'
                 'this file."""\n'
                 "REFERENCE = {\n")
        for key, rows in data.items():
            fh.write(f"    {key!r}: [\n")
            for e in rows:
                fh.write(f"        {e!r},\n")
            fh.write("    ],\n")
        fh.write("}\n")


def reference() -> dict:
    try:
        from dnd_app.data.dm_reference_data import REFERENCE
    except ImportError:
        return {}
    return REFERENCE


if __name__ == "__main__":
    d = build()
    write(d)
    print({k: len(v) for k, v in d.items()})
