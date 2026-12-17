"""Documents/MIMIC: the old "MIMIC Characters" folder moved across whenever it's found."""
import json
import os
import subprocess
import sys
import textwrap

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run(home, code):
    """Run code with HOME pointed at a test folder (the app reads its folders from it)."""
    env = dict(os.environ, HOME=str(home), USERPROFILE=str(home))
    out = subprocess.run([sys.executable, "-c", textwrap.dedent(code)], cwd=ROOT, env=env,
                         capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout.strip().splitlines()[-1])


def old_layout(home):
    old = home / "Documents" / "MIMIC Characters"
    (old / "DM Screens" / "images").mkdir(parents=True)
    (old / "Vessa Thornwood").mkdir()
    (old / "Vessa.json").write_text(json.dumps({"name": "Vessa", "classes": []}))
    (old / "Vessa Thornwood" / "sheet.pdf").write_text("pdf")
    (old / "DM Screens" / "The Bell.json").write_text("{}")
    (old / "DM Screens" / "images" / "map.webp").write_text("img")
    return old


CODE = """
    import json, os
    from dnd_app.core import save_load as S
    r = S.update_folders()
    again = S.update_folders()
    d = os.path.join(os.path.expanduser("~"), "Documents")
    print(json.dumps({"moved": r["moved"], "older": len(r["older"]), "again": again["moved"],
                      "top": sorted(os.listdir(d)), "mimic": sorted(os.listdir(os.path.join(d, "MIMIC"))),
                      "chars": sorted(os.listdir(os.path.join(d, "MIMIC", "Characters"))),
                      "maps": sorted(os.listdir(os.path.join(d, "MIMIC", "Maps")))}))
"""


def test_old_folder_is_moved_and_removed(tmp_path):
    old_layout(tmp_path)
    r = run(tmp_path, CODE)
    assert r["moved"] == 4 and r["again"] == 0
    assert r["top"] == ["MIMIC"] and r["mimic"] == ["Characters", "Maps"]
    assert r["chars"] == ["Vessa Thornwood", "Vessa.json"]
    assert r["maps"] == ["The Bell.json", "images"]


def test_a_file_in_both_places_is_never_lost(tmp_path):
    old_layout(tmp_path)
    new = tmp_path / "Documents" / "MIMIC" / "Characters"
    new.mkdir(parents=True)
    (new / "Vessa.json").write_text(json.dumps({"name": "Vessa", "classes": [], "newer": True}))
    os.utime(tmp_path / "Documents" / "MIMIC Characters" / "Vessa.json", (1, 1))      # (the old one is older)
    r = run(tmp_path, CODE)
    assert r["older"] == 1 and "Older copies" in r["chars"]
    assert json.loads((new / "Vessa.json").read_text()).get("newer")
    assert json.loads((new / "Older copies" / "Vessa.json").read_text()) == {"name": "Vessa", "classes": []}
