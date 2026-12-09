"""Draws the README images of EgressMap from the real engine (grasshopper/egressmap.py).

- logo.svg: a small plan, its walking distance bands and its exit;
- hero.svg: the demo office floods from both exits, then loses the east exit;
- two_methods.svg: the grid route and the exact route of the longest walk;
- tuwien.svg: a real floor in Vienna floods from its stair;
- accuracy.svg and accuracy-dark.svg: straight line and grid against the exact walk;
- speed.svg and speed-dark.svg: where the time of one update goes;
- benchmarks.json: every number the charts and the README use.
Run from this folder: python make_media.py (the Vienna floor needs: pip install rhino3dm).
Without motion (prefers-reduced-motion) each drawing shows its finished state.
"""
import html
import json
import math
import platform
import statistics
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT / "grasshopper"))
import egressmap as em  # noqa: E402

INF = em.INF
SANS = "'Helvetica Neue', Helvetica, Arial, sans-serif"
INK, INK2, MUTED, RULE = "#15191A", "#3E4A44", "#66736B", "#C9D3CC"
GROUND, SHEET = "#F2F4EF", "#FFFFFF"
EXIT, FAIL, VIOLET, ORANGE = "#0A8A43", "#C80028", "#4A32B8", "#E8771E"
LOOP = 16  # seconds
EASE, GLIDE = "cubic-bezier(.16,1,.3,1)", "cubic-bezier(.65,0,.35,1)"


def esc(s):
    return html.escape(str(s), quote=True)


def rgb(c):
    return "#%02X%02X%02X" % c


def m(v):
    """A distance as the README writes it: one decimal, metres."""
    return "%.1f m" % v


def signed(v, unit=" m"):
    """+1.1 m or −2.3 m, with a real minus sign."""
    return ("%+.1f" % v).replace("-", "−") + unit


# ---------------------------------------------------------------------------
# Plans
# ---------------------------------------------------------------------------

def demo_plan():
    """The 40 x 20 m office of examples/make_demo_plan.py and tests/test_core.py."""
    W, H = 40.0, 20.0
    walls = [((0, 0), (W, 0)), ((W, 0), (W, 9)), ((W, 10.5), (W, H)), ((W, H), (0, H)),
             ((0, H), (0, 10.5)), ((0, 9), (0, 0))]
    for y in (8.0, 11.0):
        x = 0.0
        while x < W:
            walls += [((x, y), (x + 3.5, y)), ((x + 4.5, y), (x + 8, y))]
            x += 8
    for x in range(8, 40, 8):
        walls += [((x, 0), (x, 8)), ((x, 11), (x, H))]
    rooms = []
    for x in range(0, 40, 8):
        rooms.append(("S%d" % x, [(x, 0), (x + 8, 0), (x + 8, 8), (x, 8)]))
        rooms.append(("N%d" % x, [(x, 11), (x + 8, 11), (x + 8, 20), (x, 20)]))
    return [(0, 0), (W, 0), (W, H), (0, H)], walls, [(0, 9.75), (W, 9.75)], rooms


def tuwien_plan():
    """Floor OG1 of the TU Wien test model, from examples/tuwien_og1/tuwien_og1.3dm."""
    import rhino3dm
    doc = rhino3dm.File3dm.Read(str(ROOT / "examples/tuwien_og1/tuwien_og1.3dm"))
    layer = {i: lay.FullPath for i, lay in enumerate(doc.Layers)}
    floor, walls, exits, rooms = None, [], [], []

    def points(g):
        if type(g).__name__ == "LineCurve":
            return [(g.PointAtStart.X, g.PointAtStart.Y), (g.PointAtEnd.X, g.PointAtEnd.Y)]
        return [(g.Point(i).X, g.Point(i).Y) for i in range(g.PointCount)]

    def closed(p):
        return p[:-1] if p[0] == p[-1] else p

    for o in doc.Objects:
        name, g = layer[o.Attributes.LayerIndex], o.Geometry
        if name == "EM_Exits":
            exits.append((g.Location.X, g.Location.Y))
        elif name == "EM_Floor":
            floor = closed(points(g))
        elif name == "EM_Walls":
            p = points(g)
            walls += list(zip(p[:-1], p[1:]))
        elif name == "EM_Rooms":
            rooms.append((o.Attributes.Name, closed(points(g))))
    return floor, walls, exits, rooms


# ---------------------------------------------------------------------------
# Drawing with CSS keyframes, in the manner of RightFit's make_diagrams.py
# ---------------------------------------------------------------------------

