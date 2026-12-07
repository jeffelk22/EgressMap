"""EgressMap: escape route distance checker for Grasshopper (Rhino 8, Python 3).

Paste this whole file into a Grasshopper "Script" component (Python 3).
See docs/SETUP.md for the inputs and outputs to create on the component.

The top half is plain Python (no Rhino) so it can be tested anywhere.
The bottom half converts Rhino geometry and builds the Grasshopper outputs.
"""

import heapq
import math

INF = float("inf")


# ---------------------------------------------------------------------------
# Geometry helpers (2D, plain tuples)
# ---------------------------------------------------------------------------

def point_in_polygon(x, y, poly):
    """Ray casting test. poly is a list of (x, y) without repeating the first point."""
    inside = False
    n = len(poly)
    j = n - 1
    for i in range(n):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if (yi > y) != (yj > y):
            x_cross = (xj - xi) * (y - yi) / (yj - yi) + xi
            if x < x_cross:
                inside = not inside
        j = i
    return inside


def _orient(ax, ay, bx, by, cx, cy):
    v = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
    if abs(v) < 1e-12:
        return 0
    return 1 if v > 0 else -1


def _on_segment(ax, ay, bx, by, cx, cy):
    return (min(ax, bx) - 1e-12 <= cx <= max(ax, bx) + 1e-12 and
            min(ay, by) - 1e-12 <= cy <= max(ay, by) + 1e-12)


def segments_intersect(p1, p2, q1, q2):
    """True if segment p1-p2 touches or crosses segment q1-q2."""
    o1 = _orient(p1[0], p1[1], p2[0], p2[1], q1[0], q1[1])
    o2 = _orient(p1[0], p1[1], p2[0], p2[1], q2[0], q2[1])
    o3 = _orient(q1[0], q1[1], q2[0], q2[1], p1[0], p1[1])
    o4 = _orient(q1[0], q1[1], q2[0], q2[1], p2[0], p2[1])
    if o1 != o2 and o3 != o4:
        return True
    if o1 == 0 and _on_segment(p1[0], p1[1], p2[0], p2[1], q1[0], q1[1]):
        return True
    if o2 == 0 and _on_segment(p1[0], p1[1], p2[0], p2[1], q2[0], q2[1]):
        return True
    if o3 == 0 and _on_segment(q1[0], q1[1], q2[0], q2[1], p1[0], p1[1]):
        return True
    if o4 == 0 and _on_segment(q1[0], q1[1], q2[0], q2[1], p2[0], p2[1]):
        return True
    return False


# ---------------------------------------------------------------------------
# Core solver
# ---------------------------------------------------------------------------

class EgressResult(object):
    def __init__(self):
        self.cells = []        # list of (i, j, cx, cy) for walkable cells
        self.distance = []     # walking distance to nearest exit per cell (INF if unreachable)
        self.parent = []       # index of next cell toward the exit, -1 = exit link, -2 = none
        self.exit_of = []      # index of the exit each cell escapes to
        self.cell_size = 0.0
        self.exits = []


