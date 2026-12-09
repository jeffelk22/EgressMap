"""EgressMap as a Hops component.

Runs the EgressMap analysis in an external CPython process instead of inside
the Grasshopper canvas. Grasshopper's Hops component sends the geometry here
over HTTP, this server runs the pure-Python core from grasshopper/egressmap.py
and sends the results back.

Start it with:
    python hops/egressmap_hops.py
then point a Hops component in Grasshopper at
    http://localhost:5000/egressmap
See docs/HOPS.md for the full setup.
"""

import os
import sys

import ghhops_server as hs
import rhino3dm as r3

# Reuse the core of the in-canvas script as-is (one source of truth).
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "grasshopper"))
import egressmap as em  # noqa: E402

hops = hs.Hops()  # standalone HTTP server, no Flask needed


# ---------------------------------------------------------------------------
# rhino3dm <-> plain tuples
# ---------------------------------------------------------------------------

def _polyline_pts(crv, samples=64):
    """(x, y) points along a curve. Polylines and lines are exact, others sampled."""
    pts = None
    try:
        ok, pl = crv.TryGetPolyline()
        if ok:
            pts = [(pl[i].X, pl[i].Y) for i in range(pl.Count)]
    except Exception:
        pts = None
    if pts is None:
        if isinstance(crv, r3.PolylineCurve):
            pts = [(crv.Point(i).X, crv.Point(i).Y) for i in range(crv.PointCount)]
        elif crv.IsLinear() if callable(getattr(crv, "IsLinear", None)) else False:
            a, b = crv.PointAtStart, crv.PointAtEnd
            pts = [(a.X, a.Y), (b.X, b.Y)]
        else:
            nc = crv.ToNurbsCurve()
            if nc is not None and nc.Degree == 1:
                pts = [(nc.Points[i].X, nc.Points[i].Y) for i in range(len(nc.Points))]
            else:
                d = crv.Domain
                n = samples
                pts = []
                for i in range(n + 1):
                    p = crv.PointAt(d.T0 + (d.T1 - d.T0) * i / n)
                    pts.append((p.X, p.Y))
    return pts


def _curve_points(crv):
    pts = _polyline_pts(crv)
    if len(pts) > 1 and abs(pts[0][0] - pts[-1][0]) < 1e-9 and abs(pts[0][1] - pts[-1][1]) < 1e-9:
        pts = pts[:-1]
    return pts


