# EgressMap

Escape route distance checker for Rhino / Grasshopper.
IAAC MaAI 2026-27 hackathon project by Jeff and Luca.

EgressMap reads a floor plan with rooms, walls and exits, computes the real
walking distance from every point on the floor to the nearest exit, and colours
the plan so areas that exceed a chosen travel-distance limit stand out
immediately.

## Objectives
- Give designers instant feedback on escape distances while the plan is still changing.
- Replace manual measuring of travel paths with a live heat map.
- Flag rooms and zones that break the chosen limit, with a short report.

## How it works (system architecture)
1. **Input**: floor outline, wall/obstacle curves, exit points (Rhino layers
   `EM_Floor`, `EM_Walls`, `EM_Exits`), optional rooms, grid size and distance limit.
2. **Heat map (grid)**: the floor is sampled with a square grid; neighbouring cells are
   linked in 8 directions unless a wall crosses the link, and a multi-source Dijkstra
   from all exits gives every cell its walking distance. This drives the colours.
3. **Exact routes (visibility graph)**: nodes are the exits plus points just off every
   wall corner and free wall end. Nodes that can see each other are linked by straight
   lines, so routes bend only at corners, like a real shortest path.
4. **Evaluate**: room corners and the farthest grid cells are checked against the
   visibility graph to get exact distances, compared with the limit (for example 30 m,
   set to your local code).
5. **Output**: coloured heat map, exact longest escape route, per-room pass/fail table
   exported to CSV.

## Requirements
- Rhino 8 with Grasshopper. Core logic in a GhPython / C# script component;
  no extra plugins needed.

## Usage
1. Draw the plan on the `EM_Floor`, `EM_Walls` (doors = gaps) and `EM_Exits` layers,
   rooms optionally on `EM_Rooms`. Or run `examples/make_demo_plan.py` to get a demo plan.
2. Paste `grasshopper/egressmap.py` into a Grasshopper Python 3 Script component and set its
   inputs and outputs as described in [docs/SETUP.md](docs/SETUP.md).
3. Set grid size and distance limit with sliders.
4. Move walls or exits in Rhino and watch the map update.
5. Optionally give a CSV path to export the room report.

## Tests
The distance engine is plain Python and can be tested without Rhino:

```
python3 tests/test_core.py
```

## Limits
- 2D, single floor: stairs and vertical routes are not modelled.
- Heat map colours come from the grid (up to about 8% long); room results and the longest
  route use exact distances, checked at room corners and the farthest grid cells.
- Doors are treated as openings in wall curves; door widths and swing are not checked.
- Distance limits are user inputs, not a full code compliance check.

## Repo layout
- `grasshopper/egressmap.py` the Grasshopper script component
- `tests/` tests for the distance engine
- `examples/make_demo_plan.py` draws a demo office plan in Rhino
- `docs/` tool documentation

## Team
Jeff and Luca, IAAC Master in AI for Architecture & Business Innovation 2026-27.