def solve(floor, walls, exits, cell_size, exit_reach=1.5):
    """Compute walking distance from every grid cell to the nearest exit.

    floor     : list of (x, y) for the closed floor outline
    walls     : list of ((x1, y1), (x2, y2)) wall segments (doors = gaps)
    exits     : list of (x, y) exit points
    cell_size : grid spacing in model units
    exit_reach: how far (in cells) an exit links to nearby cells
    """
    res = EgressResult()
    res.cell_size = cell_size
    res.exits = list(exits)
    if cell_size <= 0:
        raise ValueError("Cell size must be greater than 0")

    xs = [p[0] for p in floor]
    ys = [p[1] for p in floor]
    x0, y0 = min(xs), min(ys)
    nx = int(math.ceil((max(xs) - x0) / cell_size))
    ny = int(math.ceil((max(ys) - y0) / cell_size))

    # 1. Grid cells whose centres are inside the floor
    index = {}
    for i in range(nx):
        cx = x0 + (i + 0.5) * cell_size
        for j in range(ny):
            cy = y0 + (j + 0.5) * cell_size
            if point_in_polygon(cx, cy, floor):
                index[(i, j)] = len(res.cells)
                res.cells.append((i, j, cx, cy))

    # 2. Put wall segments into grid buckets so each link only checks nearby walls
    buckets = {}
    for w in walls:
        (ax, ay), (bx, by) = w
        i0 = int(math.floor((min(ax, bx) - x0) / cell_size)) - 1
        i1 = int(math.floor((max(ax, bx) - x0) / cell_size)) + 1
        j0 = int(math.floor((min(ay, by) - y0) / cell_size)) - 1
        j1 = int(math.floor((max(ay, by) - y0) / cell_size)) + 1
        for i in range(i0, i1 + 1):
            for j in range(j0, j1 + 1):
                buckets.setdefault((i, j), []).append(w)

    def blocked(p, q, keys):
        checked = set()
        for key in keys:
            for w in buckets.get(key, ()):
                if id(w) in checked:
                    continue
                checked.add(id(w))
                if segments_intersect(p, q, w[0], w[1]):
                    return True
        return False

    # 3. Links between neighbouring cells (8 directions) unless a wall is in the way
    n = len(res.cells)
    neighbours = [[] for _ in range(n)]
    steps = [(1, 0), (0, 1), (1, 1), (1, -1)]
    for k, (i, j, cx, cy) in enumerate(res.cells):
        for di, dj in steps:
            m = index.get((i + di, j + dj))
            if m is None:
                continue
            ox, oy = res.cells[m][2], res.cells[m][3]
            if di and dj:
                # diagonal: do not squeeze past wall corners
                if (i + di, j) not in index or (i, j + dj) not in index:
                    continue
            if blocked((cx, cy), (ox, oy), [(i, j), (i + di, j + dj)]):
                continue
            d = cell_size * (math.sqrt(2.0) if di and dj else 1.0)
            neighbours[k].append((m, d))
            neighbours[m].append((k, d))

    # 4. Multi-source Dijkstra starting from every exit at once
    res.neighbours = neighbours
    res.exit_links = [[] for _ in exits]
    res.distance = [INF] * n
    res.parent = [-2] * n
    res.exit_of = [None] * n
    heap = []
    reach = exit_reach * cell_size
    for e_idx, (ex, ey) in enumerate(exits):
        ei = int(math.floor((ex - x0) / cell_size))
        ej = int(math.floor((ey - y0) / cell_size))
        r = int(math.ceil(exit_reach)) + 1
        for i in range(ei - r, ei + r + 1):
            for j in range(ej - r, ej + r + 1):
                k = index.get((i, j))
                if k is None:
                    continue
                cx, cy = res.cells[k][2], res.cells[k][3]
                d = math.hypot(cx - ex, cy - ey)
                if d > reach:
                    continue
                # stop just short of the exit so a door point on a wall line still links
                t = 0.95
                near = (cx + (ex - cx) * t, cy + (ey - cy) * t)
                if blocked((cx, cy), near, [(i, j), (ei, ej)]):
                    continue
                res.exit_links[e_idx].append(k)
                if d < res.distance[k]:
                    res.distance[k] = d
                    res.parent[k] = -1
                    res.exit_of[k] = e_idx
                    heapq.heappush(heap, (d, k))

    while heap:
        d, k = heapq.heappop(heap)
        if d > res.distance[k]:
            continue
        for m, w in neighbours[k]:
            nd = d + w
            if nd < res.distance[m]:
                res.distance[m] = nd
                res.parent[m] = k
                res.exit_of[m] = res.exit_of[k]
                heapq.heappush(heap, (nd, m))

    # Unreachable pockets that are only one or two cells wide (inside thick walls,
    # behind a railing, between a wall and the floor edge) are not rooms: mark them
    # as slivers so they do not fail the check. A pocket counts as a real closed-off
    # area as soon as one of its cells has all 8 neighbours linked.
    res.sliver = [False] * n
    seen_inf = set()
    for k in range(n):
        if res.distance[k] != INF or k in seen_inf:
            continue
        pocket = [k]
        seen_inf.add(k)
        stack = [k]
        while stack:
            a = stack.pop()
            for m, _ in neighbours[a]:
                if m not in seen_inf:
                    seen_inf.add(m)
                    pocket.append(m)
                    stack.append(m)
        if not any(len(neighbours[a]) >= 8 for a in pocket):
            for a in pocket:
                res.sliver[a] = True

    # how many exits each cell can reach (decides single- or multi-exit limit)
    res.exit_count = [0] * n
    for links in res.exit_links:
        seen = set(links)
        stack = list(links)
        while stack:
            k = stack.pop()
            for m, _ in neighbours[k]:
                if m not in seen:
                    seen.add(m)
                    stack.append(m)
        for k in seen:
            res.exit_count[k] += 1
    return res


