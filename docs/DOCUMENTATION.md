# EgressMap documentation

## 1. Overview
_What the tool does in two or three sentences, and who it is for._

## 2. Objectives and goals
- 
- 

## 3. System architecture
_Diagram of the data flow: Rhino layers → grid heat map + corner visibility graph → exact room check → outputs._

| Stage | Grasshopper components / code | Notes |
|---|---|---|
| Input | Layer reference (Elefront or Rhino 8 Query Layer Objects) | |
| Grid | Square Grid, Point in Curve | |
| Graph | Script: neighbour links, Curve-Curve intersection with walls | |
| Distances | Script: multi-source Dijkstra on the grid | colours |
| Exact routes | Script: visibility graph through wall corners | room pass/fail, longest route |
| Evaluate | Larger Than, Gradient | |
| Output | Custom Preview, Shortest path polyline, CSV export | |

## 4. Inputs and parameters
| Name | Type | Default | Description |
|---|---|---|---|
| Floor | Curve | | Closed floor outline |
| Walls | Curves | | Walls and obstacles |
| Exits | Points | | Exit locations |
| Rooms | Curves (optional) | | Room outlines for the report |
| Grid size | Number (m) | 0.5 | Sampling cell size |
| Code | Text | CTE | Code for the limits: CTE or IBC |
| Use | Text | general | Building use, e.g. office, residential, school |
| Sprinklered | Boolean | False | Sprinklers raise the limits |
| LimitOverride | Number (m) | empty | Fixed limit that replaces the code values |

## 5. Outputs
- Heat map of travel distance
- Cells over the limit highlighted
- Longest escape path
- CSV report: room, max distance, reachable exits, limit, pass/fail

## 6. Step-by-step use
1. 
2. 
3. 

## 7. Examples
_Screenshots of 2 or 3 test plans and results._

## 8. Limits and future work
- 
- 

## 9. Video
The screen recording, sped up twice, is at the top of the [README](../README.md#in-rhino) as `docs/images/tour.gif`.