class Drawing:
    def __init__(self, width, height, ground=GROUND):
        self.w, self.h, self.ground = width, height, ground
        self.css, self.body = [], []

    def anim(self, name, frames, ease=EASE):
        self.css.append(f".{name}{{animation:{name} {LOOP}s {ease} infinite}}@keyframes {name}{{{frames}}}")
        return name

    def show(self, name, t_in, t_out=93.0, fade=1.5):
        """Hidden until t_in % of the loop, shown fade % later, gone again after t_out %."""
        t_in, t_out = round(t_in, 2), round(t_out, 2)
        return self.anim(name, f"0%,{t_in}%{{opacity:0}}{round(t_in + fade, 2)}%,{t_out}%{{opacity:1}}"
                               f"{round(min(t_out + fade, 100), 2)}%,100%{{opacity:0}}")

    def draw_in(self, name, start, end, t_out=93.0):
        """A path with pathLength='1' and stroke-dasharray='1', drawn from start to end % of the loop."""
        return self.anim(name, f"0%,{start}%{{stroke-dashoffset:1;opacity:0}}{start + 0.4}%{{opacity:1}}"
                               f"{end}%,{t_out}%{{stroke-dashoffset:0;opacity:1}}"
                               f"{min(t_out + 2, 100)}%,100%{{stroke-dashoffset:0;opacity:0}}", GLIDE)

    def add(self, *parts):
        self.body.extend(parts)

    def save(self, name, title, desc):
        svg = (f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 {self.w} {self.h}' width='{self.w}' "
               f"height='{self.h}' role='img' aria-labelledby='t d' font-family=\"{SANS}\">\n"
               f"<title id='t'>{esc(title)}</title><desc id='d'>{esc(desc)}</desc>\n"
               f"<style>{''.join(self.css)}"
               f"@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>\n"
               f"<rect width='{self.w}' height='{self.h}' rx='14' fill='{self.ground}'/>\n"
               + "\n".join(self.body) + "\n</svg>\n")
        (HERE / name).write_text(svg, encoding="utf-8")
        print("%-20s %7d bytes" % (name, len(svg)))


class View:
    """Model metres to picture pixels, y up in the model and down on the page."""

    def __init__(self, x0, y0, x1, y1, left, top, scale):
        self.x0, self.y1, self.left, self.top, self.s = x0, y1, left, top, scale
        self.width, self.height = (x1 - x0) * scale, (y1 - y0) * scale

    def X(self, x):
        return self.left + (x - self.x0) * self.s

    def Y(self, y):
        return self.top + (self.y1 - y) * self.s

    def pt(self, p):
        return "%.1f %.1f" % (self.X(p[0]), self.Y(p[1]))

    def poly(self, pts, closed=True):
        return "M" + " L".join(self.pt(p) for p in pts) + (" Z" if closed else "")


