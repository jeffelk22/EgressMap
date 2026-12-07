"""Turn ifc_extract_storey output into EgressMap inputs (floor, walls, exits, rooms).

Usage: python ifc_prepare_plan.py storey.json plan.json
Floor = outline of all spaces plus walls. Exit = where the fire-exit corridor meets the stair
(TU Wien model: spaces with FireExit=True). Shafts and lifts are left out of the rooms.
"""
import json, sys
from shapely.geometry import Polygon, LineString
from shapely.ops import unary_union
d = json.load(open(sys.argv[1]))
skip = ("Schacht", "Aufzug")
sp = [s for s in d["spaces"] if not s["name"].startswith(skip)]
walls_poly = [Polygon(w) for w in d["walls"] if len(w) > 3]
# floor = outline of spaces + wall poche
U = unary_union([Polygon(s["poly"]).buffer(0.05) for s in sp] + [p.buffer(0) for p in walls_poly]).buffer(0.05).buffer(-0.05)
if U.geom_type != "Polygon":
    U = max(U.geoms, key=lambda g: g.area)
floor = [list(c) for c in U.exterior.simplify(0.01).coords][:-1]
segs = []
for w in d["walls"]:
    for a, b in zip(w[:-1], w[1:]):
        segs.append((tuple(a), tuple(b)))
gang = [s for s in sp if s["name"] == "Gang" and s["fireexit"]][0]
stair = [s for s in sp if s["name"] == "Treppenlauf"][0]
shared = Polygon(gang["poly"]).buffer(0.05).intersection(Polygon(stair["poly"]).buffer(0.05))
c = shared.centroid
exits = [(c.x, c.y)]
rooms = [(s["name"], [tuple(p) for p in s["poly"][:-1]]) for s in sp if s["name"] != "Treppenlauf"]
# unique names
cnt = {}
named = []
for n, p in rooms:
    cnt[n] = cnt.get(n, 0) + 1
    named.append(("%s %d" % (n, cnt[n]), p))
json.dump({"floor": floor, "walls": segs, "exits": exits, "rooms": named, "z0": d["z0"]}, open(sys.argv[2], "w"))
print("floor pts", len(floor), "area", round(U.area, 1), "wall segs", len(segs), "exit", exits, "rooms", len(named))
