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


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
