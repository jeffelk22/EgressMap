# Setting up the EgressMap component in Grasshopper

Tested logic: the distance engine is covered by `tests/test_core.py` (13 tests, plain Python).
The Rhino/Grasshopper part has **not** been run in Rhino yet. Check it with the steps below.

## 1. Draw a plan (or use the demo)
- Quick start: in Rhino 8 run `ScriptEditor`, open `examples/make_demo_plan.py`, and run it.
  It draws a 40 x 20 m office (corridor, 10 rooms, two exits) on the layers below.
  The longest exact escape is about 29.2 m (middle north room), so at a 30 m limit everything
  just passes. Set the limit to 25 m to show the two middle rooms failing.
  Nice demo point: the grid alone says about 30.6 m (fail), the exact check says 29.2 m (pass).
- Your own plan, on the XY plane:
  - `EM_Floor`: one closed curve, the floor outline
  - `EM_Walls`: wall curves (lines or polylines). **Leave a gap where a door is.**
  - `EM_Exits`: points at each exit (can sit in a door gap of an outer wall)
  - `EM_Rooms` (optional): closed room outlines for the pass/fail report

## 2. Create the component
1. In Grasshopper, place a **Script** component (Maths > Script) and choose **Python 3**.
2. Paste the whole of `grasshopper/egressmap.py` into it.
3. Set these **inputs** (zoom in on the component and use + to add, right-click to rename / set access and type hint):

| Input | Access | Type hint | Connect |
|---|---|---|---|
| `Floor` | Item | Curve | floor curve |
| `Walls` | List | Curve | wall curves |
| `Exits` | List | Point3d | exit points |
| `Rooms` | List | Curve | room curves (optional) |
| `RoomNames` | List | str | room names (optional) |
| `CellSize` | Item | float | slider, 0.25 to 1.0, default 0.5 |
| `Limit` | Item | float | slider, e.g. 30 (set from your local code) |
| `CsvPath` | Item | str | panel with a file path (optional) |

4. Set these **outputs**:

| Output | What it is |
|---|---|
| `Map` | coloured mesh: green (close) to orange (near limit), red = over limit, grey = no route |
| `WorstPath` | exact polyline of the longest escape route (bends at wall corners) |
| `MaxDistance` | longest exact escape distance |
| `Pass` | True if every room passes, the longest exact route is within the limit and every cell has a route |
| `Report` | text lines; connect a Panel |
| `Distances` | distance per cell (-1 = no route) |
| `Points` | cell centre points |

5. To reference Rhino geometry by layer, use Rhino 8's **Query Model Objects** with a layer filter
   (or simply right-click a Curve/Point param and *Set Multiple*).

## 3. What to check in Rhino
- [ ] The component runs without errors on the demo plan.
- [ ] `Map` lines up with the plan (it is drawn at the floor curve's height).
- [ ] Mesh colours show (if the mesh is white, set the preview to show vertex colours or use a Custom Preview).
- [ ] Moving a wall or an exit updates the map within a second or two.
- [ ] Demo plan: all rooms PASS at 30 m; at 25 m the two middle rooms (16 to 24 m) FAIL.
- [ ] `WorstPath` runs through the door gaps and bends at the door edges, not through walls.
- [ ] `Report` shows a sensible number of corner nodes (about 30 on the demo).
- [ ] `CsvPath` writes a file you can open in Excel.

## How distances are calculated
- **Heat map (colours)**: an 8-direction grid. Fast, but it can read up to about 8% long.
- **Exact check (room pass/fail, MaxDistance, WorstPath)**: a visibility graph. Nodes are the
  exits plus points set about 0.1 m off every wall corner and free wall end. Routes are straight
  lines that bend only at those corners, which is the true shortest walking path.
  It is evaluated at every room corner (slightly inset) and at the farthest grid cells of each room
  and of the whole floor.

## Notes and limits
- Colours come from the grid, so a cell can look red while the exact room check passes. The
  report and `Pass` use the exact numbers.
- The exact check tests candidate points, not every point; the farthest spot is almost always a
  room corner or one of the farthest grid cells, which are both checked.
- Very large plans with hundreds of walls make the exact check slower (it compares every pair of corners).
- Smaller `CellSize` is more precise but slower. 0.5 m is fine for a demo; 0.25 m for final images.
- Doors must be real gaps in wall curves; gaps narrower than about one cell may be closed off.
- One floor only; stairs and door widths are not checked.
