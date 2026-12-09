<p align="center"><img src="docs/images/logo.svg" width="88" height="88" alt="The logo: a small plan in walking distance bands, green near its exit on the left and orange far from it"></p>

<h1 align="center">EgressMap</h1>

<p align="center">
Escape route distances, live in Rhino and Grasshopper<br>
Jeff El Khoury, Luca Obejdeanu<br>
Computational Design for AI Workflows, hackathon, IAAC MaAI 2026/27 (9 December 2026)
</p>

<p align="center">
<a href="#running-it"><img alt="Runs in Rhino 8 and Grasshopper" src="https://img.shields.io/badge/runs_in-Rhino_8_%2B_Grasshopper-15191A?style=flat-square"></a>
<a href="grasshopper/egressmap.py"><img alt="One Python 3 script component, no plugins" src="https://img.shields.io/badge/engine-Python_3,_no_plugins-15191A?style=flat-square&logo=python&logoColor=white"></a>
<a href="tests/test_core.py"><img alt="21 tests passing" src="https://img.shields.io/badge/tests-21_passing-0A8A43?style=flat-square"></a>
<a href="#the-limit-depends-on-the-exits-a-room-can-reach"><img alt="Limits from CTE DB-SI and IBC" src="https://img.shields.io/badge/limits-CTE_DB--SI_%C2%B7_IBC-15191A?style=flat-square"></a>
<a href="examples/tuwien_og1/"><img alt="Tested on a real floor from the TU Wien test model, CC BY 4.0" src="https://img.shields.io/badge/tested_on-a_real_floor,_TU_Wien-15191A?style=flat-square"></a>
</p>

EgressMap colours a floor plan by how far you have to walk to the nearest exit, finds the longest escape route around the walls and tells you which rooms break the travel distance limit of the fire code. It is one Python 3 script component in Grasshopper. Delete an exit or move a wall in Rhino, or tick Sprinklered in Grasshopper, and the map, the route and the verdict follow in about a second.

