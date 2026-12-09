# Running EgressMap through Hops

## Why Hops (the short version)

The in-canvas Script component runs EgressMap inside Grasshopper itself, so a
big plan freezes the canvas while it solves, and the code only exists inside
one .gh file. With Hops, the analysis runs in a separate Python process (a small
local web server). Grasshopper just sends the geometry to it and gets the map
back. That keeps the canvas responsive and lets Hops run the solve
asynchronously and cache results. The engine also becomes one Python file under
version control that any .gh file, or any other tool (Rhino.Compute, a web app,
a batch script), can call, and it runs on normal CPython with any pip package,
not only what Rhino's script editor ships. The same pure-Python core
(`grasshopper/egressmap.py`) is used, so the numbers are identical.

## Setup (Windows, Rhino 8)

1. Install Hops in Rhino: run `_PackageManager`, search **Hops**, install, restart Rhino.
   For Rhino 8 pick Hops **0.17.2** (Hops 9.x only supports Rhino 9). From a command line:
   `"C:\Program Files\Rhino 8\System\Yak.exe" install hops 0.17.2`
2. Install the server packages with any Python 3.9+ (Rhino 8's own Python works):

   ```
   %USERPROFILE%\.rhinocode\py39-rh8\python.exe -m pip install ghhops-server rhino3dm flask
   ```

   (ghhops-server needs Flask/Werkzeug installed even in standalone mode.)

3. Start the server from the repo folder and leave the window open:

   ```
   %USERPROFILE%\.rhinocode\py39-rh8\python.exe hops\egressmap_hops.py
   ```

   It prints `EgressMap Hops server: http://localhost:5000/egressmap`.
   Opening that URL in a browser shows the component's inputs and outputs as JSON.

4. In Grasshopper, place **Params > Util > Hops**, right-click it, choose
   **Path...** and enter `http://localhost:5000/egressmap`. The component grows
   the same inputs and outputs as the Script version.
5. Wire it exactly like the Script component (or replace the Script component
   in a copy of the demo .gh and reconnect the wires).

## Inputs and outputs

Same names as the Script component.

| Input | Type | Default when not connected |
|---|---|---|
| Floor | Curve | required |
| Walls | Curve list | required |
| Exits | Point list | required |
| Rooms | Curve list | required |
| RoomNames | Text list | required (one name per room, or one multiline Panel) |
| CellSize | Number | 0.5 |
| Code | Text | CTE |
| Use | Text | general |
| Sprinklered | Boolean | False |
| LimitOverride | Number | -1 (0 or less = use the code) |
| CsvPath | Text | `-` (no CSV). The CSV is written by the server, on the server's disk. |

Outputs: Map (coloured mesh), WorstPath, MaxDistance (-1 = no route), Pass,
Report, Distances, Points. The first Report line says the result came from the
Hops server.

## Notes

- Hops "Asynchronous" and "Cache in memory" can be switched on from the Hops
  component's right-click menu.
- Another port: set `EGRESSMAP_PORT=5001` before starting the server and use
  that port in the Hops path.
- Checked against the demo plan (`examples/egressmap_demo.3dm`, CTE office):
  3200 cells, 30 corner nodes, longest escape 29.1 m, all 10 rooms PASS,
  the same as the Script component.
- Checked in Rhino 8 + Hops 0.17.2 on the TU Wien OG1 plan: 4581 cells, longest
  escape 19.5 m, all 21 rooms PASS, every report line identical to the Script component.