def escape_path(res, k):
    """Points from cell k to its exit (empty if unreachable)."""
    if k is None or res.distance[k] == INF:
        return []
    ex, ey = res.exits[res.exit_of[k]]
    pts = []
    guard = 0
    while k >= 0 and guard <= len(res.cells):
        pts.append((res.cells[k][2], res.cells[k][3]))
        k = res.parent[k]
        guard += 1
    pts.append((ex, ey))
    return pts


def worst_cell(res):
    """Index of the reachable cell farthest from an exit (None if none)."""
    best, best_d = None, -1.0
    for k, d in enumerate(res.distance):
        if d != INF and d > best_d:
            best, best_d = k, d
    return best


def room_report(res, rooms, limit):
    """rooms: list of (name, polygon). Returns list of dicts."""
    rows = []
    for name, poly in rooms:
        sliver = getattr(res, "sliver", None) or [False] * len(res.cells)
        ds = [res.distance[k] for k, c in enumerate(res.cells)
              if point_in_polygon(c[2], c[3], poly) and not sliver[k]]
        reach = [d for d in ds if d != INF]
        max_d = max(reach) if reach else INF
        unreachable = len(ds) - len(reach)
        if not ds:
            status = "NO CELLS"
        elif unreachable:
            status = "FAIL (no route)"
        elif max_d > limit:
            status = "FAIL"
        else:
            status = "PASS"
        rows.append({"room": name, "cells": len(ds), "max_distance": max_d,
                     "unreachable": unreachable, "exits": None, "limit": limit,
                     "status": status})
    return rows


# ---------------------------------------------------------------------------
# Exact distances: visibility graph through wall corners
# ---------------------------------------------------------------------------

class VisibilityGraph(object):
    """Shortest straight-line routes that bend only at wall corners.

    Nodes are the exits plus points set slightly off every wall corner or free
    wall end (on its open side). Two nodes are linked when nothing blocks the
    straight line between them. Dijkstra from all exits gives each node its
    exact distance; a query point then connects to every node it can see.
    """

    def __init__(self, floor, walls, exits, offset=0.1):
        self.offset = offset
        self.exits = [tuple(e) for e in exits]
        n = len(floor)
        edges = [(tuple(floor[i]), tuple(floor[(i + 1) % n])) for i in range(n)]
        self.segs = [(tuple(a), tuple(b)) for a, b in walls] + edges
        self.boxes = [(min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1]))
                      for a, b in self.segs]
        self.floor = floor

        # corner nodes
        ends = {}
        for a, b in self.segs:
            for p, q in ((a, b), (b, a)):
                dx, dy = q[0] - p[0], q[1] - p[1]
                L = math.hypot(dx, dy)
                if L < 1e-9:
                    continue
                key = (round(p[0], 6), round(p[1], 6))
                ends.setdefault(key, [p, []])[1].append((dx / L, dy / L))
        self.nodes = list(self.exits)
        for p, dirs in ends.values():
            sx = sum(d[0] for d in dirs)
            sy = sum(d[1] for d in dirs)
            L = math.hypot(sx, sy)
            if L < 1e-6:
                continue  # straight wall or symmetric junction: no bend here
            c = (p[0] - offset * sx / L, p[1] - offset * sy / L)
            if point_in_polygon(c[0], c[1], floor):
                self.nodes.append(c)

        # links and Dijkstra
        m = len(self.nodes)
        self.links = [[] for _ in range(m)]
        ne = len(self.exits)
        for i in range(m):
            for j in range(i + 1, m):
                if i < ne and j < ne:
                    continue
                if self.visible(self.nodes[j], self.nodes[i], i < ne):
                    d = math.hypot(self.nodes[i][0] - self.nodes[j][0],
                                   self.nodes[i][1] - self.nodes[j][1])
                    self.links[i].append((j, d))
                    self.links[j].append((i, d))
        self.dist = [INF] * m
        self.parent = [-1] * m
        heap = []
        for e in range(ne):
            self.dist[e] = 0.0
            heap.append((0.0, e))
        heapq.heapify(heap)
        while heap:
            d, k = heapq.heappop(heap)
            if d > self.dist[k]:
                continue
            for j, w in self.links[k]:
                if d + w < self.dist[j]:
                    self.dist[j] = d + w
                    self.parent[j] = k
                    heapq.heappush(heap, (d + w, j))

    def visible(self, p, q, q_is_exit=False):
        """True if the straight line p-q crosses no wall.

        Exits may sit on a wall line (a door in an outer wall), so the last
        few centimetres before an exit are not checked.
        """
        if q_is_exit:
            L = math.hypot(q[0] - p[0], q[1] - p[1])
            if L > 1e-9:
                t = max(0.0, (L - 0.02) / L)
                q = (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)
        x0, x1 = min(p[0], q[0]), max(p[0], q[0])
        y0, y1 = min(p[1], q[1]), max(p[1], q[1])
        for (a, b), (bx0, by0, bx1, by1) in zip(self.segs, self.boxes):
            if bx1 < x0 or bx0 > x1 or by1 < y0 or by0 > y1:
                continue
            if segments_intersect(p, q, a, b):
                return False
        return True

    def query(self, q):
        """Exact walking distance from point q to the nearest exit, and the route."""
        ne = len(self.exits)
        best, best_k = INF, None
        for k, nd in enumerate(self.nodes):
            if self.dist[k] == INF:
                continue
            d = math.hypot(q[0] - nd[0], q[1] - nd[1]) + self.dist[k]
            if d >= best:
                continue
            if self.visible(q, nd, k < ne):
                best, best_k = d, k
        if best_k is None:
            return INF, []
        pts = [tuple(q)]
        k = best_k
        while k >= 0:
            pts.append(self.nodes[k])
            k = self.parent[k] if k >= ne else -1
        return best, pts


