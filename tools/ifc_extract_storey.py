"""Cut one storey of an IFC model into plan geometry for EgressMap (runs outside Rhino).

Usage: python ifc_extract_storey.py model.ifc STOREY out.json [cut_height_m] [--detail]
Needs: pip install ifcopenshell shapely numpy
Cuts every wall, column and curtain wall (whole model, so walls owned by other storeys count)
at cut_height above the storey's room floors (default 0.5 m: below window sills, through doors).
--detail also cuts windows and railings (many more corners, slower exact check).
"""
import ifcopenshell, ifcopenshell.geom, ifcopenshell.util.element as ue, sys, json
import numpy as np
from shapely.geometry import LineString
from shapely.ops import polygonize, unary_union
f = ifcopenshell.open(sys.argv[1])
storey_name = sys.argv[2]
s = [x for x in f.by_type("IfcBuildingStorey") if x.Name == storey_name][0]
st = ifcopenshell.geom.settings()
st.set("use-world-coords", True)
els = [e for r in s.ContainsElements for e in r.RelatedElements]
spaces = [o for r in s.IsDecomposedBy for o in r.RelatedObjects]

def tris(e):
    reps = [r for r in (e.Representation.Representations if e.Representation else []) if r.RepresentationIdentifier == "Body"]
    sh = ifcopenshell.geom.create_shape(st, e, reps[0]) if reps else ifcopenshell.geom.create_shape(st, e)
    v = np.array(sh.geometry.verts).reshape(-1, 3); fa = np.array(sh.geometry.faces).reshape(-1, 3)
    return v, fa

def slice_(e, z):
    v, fa = tris(e)
    segs = []
    for t in fa:
        p = v[t]; d = p[:, 2] - z
        pts = []
        for i in range(3):
            a, b = p[i], p[(i + 1) % 3]; da, db = d[i], d[(i + 1) % 3]
            if (da < 0) != (db < 0):
                k = da / (da - db); q = a + k * (b - a); pts.append((round(q[0], 4), round(q[1], 4)))
        if len(pts) == 2 and pts[0] != pts[1]:
            segs.append(tuple(pts))
    return segs

zs = [tris(sp)[0][:, 2].min() for sp in spaces]
z0 = float(np.median(zs)); print("space base z", z0, "storey elev", s.Elevation)
out = {"walls": [], "spaces": [], "doors": [], "z0": z0}
all_segs = []; nfail = 0; nparts = 0
h = float(sys.argv[4]) if len(sys.argv) > 4 else 0.5
walls_all = [x for t in (("IfcWall", "IfcColumn", "IfcCurtainWall", "IfcWindow", "IfcRailing") if "--detail" in sys.argv else ("IfcWall", "IfcColumn", "IfcCurtainWall")) for x in f.by_type(t)]
for e in walls_all + [x for x in els if x.is_a("IfcDoor")]:
    if not e.is_a("IfcDoor"):
        parts = [o for r in (e.IsDecomposedBy or []) for o in r.RelatedObjects] or [e]
        for pt in parts:
            nparts += 1
            try:
                all_segs.extend(slice_(pt, z0 + h))
            except Exception:
                nfail += 1
    if e.is_a("IfcDoor"):
        v, _ = tris(e); c = v.mean(axis=0)
        out["doors"].append({"name": e.Name, "w": e.OverallWidth, "c": [float(c[0]), float(c[1])]})
print("wall parts", nparts, "failed", nfail, "segments", len(all_segs))
from shapely.geometry import MultiLineString
L = unary_union(MultiLineString([LineString(sg) for sg in all_segs]))
W = unary_union([p.buffer(0.003) for p in polygonize(L)]).buffer(-0.003).simplify(0.005)
geoms = [W] if W.geom_type == "Polygon" else list(W.geoms)
for g in geoms:
    out["walls"].append([list(c) for c in g.exterior.coords])
    for hh in g.interiors:
        out["walls"].append([list(c) for c in hh.coords])
# any segment not inside the poche (open pieces) is kept as a line
left = L.difference(W.buffer(0.01))
lg = [left] if left.geom_type == "LineString" else list(getattr(left, "geoms", []))
for g in lg:
    if g.length > 0.05:
        out["walls"].append([list(c) for c in g.coords])
print("open wall pieces kept", sum(1 for g in lg if g.length > 0.05))
for sp in spaces:
    polys = list(polygonize([LineString(sg) for sg in slice_(sp, z0 + 0.5)]))
    if not polys:
        print("no poly", sp.LongName); continue
    P = max(polys, key=lambda p: p.area).simplify(0.01)
    fe = ue.get_psets(sp).get("Pset_SpaceFireSafetyRequirements", {}).get("FireExit")
    out["spaces"].append({"name": sp.LongName, "id": sp.Name, "fireexit": fe,
                          "poly": [list(c) for c in P.exterior.coords], "area": P.area})
json.dump(out, open(sys.argv[3], "w"))
print(len(out["walls"]), "wall lines", len(geoms), "wall polys", round(W.area, 1), "m2;", len(out["spaces"]), "spaces", len(out["doors"]), "doors")
