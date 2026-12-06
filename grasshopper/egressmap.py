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
        ds = [res.distance[k] for k, c in enumerate(res.cells)
              if point_in_polygon(c[2], c[3], poly)]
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
                     "unreachable": unreachable, "status": status})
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


def analyse(floor, walls, exits, cell_size, limit, rooms=(), top_k=5):
    """Grid heat map plus exact distances for rooms and the longest route.

    Returns (grid_result, room_rows, worst_distance, worst_path_points).
    The grid gives the colours. The exact check runs on candidate points:
    every room corner (slightly inset) and the farthest few grid cells of each
    room and of the whole floor.
    """
    res = solve(floor, walls, exits, cell_size)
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
        unreachable = sum(1 for k in keys if res.distance[k] == INF)
        exact = consider(_inset_corners(poly, inset) + far_cells(keys))
        max_d = exact if exact >= 0 else INF
        if not keys:
            status = "NO CELLS"
        elif unreachable:
            status = "FAIL (no route)"
        elif max_d > limit:
            status = "FAIL"
        else:
            status = "PASS"
        rows.append({"room": name, "cells": len(keys), "max_distance": max_d,
                     "unreachable": unreachable, "status": status})

    consider(_inset_corners(floor, inset) + far_cells(range(len(res.cells))))
    if worst_d < 0:
        worst_d = None
    return res, rows, worst_d, worst_pts


def distance_colour(d, limit):
    """RGB for a distance: green -> yellow -> orange under the limit, red over, grey if no route."""
    if d == INF:
        return (150, 150, 150)
    if d > limit:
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
        w.writerow(["room", "cells", "max_distance", "unreachable_cells", "status"])
        for r in rows:
            md = "" if r["max_distance"] == INF else round(r["max_distance"], 2)
            w.writerow([r["room"], r["cells"], md, r["unreachable"], r["status"]])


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


def _run_component(Floor, Walls, Exits, Rooms, RoomNames, CellSize, Limit, CsvPath):
    cell = CellSize if CellSize else 0.5
    limit = Limit if Limit else 30.0
    z = Floor.PointAtStart.Z

    floor = _curve_points(Floor)
    walls = []
    for c in (Walls or []):
        if c is not None:
            walls.extend(_curve_segments(c))
    exits = [(p.X, p.Y) for p in (Exits or []) if p is not None]

    rooms = []
    for n, c in enumerate(Rooms or []):
        if c is None:
            continue
        name = RoomNames[n] if RoomNames and n < len(RoomNames) and RoomNames[n] else "Room %d" % (n + 1)
        rooms.append((name, _curve_points(c)))

    res, rows, max_d, pts = analyse(floor, walls, exits, cell, limit, rooms)

    # Coloured mesh, one square per cell
    mesh = rg.Mesh()
    h = cell / 2.0
    for k, (i, j, cx, cy) in enumerate(res.cells):
        v = mesh.Vertices.Count
        for dx, dy in ((-h, -h), (h, -h), (h, h), (-h, h)):
            mesh.Vertices.Add(cx + dx, cy + dy, z)
        mesh.Faces.AddFace(v, v + 1, v + 2, v + 3)
        r, g, b = distance_colour(res.distance[k], limit)
        col = sd.Color.FromArgb(r, g, b)
        for _ in range(4):
            mesh.VertexColors.Add(col)

    reach = [d for d in res.distance if d != INF]
    over = sum(1 for d in reach if d > limit)
    no_route = len(res.distance) - len(reach)

    path = rg.Polyline([rg.Point3d(x, y, z) for x, y in pts]).ToPolylineCurve() if len(pts) > 1 else None

    report = ["Cells: %d (cell %.2f)" % (len(res.cells), cell),
              "Corner nodes: %d" % (len(res.graph.nodes) - len(exits)),
              "Longest escape (exact): %s" % ("%.1f" % max_d if max_d is not None else "no route"),
              "Limit: %.1f" % limit,
              "Grid cells over limit: %d" % over,
              "Cells with no route: %d" % no_route]
    for r in rows:
        md = "no route" if r["max_distance"] == INF else "%.1f" % r["max_distance"]
        report.append("%s: max %s -> %s" % (r["room"], md, r["status"]))

    if CsvPath:
        write_csv(CsvPath, rows)
        report.append("CSV written to %s" % CsvPath)

    distances = [(-1.0 if d == INF else d) for d in res.distance]
    centres = [rg.Point3d(c[2], c[3], z) for c in res.cells]
    passed = (no_route == 0 and max_d is not None and max_d <= limit and
              all(r["status"] == "PASS" for r in rows))
    return mesh, path, max_d, passed, report, distances, centres


if IN_RHINO and "Floor" in globals() and Floor is not None:  # noqa: F821
    _g = globals()
    Map, WorstPath, MaxDistance, Pass, Report, Distances, Points = _run_component(
        _g.get("Floor"), _g.get("Walls"), _g.get("Exits"), _g.get("Rooms"),
        _g.get("RoomNames"), _g.get("CellSize"), _g.get("Limit"), _g.get("CsvPath"))