def _inset_corners(poly, d):
    """Room corners moved a little toward the inside of the room."""
    out = []
    n = len(poly)
    for i in range(n):
        p, a, b = poly[i], poly[i - 1], poly[(i + 1) % n]
        ux, uy = a[0] - p[0], a[1] - p[1]
        vx, vy = b[0] - p[0], b[1] - p[1]
        lu, lv = math.hypot(ux, uy), math.hypot(vx, vy)
        if lu < 1e-9 or lv < 1e-9:
            continue
        bx, by = ux / lu + vx / lv, uy / lu + vy / lv
        lb = math.hypot(bx, by)
        if lb < 1e-9:
            continue
        for s in (1, -1):
            c = (p[0] + s * d * bx / lb, p[1] + s * d * by / lb)
            if point_in_polygon(c[0], c[1], poly):
                out.append(c)
                break
    return out


# ---------------------------------------------------------------------------
# Code-based travel distance limits (INDICATIVE, check the current code text)
# ---------------------------------------------------------------------------
# Each use: "single" = limit when only one exit can be reached,
#           "multi"  = limit when two or more exits can be reached.
# Values are (without sprinklers, with sprinklers) in metres; None = not permitted.
# CTE: DB-SI Section SI 3, Tabla 3.1. Lengths may be increased 25% in fire
#      sectors protected by an automatic extinguishing installation (note 1).
# IBC: single = Table 1006.2.1 common path of egress travel (spaces with one exit;
#      the stricter occupant load > 30 value is used without sprinklers),
#      multi = Table 1017.2 exit access travel distance. 1 ft = 0.3048 m.

FT = 0.3048

CODE_LIMITS = {
    "CTE": {
        "name": "CTE DB-SI (Spain), SI 3 Tabla 3.1",
        "uses": {
            "general":     {"single": (25.0, 25.0 * 1.25), "multi": (50.0, 50.0 * 1.25)},
            "residential": {"single": (25.0, 25.0 * 1.25), "multi": (35.0, 35.0 * 1.25)},
            "school":      {"single": (25.0, 25.0 * 1.25), "multi": (35.0, 35.0 * 1.25)},
            "hospital":    {"single": (None, None),        "multi": (35.0, 35.0 * 1.25)},
            "parking":     {"single": (35.0, 35.0 * 1.25), "multi": (50.0, 50.0 * 1.25)},
        },
    },
    "IBC": {
        "name": "IBC (US), Tables 1006.2.1 and 1017.2",
        "uses": {
            "business":    {"single": (75 * FT, 100 * FT), "multi": (200 * FT, 300 * FT)},
            "assembly":    {"single": (75 * FT, 75 * FT),  "multi": (200 * FT, 250 * FT)},
            "educational": {"single": (75 * FT, 75 * FT),  "multi": (200 * FT, 250 * FT)},
            "mercantile":  {"single": (75 * FT, 75 * FT),  "multi": (200 * FT, 250 * FT)},
            "residential": {"single": (None, 125 * FT),    "multi": (200 * FT, 250 * FT)},
            "factory":     {"single": (75 * FT, 100 * FT), "multi": (200 * FT, 250 * FT)},
        },
    },
}

