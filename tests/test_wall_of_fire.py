"""Wall of Fire on the DM screen's map: a foot thick, one square deep, along
the grid or straight, stopping at walls, a hot side 10 ft deep, a ring."""
import pytest

from dnd_app.core import dm_map as M


def room_map():
    """A 20 x 12 map with a room from (2, 2) to (10, 8): walls all round."""
    m = M.blank_map("Test", 20, 12)
    edges = m["edges"]["f0"]
    for x in range(2, 10):
        edges[f"{x},2,h"] = "wall"
        edges[f"{x},8,h"] = "wall"
    for y in range(2, 8):
        edges[f"2,{y},v"] = "wall"
        edges[f"10,{y},v"] = "wall"
    for x in range(2, 10):
        for y in range(2, 8):
            m["cells"]["f0"][f"{x},{y}"] = "floor"
    return m


def wall(m, x, y, angle, full=60, **extra):
    a = M.area_from_preset("Wall of Fire", "f0", x, y, angle)
    a["full"] = a["size"] = full
    a.update(extra)
    m["areas"].append(a)
    M.wall_clipped(m, a)
    return a


def test_preset_is_a_foot_thick_and_stops_at_walls():
    a = M.area_from_preset("Wall of Fire", "f0", 0, 0)
    assert a["width"] == 1 and a["through"] is False and a["opaque"] is True


def test_along_the_grid_it_stops_at_the_room_wall():
    m = room_map()
    a = wall(m, 4, 2, 90)                                   # down from the top wall
    assert a["size"] == 30                                  # 6 squares to the bottom wall
    assert M.area_cells(m, a) == {(3, y) for y in range(2, 8)}     # hot side west: the squares west of the line


def test_hot_side_is_one_square_beyond_the_wall_square():
    m = room_map()
    a = wall(m, 4, 2, 90)
    assert M.hot_cells(m, a) == {(2, y) for y in range(2, 8)}
    a["hot"] = -1
    assert M.area_cells(m, a) == {(4, y) for y in range(2, 8)}
    assert M.hot_cells(m, a) == {(5, y) for y in range(2, 8)}
    assert M.hot_side_names(a) == ("east", "west")


def test_through_walls_keeps_its_whole_length():
    m = room_map()
    a = wall(m, 4, 2, 90, through=True, through_set=True)
    assert a["size"] == 60


def test_straight_wall_is_cut_short_at_a_wall():
    m = room_map()
    a = wall(m, 3, 4, 0, grid=False)
    assert a["size"] == 35                                  # from x 3 to the wall at x 10


def test_slanted_along_the_grid_is_one_square_deep():
    m = room_map()
    a = wall(m, 3, 3, 45, full=20)
    path = M.wall_path(m, a)
    assert all(abs(p[0] - p[2]) + abs(p[1] - p[3]) == 1 for p in path)       # corner to corner
    # one square deep: at each corner its two sides share the square inside it
    assert M.area_cells(m, a) == {(3, 3), (4, 4)}


def test_a_ring_and_its_inside():
    m = room_map()
    a = wall(m, 6, 5, 0)
    a.update(shape="ring", size=20)
    M.wall_clipped(m, a)
    assert len(M.area_cells(m, a)) == 12
    assert M.hot_cells(m, a) == {(5, 4), (6, 4), (5, 5), (6, 5)}
    assert M.hot_side_names(a)[0] == "inside"


def test_it_blocks_sight_along_its_path_and_gives_light():
    m = room_map()
    a = wall(m, 4, 2, 90)
    segs = M.area_sight_segments(m, "f0")
    assert (4, 2, 4, 3) in segs and len(segs) == 6
    assert len(M.wall_lights(m, "f0")) == 12               # each square, both sides
    a["light"] = False
    assert M.wall_lights(m, "f0") == []


def test_old_maps_get_a_foot_thick_wall_that_stops_at_walls():
    m = room_map()
    m["areas"].append({"id": "old", "floor": "f0", "name": "Wall of Fire", "shape": "line", "size": 60,
                       "width": 5, "colour": "#fa5252", "x": 4.0, "y": 2.0, "angle": 90, "through": True})
    M.tidy(m)
    a = m["areas"][0]
    assert a["width"] == 1 and a["through"] is False and a["size"] == 30


def test_walking_goes_round_walls_and_counts_feet():
    m = room_map()
    m["edges"]["f0"]["6,4,v"] = "wall"                  # a wall in the room's middle, x 6, y 4 to 5
    pc = {"id": "p", "pc": "a", "floor": "f0", "x": 4, "y": 4, "size": "Medium"}
    m["pieces"] = [pc]
    path, ft = M.walk_path(m, pc, (8, 4))
    assert path[0] == (4, 4) and path[-1] == (8, 4)
    assert ft == 20                                     # round the wall's end, diagonals 5 ft
    m["cells"]["f0"]["5,3"] = m["cells"]["f0"]["5,5"] = "difficult"
    assert M.walk_path(m, pc, (8, 4))[1] >= 20
    assert M.walk_path(m, pc, (15, 4)) is None          # outside the room: walls all round
    m["pieces"].append({"id": "q", "entry": "g", "floor": "f0", "x": 8, "y": 4, "size": "Small"})
    assert M.walk_path(m, pc, (8, 4)) is None           # someone's there


def test_walking_goes_round_scenery_and_foes_not_friends():
    m = room_map()
    pc = {"id": "p", "pc": "a", "floor": "f0", "x": 3, "y": 4, "size": "Medium"}
    m["pieces"] = [pc]
    assert M.walk_path(m, pc, (7, 4))[1] == 20                     # straight along
    m["props"] = [{"id": "c", "floor": "f0", "name": "Crate", "kind": "box", "x": 5.5, "y": 4.5,
                   "w": 5, "d": 5, "h": 4, "angle": 0}]
    path, ft = M.walk_path(m, pc, (7, 4))
    assert (5, 4) not in path and ft == 20                       # round the crate (a diagonal costs the same)
    m["props"] = []
    m["pieces"].append({"id": "g", "entry": "gob", "floor": "f0", "x": 5, "y": 4, "size": "Small"})
    sides = {"gob": "monster"}
    assert (5, 4) not in M.walk_path(m, pc, (7, 4), sides=sides)[0]    # round the goblin
    sides = {"gob": "ally"}
    assert (5, 4) in M.walk_path(m, pc, (7, 4), sides=sides)[0]        # through a friend