def _curve_segments(crv):
    pts = _polyline_pts(crv)
    return [(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]


def _as_list(v):
    if v is None:
        return []
    if isinstance(v, (list, tuple)):
        return [x for x in v if x is not None]
    return [v]


# ---------------------------------------------------------------------------
# The Hops component
# ---------------------------------------------------------------------------

@hops.component(
    "/egressmap",
    name="EgressMap",
    nickname="Egress",
    description="Escape route distance checker (CTE DB-SI / IBC limits)",
    inputs=[
        hs.HopsCurve("Floor", "Floor", "Closed floor outline"),
        hs.HopsCurve("Walls", "Walls", "Wall curves", access=hs.HopsParamAccess.LIST),
        hs.HopsPoint("Exits", "Exits", "Exit points", access=hs.HopsParamAccess.LIST),
        hs.HopsCurve("Rooms", "Rooms", "Closed room outlines", access=hs.HopsParamAccess.LIST),
        hs.HopsString("RoomNames", "RoomNames", "One name per room", access=hs.HopsParamAccess.LIST),
        hs.HopsNumber("CellSize", "CellSize", "Grid cell size in model units"),
        hs.HopsString("Code", "Code", "CTE or IBC"),
        hs.HopsString("Use", "Use", "Occupancy use, e.g. general, residential"),
        hs.HopsBoolean("Sprinklered", "Sprinklered", "Building has sprinklers"),
        hs.HopsNumber("LimitOverride", "LimitOverride", "Fixed limit in metres (0 = use the code)"),
        hs.HopsString("CsvPath", "CsvPath", "Optional CSV report path ('-' = none)"),
    ],
    outputs=[
        hs.HopsMesh("Map", "Map", "Coloured distance heat map"),
        hs.HopsCurve("WorstPath", "WorstPath", "Longest escape route"),
        hs.HopsNumber("MaxDistance", "MaxDistance", "Longest escape distance"),
        hs.HopsBoolean("Pass", "Pass", "True if every room passes"),
        hs.HopsString("Report", "Report", "Text report", access=hs.HopsParamAccess.LIST),
        hs.HopsNumber("Distances", "Distances", "Distance per cell (-1 = no route)", access=hs.HopsParamAccess.LIST),
        hs.HopsPoint("Points", "Points", "Cell centres", access=hs.HopsParamAccess.LIST),
    ],
)
def egressmap(Floor, Walls, Exits, Rooms, RoomNames, CellSize=0.5, Code="CTE",
              Use="general", Sprinklered=False, LimitOverride=-1.0, CsvPath="-"):
    out = run(Floor, Walls, Exits, Rooms, RoomNames, CellSize, Code, Use,
              Sprinklered, LimitOverride, CsvPath)
    return out


def run(Floor, Walls, Exits, Rooms, RoomNames, CellSize, Code, Use,
        Sprinklered, LimitOverride, CsvPath):
    cell = CellSize if CellSize and CellSize > 0 else 0.5
    override = LimitOverride if LimitOverride and LimitOverride > 0 else None
    rule = em.LimitRule(Code or "CTE", Use or "general", bool(Sprinklered), override)
    z = Floor.PointAtStart.Z

    floor = _curve_points(Floor)
    walls = []
    for c in _as_list(Walls):
        walls.extend(_curve_segments(c))
    exits = [(p.X, p.Y) for p in _as_list(Exits)]

    names = [n for n in _as_list(RoomNames)]
    if len(names) == 1 and "\n" in names[0]:
        names = [s.strip() for s in names[0].splitlines() if s.strip()]
    rooms = []
    for n, c in enumerate(_as_list(Rooms)):
        name = names[n] if n < len(names) and names[n] else "Room %d" % (n + 1)
        rooms.append((name, _curve_points(c)))

    res, rows, max_d, pts = em.analyse(floor, walls, exits, cell, rule, rooms)
    limits = em.cell_limits(res, rule)

    # Coloured mesh, one square per cell
    mesh = r3.Mesh()
    h = cell / 2.0
    for k, (i, j, cx, cy) in enumerate(res.cells):
        if res.sliver[k]:
            continue
        v = len(mesh.Vertices)
        for dx, dy in ((-h, -h), (h, -h), (h, h), (-h, h)):
            mesh.Vertices.Add(cx + dx, cy + dy, z)
        mesh.Faces.AddFace(v, v + 1, v + 2, v + 3)
        r, g, b = em.distance_colour(res.distance[k], limits[k])
        for _ in range(4):
            mesh.VertexColors.Add(r, g, b)

    INF = em.INF
    reach = [d for d in res.distance if d != INF]
    over = sum(1 for d, L in zip(res.distance, limits) if d != INF and (L is None or d > L))
    slivers = sum(res.sliver)
    no_route = len(res.distance) - len(reach) - slivers
    if rooms:
        polys = [poly for _, poly in rooms]
        no_route_rooms = sum(1 for k, c in enumerate(res.cells)
                             if res.distance[k] == INF and not res.sliver[k]
                             and any(em.point_in_polygon(c[2], c[3], pl) for pl in polys))
    else:
        no_route_rooms = no_route

    if len(pts) > 1:
        path = r3.PolylineCurve([r3.Point3d(x, y, z) for x, y in pts])
    else:
        path = r3.PolylineCurve([r3.Point3d(0, 0, z), r3.Point3d(0, 0, z)])

    report = ["Computed by Hops server (CPython %d.%d)" % sys.version_info[:2],
              "Cells: %d (cell %.2f)" % (len(res.cells), cell),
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

    if CsvPath and CsvPath.strip() not in ("-", ""):
        em.write_csv(CsvPath, rows)
        report.append("CSV written to %s" % CsvPath)

    distances = [(-1.0 if d == INF else float(d)) for d in res.distance]
    centres = [r3.Point3d(c[2], c[3], z) for c in res.cells]
    passed = (no_route_rooms == 0 and max_d is not None and
              all(r["status"] == "PASS" for r in rows))
    return mesh, path, float(max_d if max_d is not None else -1.0), bool(passed), report, distances, centres


if __name__ == "__main__":
    port = int(os.environ.get("EGRESSMAP_PORT", "5000"))
    print("EgressMap Hops server: http://localhost:%d/egressmap" % port)
    hops.start(port=port, debug=False)
