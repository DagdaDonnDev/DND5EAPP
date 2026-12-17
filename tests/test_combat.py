"""The DM screen's fight: recharge, timers, concentration, saves and damage."""
import random

from dnd_app.core import dm_combat as C
from dnd_app.core import dm_map as M


def state():
    return {"init": {"round": 1, "turn": 0, "order": []}, "party": {}, "timers": []}


def test_recharge_is_found_and_rolled():
    rech = dict(C.recharges("Young Red Dragon"))
    action = next(a for a in rech if a.startswith("Fire Breath"))
    assert rech[action] == 5
    e = {"id": "d1", "creature": "Young Red Dragon"}
    C.use(e, action)
    assert action in e["spent"]
    rng = random.Random(1)
    rolls = [C.roll_recharge(dict(e, spent=[action]), action, 5, rng) for _ in range(50)]
    assert all((n >= 5) == back for n, back in rolls)


def test_timers_count_down_on_the_holders_turn_and_end():
    st = state()
    dragon = {"id": "d1", "kind": "monster", "name": "Dragon"}
    C.add_timer(st, "Hold Person", 2, on="d1", by="vessa", note="a Wisdom save at the end of its turn")
    vessa = {"kind": "pc", "key": "vessa"}
    assert C.start_of_turn(st, dragon) == ["Hold Person: a Wisdom save at the end of its turn"]
    C.start_of_turn(st, vessa)
    assert st["timers"][0]["rounds"] == 1
    assert C.start_of_turn(st, vessa) == ["Hold Person ends"] and st["timers"] == []


def test_concentration_save_on_damage_and_dropping_it_at_zero():
    st = state()
    C.add_timer(st, "Hold Person", 10, on="d1", by="vessa")
    assert C.concentration_on_damage(st, "vessa", "Vessa", 24, 8).endswith("DC 12, to keep Hold Person")
    assert "DC 10" in C.concentration_on_damage(st, "vessa", "Vessa", 6, 26)
    assert C.concentration_on_damage(st, "vessa", "Vessa", 30, 0) == "Vessa is down: Hold Person ends"
    assert st["timers"] == []
    assert C.concentration_on_damage(st, "brannoc", "Brannoc", 10, 5) == ""


def test_spell_saves_and_damage_types():
    fb = C.spell_save("Fireball")
    assert fb["ability"] == "DEX" and fb["damage_type"] == "fire" and fb["half"]
    assert C.damage_taken(20, "fire", "Young Red Dragon") == (0, "immune")
    assert C.damage_taken(20, "fire", "Goblin") == (20, "")


def test_ending_a_turn_in_the_heat():
    m = M.blank_map("Test", 12, 8)
    a = M.area_from_preset("Wall of Fire", "f0", 5, 0, 90)
    a["full"] = a["size"] = 30
    m["areas"].append(a)
    m["pieces"] = [{"id": "p1", "entry": "g1", "floor": "f0", "x": 3, "y": 2, "size": "Small"},
                   {"id": "p2", "entry": "g2", "floor": "f0", "x": 8, "y": 2, "size": "Small"},
                   {"id": "p3", "entry": "g3", "floor": "f0", "x": 4, "y": 3, "size": "Small"}]
    st = state(); st["maps"] = [m]; st["map_index"] = 0
    near = C.burns_at_end(st, {"id": "g1", "kind": "monster"}, "Goblin 1")
    assert near == ["Goblin 1 ends its turn within 10 ft of the Wall of Fire's hot side: 5d8 fire"]
    assert C.burns_at_end(st, {"id": "g2", "kind": "monster"}, "Goblin 2") == []
    assert "inside" in C.burns_at_end(st, {"id": "g3", "kind": "monster"}, "Goblin 3")[0]