# Friendly names that map to each code's own use names
USE_ALIASES = {
    "office":      {"CTE": "general", "IBC": "business"},
    "general":     {"CTE": "general", "IBC": "business"},
    "business":    {"CTE": "general", "IBC": "business"},
    "retail":      {"CTE": "general", "IBC": "mercantile"},
    "mercantile":  {"CTE": "general", "IBC": "mercantile"},
    "assembly":    {"CTE": "general", "IBC": "assembly"},
    "school":      {"CTE": "school", "IBC": "educational"},
    "educational": {"CTE": "school", "IBC": "educational"},
    "housing":     {"CTE": "residential", "IBC": "residential"},
    "hotel":       {"CTE": "residential", "IBC": "residential"},
    "residential": {"CTE": "residential", "IBC": "residential"},
    "hospital":    {"CTE": "hospital"},
    "parking":     {"CTE": "parking"},
    "factory":     {"IBC": "factory"},
}


class LimitRule(object):
    """Works out the travel distance limit from a code, use and sprinklers.

    override > 0 replaces the code values with one fixed limit.
    """

    def __init__(self, code="CTE", use="general", sprinklered=False, override=None):
        self.override = override if override and override > 0 else None
        self.code = (code or "CTE").strip().upper()
        if self.override is None and self.code not in CODE_LIMITS:
            raise ValueError("Unknown code '%s'. Use one of: %s" % (code, ", ".join(CODE_LIMITS)))
        self.sprinklered = bool(sprinklered)
        u = (use or "general").strip().lower()
        if self.override is None:
            uses = CODE_LIMITS[self.code]["uses"]
            if u not in uses:
                u = USE_ALIASES.get(u, {}).get(self.code, u)
            if u not in uses:
                valid = set(uses) | set(a for a, m in USE_ALIASES.items() if self.code in m)
                raise ValueError("Use '%s' is not in %s. Use one of: %s"
                                 % (use, self.code, ", ".join(sorted(valid))))
        self.use = u
        self.use_label = (use or "general").strip().lower()

    def limit(self, n_exits):
        """Limit in metres for a place that can reach n_exits exits (None = not permitted)."""
        if self.override is not None:
            return self.override
        if n_exits <= 0:
            return None
        entry = CODE_LIMITS[self.code]["uses"][self.use]["multi" if n_exits >= 2 else "single"]
        return entry[1 if self.sprinklered else 0]

    def describe(self):
        if self.override is not None:
            return "Limit: manual override %.1f m" % self.override

        def f(v):
            return "not permitted" if v is None else ("%.2f" % v).rstrip("0").rstrip(".") + " m"
        return "%s, use '%s', %s: 1 exit %s, 2+ exits %s (indicative)" % (
            CODE_LIMITS[self.code]["name"],
            self.use if self.use_label == self.use else "%s' as '%s" % (self.use_label, self.use),
            "sprinklered" if self.sprinklered else "no sprinklers",
            f(self.limit(1)), f(self.limit(2)))


def _as_rule(limit):
    if isinstance(limit, LimitRule):
        return limit
    return LimitRule(override=float(limit))


def cell_limits(res, rule):
    """Limit for each grid cell, based on how many exits it can reach."""
    rule = _as_rule(rule)
    return [rule.limit(n) for n in res.exit_count]


