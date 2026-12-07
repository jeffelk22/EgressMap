# Setting up the EgressMap component in Grasshopper

Tested logic: the distance engine is covered by `tests/test_core.py` (19 tests, plain Python).

**Tested in Rhino 8 + Grasshopper (Windows, 7 Dec 2026)** on the demo plan, CTE office, no sprinklers:
- Both exits: all 10 rooms PASS at 50 m, longest exact escape 29.1 m, 30 corner nodes, 3200 cells.
- East exit removed: limit drops to 25 m, S16, N16, S24, N24, S32 and N32 FAIL (longest 45.5 m).
- West exit only and sprinklered: limits 31.25 m / 62.5 m, S24 to N32 still FAIL.
- A wrong `Use` shows an error listing the valid names; `CsvPath` writes the CSV.
- Screenshots: `docs/screenshots/`.

## Quickest way: open the ready-made files
1. Open `examples/egressmap_demo.3dm` in Rhino 8.
2. Run `Grasshopper` and open `grasshopper/egressmap_demo.gh`.
   The Floor, Walls, Exit W, Exit E and Rooms params reference the objects in that .3dm,
   so the heat map appears straight away. To test one exit, disconnect the `Exit E` wire.
   Set `CsvPath` to a folder on your own computer.

## 1. Draw a plan (or use the demo)
- Quick start: in Rhino 8 run `ScriptEditor`, open `examples/make_demo_plan.py`, and run it.
  It draws a 40 x 20 m office (corridor, 10 rooms, two exits) on the layers below.
  With both exits, every room reaches 2 exits, so CTE office allows 50 m: all rooms pass
  (longest exact escape about 29.2 m). Delete or disconnect the east exit point: every room
  now reaches only 1 exit, the limit drops to 25 m and the six eastern rooms fail.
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
| `Code` | Item | str | panel: `CTE` (default) or `IBC` |
| `Use` | Item | str | panel: e.g. `office` (see table below) |
| `Sprinklered` | Item | bool | Boolean Toggle, default False |
| `LimitOverride` | Item | float | optional; a number in metres replaces the code limits |
| `CsvPath` | Item | str | panel with a file path (optional) |

4. Set these **outputs**:

| Output | What it is |
|---|---|
| `Map` | coloured mesh: green (close) to orange (near limit), red = over limit, grey = no route |
| `WorstPath` | exact polyline of the longest escape route (bends at wall corners) |
| `MaxDistance` | longest exact escape distance |
| `Pass` | True if every room passes, the longest exact route is within the limit and no room has closed-off cells |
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
- [ ] Demo plan, CTE office: all rooms PASS with both exits; with the east exit removed, S16 to N32 FAIL at 25 m.
- [ ] Toggling `Sprinklered` changes the limits in `Report` (CTE 25 -> 31.25 m, 50 -> 62.5 m).
- [ ] A wrong `Code` or `Use` shows a clear error listing the valid options.
- [ ] `WorstPath` runs through the door gaps and bends at the door edges, not through walls.
- [ ] `Report` shows a sensible number of corner nodes (about 30 on the demo).
- [ ] `CsvPath` writes a file you can open in Excel.

## Code, use and limits
The limit for each room depends on how many exits it can reach (through the walkable floor):
one exit uses the single-exit limit, two or more use the multi-exit limit.
Values are **indicative** (see README for sources); always check the current code text.

| Code | `Use` | 1 exit | 2+ exits | Sprinklered |
|---|---|---|---|---|
| CTE | `general` / `office` / `retail` | 25 m | 50 m | +25% |
| CTE | `residential` / `housing` / `hotel` (people sleep) | 25 m | 35 m | +25% |
| CTE | `school` (infant / primary) | 25 m | 35 m | +25% |
| CTE | `hospital` (wards) | not permitted | 35 m | +25% |
| CTE | `parking` | 35 m | 50 m | +25% |
| IBC | `business` / `office` | 22.9 m (75 ft) | 61.0 m (200 ft) | 30.5 m / 91.4 m |
| IBC | `assembly`, `educational`, `mercantile` | 22.9 m | 61.0 m | 22.9 m / 76.2 m |
| IBC | `residential` (R-2) | not permitted | 61.0 m | 38.1 m / 76.2 m |
| IBC | `factory` (F-1) | 22.9 m | 61.0 m | 30.5 m / 76.2 m |

## How distances are calculated
- **Heat map (colours)**: an 8-direction grid. Fast, but it can read up to about 8% long.
- **Exact check (room pass/fail, MaxDistance, WorstPath)**: a visibility graph. Nodes are the
  exits plus points set about 0.1 m off every wall corner and free wall end. Routes are straight
  lines that bend only at those corners, which is the true shortest walking path.
  It is evaluated at every room corner (slightly inset) and at the farthest grid cells of each room
  and of the whole floor.

## Notes and limits
- Thin pockets with no route (inside thick walls drawn as outlines, behind a railing, a
  sliver between a wall and the floor edge) are ignored: they are not drawn and do not fail
  `Pass`. A closed-off area that is wider than about two cells still fails. With `Rooms`
  connected, `Pass` only looks at cells inside the rooms (shafts and lifts outside the rooms
  do not fail it). The report lists how many cells were ignored.
- Speed: the exact check compares every pair of wall corners. A real flat floor (TU Wien
  model, `examples/tuwien_og1`) with ~300 corners runs in 1.5 s; adding window frames and
  railings (~670 corners) takes 13 s. Feed walls, not every frame and mullion.
- From IFC: cut the plan below the window sills (0.5 m) so windows stay closed and doors open,
  and include walls from all storeys (multi-storey facade walls belong to another storey).
  See `tools/`.
- Use a **Panel with Multiline Data off** for `RoomNames`, one name per line. (If it is on,
  the component now splits the single text into lines itself.)
- The `Points` output previews every cell centre as a cross and hides the heat map.
  The demo .gh leaves that output off; add it back only when you need the points.
- Turn off Grasshopper's *Preview Mesh Edges* (Display menu, Ctrl+M) so the heat map
  looks smooth; with it on you see a grid of cell edges. This is a Grasshopper setting,
  not saved in the .gh file.
- The model must be in metres. `make_demo_plan.py` switches the model to metres.
- Not checked: CTE's extra rule that the route to the point where two alternative routes start
  must not exceed the single-exit length; IBC occupant load limits; stairs and door widths.
- Colours come from the grid, so a cell can look red while the exact room check passes. The
  report and `Pass` use the exact numbers.
- The exact check tests candidate points, not every point; the farthest spot is almost always a
  room corner or one of the farthest grid cells, which are both checked.
- Very large plans with hundreds of walls make the exact check slower (it compares every pair of corners).
- Smaller `CellSize` is more precise but slower. 0.5 m is fine for a demo; 0.25 m for final images.
- Doors must be real gaps in wall curves; gaps narrower than about one cell may be closed off.
- One floor only; stairs and door widths are not checked.