**[See it in Rhino](#in-rhino)** · [how it works](#how-it-works) · [benchmarks](#benchmarks) · [run it](#running-it)

![The demo office, 40 by 20 metres, fills with walking distance bands from both exits, green near an exit and yellow far away. The longest exact route, 29.1 m, draws in and all ten rooms pass the 50 m limit. Then the east exit is crossed out: the floor fills again from the west exit only, the limit drops to 25 m, the six eastern rooms turn red and fail, and the longest route becomes 45.5 m](docs/images/hero.svg)

<p align="center"><b>The grid paints the map, the corner graph gives the verdict.</b></p>

## The problem

Travel distance to an exit is one of the hard limits of every fire code. In Spain, CTE DB-SI allows, for most uses, 25 m from any point of a floor to an exit when only one exit can be reached, and 50 m when two or more can. In practice the distance is measured by hand, one path at a time, once the plan is almost fixed. Move a wall and the measuring starts again.

We looked for an open Grasshopper tool that checks escape distances against a code and found none that works. The closest, [cocoon-pilla/emergency-exit-routing](https://github.com/cocoon-pilla/emergency-exit-routing) (2016), describes the idea, but the repository holds only its README.

## What it does

From a plan drawn on four Rhino layers, EgressMap:

- samples the floor with a grid and gives every cell its walking distance to the nearest exit, around the walls and through the door gaps;
- finds the exact longest escape route, straight from corner to corner, the way a person walks;
- counts the exits each room can reach and takes the limit for one exit or for two or more from CTE DB-SI or IBC, with the sprinkler bonus;
- marks every room PASS or FAIL against its own limit, with its longest walk, and writes the table to CSV;
- runs live: the map, the route and the report update with every change in Rhino;

## In Rhino

![Screen recording of EgressMap in the Rhino 8 viewport, sped up twice. The demo office with both exits is green and yellow and all 10 rooms pass. The east exit is cut: the east half turns red and 6 rooms fail. Then a real floor in Vienna, rotated as in the model, fills from its stair and all 18 rooms pass](docs/images/tour.gif)

<sub>Screen recording in Rhino 8 and Grasshopper, sped up twice and cropped to the viewport.</sub>

<table>
<tr>
<td width="50%"><img alt="The EgressMap component on the Grasshopper canvas: Floor, Walls, Exit W, Exit E and Rooms on the left, the code settings below, and the report panel on the right listing each room against its limit, with the east exit disconnected" src="docs/screenshots/04_grasshopper_canvas_east_exit_removed.png"></td>
<td width="50%"><img alt="The Vienna floor with windows and balcony railings also cut as walls: the same colours and the same verdict" src="docs/screenshots/09_tuwien_og1_with_windows_railings_viewcapture.png"></td>
</tr>
<tr>
<td><sub>One component: geometry and code settings in, map, longest route, verdict, report and CSV out.</sub></td>
<td><sub>The Vienna floor with windows and railings cut as walls: 674 corners, same result.</sub></td>
</tr>
</table>

## How it works

```mermaid
flowchart LR
    A["Rhino layers<br/>floor · walls with door gaps<br/>exits · rooms"] --> B["Grid<br/>each cell linked to 8 neighbours<br/>unless a wall cuts the link"]
    B --> C["Dijkstra from all exits at once<br/>walking distance per cell"]
    C --> D["Heat map<br/>the colours"]
    A --> E["Corner graph<br/>exits and points just off<br/>every wall corner"]
    E --> F["Exact routes<br/>straight lines that bend<br/>only at corners"]
    C --> G["Exits each room<br/>can reach: 1 or 2+"]
    G --> H["Limit from the code<br/>CTE DB-SI or IBC,<br/>sprinkler bonus"]
    F --> I["PASS or FAIL per room<br/>longest route · report · CSV"]
    H --> I
    classDef grid fill:#e3f1e6,stroke:#0a8a43,color:#0f2e1f
    classDef exact fill:#ece9fb,stroke:#4a32b8,color:#1b1446
    classDef code fill:#fdeee4,stroke:#e8771e,color:#3d1a09
    class B,C,D grid
    class E,F exact
    class G,H code
```

Green is the fast grid, violet the exact corner graph, orange the code rules. The same colours are used in the images below.

1. Inputs come from the Rhino layers `EM_Floor`, `EM_Walls` (doors are gaps), `EM_Exits` and, optionally, `EM_Rooms`, plus the cell size and the code settings `Code`, `Use`, `Sprinklered` and `LimitOverride`.
2. The floor is sampled with a square grid. Each cell links to its 8 neighbours unless a wall crosses the link, and one Dijkstra run from all exits at once gives every cell its walking distance. That drives the colours.
3. For exact numbers a visibility graph links the exits and points set just off every wall corner and free wall end, whenever nothing blocks the straight line between them. Routes bend only at corners.
4. A flood fill from each exit counts how many exits each room can reach, which picks the limit for one exit or for two or more.
5. Room corners and the farthest grid cells of each room are measured on the exact graph and compared with the room's limit.
6. Out come the coloured mesh, the longest escape route as a polyline, a pass flag, a text report and the CSV.

## Two methods, one verdict

![The east half of the demo office. The corner points of the walls pop in. A violet route steps through the grid in eight directions and measures 30.6 m. Then the exact route draws in, straight from the room corner to the door corner and on to the east exit: 29.1 m](docs/images/two_methods.svg)

On a grid a walk can only step in 8 directions, so long diagonals zigzag and come out longer than they are. For the longest walk of the demo office the grid says 30.6 m and the exact route says 29.1 m. That does not matter for the colours, but a room at 24.5 m against a 25 m limit needs the right number. So every PASS or FAIL, and the route drawn in Rhino, come from the exact graph. The [benchmarks](#benchmarks) measure the gap on every room.

## The limit depends on the exits a room can reach

| Code | Use | 1 exit | 2+ exits | With sprinklers |
|---|---|---|---|---|
| CTE DB-SI | general, office | 25 m | 50 m | +25% (31.25 / 62.5 m) |
| CTE DB-SI | residential (sleeping), school | 25 m | 35 m | +25% |
| CTE DB-SI | parking | 35 m | 50 m | +25% |
| IBC | business (B) | 75 ft / 22.9 m | 200 ft / 61.0 m | 100 ft / 300 ft (30.5 / 91.4 m) |
| IBC | assembly, educational, mercantile | 75 ft | 200 ft | 75 ft / 250 ft |

Full table and aliases in [docs/SETUP.md](docs/SETUP.md). **These values are indicative, for design studies only.** They are simplified from the sources below, ignore many conditions (occupant load, special uses, local amendments) and must be checked against the code text that applies to your project.

What the same demo office gets under each rule, straight from the engine (`docs/images/benchmarks.json`):

| Rule | Exits | Limit | Rooms that fail | Longest route |
|---|---|---|---|---|
| CTE, office | both | 50 m | none | 29.1 m |
| CTE, office | west only | 25 m | S16, N16, S24, N24, S32, N32 | 45.5 m |
| CTE, office, sprinklers | west only | 31.25 m | S24, N24, S32, N32 | 45.5 m |
| IBC, business | both | 61.0 m | none | 29.1 m |
| IBC, business | west only | 22.9 m | S16, N16, S24, N24, S32, N32 | 45.5 m |
| IBC, business, sprinklers | west only | 30.5 m | S24, N24, S32, N32 | 45.5 m |

Sprinklers save the two middle rooms: their longest walks, 28.6 and 29.5 m, fit under 31.25 m but not under 25 m.

Sources (checked December 2026):

- CTE DB-SI, Section SI 3, Tabla 3.1 (single exit 25 m, more than one exit 50 m, 35 m where people sleep and in infant and primary schools, +25% with automatic extinguishing): [normatia.com, CTE DB-SI SI 3](https://normatia.com/es/normativa/cte-db-si/2025/seccion-si-3-evacuacion-de-ocupantes), [summary of evacuation distances](https://normatia.com/es/blog/distancia-maxima-recorridos-evacuacion-cte-db-si/);
- IBC Table 1017.2, exit access travel distance (B: 200 ft, 300 ft sprinklered; A, E, M, R, F-1: 200 ft, 250 ft sprinklered), as adopted in [Washington WAC 51-54A-1017](https://lawfilesext.leg.wa.gov/Law/WACArchive/2024/htm/WAC%20%2051%20-%2054A%20CHAPTER/WAC%20%2051%20-%2054A-1017.htm);
- IBC Table 1006.2.1, common path of egress travel for spaces with one exit (B: 75 ft for an occupant load over 30, 100 ft sprinklered), as adopted in [Washington WAC 51-50-1006](https://lawfilesext.leg.wa.gov/Law/WACArchive/2024/pdf/WAC%20%2051%20-%2050%20%20CHAPTER/WAC%20%2051%20-%2050%20-1006.pdf);

## Tested on a real building

![Floor OG1 of the TU Wien escape route test model. Walking distance bands of one metre spread from the stair through the corridor into every flat, green near the stair and yellow towards the balconies. The longest exact route, 19.4 m from a balcony corner to the stair, draws in. All 18 rooms pass the 25 m limit](docs/images/tuwien.svg)

To see if it holds beyond a toy plan we took one floor of a real apartment block in Vienna from a public research model made for escape route analysis ([details](examples/tuwien_og1/)). We cut it at 0.5 m, converted it to plan curves and set the exit at the door to the protected stair.

- 18 rooms, all PASS against the 25 m single exit limit of CTE residential;
- longest exact route 19.4 m, from a balcony corner to the stair;
- 4,553 cells and 296 corners, 1.5 s per update in Grasshopper;
- with windows and balcony railings also cut as walls, 674 corners and 12.8 s per update, same verdict;

The test found a real bug. Real walls are thick, drawn as two lines. On the Vienna floor, routes leaked through the middle of those walls, and the cells inside them could fail a room for nothing. Now the inside of a thick wall gets no route and is ignored as a thin pocket, while a room closed on all sides still fails. Both cases are covered by tests (`test_thick_wall_pocket_is_ignored`, `test_closed_room_still_fails`).

## Benchmarks

Every number here comes from [`docs/images/make_media.py`](docs/images/make_media.py), which runs the same engine as the Grasshopper component outside Rhino and writes [`benchmarks.json`](docs/images/benchmarks.json).

### How far off is each way of measuring?

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/accuracy-dark.svg">
  <img alt="Two rows of dots, one per room, 38 rooms. Straight line to the nearest exit: every dot left of zero, from minus 11.1 m to minus 0.1 m, so it always says a room is closer than it is. Grid in eight directions: every dot just right of zero, from plus 0.2 m to plus 1.6 m, so it always errs on the safe side" src="docs/images/accuracy.svg">
</picture>

We measured the longest walk of 38 rooms (the demo office with two exits and with one, and the Vienna floor) three ways against the exact route:

| Method | Longest walk per room vs exact | Which side |
|---|---|---|
| straight line to the nearest exit | median −2.3 m, worst −11.1 m | always short, so a room can look safe when it is not |
| grid, 8 directions | median +1.1 m (+5.6%), worst +1.6 m (+8.7%) | always long, the safe side |
| exact corner graph | reference | what EgressMap uses for every verdict |

The worst straight line is a bathroom in Vienna: 6.1 m from the stair as the crow flies, 17.2 m on foot. Over every walkable cell at least 5 m from an exit (9,740 cells) the grid is +5.5% long at the median and within +11.1% for 95% of them.

### Where the time of one update goes

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/speed-dark.svg">
  <img alt="Stacked bars for the demo office and the Vienna floor at three cell sizes each: grid, corner graph and room checks. The demo office takes 0.02 to 0.16 s, the Vienna floor 0.72 to 0.86 s, most of it in the corner graph" src="docs/images/speed.svg">
</picture>

| Plan | Cell | Cells | Corners | One update, Python 3.13 | In Grasshopper |
|---|---|---|---|---|---|
| demo office | 1.0 m | 800 | 30 | 0.02 s | |
| demo office | 0.5 m | 3,200 | 30 | 0.05 s | about 1 s |
| demo office | 0.25 m | 12,800 | 30 | 0.16 s | |
| Vienna floor | 0.5 m | 1,138 | 296 | 0.72 s | |
| Vienna floor | 0.25 m | 4,553 | 296 | 0.76 s | 1.5 s |
| Vienna floor, windows and railings | 0.25 m | 4,553 | 674 | | 12.8 s |

Python 3.13 outside Rhino on one core of an Intel Xeon at 2.3 GHz, median of 3 runs. The Grasshopper times were measured by the team in Rhino 8. The corner graph does not depend on the cell size, so a finer map costs little; plans with many short wall pieces cost more, which is why the input should stay simple for live work.

### Tests

21 tests cover the distance engine without Rhino: detours around walls, closed rooms, exits on a wall line, the nearest of two exits, the exits each cell can reach, the CTE and IBC limits with sprinklers, the demo plan with one and two exits, and the thick wall pockets found on the Vienna floor.

```
python3 tests/test_core.py
```

## Running it

You need Rhino 8 with Grasshopper. Nothing else: the component is plain Python 3.

The quickest way, with the ready-made files:

1. Open [`examples/egressmap_demo.3dm`](examples/egressmap_demo.3dm) in Rhino 8.
2. Run `Grasshopper` and open [`grasshopper/egressmap_demo.gh`](grasshopper/egressmap_demo.gh). The map appears straight away.
3. Disconnect the `Exit E` wire to see six rooms fail, or toggle `Sprinklered`.
4. Set `CsvPath` to a folder on your computer to get the room table.

For the Vienna floor open [`examples/tuwien_og1/tuwien_og1.3dm`](examples/tuwien_og1/tuwien_og1.3dm) with [`tuwien_og1.gh`](examples/tuwien_og1/tuwien_og1.gh).

With your own plan:

1. Draw it on the `EM_Floor`, `EM_Walls` (leave a gap where a door is) and `EM_Exits` layers, rooms optionally on `EM_Rooms`. Or run [`examples/make_demo_plan.py`](examples/make_demo_plan.py) to draw the demo office.
2. Paste [`grasshopper/egressmap.py`](grasshopper/egressmap.py) into a Grasshopper Python 3 Script component and set its inputs and outputs as in [docs/SETUP.md](docs/SETUP.md).
3. Set the cell size, `Code` (CTE or IBC), `Use` (for example office) and `Sprinklered`.
4. Move walls or exits in Rhino and watch the map update.

**Or run it through Hops:** start `python hops/egressmap_hops.py` and point a Grasshopper
Hops component at `http://localhost:5000/egressmap`. The solve then runs in a separate
CPython process with the same inputs and outputs and the same results. Setup and the reasons in
[docs/HOPS.md](docs/HOPS.md).

From an IFC model (Revit exports one), the scripts in [`tools/`](tools/) cut one storey and turn it into a .3dm on the `EM_` layers, as we did for the Vienna floor.

To redraw the images and the benchmarks of this README: `pip install rhino3dm`, then `python docs/images/make_media.py`. The recording, `tour.gif`, is cut from our screen capture.

## Limits

- 2D, one floor: stairs and vertical routes are not modelled;
- heat map colours come from the grid and run a few percent long; room results and the longest route use exact distances, checked at room corners and the farthest grid cells;
- doors are openings in wall curves; door widths, door swing and occupant load are not checked;
- code limits are simplified and indicative, not a full compliance check; CTE's rule on the distance to the point where two alternative routes start is not checked;
- messy CAD needs cleaning first, and plans with many short wall pieces slow it down;
- from Revit there is no live link yet, only an export;

## Next steps

1. Rhino.Inside.Revit, to read walls, doors and rooms straight from the BIM model.
2. Several floors, with stairs as links between levels and the distance to the final exit.
3. Occupant load and door widths, to check exit capacity as well as distance.

## How the repository is organised

| Path | What it holds |
|---|---|
| `grasshopper/egressmap.py` | the engine and the Grasshopper Python 3 component, in one file |
| `hops/egressmap_hops.py` | the same engine as a Hops server (ghhops-server), see [docs/HOPS.md](docs/HOPS.md) |
| `grasshopper/egressmap_demo.gh` | the component wired to the demo plan |
| `examples/egressmap_demo.3dm`, `examples/make_demo_plan.py` | the 40 × 20 m demo office, ready made or drawn by a script |
| `examples/egress_report_sample.csv` | a sample room report |
| `examples/tuwien_og1/` | the Vienna floor: .3dm, .gh, source and licence |
| `tools/` | from an IFC storey to plan curves and a .3dm |
| `tests/test_core.py` | 21 tests for the engine, plain Python |
| `docs/SETUP.md`, `docs/DOCUMENTATION.md` | how to set up the component, and the tool documentation |
| `docs/screenshots/` | Rhino and Grasshopper captures |
| `docs/images/` | the images of this README and the script that draws them |

## Credits

EgressMap is a project of IAAC, Institute for Advanced Architecture of Catalonia, developed in the Master in AI for Architecture and Business Innovation 2026/27, Computational Design for AI Workflows seminar, by:<br>
Students: Jeff El Khoury, Luca Obejdeanu<br>
Faculty: Akshay Madapura

The Vienna floor is derived from [Real-World Test Model for Escape Route Analysis in IFC format](https://doi.org/10.48436/wzp90-dmf60) by Simon Fischer, Christian Schranz, Harald Urban, Daniel Pfeiffer and Lukas Flamm (TU Wien), version 2.0.0, 2024, licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We cut one storey at 0.5 m and converted it to plan curves.
