# Stress test: real apartment building, Vienna (floor OG1)

## Source and licence
Plan geometry is derived from **"Real-World Test Model for Escape Route Analysis in IFC format"**
by Simon Fischer, Christian Schranz, Harald Urban, Daniel Pfeiffer and Lukas Flamm (TU Wien),
version 2.0.0, 2024, DOI [10.48436/wzp90-dmf60](https://doi.org/10.48436/wzp90-dmf60),
licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
Changes: one storey (OG1) cut at 0.5 m above the floor and converted to plan curves; the IFC file
itself is not included here (13.5 MB, download it from the DOI link).

## Files
- `tuwien_og1.3dm`: floor, walls (with door gaps), exit and 18 rooms on the `EM_` layers, metres.
- `tuwien_og1.gh`: EgressMap wired to that file (CellSize 0.25, CTE, residential, no sprinklers).
- Rebuild from the IFC with `tools/ifc_extract_storey.py`, `tools/ifc_prepare_plan.py`, `tools/plan_to_3dm.py`.

## Set-up choices
- Exit: the door line between the protected escape corridor and the staircase
  (the spaces the model marks `FireExit = True`), so distances run to the stair.
- Rooms: all spaces except shafts and the lift. Balconies are included.

## Result (Rhino 8, 7 Dec 2026)
- 4,553 cells, 296 corner nodes; one solve takes **1.5 s** in Grasshopper.
- All 18 rooms PASS the 25 m single-exit limit; longest exact route 19.4 m (balcony corner to stair).
- With windows and balcony railings also cut as walls: 674 corner nodes and **12.8 s** per solve,
  same results. Keep the wall input simple for interactive work.
