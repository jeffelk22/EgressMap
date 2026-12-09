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
   `EM_Floor`, `EM_Walls`, `EM_Exits`), optional rooms, grid size, and the code rules:
   `Code` (CTE or IBC), `Use`, `Sprinklered`, optional `LimitOverride`.
2. **Heat map (grid)**: the floor is sampled with a square grid; neighbouring cells are
   linked in 8 directions unless a wall crosses the link, and a multi-source Dijkstra
   from all exits gives every cell its walking distance. This drives the colours.
3. **Exact routes (visibility graph)**: nodes are the exits plus points just off every
   wall corner and free wall end. Nodes that can see each other are linked by straight
   lines, so routes bend only at corners, like a real shortest path.
4. **Limits from code rules**: the tool counts how many exits each room can reach.
   One exit uses the code's single-exit limit, two or more use the multi-exit limit,
   adjusted for sprinklers.
5. **Evaluate**: room corners and the farthest grid cells are checked against the
   visibility graph to get exact distances, compared with each room's limit.
6. **Output**: coloured heat map, exact longest escape route, per-room pass/fail table
   exported to CSV.

## Previews
Mock-ups made with the real engine (not Rhino screenshots):
[viewport](docs/previews/01_rhino_viewport_mockup.png) ·
[Grasshopper canvas](docs/previews/02_grasshopper_canvas_mockup.png)

## Requirements
- Rhino 8 with Grasshopper. Core logic in a GhPython / C# script component;
  no extra plugins needed.

## Usage
1. Draw the plan on the `EM_Floor`, `EM_Walls` (doors = gaps) and `EM_Exits` layers,
   rooms optionally on `EM_Rooms`. Or run `examples/make_demo_plan.py` to get a demo plan.
2. Paste `grasshopper/egressmap.py` into a Grasshopper Python 3 Script component and set its
   inputs and outputs as described in [docs/SETUP.md](docs/SETUP.md).
3. Set the grid size, choose `Code` (CTE or IBC), `Use` (e.g. office) and `Sprinklered`.
4. Move walls or exits in Rhino and watch the map update.
5. Optionally give a CSV path to export the room report.

**Or run it through Hops:** start `python hops/egressmap_hops.py` and point a Grasshopper
Hops component at `http://localhost:5000/egressmap`. The solve then runs in a separate
CPython process with the same inputs and outputs. Setup and the reasons in
[docs/HOPS.md](docs/HOPS.md).

## Tests
The distance engine is plain Python and can be tested without Rhino:

```
python3 tests/test_core.py
```

## Code limits (indicative)
| Code | Use | 1 exit | 2+ exits | With sprinklers |
|---|---|---|---|---|
| CTE DB-SI | general / office | 25 m | 50 m | +25% (31.25 / 62.5 m) |
| CTE DB-SI | residential (sleeping), school | 25 m | 35 m | +25% |
| CTE DB-SI | parking | 35 m | 50 m | +25% |
| IBC | business (B) | 75 ft / 22.9 m | 200 ft / 61.0 m | 100 ft / 300 ft (30.5 / 91.4 m) |
| IBC | assembly, educational, mercantile | 75 ft | 200 ft | 75 ft / 250 ft |

Full table and aliases in [docs/SETUP.md](docs/SETUP.md). **These values are indicative
for design studies only. They are simplified from the sources below, ignore many conditions
(occupant load, special uses, local amendments), and must be checked against the code text
that applies to your project.**

Sources (checked December 2026):
- CTE DB-SI, Section SI 3, Tabla 3.1 (single exit 25 m, more than one exit 50 m, 35 m where
  people sleep and in infant/primary schools, +25% with automatic extinguishing):
  [normatia.com, CTE DB-SI SI 3](https://normatia.com/es/normativa/cte-db-si/2025/seccion-si-3-evacuacion-de-ocupantes),
  [summary of evacuation distances](https://normatia.com/es/blog/distancia-maxima-recorridos-evacuacion-cte-db-si/)
- IBC Table 1017.2, exit access travel distance (B: 200 ft / 300 ft sprinklered;
  A, E, M, R, F-1: 200 ft / 250 ft), as adopted in
  [Washington WAC 51-54A-1017](https://lawfilesext.leg.wa.gov/Law/WACArchive/2024/htm/WAC%20%2051%20-%2054A%20CHAPTER/WAC%20%2051%20-%2054A-1017.htm)
- IBC Table 1006.2.1, common path of egress travel for spaces with one exit (B: 75 ft for
  occupant load over 30, 100 ft sprinklered), as adopted in
  [Washington WAC 51-50-1006](https://lawfilesext.leg.wa.gov/Law/WACArchive/2024/pdf/WAC%20%2051%20-%2050%20%20CHAPTER/WAC%20%2051%20-%2050%20-1006.pdf)

## Limits
- 2D, single floor: stairs and vertical routes are not modelled.
- Heat map colours come from the grid (up to about 8% long); room results and the longest
  route use exact distances, checked at room corners and the farthest grid cells.
- Doors are treated as openings in wall curves; door widths and swing are not checked.
- Code limits are simplified and indicative, not a full compliance check. CTE's rule on the
  distance to the point where two alternative routes start is not checked.

## Repo layout
- `grasshopper/egressmap.py` the Grasshopper script component
- `hops/egressmap_hops.py` the same engine as a Hops server (ghhops-server)
- `tests/` tests for the distance engine
- `examples/make_demo_plan.py` draws a demo office plan in Rhino
- `docs/` tool documentation

## Team
Jeff and Luca, IAAC Master in AI for Architecture & Business Innovation 2026-27.