def band_paths(res, view, band_m):
    """One path per distance band, made of the horizontal runs of grid cells in it."""
    h = res.cell_size
    rows = {}
    for k, (i, j, cx, cy) in enumerate(res.cells):
        if res.distance[k] == INF or res.sliver[k]:
            continue
        rows.setdefault(j, []).append((i, int(res.distance[k] // band_m), cx, cy))
    paths = {}
    for cells in rows.values():
        cells.sort()
        run = [cells[0]]
        for c in cells[1:] + [None]:
            if c is not None and c[1] == run[-1][1] and c[0] == run[-1][0] + 1:
                run.append(c)
                continue
            a, b = run[0], run[-1]
            x, y = view.X(a[2] - h / 2), view.Y(a[3] + h / 2)
            w, hh = (b[2] - a[2] + h) * view.s, h * view.s
            paths.setdefault(a[1], []).append("M%.1f %.1fh%.1fv%.1fh%.1fz" % (x, y, w, hh, -w))
            run = [c]
    return {b: "".join(p) for b, p in paths.items()}


def flood(d, res, view, band_m, limit, t0, t1, t_out, tag, static):
    """The distance bands appearing one after another, from the exits outwards."""
    paths = band_paths(res, view, band_m)
    nb = max(paths) + 1
    out = ["<g shape-rendering='crispEdges'>"]
    hidden = "" if static == 1 else " opacity='0'"
    for b in sorted(paths):
        mid = (b + 0.5) * band_m
        cls = d.show(f"{tag}{b}", t0 + (t1 - t0) * b / nb, t_out, fade=1.2)
        out.append(f"<path class='{cls}' d='{paths[b]}' fill='{rgb(em.distance_colour(mid, limit))}'{hidden}/>")
    out.append("</g>")
    d.add(*out)
    return nb


def walls_svg(walls, view, width=4.0, colour=INK):
    d = "".join("M%sL%s" % (view.pt(a), view.pt(b)) for a, b in walls)
    return f"<path d='{d}' stroke='{colour}' stroke-width='{width}' stroke-linecap='square' fill='none'/>"


def exit_marker(view, p, label=True):
    x, y = view.X(p[0]), view.Y(p[1])
    s = [f"<circle cx='{x:.1f}' cy='{y:.1f}' r='11' fill='{EXIT}' stroke='#fff' stroke-width='3'/>",
         f"<path d='M{x - 5:.1f} {y:.1f}h9m-4 -4l4 4l-4 4' stroke='#fff' stroke-width='2.2' fill='none' "
         f"stroke-linecap='round' stroke-linejoin='round' transform='rotate({180 if p[0] < view.x0 + 1 else 0} {x:.1f} {y:.1f})'/>"]
    if label:
        s.append(pill(x, y - 30, "EXIT", EXIT, "#fff", 12))
    return "".join(s)


def pill(x, y, text, fill, colour, size=13, weight=700, anchor="middle"):
    w = 0.62 * size * len(text) + 14
    x0 = x - w / 2 if anchor == "middle" else x
    return (f"<rect x='{x0:.1f}' y='{y - size * 0.8 - 5:.1f}' width='{w:.1f}' height='{size * 1.3 + 6:.1f}' "
            f"rx='{(size * 1.3 + 6) / 2:.1f}' fill='{fill}'/>"
            f"<text x='{x0 + w / 2:.1f}' y='{y + 0.5:.1f}' font-size='{size}' font-weight='{weight}' fill='{colour}' "
            f"text-anchor='middle' letter-spacing='0.6'>{esc(text)}</text>")


def route(d, view, pts, name, start, end, t_out, static=1):
    """The exact longest route: a white halo and an ink line, drawn in."""
    path = view.poly(pts, closed=False)
    op = "" if static == 1 else " opacity='0'"
    halo = d.draw_in(name + "h", start, end, t_out)
    line = d.draw_in(name, start, end, t_out)
    x, y = view.X(pts[0][0]), view.Y(pts[0][1])
    dot = d.show(name + "d", start, t_out)
    return (f"<g><path class='{halo}' pathLength='1' stroke-dasharray='1' d='{path}' stroke='#fff' "
            f"stroke-width='9' stroke-linejoin='round' stroke-linecap='round' fill='none'{op or chr(32) + 'opacity=' + chr(39) + '.9' + chr(39)}/>"
            f"<path class='{line}' pathLength='1' stroke-dasharray='1' d='{path}' stroke='{INK}' stroke-width='3.6' "
            f"stroke-linejoin='round' stroke-linecap='round' fill='none'{op}/>"
            f"<circle class='{dot}' cx='{x:.1f}' cy='{y:.1f}' r='6.5' fill='{INK}' stroke='#fff' stroke-width='2.5'{op}/></g>")


def label(x, y, text, size=13, colour=MUTED, weight=700, spacing=1.6, anchor="start", extra=""):
    return (f"<text x='{x}' y='{y}' font-size='{size}' font-weight='{weight}' fill='{colour}' "
            f"letter-spacing='{spacing}' text-anchor='{anchor}'{extra}>{esc(text)}</text>")


def legend(d, x, y, limit_text):
    stops = "".join(f"<stop offset='{t}' stop-color='{rgb(em.distance_colour(t * 10, 10))}'/>" for t in (0, .25, .5, .75, 1))
    d.add(f"<defs><linearGradient id='ramp' x1='0' x2='1'>{stops}</linearGradient></defs>",
          f"<rect x='{x}' y='{y}' width='180' height='14' rx='3' fill='url(#ramp)'/>",
          label(x, y + 34, "0 m", 12, INK2, 600, 0.3),
          label(x + 180, y + 34, limit_text, 12, INK2, 600, 0.3, "end"),
          f"<rect x='{x + 204}' y='{y}' width='40' height='14' rx='3' fill='{rgb(em.distance_colour(99, 10))}'/>",
          label(x + 254, y + 12, "over the limit", 13, INK2, 600, 0.3),
          f"<path d='M{x + 390} {y + 7}h46' stroke='#fff' stroke-width='9' stroke-linecap='round'/>"
          f"<path d='M{x + 390} {y + 7}h46' stroke='{INK}' stroke-width='3.6' stroke-linecap='round'/>",
          label(x + 446, y + 12, "longest route, exact", 13, INK2, 600, 0.3),
          f"<circle cx='{x + 622}' cy='{y + 7}' r='8' fill='{EXIT}' stroke='#fff' stroke-width='2'/>",
          label(x + 636, y + 12, "exit", 13, INK2, 600, 0.3))


# ---------------------------------------------------------------------------
# Logo
# ---------------------------------------------------------------------------

def logo():
    d = Drawing(88, 88, "#15191A")
    ex = (12, 44)
    rings = "".join(f"<circle cx='{ex[0]}' cy='{ex[1]}' r='{r}' fill='{rgb(em.distance_colour(t, 1))}'/>"
                    for r, t in ((96, 1.2), (74, .9), (56, .7), (40, .45), (24, .15)))
    d.add("<defs><clipPath id='plan'><rect x='12' y='16' width='64' height='56'/></clipPath></defs>",
          f"<g clip-path='url(#plan)'>{rings}</g>",
          "<path d='M12 36V16h64v56H12V52' stroke='#fff' stroke-width='4' fill='none' stroke-linecap='square'/>",
          "<path d='M44 16v22M44 50v22' stroke='#fff' stroke-width='3' fill='none'/>",
          f"<circle cx='12' cy='44' r='7' fill='{EXIT}' stroke='#fff' stroke-width='2.5'/>")
    d.save("logo.svg", "EgressMap", "A small plan in walking distance bands, green near its exit on the left and red far from it")


# ---------------------------------------------------------------------------
# Hero: the demo office, both exits, then the east exit removed
# ---------------------------------------------------------------------------

def hero(out):
    floor, walls, exits, rooms = demo_plan()
    rule = em.LimitRule("CTE", "office", False)
    A = em.analyse(floor, walls, exits, 0.5, rule, rooms)
    B = em.analyse(floor, walls, exits[:1], 0.5, rule, rooms)
    d = Drawing(1200, 610)
    v = View(0, 0, 40, 20, 70, 120, 20)
    d.add(label(70, 62, "DEMO OFFICE · 40 × 20 M · CTE DB-SI, OFFICE USE, NO SPRINKLERS · CELL 0.5 M", 13, MUTED),
          f"<path d='{v.poly(floor)}' fill='{SHEET}'/>")
    # state A, both exits: floods from 5 to 25 %, gone at 47 %
    flood(d, A[0], v, 2.5, A[1][0]["limit"], 5, 25, 46, "a", 0)
    # state B, east exit removed: floods from 50 to 70 %
    flood(d, B[0], v, 2.5, B[1][0]["limit"], 50, 70, 93, "b", 1)
    d.add(walls_svg(walls, v))
    d.add(route(d, v, A[3], "ra", 25.5, 30, 45, static=0), route(d, v, B[3], "rb", 70.5, 76, 93))
    for name, poly in rooms:
        cx = sum(p[0] for p in poly) / 4
        cy = sum(p[1] for p in poly) / 4
        d.add(pill(v.X(cx), v.Y(cy) - 6, name, "rgba(255,255,255,.86)", INK, 13, 700))
        ra = next(r for r in A[1] if r["room"] == name)
        rb = next(r for r in B[1] if r["room"] == name)
        ok_b = rb["status"] == "PASS"
        d.add(f"<g class='{d.show('pa' + name, 27, 46)}' opacity='0'>"
              + pill(v.X(cx), v.Y(cy) + 24, "PASS " + m(ra["max_distance"]), EXIT, "#fff", 12) + "</g>",
              f"<g class='{d.show('pb' + name, 72 + (0 if ok_b else 2), 93)}'>"
              + pill(v.X(cx), v.Y(cy) + 24, ("PASS " if ok_b else "FAIL ") + m(rb["max_distance"]),
                     EXIT if ok_b else "#fff", "#fff" if ok_b else FAIL, 12) + "</g>")
    # exits: the west one stays, the east one goes at 46 %
    west, east = exits
    d.add(f"<g class='{d.show('xw', 3, 93)}'>{exit_marker(v, west)}</g>")
    east_frames = "0%,3%{opacity:0}4.5%,46%{opacity:1}48%,93%{opacity:.22}95%,100%{opacity:0}"
    d.add(f"<g class='{d.anim('xe', east_frames)}' opacity='.22'>{exit_marker(v, east)}</g>")
    xe, ye = v.X(east[0]), v.Y(east[1])
    d.add(f"<path class='{d.show('xx', 46.5, 93)}' d='M{xe - 15:.1f} {ye - 15:.1f}l30 30m0 -30l-30 30' "
          f"stroke='{FAIL}' stroke-width='5' stroke-linecap='round'/>")
    # the panel on the right
    px = 920
    d.add(label(px, 132, "SCENARIO"), label(px, 262, "LONGEST ROUTE, EXACT"), label(px, 380, "ROOMS"))
    for tag, t_in, t_out, static, title, sub, worst, rows, colour in (
            ("A", 4, 46, 0, "Both exits", "limit 50 m · 2 exits reachable", A[2], A[1], INK),
            ("B", 48, 93, 1, "East exit removed", "limit 25 m · 1 exit reachable", B[2], B[1], FAIL)):
        fails = sum(r["status"] != "PASS" for r in rows)
        verdict = "all %d rooms pass" % len(rows) if not fails else "%d of %d rooms fail" % (fails, len(rows))
        g = [f"<g class='{d.show('t' + tag, t_in, t_out)}'" + (" opacity='0'>" if not static else ">"),
             label(px, 172, title, 31, INK, 800, -0.4), label(px, 204, sub, 16, INK2, 500, 0),
             label(px, 322, m(worst), 58, colour, 800, -1.5)]
        g.append(label(px, 548, verdict, 22, EXIT if not fails else FAIL, 800, -0.2))
        g.append("</g>")
        d.add(*g)
    # the mini map of the rooms, north row on top, as on the plan
    for tag, rows, t_in, t_out, static in (("A", A[1], 27, 46, 0), ("B", B[1], 72, 93, 1)):
        g = [f"<g class='{d.show('m' + tag, t_in, t_out)}'" + (" opacity='0'>" if not static else ">")]
        for r in rows:
            col = int(r["room"][1:]) // 8
            row = 0 if r["room"][0] == "N" else 1
            x, y = px + col * 48, 398 + row * 54
            ok = r["status"] == "PASS"
            g.append(f"<rect x='{x}' y='{y}' width='42' height='46' rx='6' fill='{EXIT if ok else FAIL}'/>")
            g.append(f"<path d='{'M%d %dl6 6l12 -13' % (x + 12, y + 24) if ok else 'M%d %dl14 14m0 -14l-14 14' % (x + 14, y + 16)}' "
                     f"stroke='#fff' stroke-width='3.4' fill='none' stroke-linecap='round' stroke-linejoin='round'/>")
        g.append("</g>")
        d.add(*g)
    legend(d, 70, 556, "the limit")
    d.save("hero.svg", "EgressMap: the walk to the nearest exit, coloured, with a verdict for every room",
           "The demo office, 40 by 20 metres, fills with walking distance bands from both exits, green near an exit "
           "and yellow far away. The longest exact route, %.1f m, draws in and all ten rooms pass the 50 m limit. "
           "Then the east exit is crossed out: the floor fills again from the west exit only, the limit drops to 25 m, "
           "the six eastern rooms turn red and fail, and the longest route becomes %.1f m." % (A[2], B[2]))
    out["demo"] = {"both_exits": {"worst_exact": A[2], "worst_grid": A[0].distance[em.worst_cell(A[0])],
                                  "fails": [r["room"] for r in A[1] if r["status"] != "PASS"], "limit": 50},
                   "east_removed": {"worst_exact": B[2], "worst_grid": B[0].distance[em.worst_cell(B[0])],
                                    "fails": [r["room"] for r in B[1] if r["status"] != "PASS"], "limit": 25},
                   "cells": len(A[0].cells), "corners": len(A[0].graph.nodes) - 2}
    return A


# ---------------------------------------------------------------------------
# Two methods: the grid route against the exact route
# ---------------------------------------------------------------------------

def two_methods(A):
    floor, walls, exits, rooms = demo_plan()
    res, rows, worst, pts = A
    k = min(range(len(res.cells)), key=lambda i: math.hypot(res.cells[i][2] - pts[0][0], res.cells[i][3] - pts[0][1]))
    grid_pts = em.escape_path(res, k)
    grid_d = res.distance[k]
    d = Drawing(1200, 560)
    v = View(12, 5, 40.6, 20.4, 40, 70, 26)
    d.add("<defs><clipPath id='zoom'><rect x='40' y='70' width='%.0f' height='%.0f'/></clipPath></defs>"
          % (v.width, v.height),
          label(40, 46, "THE LONGEST WALK OF THE DEMO OFFICE, BOTH EXITS · ZOOMED ON ITS EAST HALF", 13, MUTED),
          "<g clip-path='url(#zoom)'>", f"<path d='{v.poly(floor)}' fill='{SHEET}'/>")
    # the map, quiet, under the two routes
    paths = band_paths(res, v, 2.5)
    d.add("<g shape-rendering='crispEdges' opacity='.42'>" + "".join(
        f"<path d='{p}' fill='{rgb(em.distance_colour((b + .5) * 2.5, 50))}'/>" for b, p in paths.items()) + "</g>",
          walls_svg(walls, v), exit_marker(v, exits[1], label=False), "</g>")
    # the corner nodes of the visibility graph pop in first
    nodes = res.graph.nodes[len(exits):]
    g = [f"<g class='{d.show('nodes', 3, 93)}'>"]
    g += [f"<circle cx='{v.X(x):.1f}' cy='{v.Y(y):.1f}' r='4.2' fill='{INK}'/>"
          for x, y in nodes if 12 <= x <= 40.6 and 5 <= y <= 20.4]
    d.add(*g, "</g>")
    # the grid route in violet, stepping in 8 directions
    gp = v.poly(grid_pts, closed=False)
    d.add(f"<path class='{d.draw_in('grid', 12, 40)}' pathLength='1' stroke-dasharray='1' d='{gp}' stroke='{VIOLET}' "
          f"stroke-width='4' stroke-linejoin='round' fill='none'/>")
    d.add(route(d, v, pts, "ex", 44, 62, 93))
    bend = pts[1]
    d.add(f"<circle class='{d.show('bend', 62, 93)}' cx='{v.X(bend[0]):.1f}' cy='{v.Y(bend[1]):.1f}' r='15' "
          f"fill='none' stroke='{INK}' stroke-width='2.5'/>",
          f"<g class='{d.show('bendl', 63, 93)}'>" + pill(v.X(bend[0]) - 4, v.Y(bend[1]) + 40,
                                                          "bends at the door corner", INK, "#fff", 12) + "</g>")
    px = 820
    d.add(label(px, 112, "GRID, 8 DIRECTIONS"),
          f"<g class='{d.show('gv', 38, 93)}'>" + label(px, 166, m(grid_d), 52, VIOLET, 800, -1.4) + "</g>",
          label(px, 194, "fast, colours the whole floor", 15, INK2, 500, 0),
          label(px, 262, "EXACT, CORNER TO CORNER"),
          f"<g class='{d.show('ev', 60, 93)}'>" + label(px, 316, m(worst), 52, INK, 800, -1.4) + "</g>",
          label(px, 344, "decides every pass or fail", 15, INK2, 500, 0),
          f"<g class='{d.show('diff', 66, 93)}'>"
          + label(px, 412, "the grid walks %.1f m more, +%.0f %%" % (grid_d - worst, (grid_d / worst - 1) * 100),
                  18, INK, 700, -0.2)
          + label(px, 440, "steps in 8 directions zigzag on long", 15, INK2, 500, 0)
          + label(px, 462, "diagonals, so the grid is always a", 15, INK2, 500, 0)
          + label(px, 484, "little long; a verdict near the limit", 15, INK2, 500, 0)
          + label(px, 506, "needs the exact number", 15, INK2, 500, 0) + "</g>")
    d.save("two_methods.svg", "Two methods: the grid paints the map, the corner graph gives the verdict",
           "The east half of the demo office. The corner points of the walls pop in. A violet route steps through "
           "the grid in eight directions and measures %.1f m. Then the exact route draws in, straight from the room "
           "corner to the door corner and on to the east exit: %.1f m." % (grid_d, worst))


# ---------------------------------------------------------------------------
# A real floor: Vienna, TU Wien test model
# ---------------------------------------------------------------------------

def tuwien(out):
    floor, walls, exits, rooms = tuwien_plan()
    rule = em.LimitRule("CTE", "residential", False)
    t = time.perf_counter()
    res, rows, worst, pts = em.analyse(floor, walls, exits, 0.25, rule, rooms)
    took = time.perf_counter() - t
    xs, ys = [p[0] for p in floor], [p[1] for p in floor]
    pad = 1.0
    w, h = max(xs) - min(xs) + 2 * pad, max(ys) - min(ys) + 2 * pad
    s = min(700 / w, 560 / h)
    d = Drawing(1200, 660)
    v = View(min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad, 40 + (700 - w * s) / 2, 76, s)
    d.add(label(40, 50, "FLOOR OG1 OF AN APARTMENT BLOCK IN VIENNA · CTE DB-SI, RESIDENTIAL · CELL 0.25 M", 13, MUTED),
          f"<path d='{v.poly(floor)}' fill='{SHEET}'/>")
    flood(d, res, v, 1.0, rule.limit(1), 5, 42, 93, "w", 1)
    d.add(walls_svg(walls, v, 2.2),
          "".join(f"<path d='{v.poly(poly)}' fill='none' stroke='{INK}' stroke-opacity='.35' stroke-width='1'/>"
                  for _, poly in rooms),
          exit_marker(v, exits[0], label=False),
          route(d, v, pts, "rw", 44, 54, 93))
    xe, ye = v.X(exits[0][0]), v.Y(exits[0][1])
    d.add(pill(xe, ye - 26, "STAIR", EXIT, "#fff", 12))
    passed = sum(r["status"] == "PASS" for r in rows)
    px = 790
    nodes = len(res.graph.nodes) - len(exits)
    d.add(label(px, 112, "A REAL PLAN"),
          label(px, 150, "18 rooms, one stair", 31, INK, 800, -0.4),
          label(px, 180, "public test model for escape routes", 16, INK2, 500, 0),
          label(px, 246, "LONGEST ROUTE, EXACT"),
          f"<g class='{d.show('tv', 52, 93)}'>" + label(px, 302, m(worst), 58, INK, 800, -1.5)
          + label(px, 332, "balcony corner to the stair · limit 25 m", 16, INK2, 500, 0) + "</g>",
          label(px, 398, "ROOMS"),
          f"<g class='{d.show('tp', 56, 93)}'>" + label(px, 436, "%d of %d pass" % (passed, len(rows)), 31, EXIT, 800, -0.4)
          + "</g>",
          label(px, 500, "ONE UPDATE"),
          label(px, 532, "{:,} cells · {} corners".format(len(res.cells), nodes), 16, INK2, 600, 0),
          label(px, 556, "%.1f s in Python, 1.5 s in Grasshopper" % took, 16, INK2, 600, 0),
          label(40, 640, "Plan derived from Real-World Test Model for Escape Route Analysis in IFC format, "
                         "TU Wien, v2.0.0 (2024), CC BY 4.0, cut at 0.5 m", 12, MUTED, 500, 0.2))
    d.save("tuwien.svg", "A real floor: walking distances from the stair of an apartment block in Vienna",
           "Floor OG1 of the TU Wien escape route test model. Walking distance bands of one metre spread from the "
           "stair through the corridor into every flat, green near the stair and yellow towards the balconies. "
           "The longest exact route, %.1f m from a balcony corner to the stair, draws in. All %d rooms pass the "
           "25 m limit." % (worst, len(rows)))
    out["tuwien"] = {"worst_exact": worst, "rooms": len(rows), "passed": passed, "cells": len(res.cells),
                     "corners": nodes, "python_s": round(took, 2)}


# ---------------------------------------------------------------------------
# Benchmarks
# ---------------------------------------------------------------------------

def straight(q, exits):
    return min(math.hypot(q[0] - e[0], q[1] - e[1]) for e in exits)


def accuracy_data():
    cases = []
    floor, walls, exits, rooms = demo_plan()
    office = em.LimitRule("CTE", "office", False)
    cases.append(("Demo office, both exits", floor, walls, exits, rooms, 0.5, office))
    cases.append(("Demo office, east exit removed", floor, walls, exits[:1], rooms, 0.5, office))
    try:
        f2, w2, e2, r2 = tuwien_plan()
        cases.append(("Vienna floor OG1", f2, w2, e2, r2, 0.25, em.LimitRule("CTE", "residential", False)))
    except ImportError:
        print("rhino3dm missing: the Vienna floor is left out of the benchmark")
    rooms_out, cells_out = [], []
    for name, F, W, E, R, cell, rule in cases:
        res, rows, _, _ = em.analyse(F, W, E, cell, rule, R)
        for r, (rn, poly) in zip(rows, R):
            keys = [k for k, c in enumerate(res.cells)
                    if em.point_in_polygon(c[2], c[3], poly) and res.distance[k] != INF]
            rooms_out.append({"plan": name, "room": rn, "exact": r["max_distance"],
                              "grid": max(res.distance[k] for k in keys),
                              "line": max(straight(res.cells[k][2:], E) for k in keys)})
        for k, c in enumerate(res.cells):
            if res.distance[k] == INF or res.sliver[k]:
                continue
            exact, _ = res.graph.query(c[2:])
            if exact != INF and exact >= 5:
                cells_out.append((res.distance[k] / exact - 1, straight(c[2:], E) / exact - 1))
    return rooms_out, cells_out


def chart_colours(dark):
    if dark:
        return dict(ground="#0D1117", ink="#E6EDF3", ink2="#B4BEC8", muted="#8B949E", rule="#30363D",
                    line=ORANGE, grid="#8C7CF0", good="#3FB950")
    return dict(ground="#FFFFFF", ink=INK, ink2=INK2, muted=MUTED, rule=RULE, line=ORANGE, grid=VIOLET, good=EXIT)


def accuracy_chart(rooms, cells, dark):
    c = chart_colours(dark)
    d = Drawing(1200, 470, c["ground"])
    x0, x1, lo, hi = 300, 1150, -12.0, 2.0

    def X(e):
        return x0 + (e - lo) / (hi - lo) * (x1 - x0)

    d.add(label(40, 52, "How far off is each way of measuring?", 26, c["ink"], 800, -0.4),
          label(40, 80, "The longest walk in each room, %d in all (the demo office with two exits and with one, and the "
                        "Vienna floor), against the exact route" % len(rooms),
                15, c["ink2"], 500, 0))
    for e in range(-12, 3, 2):
        d.add(f"<path d='M{X(e):.1f} 110V372' stroke='{c['rule']}' stroke-width='1'/>",
              label(X(e), 394, ("%+d m" % e).replace("-", "−") if e else "0", 13, c["muted"], 600, 0, "middle"))
    d.add(f"<path d='M{X(0):.1f} 104V376' stroke='{c['ink']}' stroke-width='2.4'/>",
          label(X(0) + 8, 122, "exact route", 13, c["ink"], 700, 0.2))
    line_err = [r["line"] - r["exact"] for r in rooms]
    grid_err = [r["grid"] - r["exact"] for r in rooms]
    worst = min(rooms, key=lambda r: r["line"] - r["exact"])
    for (name, sub, errs, colour, y, note) in (
            ("Straight line", "to the nearest exit", line_err, c["line"], 190,
             "always short · median %s · worst %s, a room in %s" % (signed(statistics.median(line_err)), signed(min(line_err)),
                                                                     "Vienna" if "Vienna" in worst["plan"] else "the demo")),
            ("Grid", "8 directions", grid_err, c["grid"], 300,
             "always long · median %s · worst %s" % (signed(statistics.median(grid_err)), signed(max(grid_err))))):
        d.add(label(40, y - 4, name, 20, c["ink"], 800, -0.2), label(40, y + 20, sub, 14, c["ink2"], 500, 0))
        for i, e in enumerate(sorted(errs)):
            jitter = ((i * 37) % 11 - 5) * 3.2
            d.add(f"<circle cx='{X(e):.1f}' cy='{y + jitter:.1f}' r='6.5' fill='{colour}' fill-opacity='.78'/>")
        d.add(label(x0 if colour == c["line"] else X(0) - 14, y + 44, note, 14, c["ink2"], 600, 0,
                    "start" if colour == c["line"] else "end"))
    g_med = statistics.median(x for x, _ in cells) * 100
    g_p95 = sorted(x for x, _ in cells)[int(.95 * len(cells))] * 100
    l_med = statistics.median(y for _, y in cells) * 100
    d.add(label(40, 432, "Every walkable cell 5 m or more from an exit, %s cells: the grid is %s long at the median and within %s "
                         "for 95 %% of them; the straight line is %s at the median." % (
                             "{:,}".format(len(cells)), signed(g_med, " %"), signed(g_p95, " %"), signed(l_med, " %")),
                13, c["muted"], 500, 0),
          label(40, 452, "EgressMap colours the map from the grid and takes every pass or fail from the exact route.",
                13, c["muted"], 500, 0))
    d.save("accuracy-dark.svg" if dark else "accuracy.svg",
           "How far off the straight line and the grid are from the exact walk",
           "Two rows of dots, one per room. Straight line to the nearest exit: every dot left of zero, from %+.1f m to "
           "%+.1f m, so it always says a room is closer than it is. Grid in eight directions: every dot just right of "
           "zero, from %+.1f m to %+.1f m, so it always errs on the safe side." % (min(line_err), max(line_err),
                                                                                   min(grid_err), max(grid_err)))
    return {"rooms": len(rooms), "line_median_m": statistics.median(line_err), "line_worst_m": min(line_err),
            "line_worst_room": worst["room"], "line_worst_plan": worst["plan"],
            "grid_median_m": statistics.median(grid_err), "grid_worst_m": max(grid_err),
            "grid_median_pct": statistics.median((r["grid"] / r["exact"] - 1) * 100 for r in rooms),
            "grid_worst_pct": max((r["grid"] / r["exact"] - 1) * 100 for r in rooms),
            "cells": len(cells), "cells_grid_median_pct": g_med, "cells_grid_p95_pct": g_p95,
            "cells_line_median_pct": l_med}


def speed_data():
    def timed(fn, n=3):
        ts = []
        for _ in range(n):
            t = time.perf_counter()
            out = fn()
            ts.append(time.perf_counter() - t)
        return statistics.median(ts), out

    rows = []
    floor, walls, exits, rooms = demo_plan()
    plans = [("Demo office", floor, walls, exits, rooms, em.LimitRule("CTE", "office"), (1.0, 0.5, 0.25))]
    try:
        f2, w2, e2, r2 = tuwien_plan()
        plans.append(("Vienna floor", f2, w2, e2, r2, em.LimitRule("CTE", "residential"), (0.5, 0.25, 0.2)))
    except ImportError:
        pass
    for name, F, W, E, R, rule, sizes in plans:
        for cell in sizes:
            t_grid, res = timed(lambda: em.solve(F, W, E, cell))
            t_graph, vg = timed(lambda: em.VisibilityGraph(F, W, E, offset=min(0.1, cell * 0.25)))
            t_all, _ = timed(lambda: em.analyse(F, W, E, cell, rule, R))
            rows.append({"plan": name, "cell": cell, "cells": len(res.cells), "corners": len(vg.nodes) - len(E),
                         "grid_s": t_grid, "graph_s": t_graph, "checks_s": max(0.0, t_all - t_grid - t_graph),
                         "total_s": t_all})
    return rows


def speed_chart(rows, dark):
    c = chart_colours(dark)
    d = Drawing(1200, 120 + 62 * len(rows) + 80, c["ground"])
    x0, x1 = 330, 1080
    top = max(r["total_s"] for r in rows)
    scale = (x1 - x0) / (math.ceil(top * 10) / 10)
    d.add(label(40, 52, "Where the time of one update goes", 26, c["ink"], 800, -0.4),
          label(40, 80, "Python %s outside Rhino, %s, median of 3 runs" % (platform.python_version(), cpu_name()),
                15, c["ink2"], 500, 0))
    parts = (("grid", "grid_s", c["good"]), ("corner graph", "graph_s", c["grid"]), ("room checks", "checks_s", c["line"]))
    for i, (txt, _, col) in enumerate(parts):
        d.add(f"<rect x='{x0 + i * 170}' y='100' width='16' height='16' rx='3' fill='{col}'/>",
              label(x0 + 24 + i * 170, 113, txt, 14, c["ink2"], 600, 0))
    for i, r in enumerate(rows):
        y = 150 + i * 62
        d.add(label(40, y + 14, "%s · cell %.2g m" % (r["plan"], r["cell"]), 16, c["ink"], 700, -0.1),
              label(40, y + 34, "{:,} cells · {} corners".format(r["cells"], r["corners"]), 13, c["muted"], 500, 0))
        x = x0
        for _, key, col in parts:
            w = r[key] * scale
            d.add(f"<rect x='{x:.1f}' y='{y}' width='{max(w, 1):.1f}' height='30' fill='{col}'/>")
            x += w
        d.add(label(x + 10, y + 21, "%.2f s" % r["total_s"], 15, c["ink"], 700, 0))
    d.add(label(40, d.h - 28, "The corner graph does not depend on the cell size, so a finer map costs little; "
                              "plans with many short wall pieces cost more.", 13, c["muted"], 500, 0))
    d.save("speed-dark.svg" if dark else "speed.svg", "Where the time of one EgressMap update goes",
           "Stacked bars for the demo office and the Vienna floor at three cell sizes each: grid, corner graph and "
           "room checks. The demo office takes %.2f to %.2f s, the Vienna floor %.2f to %.2f s, most of it in the "
           "corner graph." % (min(r["total_s"] for r in rows if r["plan"] == "Demo office"),
                              max(r["total_s"] for r in rows if r["plan"] == "Demo office"),
                              min((r["total_s"] for r in rows if r["plan"] != "Demo office"), default=0),
                              max((r["total_s"] for r in rows if r["plan"] != "Demo office"), default=0)))


def cpu_name():
    try:
        for line in open("/proc/cpuinfo"):
            if line.startswith("model name"):
                return line.split(":", 1)[1].split("@")[0].replace("(R)", "").replace("Processor", "").strip()
    except OSError:
        pass
    return platform.processor() or platform.machine()


def scenarios():
    floor, walls, exits, rooms = demo_plan()
    out = []
    for code, use, spr, n_exits in (("CTE", "office", False, 2), ("CTE", "office", False, 1),
                                    ("CTE", "office", True, 1), ("IBC", "business", False, 2),
                                    ("IBC", "business", False, 1), ("IBC", "business", True, 1)):
        rule = em.LimitRule(code, use, spr)
        _, rows, worst, _ = em.analyse(floor, walls, exits[:n_exits], 0.5, rule, rooms)
        out.append({"code": code, "use": use, "sprinklered": spr, "exits": n_exits, "limit": rows[0]["limit"],
                    "fails": [r["room"] for r in rows if r["status"] != "PASS"], "worst": worst})
    return out


if __name__ == "__main__":
    numbers = {}
    logo()
    A = hero(numbers)
    two_methods(A)
    try:
        tuwien(numbers)
    except ImportError:
        print("rhino3dm missing: tuwien.svg skipped")
    rooms, cells = accuracy_data()
    for dark in (False, True):
        numbers["accuracy"] = accuracy_chart(rooms, cells, dark)
    speed = speed_data()
    for dark in (False, True):
        speed_chart(speed, dark)
    numbers["speed"] = speed
    numbers["scenarios"] = scenarios()
    numbers["machine"] = "Python %s, %s" % (platform.python_version(), cpu_name())
    (HERE / "benchmarks.json").write_text(json.dumps(numbers, indent=1, default=float), encoding="utf-8")
    print("benchmarks.json written")