def analyse(floor, walls, exits, cell_size, limit, rooms=(), top_k=5):
    # limit: a number (fixed limit) or a LimitRule (code based)
    """Grid heat map plus exact distances for rooms and the longest route.

    Returns (grid_result, room_rows, worst_distance, worst_path_points).
    The grid gives the colours. The exact check runs on candidate points:
    every room corner (slightly inset) and the farthest few grid cells of each
    room and of the whole floor.
    """
    rule = _as_rule(limit)
    rooms = list(rooms) or [("Floor", list(floor))]
    res = solve(floor, walls, exits, cell_size)
    res.rule = rule
    vg = VisibilityGraph(floor, walls, exits, offset=min(0.1, cell_size * 0.25))
    res.graph = vg
    inset = max(cell_size * 0.4, 0.15)

    def far_cells(keys):
        ks = [k for k in keys if res.distance[k] != INF]
        ks.sort(key=lambda k: -res.distance[k])
        return [(res.cells[k][2], res.cells[k][3]) for k in ks[:top_k]]

    worst_d, worst_pts = -1.0, []

    def consider(points):
        nonlocal worst_d, worst_pts
        local = -1.0
        for q in points:
            d, pts = vg.query(q)
            if d == INF:
                continue
            local = max(local, d)
            if d > worst_d:
                worst_d, worst_pts = d, pts
        return local

    rows = []
    for name, poly in rooms:
        keys = [k for k, c in enumerate(res.cells) if point_in_polygon(c[2], c[3], poly)]
        unreachable = sum(1 for k in keys if res.distance[k] == INF and not res.sliver[k])
        exact = consider(_inset_corners(poly, inset) + far_cells(keys))
        max_d = exact if exact >= 0 else INF
        n_ex = max([res.exit_count[k] for k in keys] or [0])
        room_limit = rule.limit(n_ex)
        if not keys:
            status = "NO CELLS"
        elif unreachable:
            status = "FAIL (no route)"
        elif room_limit is None:
            status = "FAIL (single exit not permitted)"
        elif max_d > room_limit:
            status = "FAIL"
        else:
            status = "PASS"
        rows.append({"room": name, "cells": len(keys), "max_distance": max_d,
                     "unreachable": unreachable, "exits": n_ex, "limit": room_limit,
                     "status": status})

    consider(_inset_corners(floor, inset) + far_cells(range(len(res.cells))))
    if worst_d < 0:
        worst_d = None
    return res, rows, worst_d, worst_pts


def distance_colour(d, limit):
    """RGB for a distance: green -> yellow -> orange under the limit, red over, grey if no route."""
    if d == INF:
        return (150, 150, 150)
    if limit is None or d > limit:
        return (200, 0, 40)
    t = d / limit if limit > 0 else 1.0
    if t < 0.5:
        u = t / 0.5
        return (int(40 + 215 * u), int(170 + 50 * u), 60)
    u = (t - 0.5) / 0.5
    return (255, int(220 - 110 * u), int(60 - 40 * u))


def write_csv(path, rows):
    import csv
    with open(path, "w") as f:
        w = csv.writer(f)
        w.writerow(["room", "cells", "max_distance_m", "reachable_exits", "limit_m",
                    "unreachable_cells", "status"])
        for r in rows:
            md = "" if r["max_distance"] == INF else round(r["max_distance"], 2)
            lim = "" if r.get("limit") is None else round(r["limit"], 2)
            w.writerow([r["room"], r["cells"], md, r.get("exits", ""), lim,
                        r["unreachable"], r["status"]])


# ---------------------------------------------------------------------------
# Grasshopper glue (only runs inside Rhino)
# ---------------------------------------------------------------------------

try:
    import Rhino.Geometry as rg
    import System.Drawing as sd
    import scriptcontext as sc
    IN_RHINO = True
except ImportError:
    IN_RHINO = False


def _curve_points(crv):
    tol = sc.doc.ModelAbsoluteTolerance if sc.doc else 0.01
    ok, pl = crv.TryGetPolyline()
    if not ok:
        pl = crv.ToPolyline(tol, math.radians(5), 0, 0).ToPolyline()
    pts = [(p.X, p.Y) for p in pl]
    if len(pts) > 1 and pts[0] == pts[-1]:
        pts = pts[:-1]
    return pts


