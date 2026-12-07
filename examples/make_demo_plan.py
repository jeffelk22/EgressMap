"""Draws a demo floor plan in Rhino for testing EgressMap.

Run in Rhino 8 with the ScriptEditor command (Python 3).
Creates layers EM_Floor, EM_Walls, EM_Exits, EM_Rooms with a 40 x 20 m office plan:
a corridor along y = 8..11, rooms above and below it, door gaps of 1 m, two exits.
With CTE office: all rooms pass with both exits; delete the east exit point to see rooms fail at 25 m.
"""
import Rhino
import scriptcontext as sc
import System.Drawing as sd

doc = sc.doc
# The plan is drawn in metres: switch the model to metres (no scaling) if it uses other units
if doc.ModelUnitSystem != Rhino.UnitSystem.Meters:
    doc.ModelUnitSystem = Rhino.UnitSystem.Meters


def layer(name, color):
    idx = doc.Layers.FindByFullPath(name, -1)
    if idx < 0:
        idx = doc.Layers.Add(name, color)
    return idx


def attrs(idx):
    a = Rhino.DocObjects.ObjectAttributes()
    a.LayerIndex = idx
    return a


L_FLOOR = layer("EM_Floor", sd.Color.Black)
L_WALLS = layer("EM_Walls", sd.Color.DarkSlateGray)
L_EXITS = layer("EM_Exits", sd.Color.Green)
L_ROOMS = layer("EM_Rooms", sd.Color.SteelBlue)

P = Rhino.Geometry.Point3d


def line(a, b, idx=L_WALLS):
    doc.Objects.AddLine(P(a[0], a[1], 0), P(b[0], b[1], 0), attrs(idx))


def rect(x0, y0, x1, y1, idx):
    pts = [P(x0, y0, 0), P(x1, y0, 0), P(x1, y1, 0), P(x0, y1, 0), P(x0, y0, 0)]
    doc.Objects.AddPolyline(pts, attrs(idx))


W, H = 40.0, 20.0
rect(0, 0, W, H, L_FLOOR)

# outer walls with exit gaps: west at y 9..10.5, east at y 9..10.5
line((0, 0), (W, 0))
line((W, 0), (W, 9))
line((W, 10.5), (W, H))
line((W, H), (0, H))
line((0, H), (0, 10.5))
line((0, 9), (0, 0))

# corridor walls with 1 m door gaps into each 8 m wide room
for y in (8.0, 11.0):
    x = 0.0
    while x < W:
        line((x, y), (x + 3.5, y))
        line((x + 4.5, y), (x + 8, y))
        x += 8

# partition walls between rooms
for x in range(8, int(W), 8):
    line((x, 0), (x, 8))
    line((x, 11), (x, H))

# rooms
n = 1
for x in range(0, int(W), 8):
    rect(x, 0, x + 8, 8, L_ROOMS)
    rect(x, 11, x + 8, H, L_ROOMS)
    n += 2

doc.Objects.AddPoint(P(0, 9.75, 0), attrs(L_EXITS))
doc.Objects.AddPoint(P(W, 9.75, 0), attrs(L_EXITS))
doc.Views.Redraw()
print("Demo plan drawn on EM_ layers")
