"""Write a plan.json as a Rhino file on the EM_ layers.

Usage: python plan_to_3dm.py plan.json out.3dm storey.json
Needs: pip install rhino3dm
"""
import json, sys, rhino3dm as r3
P = json.load(open(sys.argv[1]))
m = r3.File3dm()
m.Settings.ModelUnitSystem = r3.UnitSystem.Meters
def layer(name, rgb):
    L = r3.Layer(); L.Name = name; L.Color = (rgb[0], rgb[1], rgb[2], 255)
    return m.Layers.Add(L)
LF = layer("EM_Floor", (0, 0, 0)); LW = layer("EM_Walls", (47, 79, 79)); LE = layer("EM_Exits", (0, 128, 0)); LR = layer("EM_Rooms", (70, 130, 180))
def att(li, name=None):
    a = r3.ObjectAttributes(); a.LayerIndex = li
    if name: a.Name = name
    return a
def pl(pts, closed):
    pts = [r3.Point3d(x, y, 0) for x, y in pts]
    if closed: pts = pts + [pts[0]]
    return r3.Polyline(pts).ToPolylineCurve() if hasattr(r3.Polyline(pts), "ToPolylineCurve") else r3.PolylineCurve(pts)
def plc(pts, closed):
    q = [r3.Point3d(x, y, 0) for x, y in pts]
    if closed: q.append(q[0])
    return r3.PolylineCurve(q)
m.Objects.AddCurve(plc(P["floor"], True), att(LF, "Floor"))
for ring in json.load(open(sys.argv[3]))["walls"]:
    m.Objects.AddCurve(plc(ring, False), att(LW))
for e in P["exits"]:
    m.Objects.AddPoint(r3.Point3d(e[0], e[1], 0), att(LE, "Stair (protected)"))
for n, poly in P["rooms"]:
    m.Objects.AddCurve(plc(poly, True), att(LR, n))
m.Write(sys.argv[2], 8)
print("written", len(m.Objects))
