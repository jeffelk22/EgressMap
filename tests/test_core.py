"""Run with: python3 -m pytest tests  (or python3 tests/test_core.py)"""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "grasshopper"))
import egressmap as em  # noqa: E402

ROOM = [(0, 0), (10, 0), (10, 10), (0, 10)]


def cell_at(res, x, y):
    return min(range(len(res.cells)),
               key=lambda k: math.hypot(res.cells[k][2] - x, res.cells[k][3] - y))


def test_open_room_distance_close_to_straight_line():
    res = em.solve(ROOM, [], [(0, 5)], 0.5)
    k = cell_at(res, 9.75, 5.25)
    assert abs(res.distance[k] - 9.75) < 0.6


def test_wall_forces_detour():
    # wall at x=5 from y=0 to y=9, gap at the top
    wall = [((5, 0), (5, 9))]
    res = em.solve(ROOM, wall, [(0, 1)], 0.5)
    k = cell_at(res, 9.75, 1.25)
    # must go up through the gap and back down: much longer than 10
    assert res.distance[k] > 20
    path = em.escape_path(res, k)
    assert max(p[1] for p in path) > 9


def test_closed_room_is_unreachable():
    box = [((6, 6), (9, 6)), ((9, 6), (9, 9)), ((9, 9), (6, 9)), ((6, 9), (6, 6))]
    res = em.solve(ROOM, box, [(0, 5)], 0.5)
    k = cell_at(res, 7.5, 7.5)
    assert res.distance[k] == em.INF
    rows = em.room_report(res, [("Locked", [(6, 6), (9, 6), (9, 9), (6, 9)])], 30)
    assert rows[0]["status"] == "FAIL (no route)"


def test_exit_on_wall_line_still_links():
    outer = [((0, 0), (10, 0)), ((10, 0), (10, 10)), ((10, 10), (0, 10)),
             ((0, 10), (0, 6)), ((0, 4), (0, 0))]  # door gap 4..6 on left wall
    res = em.solve(ROOM, outer, [(0, 5)], 0.5)
    k = cell_at(res, 0.25, 5.25)
    assert res.distance[k] < 1


def test_limit_and_report():
    res = em.solve(ROOM, [], [(0, 0)], 0.5)
    rows = em.room_report(res, [("All", ROOM)], 5)
    assert rows[0]["status"] == "FAIL"
    rows = em.room_report(res, [("All", ROOM)], 30)
    assert rows[0]["status"] == "PASS"


def test_two_exits_take_nearest():
    res = em.solve(ROOM, [], [(0, 5), (10, 5)], 0.5)
    k = cell_at(res, 9.75, 5.25)
    assert res.distance[k] < 1
    assert res.exit_of[k] == 1


def test_speed_large_floor():
    import time
    big = [(0, 0), (60, 0), (60, 40), (0, 40)]
    walls = [((x, 0), (x, 35)) for x in range(5, 60, 5)]
    t = time.time()
    res = em.solve(big, walls, [(0, 20), (60, 38)], 0.5)
    assert time.time() - t < 10
    assert len(res.cells) == 120 * 80


# ---- exact distances (visibility graph) ----

def test_exact_open_room_is_straight_line():
    vg = em.VisibilityGraph(ROOM, [], [(0, 5)])
    d, pts = vg.query((9, 9))
    assert abs(d - math.hypot(9, 4)) < 1e-6
    assert len(pts) == 2


def test_exact_bends_at_wall_end():
    wall = [((5, 0), (5, 9))]
    vg = em.VisibilityGraph(ROOM, wall, [(0, 1)], offset=0.1)
    d, pts = vg.query((9.75, 1.25))
    expected = math.hypot(5, 8) + math.hypot(4.75, 7.75)
    assert abs(d - expected) < 0.2
    assert len(pts) == 3  # start, corner, exit
    # grid estimate is longer than (or equal to) the exact one
    res = em.solve(ROOM, wall, [(0, 1)], 0.5)
    k = cell_at(res, 9.75, 1.25)
    assert res.distance[k] >= d - 0.3


def test_exact_bends_at_concave_floor_corner():
    L = [(0, 0), (10, 0), (10, 4), (4, 4), (4, 10), (0, 10)]
    vg = em.VisibilityGraph(L, [], [(9.5, 2)])
    d, pts = vg.query((2, 9.5))
    expected = math.hypot(9.5 - 4, 2 - 4) + math.hypot(4 - 2, 4 - 9.5)
    assert abs(d - expected) < 0.2
    assert len(pts) == 3


def test_exact_unreachable():
    box = [((6, 6), (9, 6)), ((9, 6), (9, 9)), ((9, 9), (6, 9)), ((6, 9), (6, 6))]
    vg = em.VisibilityGraph(ROOM, box, [(0, 5)])
    d, pts = vg.query((7.5, 7.5))
    assert d == em.INF and pts == []


def test_exit_in_door_gap_of_outer_wall():
    outer = [((0, 0), (10, 0)), ((10, 0), (10, 10)), ((10, 10), (0, 10)),
             ((0, 10), (0, 6)), ((0, 4), (0, 0))]
    vg = em.VisibilityGraph(ROOM, outer, [(0, 5)])
    d, _ = vg.query((9, 5))
    assert abs(d - 9) < 1e-6


def _demo_plan():
    W, H = 40.0, 20.0
    w = [((0, 0), (W, 0)), ((W, 0), (W, 9)), ((W, 10.5), (W, H)), ((W, H), (0, H)),
         ((0, H), (0, 10.5)), ((0, 9), (0, 0))]
    for y in (8.0, 11.0):
        x = 0.0
        while x < W:
            w += [((x, y), (x + 3.5, y)), ((x + 4.5, y), (x + 8, y))]
            x += 8
    for x in range(8, 40, 8):
        w += [((x, 0), (x, 8)), ((x, 11), (x, H))]
    rooms = []
    for x in range(0, 40, 8):
        rooms.append(("S%d" % x, [(x, 0), (x + 8, 0), (x + 8, 8), (x, 8)]))
        rooms.append(("N%d" % x, [(x, 11), (x + 8, 11), (x + 8, 20), (x, 20)]))
    return [(0, 0), (W, 0), (W, H), (0, H)], w, [(0, 9.75), (W, 9.75)], rooms


def test_analyse_demo_plan():
    import time
    floor, walls, exits, rooms = _demo_plan()
    t = time.time()
    res, rows, worst, pts = em.analyse(floor, walls, exits, 0.5, 30, rooms)
    assert time.time() - t < 10
    status = {r["room"]: r["status"] for r in rows}
    # rooms next to the exits pass, the middle north room is the farthest
    assert status["S0"] == "PASS" and status["N32"] == "PASS"
    assert worst > 25 and len(pts) >= 3
    for r in rows:
        grid_max = max(res.distance[k] for k, c in enumerate(res.cells)
                       if em.point_in_polygon(c[2], c[3], dict(rooms)[r["room"]]))
        assert r["max_distance"] <= grid_max + 0.5


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