def _curve_segments(crv):
    tol = sc.doc.ModelAbsoluteTolerance if sc.doc else 0.01
    ok, pl = crv.TryGetPolyline()
    if not ok:
        pl = crv.ToPolyline(tol, math.radians(5), 0, 0).ToPolyline()
    pts = [(p.X, p.Y) for p in pl]
    return [(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]


def _run_component(Floor, Walls, Exits, Rooms, RoomNames, CellSize, Code, Use,
                   Sprinklered, LimitOverride, CsvPath):
    cell = CellSize if CellSize else 0.5
    rule = LimitRule(Code or "CTE", Use or "general", bool(Sprinklered), LimitOverride)
    z = Floor.PointAtStart.Z

    floor = _curve_points(Floor)
    walls = []
    for c in (Walls or []):
        if c is not None:
            walls.extend(_curve_segments(c))
    exits = [(p.X, p.Y) for p in (Exits or []) if p is not None]

    # A multiline Panel sends all names as one string: split it into lines
    if RoomNames and len(RoomNames) == 1 and RoomNames[0] and "\n" in RoomNames[0]:
        RoomNames = [s.strip() for s in RoomNames[0].splitlines() if s.strip()]

    rooms = []
    for n, c in enumerate(Rooms or []):
        if c is None:
            continue
        name = RoomNames[n] if RoomNames and n < len(RoomNames) and RoomNames[n] else "Room %d" % (n + 1)
        rooms.append((name, _curve_points(c)))

    res, rows, max_d, pts = analyse(floor, walls, exits, cell, rule, rooms)
    limits = cell_limits(res, rule)

    # Coloured mesh, one square per cell
    mesh = rg.Mesh()
    h = cell / 2.0
    for k, (i, j, cx, cy) in enumerate(res.cells):
        if res.sliver[k]:
            continue
        v = mesh.Vertices.Count
        for dx, dy in ((-h, -h), (h, -h), (h, h), (-h, h)):
            mesh.Vertices.Add(cx + dx, cy + dy, z)
        mesh.Faces.AddFace(v, v + 1, v + 2, v + 3)
        r, g, b = distance_colour(res.distance[k], limits[k])
        col = sd.Color.FromArgb(r, g, b)
        for _ in range(4):
            mesh.VertexColors.Add(col)

    reach = [d for d in res.distance if d != INF]
    over = sum(1 for d, L in zip(res.distance, limits) if d != INF and (L is None or d > L))
    slivers = sum(res.sliver)
    no_route = len(res.distance) - len(reach) - slivers
    if rooms:
        # with rooms, only closed-off cells inside a room fail the check
        polys = [poly for _, poly in rooms]
        no_route_rooms = sum(1 for k, c in enumerate(res.cells)
                             if res.distance[k] == INF and not res.sliver[k]
                             and any(point_in_polygon(c[2], c[3], pl) for pl in polys))
    else:
        no_route_rooms = no_route

    path = rg.Polyline([rg.Point3d(x, y, z) for x, y in pts]).ToPolylineCurve() if len(pts) > 1 else None

    report = ["Cells: %d (cell %.2f)" % (len(res.cells), cell),
              "Corner nodes: %d" % (len(res.graph.nodes) - len(exits)),
              "Longest escape (exact): %s" % ("%.1f" % max_d if max_d is not None else "no route"),
              rule.describe(),
              "Grid cells over limit: %d" % over,
              "Cells with no route: %d (in rooms: %d; thin gaps ignored: %d)" % (
                  no_route, no_route_rooms, slivers)]
    for r in rows:
        md = "no route" if r["max_distance"] == INF else "%.1f" % r["max_distance"]
        lim = "n/a" if r["limit"] is None else "%.1f" % r["limit"]
        report.append("%s: max %s / limit %s (%d exit%s) -> %s" % (
            r["room"], md, lim, r["exits"], "" if r["exits"] == 1 else "s", r["status"]))

    if CsvPath:
        write_csv(CsvPath, rows)
        report.append("CSV written to %s" % CsvPath)

    distances = [(-1.0 if d == INF else d) for d in res.distance]
    centres = [rg.Point3d(c[2], c[3], z) for c in res.cells]
    passed = (no_route_rooms == 0 and max_d is not None and
              all(r["status"] == "PASS" for r in rows))
    return mesh, path, max_d, passed, report, distances, centres


if IN_RHINO and "Floor" in globals() and Floor is not None:  # noqa: F821
    _g = globals()
    Map, WorstPath, MaxDistance, Pass, Report, Distances, Points = _run_component(
        _g.get("Floor"), _g.get("Walls"), _g.get("Exits"), _g.get("Rooms"),
        _g.get("RoomNames"), _g.get("CellSize"), _g.get("Code"), _g.get("Use"),
        _g.get("Sprinklered"), _g.get("LimitOverride"), _g.get("CsvPath"))
