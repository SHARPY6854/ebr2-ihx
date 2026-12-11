"""EBR-II primary system nodalization page (all parts), clickable, plus a static figure for the report and slides.

All numbers are read from the model objects (SHRT-17, t = 0 steady state). Re-run after changing a model.
Run:     python 결과/스크립트/make_node_page.py   (from the repository root)
Output:  결과/노드_전체.html             clickable overview; click a part to see its nodes in the side panel
         결과/도면/nodalization.svg, .png  static figure (all nodes) for the report and slides
         결과/노드표.csv                  every node, new numbering + legacy code name

Numbering: 100 cold pool, 200 pumps, 300 lower plenum, 400 core, 500 upper plenum, 600 Z-pipe, 700 IHX.
Cells are written <volume>-<cell>, e.g. 610-07 (Z-pipe sodium, cell 7), 710-80 (IHX primary, bottom layer).
"""
import csv
import html
import math
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

import system as S  # noqa: E402
from components.cold_pool import cold_pool as CP  # noqa: E402
from components.common import FLOW_GPM  # noqa: E402
from components.loop_momentum import loop_momentum as LM  # noqa: E402
from components.lower_plenum import lower_plenum as LP  # noqa: E402
from components.upper_plenum import upper_plenum as UP  # noqa: E402

OUT = os.path.join(ROOT, "결과")
FIG = os.path.join(OUT, "도면")
HOT, COLD, ACC, SUB, MUTE, WARN = "#dc2626", "#2563eb", "#1e3a5f", "#4b5563", "#6b7280", "#b45309"
PUMPC, IHXC, EMC, INK = "#4338ca", "#9a3412", "#7c2d12", "#111827"
FONT = 'font-family="Segoe UI, Helvetica, Arial, sans-serif"'
C = lambda T: T - 273.15  # noqa: E731
LP_Z = {"HP": (-0.030 - LP.H_HP_M, -0.030), "LP": (-0.464 - LP.H_LP_M, -0.464)}   # approximate (Fig. 5.2.3.2)
R_A, R_B = UP.D_A_M / 2, UP.D_B_M / 2
R_LP = 1.767 / 2
PARTS = [("100", "Cold pool"), ("200", "Primary pumps"), ("300", "Lower plenum"), ("400", "Core"),
         ("500", "Upper plenum"), ("600", "Z-pipe"), ("700", "IHX")]


def esc(t):
    return html.escape(str(t), quote=False)


def model_state():
    s = S.PrimarySystem("SHRT17")
    s.init_steady()
    m = s.flows(s.flow.pump_flow(0.0))
    return s, m


def pool_edges():
    return CP.StratifiedPool(600.0).z_edges


def leaks(s, m):
    g = FLOW_GPM["SHRT17"]
    st = s.state
    return [
        dict(name="Pump → plenum", where="Inlet pipe start (throttle valve)", gpm=g["pump_total"] - g["lower_plenum"],
             kg=m["pump_total"] - m["lower_plenum"], T="pool (pump outlet)", Tc=C(st["T_pool_K"]), z=CP.Z_LEAK["pump_to_plenum"]),
        dict(name="Core bypass", where="Assembly adapters (core, control, blanket)", gpm=g["lower_plenum"] - g["core_outlet"],
             kg=m["lower_plenum"] - m["core_outlet"], T="core inlet", Tc=C(st["T_core_in_K"]), z=CP.Z_LEAK["core_bypass"]),
        dict(name="Reactor cover", where="Upper plenum cover", gpm=g["core_outlet"] - g["ihx_inlet"],
             kg=m["core_outlet"] - m["ihx_inlet"], T="upper plenum B (520)", Tc=C(st["T_zpipe_in_K"]), z=CP.Z_LEAK["upper_plenum"]),
        dict(name="IHX inlet", where="IHX inlet nozzle", gpm=g["ihx_inlet"] - g["ihx_outlet"],
             kg=m["ihx_inlet"] - m["ihx_outlet"], T="Z-pipe outlet (610-18)", Tc=C(st["T_zpipe_out_K"]), z=CP.Z_LEAK["ihx_inlet"]),
    ]


# ---- SVG helper -----------------------------------------------------------------------------------
class Svg:
    def __init__(self, W, H, zmax, k, top=20.0):
        self.W, self.H, self.zmax, self.k, self.top = W, H, zmax, k, top
        self.o = []

    def Y(self, z):
        return self.top + (self.zmax - z) * self.k

    def add(self, s):
        self.o.append(s)

    def text(self, x, y, t, size=11, col=SUB, anchor="start", weight="normal", extra=""):
        self.o.append(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{col}" text-anchor="{anchor}" '
                      f'font-weight="{weight}"{extra}>{esc(t)}</text>')

    def tz(self, x, z, t, size=11, col=SUB, anchor="start", weight="normal", dy=4, extra=""):
        self.text(x, self.Y(z) + dy, t, size, col, anchor, weight, extra)

    def rect(self, x0, z0, x1, z1, fill, stroke="#374151", sw=1.2, extra=""):
        y0, y1 = self.Y(z1), self.Y(z0)
        self.o.append(f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{x1-x0:.1f}" height="{y1-y0:.1f}" fill="{fill}" '
                      f'stroke="{stroke}" stroke-width="{sw}"{extra}/>')

    def line(self, pts, col, sw=2.0, dash=None, mk=None, extra=""):
        p = " ".join(f"{x:.1f},{self.Y(z):.1f}" for x, z in pts)
        self.o.append(f'<polyline points="{p}" fill="none" stroke="{col}" stroke-width="{sw}" stroke-linejoin="round"'
                      + (f' stroke-dasharray="{dash}"' if dash else "") + (f' marker-end="url(#{mk})"' if mk else "")
                      + f"{extra}/>")

    def ruler(self, x, zmin, zmax, major=1.0, minor=0.5, size=10):
        self.line([(x, zmin), (x, zmax)], "#9ca3af", 1)
        n = int(round((zmax - zmin) / minor))
        for i in range(n + 1):
            zz = zmin + i * minor
            big = abs(zz / major - round(zz / major)) < 1e-6
            self.add(f'<line x1="{x-(6 if big else 3)}" x2="{x}" y1="{self.Y(zz):.1f}" y2="{self.Y(zz):.1f}" stroke="#9ca3af"/>')
            if big:
                self.text(x - 8, self.Y(zz) + 4, f"{zz:g}", size, SUB, "end")

    def tag(self, x, z, num, name, col, size=11, anchor="start"):
        w = 8 + 7 * len(num)
        y = self.Y(z)
        if anchor == "middle":
            x = x - (w + 6 + 6.2 * len(name)) / 2
        self.add(f'<rect x="{x:.1f}" y="{y-9:.1f}" width="{w}" height="18" rx="4" fill="{col}"/>'
                 f'<text class="nh" x="{x+w/2:.1f}" y="{y+4:.1f}" font-size="{size}" fill="#fff" text-anchor="middle" '
                 f'font-weight="bold">{num}</text>')
        if name:
            self.text(x + w + 5, y + 4, name, size, col, "start", "bold")

    def head(self):
        return self.svg().split(">", 1)[1].rsplit("</svg>", 1)[0]

    def svg(self, attrs="", defs=True):
        d = ('<defs>' + "".join(
            f'<marker id="{n}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">'
            f'<path d="M0,0 L10,5 L0,10 z" fill="{col}"/></marker>'
            for n, col in (("ah", HOT), ("ac", COLD), ("al", WARN), ("ap", PUMPC), ("ag", MUTE))) + '</defs>') if defs else ""
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.W} {self.H}" {FONT} {attrs}>{d}'
                f'<style>text{{paint-order:stroke;stroke:#fff;stroke-width:3px;stroke-linejoin:round}}'
                f'text.nh{{stroke:none}}</style>{"".join(self.o)}</svg>')

    def inner(self):
        return "".join(self.o)


def spread(ys, gap):
    order = sorted(range(len(ys)), key=lambda i: ys[i])
    out, prev = list(ys), -1e9
    for i in order:
        out[i] = max(ys[i], prev + gap)
        prev = out[i]
    return out


def tcolor(Tc, lo=300.0, hi=455.0):
    f = min(max((Tc - lo) / (hi - lo), 0.0), 1.0)
    a, b, c = (147, 197, 253), (245, 245, 244), (252, 165, 165)
    p, q, t = (a, b, f / 0.5) if f < 0.5 else (b, c, (f - 0.5) / 0.5)
    return "#%02x%02x%02x" % tuple(int(p[i] + (q[i] - p[i]) * t) for i in range(3))


# ---- overview (outline) --------------------------------------------------------------------------
def zpipe_cells_xy(z, xa, xr, xi):
    """Map each Z-pipe cell to a drawn segment: bottom run xa->xr at 1.182, riser at xr by true z, top run xr->xi."""
    cells = z.cells
    bot, rise, top = cells[0:6], cells[6:12], cells[12:18]
    segs = []
    Lb, Lt = sum(c.L for c in bot), sum(c.L for c in top)
    x = xa
    for c in bot:
        dx = (xr - xa) * c.L / Lb
        segs.append(((x, c.z0), (x + dx, c.z1)))
        x += dx
    for c in rise:
        segs.append(((xr, c.z0), (xr, c.z1)))
    x = xr
    for c in top:
        dx = (xi - xr) * c.L / Lt
        segs.append(((x, c.z0), (x + dx, c.z1)))
        x += dx
    return segs


def overview(s, m, detail=False):
    st, z, ihx = s.state, s.c["zpipe"], s.c["ihx"].model
    k = 80.0
    g = Svg(900, 850, zmax=6.75, k=k, top=44)
    XR, x0 = 62, 110
    x1 = x0 + CP.D_TANK_M * k
    cx = (x0 + x1) / 2
    X = lambda r: cx + r * k  # noqa: E731
    part = (lambda pid, name: g.add(f'<g class="part" data-part="{pid}" tabindex="0" role="button" aria-label="{pid} {name}">')) \
        if not detail else (lambda pid, name: g.add('<g>'))
    end = lambda: g.add('</g>')  # noqa: E731
    NP = ' pointer-events="none"'

    g.ruler(XR, -2.5, 6.5, 1.0, 0.5)
    g.text(XR - 50, 30 if not detail else 52, "Elevation [m]  (0 = core bottom)", 11, SUB)

    # 100 cold pool (background, clickable)
    part("100", "Cold pool")
    g.rect(x0, CP.Z_TANK_BOTTOM_M, x1, 5.484, "#eff6ff", "none", 0, ' class="shape"')
    end()
    g.rect(x0, 5.484, x1, CP.Z_TANK_TOP_M, "#f8fafc", "none", 0, NP)
    g.rect(x0, CP.Z_TANK_BOTTOM_M, x1, CP.Z_TANK_TOP_M, "none", INK, 2, NP)
    g.line([(x0, 5.484), (x1, 5.484)], COLD, 1, "5 3", extra=NP)
    g.tz(x0 + 170, 5.484 - 0.14, "Free surface 5.484 m", 10, COLD)
    g.tz(x0 + 170, 5.68, "Argon cover gas", 9, MUTE)
    g.tag(x0 + 12, -1.85, "100", "Cold pool", COLD)
    g.tz(x0 + 12, -2.07, f"{CP.POOL_VOLUME_M3:.0f} m³, well mixed, {C(st['T_pool_K']):.1f} °C", 10, COLD)
    g.tz(cx, CP.Z_TANK_BOTTOM_M - 0.2, f"Primary tank, D {CP.D_TANK_M:.3f} m (to scale)", 10, MUTE, "middle")
    if detail:
        ed = pool_edges()
        for zz in ed[1:-1]:
            g.add(f'<line x1="{x0}" x2="{x0+18}" y1="{g.Y(zz):.1f}" y2="{g.Y(zz):.1f}" stroke="#93c5fd"/>')
        for j in (0, 5, 11, 17, 23):
            g.tz(x0 - 4, (ed[j] + ed[j + 1]) / 2, f"101-{j+1:02d}", 9, COLD, "end")

    # reactor vessel + shield (not a node)
    g.rect(X(-CP.R_SHIELD_M), CP.Z_SHIELD[0], X(CP.R_SHIELD_M), CP.Z_SHIELD[1], "#f9fafb", "#9ca3af", 1,
           ' stroke-dasharray="5 3"' + NP)
    g.tz(X(-CP.R_SHIELD_M) + 5, CP.Z_SHIELD[1] - 0.14, "Reactor vessel + shield", 9, MUTE)

    # 300 lower plenum
    part("300", "Lower plenum")
    g.rect(X(-R_LP), *LP_Z["HP"][:1], X(R_LP), LP_Z["HP"][1], "#dbeafe", COLD, 1.2, ' class="shape"')
    g.rect(X(-R_LP), LP_Z["LP"][0], X(R_LP), LP_Z["LP"][1], "#bfdbfe", COLD, 1.2, ' class="shape"')
    g.tz(cx, sum(LP_Z["HP"]) / 2, "310 HP plenum (85 %)", 10, ACC, "middle", "bold")
    g.tz(cx, sum(LP_Z["LP"]) / 2, "320 LP plenum (15 %)", 10, ACC, "middle", "bold")
    g.tz(cx, LP_Z["LP"][0] - 0.2, "300 Lower plenum (elevations approx.)", 10, ACC, "middle")
    end()

    # 400 core
    part("400", "Core")
    g.rect(X(-R_A), 0.0, X(R_A), UP.Z_OUTLET_M, "#fff1f2", HOT, 1.2, ' class="shape"')
    g.rect(X(-R_A), 0.0, X(R_A), UP.Z_FUEL_TOP_M, "#fecaca", "none", 0, NP)
    g.tz(cx, 0.17, "heated 0–0.343 m", 9, HOT, "middle")
    g.tag(cx, 0.74, "400", "Core", HOT, anchor="middle")
    end()

    # 500 upper plenum
    part("500", "Upper plenum")
    g.rect(X(-R_A), UP.Z_OUTLET_M, X(R_A), UP.Z_TOP_M, "#fee2e2", HOT, 1.2, ' class="shape"')
    for a, b in ((-R_B, -R_A), (R_A, R_B)):
        g.rect(X(a), UP.Z_B_BOTTOM_M, X(b), UP.Z_TOP_M, "#ffedd5", WARN, 1.2, ' class="shape"')
    g.tz(cx, (UP.Z_OUTLET_M + UP.Z_TOP_M) / 2, "510 zone A", 10, HOT, "middle", "bold")
    g.tz(X((R_A + R_B) / 2), 1.30, "520", 9, WARN, "middle", "bold")
    g.tag(cx, UP.Z_TOP_M + 0.22, "500", "Upper plenum", HOT, anchor="middle")
    end()

    # 200 pumps
    part("200", "Primary pumps")
    pxs = (x0 + 44, x0 + 114)
    for i, px in zip((1, 2), pxs):
        r = CP.R_PUMP_M * k
        g.rect(px - r, CP.Z_PUMP_BOTTOM_M, px + r, 6.40, "#e0e7ff", PUMPC, 1.2, ' class="shape"')
        g.tz(px, 4.75, f"2{i}0", 10, PUMPC, "middle", "bold")
        g.tz(px, 4.55, f"#{i}", 9, PUMPC, "middle")
        g.line([(px - r - 20, CP.Z_PUMP_SUCTION_M), (px - r - 2, CP.Z_PUMP_SUCTION_M)], COLD, 2, mk="ac")
        zr = -0.30 if i == 1 else -0.12
        g.line([(px, CP.Z_PUMP_BOTTOM_M), (px, zr), (X(-R_LP) - 2, zr)], COLD, 3, mk="ac", extra=' class="shape"')
    g.add(f'<polyline points="{pxs[0]},{g.Y(3.0):.1f} {pxs[0]},{g.Y(-0.3):.1f}" stroke="transparent" stroke-width="16" fill="none"/>')
    g.tag(pxs[1] + 34, 6.15, "200", "Primary pumps ×2", PUMPC)
    end()

    # 600 Z-pipe
    xi0, xi1 = x1 - 8 - CP.D_IHX_OUT_M * k, x1 - 8
    xa, xr = X(R_B), X(CP.R_SHIELD_M) + 14
    zpath = [(xa, UP.Z_OUTLET_M), (xr, UP.Z_OUTLET_M), (xr, 4.908), (xi0, 4.908)]
    part("600", "Z-pipe")
    g.line(zpath, "transparent", 20, extra=' pointer-events="stroke"')
    g.line(zpath, "#7f1d1d", 11, extra=' class="shape"')
    g.line(zpath, HOT, 7)
    segs = zpipe_cells_xy(z, xa, xr, xi0)
    for (a, b), cell in zip(segs, z.cells):
        if cell.region == "S4":
            g.line([a, b], EMC, 7)
    g.tag(xr - 44, 3.55, "600", "", HOT)
    g.tz(xr - 10, 3.30, "Z-pipe", 11, HOT, "end", "bold", dy=4)
    end()
    if detail:
        for (a, b) in segs[1:]:
            x, zz = a
            if abs(b[1] - a[1]) < 1e-6:
                g.add(f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{g.Y(zz)-5:.1f}" y2="{g.Y(zz)+5:.1f}" stroke="#fff" stroke-width="1.6"/>')
            else:
                g.add(f'<line x1="{x-5:.1f}" x2="{x+5:.1f}" y1="{g.Y(zz):.1f}" y2="{g.Y(zz):.1f}" stroke="#fff" stroke-width="1.6"/>')
        g.tz((xa + xr) / 2, UP.Z_OUTLET_M - 0.2, "610-01…06", 9, HOT, "middle", "bold")
        for j in range(6, 12):
            c = z.cells[j]
            g.tz(xr + 8, (c.z0 + c.z1) / 2, f"610-{j+1:02d}", 9, HOT, "start", "bold")
        g.tz((xr + xi0) / 2, 4.908 + 0.17, "610-13…18", 9, HOT, "middle", "bold")

    # 700 IHX
    part("700", "IHX")
    g.rect(xi0, CP.Z_IHX_BOTTOM_M, xi1, 6.40, "#f8fafc", "#6b7280", 1, ' class="shape"')
    g.rect(xi0 + 8, ihx.z_bot, xi1 - 8, ihx.z_top, "#fff7ed", IHXC, 1.4, ' class="shape"')
    g.tag((xi0 + xi1) / 2, 5.25, "700", "IHX", IHXC, anchor="middle")
    if detail:
        cw = (xi1 - xi0 - 16) / 3
        for j in range(1, 3):
            xx = xi0 + 8 + j * cw
            g.add(f'<line x1="{xx:.1f}" x2="{xx:.1f}" y1="{g.Y(ihx.z_top):.1f}" y2="{g.Y(ihx.z_bot):.1f}" stroke="#fdba74"/>')
        for j in range(0, ihx.N + 1, 10):
            zz = ihx.z_top - j * ihx.dz
            g.add(f'<line x1="{xi0+8}" x2="{xi1-8}" y1="{g.Y(zz):.1f}" y2="{g.Y(zz):.1f}" stroke="#fdba74" stroke-width="0.8"/>')
        for j, lab in enumerate(("710", "750", "790")):
            g.tz(xi0 + 8 + (j + 0.5) * cw, ihx.z_top - 0.15, lab, 9, IHXC, "middle", "bold")
        g.tz((xi0 + xi1) / 2, ihx.z_bot + 0.15, "-80", 9, IHXC, "middle", "bold")
        g.tz((xi0 + xi1) / 2, ihx.z_top - 0.33, "-01", 9, IHXC, "middle", "bold")
    end()
    g.line([(xi0 + 20, ihx.z_bot), (xi0 + 20, CP.Z_IHX_OUTLET_M), (xi0 - 30, CP.Z_IHX_OUTLET_M)], COLD, 2.4, mk="ac", extra=NP)
    g.tz(x1 + 10, CP.Z_IHX_OUTLET_M + 0.1, "IHX outlet → pool", 10, COLD, weight="bold")
    g.tz(x1 + 10, CP.Z_IHX_OUTLET_M - 0.1, f"2.340 m, {C(st['T_ihx1_out_K']):.1f} °C", 10, COLD)
    g.line([(xi1 - 22, 6.70), (xi1 - 22, ihx.z_bot + 0.1)], COLD, 1.4, "5 3", "ac", extra=NP)
    g.line([(xi0 + 30, ihx.z_top), (xi0 + 30, 6.70)], HOT, 1.4, "5 3", "ah", extra=NP)
    g.tz(x1 + 10, 6.55, "IHX secondary side", 10, SUB, weight="bold")
    g.tz(x1 + 10, 6.35, "= boundary condition (CSV)", 10, SUB)
    g.tz(x1 + 10, 6.15, f"in {C(st['T_ihx2_in_K']):.1f} °C, out {C(st['T_ihx2_out_K']):.1f} °C", 10, SUB)
    if detail:
        g.tz(x1 + 10, 4.70, "IHX 80 layers × 3", 10, IHXC, weight="bold")
        g.tz(x1 + 10, 4.50, "710 primary (shell) ↓", 10, IHXC)
        g.tz(x1 + 10, 4.30, "750 tube wall", 10, IHXC)
        g.tz(x1 + 10, 4.10, "790 secondary (tube) ↑", 10, IHXC)
        g.tz(x1 + 10, 3.90, f"layer {ihx.dz*1000:.1f} mm", 10, IHXC)
        g.tz(x1 + 10, 3.40, "Z-pipe 18 cells × 2", 10, HOT, weight="bold")
        g.tz(x1 + 10, 3.20, "610 sodium, 650 structure", 10, HOT)
        g.tz(x1 + 10, 3.00, "brown: S4 aux EM pump", 10, EMC)

    # leaks (dashed, to the pool at that elevation)
    lk = [([(pxs[1] + 28, CP.Z_LEAK["pump_to_plenum"]), (pxs[1] + 60, CP.Z_LEAK["pump_to_plenum"] - 0.12)], "pump→plenum"),
          ([(X(-R_LP), -0.62), (X(-CP.R_SHIELD_M) - 22, CP.Z_LEAK["core_bypass"])], "core bypass"),
          ([(X(-1.0), UP.Z_TOP_M), (X(-1.0), CP.Z_LEAK["upper_plenum"] + 0.22)], "cover"),
          ([(xi0 + 10, ihx.z_top + 0.02), (xi0 - 30, 5.30)], "IHX inlet")]
    for pts, lab in lk:
        g.line(pts, WARN, 1.5, "3 3", "al", extra=NP)
        if detail:
            x, zz = pts[-1]
            g.tz(x + (4 if lab != "core bypass" and lab != "IHX inlet" else -4), zz + 0.1, lab, 9, WARN,
                 "start" if lab not in ("core bypass", "IHX inlet") else "end")

    # selection guides (interactive only)
    guides = {"100": [CP.Z_TANK_BOTTOM_M, CP.Z_IHX_OUTLET_M, CP.Z_PUMP_SUCTION_M, 5.484],
              "200": [CP.Z_PUMP_BOTTOM_M, CP.Z_PUMP_SUCTION_M], "300": [LP_Z["LP"][0], LP_Z["HP"][1]],
              "400": [0.0, UP.Z_FUEL_TOP_M, UP.Z_OUTLET_M], "500": [UP.Z_B_BOTTOM_M, UP.Z_OUTLET_M, UP.Z_TOP_M],
              "600": [UP.Z_OUTLET_M, 4.908], "700": [ihx.z_bot, ihx.z_top]}
    if not detail:
        for pid, zs in guides.items():
            g.add(f'<g class="guide" data-for="{pid}" style="display:none" pointer-events="none">')
            for zz in zs:
                g.line([(XR + 2, zz), (x1, zz)], INK, 1, "2 3")
                g.text(XR + 6, g.Y(zz) - 3, f"{zz:.3f}", 10, INK, "start", "bold")
            g.add('</g>')

    # legend
    ly = g.H - 34
    items = [(HOT, None, "hot flow"), (COLD, None, "cold flow"), (WARN, "3 3", "leak → pool"), ("#9ca3af", "5 3", "not a node")]
    for i, (col, dash, lab) in enumerate(items):
        lx = 70 + 150 * i
        g.add(f'<line x1="{lx}" x2="{lx+24}" y1="{ly}" y2="{ly}" stroke="{col}" stroke-width="2.4"'
              + (f' stroke-dasharray="{dash}"' if dash else "") + "/>")
        g.text(lx + 30, ly + 4, lab, 10)
    g.text(70, ly + 22, "Vertical: true elevation. Widths of tank, shield, plena, IHX, pumps to scale; "
           "horizontal positions schematic." if detail else "Vertical: true elevation. Horizontal: schematic.", 10, MUTE)
    return g


# ---- detail panels -------------------------------------------------------------------------------
def detail_pool(s, m):
    st = s.state
    g = Svg(460, 560, zmax=6.1, k=61.0, top=22)
    g.ruler(42, -2.4, 6.0)
    g.text(4, 12, "Elevation [m]", 10)
    xa, xb = 70, 220
    g.rect(xa, CP.Z_TANK_BOTTOM_M, xb, 5.484, "#eff6ff", "none", 0)
    g.rect(xa, CP.Z_TANK_BOTTOM_M, xb, CP.Z_TANK_TOP_M, "none", INK, 1.8)
    ed = pool_edges()
    for zz in ed[1:-1]:
        g.line([(xa, zz), (xb, zz)], "#93c5fd", 0.8, "4 3")
    for j in (0, 3, 7, 11, 15, 19, 23):
        g.tz(xa + 5, (ed[j] + ed[j + 1]) / 2, f"101-{j+1:02d}", 8, COLD)
    g.line([(xa, 5.484), (xb, 5.484)], COLD, 1.2)
    g.tag((xa + xb) / 2 + 14, 0.9, "100", "", COLD, 13)
    g.tz((xa + xb) / 2 + 14, 0.45, "default: 1 well-mixed node", 9, COLD, "middle")
    g.tz((xa + xb) / 2 + 14, 0.22, "option: 24 layers (dashed)", 9, COLD, "middle")
    ports = [(5.484, "Free surface 5.484 m", COLD, None),
             (CP.Z_TANK_TOP_M, "Tank top 5.827 m", MUTE, None),
             (CP.Z_TANK_BOTTOM_M, "Tank bottom −2.161 m", MUTE, None),
             (CP.Z_IHX_OUTLET_M, f"IN  IHX outlet 2.340 m: {m['ihx_outlet']:.1f} kg/s, {C(st['T_ihx1_out_K']):.1f} °C", COLD, "in"),
             (CP.Z_PUMP_SUCTION_M, f"OUT pump suction 3.694 m: {m['pump_total']:.1f} kg/s", COLD, "out")]
    for L in leaks(s, m):
        ports.append((L["z"], f"IN  leak {L['name']} {L['z']:.3f} m: {L['kg']:.2f} kg/s", WARN, "in"))
    ys = spread([g.Y(p[0]) for p in ports], 13)
    for (zz, lab, col, kind), yl in zip(ports, ys):
        y = g.Y(zz)
        if kind == "in":
            g.add(f'<line x1="{xb+18}" x2="{xb+2}" y1="{y:.1f}" y2="{y:.1f}" stroke="{col}" stroke-width="2" marker-end="url(#{"ac" if col == COLD else "al"})"/>')
        elif kind == "out":
            g.add(f'<line x1="{xb-2}" x2="{xb+18}" y1="{y:.1f}" y2="{y:.1f}" stroke="{col}" stroke-width="2" marker-end="url(#ac)"/>')
        g.add(f'<polyline points="{xb+20},{y:.1f} {xb+26},{yl:.1f} {xb+30},{yl:.1f}" fill="none" stroke="#d1d5db"/>')
        g.text(xb + 32, yl + 4, lab, 9, col)
    g.add(f'<line x1="{xb+6}" x2="{xb+6}" y1="{g.Y(4.908):.1f}" y2="{g.Y(1.182):.1f}" stroke="{HOT}" stroke-width="4" opacity=".5"/>')
    g.tz(xb + 10, 1.6, "Z-pipe wall heat", 9, HOT, extra=' transform="rotate(-90 0 0)"' if False else "")
    g.tz(xb + 10, 1.42, f"{st['Q_zpipe_loss_W']/1e6:.2f} MW, 1.182–4.908 m", 9, HOT)
    rows = [("Node", "100 (well mixed), option 101-01…24"),
            ("Volume", f"{CP.POOL_VOLUME_M3:.0f} m³ (90,000 gal minus sodium inside parts)"),
            ("Tank", f"D {CP.D_TANK_M:.3f} m, {CP.Z_TANK_BOTTOM_M:.3f} to {CP.Z_TANK_TOP_M:.3f} m"),
            ("t = 0 temperature", f"{C(st['T_pool_K']):.2f} °C"),
            ("Layer option", f"24 layers, {ed[1]-ed[0]:.3f} m each, buoyant plume + diffusion"),
            ("Equation", "M cp dT/dt = Σ ṁᵢ cp (Tᵢ − T) + Σ Q"),
            ("Checks", "10 self-checks; mixed model chosen from inlet-plena data"),
            ("Source", "Spec. 5.2.1, 5.2.5, 5.2.7")]
    return g, kv_table(rows)


def detail_pumps(s, m):
    st = s.state
    g = Svg(460, 520, zmax=6.6, k=60.0, top=22)
    g.ruler(42, -1.4, 6.5)
    g.text(4, 12, "Elevation [m]", 10)
    g.rect(56, -1.4, 452, 5.484, "#f5f9ff", "none", 0)
    g.line([(56, 5.484), (452, 5.484)], COLD, 1, "5 3")
    g.tz(450, 5.484 + 0.14, "free surface 5.484", 9, COLD, "end")
    hp = (300, 420)
    g.rect(hp[0], LP_Z["HP"][0], hp[1], LP_Z["HP"][1], "#dbeafe", COLD)
    g.tz(sum(hp) / 2, sum(LP_Z["HP"]) / 2, "310 HP plenum", 10, ACC, "middle", "bold")
    for i, px in ((1, 120), (2, 205)):
        g.rect(px - 22, CP.Z_PUMP_BOTTOM_M, px + 22, 6.4, "#e0e7ff", PUMPC)
        g.tz(px, 5.0, f"2{i}0", 12, PUMPC, "middle", "bold")
        g.tz(px, 4.75, f"pump #{i}", 9, PUMPC, "middle")
        g.tz(px, 4.55, f"{s.flow.w[i]:.1f} kg/s", 9, PUMPC, "middle")
        g.line([(px - 46, CP.Z_PUMP_SUCTION_M), (px - 24, CP.Z_PUMP_SUCTION_M)], COLD, 2, mk="ac")
        zr = -0.30 if i == 1 else -0.12
        g.line([(px, CP.Z_PUMP_BOTTOM_M), (px, zr), (hp[0] - 2, zr)], COLD, 3, mk="ac")
    g.tz(250, 3.72, "suction 3.694 m (from 100)", 9, COLD)
    g.tz(250, 3.30, "pump bottom 3.446 m", 9, PUMPC)
    g.line([(227, 3.446), (262, 3.10)], WARN, 1.4, "3 3", "al")
    g.tz(266, 3.05, "leak → pool at 3.446 m", 9, WARN)
    g.tz(125, 1.2, f"inlet pipe ×2 (one per pump)", 9, COLD)
    g.tz(125, 1.0, f"L {LM.BRANCH_L_M:.2f} m, D {LM.BRANCH_ID_M:.3f} m, K {LM.BRANCH_K:.2f}", 9, COLD)
    g.tz(125, 0.8, "pipe route schematic", 9, MUTE)
    LA = LM.BRANCH_L_M / (math.pi / 4 * LM.BRANCH_ID_M ** 2)
    rows = [("Nodes", "210 pump #1 branch, 220 pump #2 branch (momentum only, no thermal volume)"),
            ("Flow, t = 0", f"#1 {s.flow.w[1]:.1f} kg/s, #2 {s.flow.w[2]:.1f} kg/s"),
            ("Speed scale", f"#1 {s.c['pump'].speed_scale[1]:.4f}, #2 {s.c['pump'].speed_scale[2]:.4f} (fit to t = 0)"),
            ("Head", "Spec. eqs 3.1–3.7, speed from CSV; locked rotor after stop"),
            ("Inlet pipe", f"L {LM.BRANCH_L_M:.3f} m, D {LM.BRANCH_ID_M:.4f} m, K {LM.BRANCH_K:.2f}, L/A {LA:.1f} 1/m"),
            ("Temperature", f"pool temperature {C(st['T_pool_K']):.2f} °C (no heating)"),
            ("Checks", "rated point, locked rotor; pump #2 flow vs SHRT-17 data RMSE 1.11 kg/s"),
            ("Source", "Table 3.1.4.1.1, Spec. 5.2.6")]
    return g, kv_table(rows)


def detail_lp(s, m):
    lp = s.c["lower_plenum"]
    g = Svg(460, 330, zmax=0.25, k=230.0, top=20)
    g.ruler(42, -1.0, 0.2, 0.2, 0.1)
    g.text(4, 12, "Elevation [m]", 10)
    hp, lpx = (90, 320), (90, 400)
    g.rect(hp[0], LP_Z["HP"][0], hp[1], LP_Z["HP"][1], "#dbeafe", COLD)
    g.rect(lpx[0], LP_Z["LP"][0], lpx[1], LP_Z["LP"][1], "#bfdbfe", COLD)
    g.tz(sum(hp) / 2, sum(LP_Z["HP"]) / 2 + 0.04, "310 high-pressure plenum", 11, ACC, "middle", "bold")
    g.tz(sum(hp) / 2, sum(LP_Z["HP"]) / 2 - 0.06, f"{LP.V_HP_M3:.2f} m³, {LP.HP_FLOW_FRACTION*100:.0f} % of flow", 10, ACC, "middle")
    g.tz(sum(lpx) / 2, sum(LP_Z["LP"]) / 2 + 0.04, "320 low-pressure plenum", 11, ACC, "middle", "bold")
    g.tz(sum(lpx) / 2, sum(LP_Z["LP"]) / 2 - 0.06, f"{LP.V_LP_M3:.2f} m³, {(1-LP.HP_FLOW_FRACTION)*100:.0f} % of flow", 10, ACC, "middle")
    g.line([(60, -0.25), (88, -0.25)], COLD, 2.4, mk="ac")
    g.line([(60, -0.65), (88, -0.65)], COLD, 2.4, mk="ac")
    g.tz(58, -0.18, "from 210, 220", 9, COLD, "end")
    g.line([(200, LP_Z["HP"][1]), (200, 0.17)], COLD, 2.4, mk="ac")
    g.tz(206, 0.13, "to 400 core rows 1–7", 9, COLD)
    g.line([(370, LP_Z["LP"][1]), (370, 0.17)], COLD, 2.4, mk="ac")
    g.tz(366, 0.13, "rows 8–16", 9, COLD, "end")
    g.line([(lpx[1], -0.75), (436, -0.75)], WARN, 1.5, "3 3", "al")
    g.tz(440, -0.68, "bypass leak", 9, WARN, "end")
    rows = [("Nodes", "310 high-pressure, 320 low-pressure (mixing tanks)"),
            ("Volume", f"310: {LP.V_HP_M3:.3f} m³ (H {LP.H_HP_M:.3f} m), 320: {LP.V_LP_M3:.3f} m³ (H {LP.H_LP_M:.3f} m)"),
            ("Flow, t = 0", f"310: {m['lower_plenum']*LP.HP_FLOW_FRACTION:.1f} kg/s, 320: {m['lower_plenum']*(1-LP.HP_FLOW_FRACTION):.1f} kg/s"),
            ("t = 0 temperature", f"310: {C(lp.T_HP):.2f} °C, 320: {C(lp.T_LP):.2f} °C"),
            ("Elevation", "approximate, read from Fig. 5.2.3.2 (±30 %)"),
            ("Checks", "5 self-checks; HP plenum change vs data RMSE 0.61 K"),
            ("Open item", "LP pipe heat exchange with pool (LP data −2.3 K)")]
    return g, kv_table(rows)


def detail_core(s, m):
    st = s.state
    hc = s.c["core"].hydraulics(m["core_outlet"])
    g = Svg(460, 360, zmax=1.45, k=200.0, top=20)
    g.ruler(42, -0.2, 1.4, 0.2, 0.1)
    g.text(4, 12, "Elevation [m]", 10)
    xa, xb = 150, 290
    g.rect(xa, 0, xb, UP.Z_OUTLET_M, "#fff1f2", HOT, 1.4)
    g.rect(xa, 0, xb, UP.Z_FUEL_TOP_M, "#fecaca", "none", 0)
    g.tz((xa + xb) / 2, 0.75, "410", 14, HOT, "middle", "bold")
    g.tz((xa + xb) / 2, 0.62, "one channel (temporary)", 9, HOT, "middle")
    g.tz((xa + xb) / 2, 0.17, "heated (fuel)", 9, HOT, "middle")
    g.line([((xa + xb) / 2 - 30, -0.18), ((xa + xb) / 2 - 30, -0.02)], COLD, 2.4, mk="ac")
    g.line([((xa + xb) / 2 + 30, -0.18), ((xa + xb) / 2 + 30, -0.02)], COLD, 2.4, mk="ac")
    g.tz((xa + xb) / 2, -0.12, "310 / 320", 9, COLD, "middle")
    g.line([((xa + xb) / 2, UP.Z_OUTLET_M), ((xa + xb) / 2, 1.40)], HOT, 2.4, mk="ah")
    g.tz((xa + xb) / 2 + 6, 1.34, "to 510", 9, HOT)
    for zz, lab in ((0.0, "core bottom 0.000"), (UP.Z_FUEL_TOP_M, "fuel top 0.343"), (UP.Z_OUTLET_M, "assembly outlet 1.182")):
        g.line([(xb, zz), (xb + 20, zz)], MUTE, 1, "2 2")
        g.tz(xb + 24, zz, lab + " m", 9, SUB)
    rows = [("Node", "410 (one channel, no heat capacity)", ),
            ("Power, t = 0", f"{st['P_core_W']/1e6:.2f} MW (SHRT-17 table; SHRT-45R measured power)"),
            ("Flow, t = 0", f"{m['core_outlet']:.1f} kg/s (pump flow × {s.frac['core_outlet']:.4f})"),
            ("Inlet → outlet", f"{C(st['T_core_in_K']):.2f} → {C(st['T_core_out_K']):.2f} °C"),
            ("Model", "T_out = T_in + P/(ṁ cp); rod-bundle friction Cheng-Todreas"),
            ("Hydraulics", f"ΔP {hc['dp_loss_Pa']/1e3:.2f} kPa, L/A {hc['L_over_A_m_inv']:.1f} 1/m"),
            ("Status", "TEMPORARY → teammate core model (multi-channel, fuel/clad heat capacity, point kinetics)")]
    return g, kv_table(rows, hl=True)


def detail_up(s, m):
    c, st = s.c, s.state
    k = 130.0
    g = Svg(460, 200, zmax=1.85, k=k, top=26)
    g.ruler(42, 0.7, 1.8, 0.2, 0.1)
    g.text(4, 12, "Elevation [m]", 10)
    cx = 60 + 1.30 * k
    X = lambda r: cx + r * k  # noqa: E731
    g.rect(X(-R_A), 0.70, X(R_A), UP.Z_OUTLET_M, "#fff1f2", HOT, 1, ' stroke-dasharray="4 3"')
    g.tz(cx, 0.85, "core assemblies (400)", 9, HOT, "middle")
    g.rect(X(-R_A), UP.Z_OUTLET_M, X(R_A), UP.Z_TOP_M, "#fee2e2", HOT, 1.4)
    for a, b in ((-R_B, -R_A), (R_A, R_B)):
        g.rect(X(a), UP.Z_B_BOTTOM_M, X(b), UP.Z_TOP_M, "#ffedd5", WARN, 1.4)
    g.tz(cx, 1.47, f"510 zone A  {UP.V_A_M3:.2f} m³", 11, HOT, "middle", "bold")
    g.tz(cx, 1.32, f"{C(c['upper_plenum'].T_A):.1f} °C", 10, HOT, "middle")
    g.tz(X(-(R_A + R_B) / 2), 1.0, "520", 10, WARN, "middle", "bold")
    g.tz(X((R_A + R_B) / 2), 1.0, "520", 10, WARN, "middle", "bold")
    g.line([(cx, 1.05), (cx, 1.26)], HOT, 2.2, mk="ah")
    g.line([(X(0.55), 1.55), (X(0.95), 1.55), (X(0.99), 1.30)], HOT, 2.0, mk="ah")
    g.line([(X(R_B), UP.Z_OUTLET_M), (X(R_B) + 26, UP.Z_OUTLET_M)], HOT, 3, mk="ah")
    g.tz(X(R_B) + 30, UP.Z_OUTLET_M + 0.06, "610-01", 9, HOT)
    g.tz(X(R_B) + 30, UP.Z_OUTLET_M - 0.08, "1.182 m", 9, HOT)
    yd = g.Y(UP.Z_TOP_M) - 12
    for r, lab, dy in ((R_A, f"D_A {UP.D_A_M:.3f} m", 0), (R_B, f"D_B {UP.D_B_M:.3f} m", -13)):
        g.add(f'<line x1="{X(-r):.1f}" x2="{X(r):.1f}" y1="{yd+dy:.1f}" y2="{yd+dy:.1f}" stroke="{MUTE}" '
              f'marker-start="url(#ag)" marker-end="url(#ag)"/>')
        g.text(cx, yd + dy - 3, lab, 9, MUTE, "middle")
    g.tz(X(-R_B) - 4, UP.Z_B_BOTTOM_M, "0.814", 9, SUB, "end")
    rows = [("Nodes", "510 zone A (cylinder above core) → 520 zone B (annulus) in series"),
            ("Volume", f"510: {UP.V_A_M3:.3f} m³, 520: {UP.V_B_M3:.3f} m³"),
            ("Elevation", f"510: {UP.Z_OUTLET_M:.3f}–{UP.Z_TOP_M:.3f} m, 520: {UP.Z_B_BOTTOM_M:.3f}–{UP.Z_TOP_M:.3f} m"),
            ("t = 0 temperature", f"510: {C(c['upper_plenum'].T_A):.2f} °C, 520: {C(st['T_zpipe_in_K']):.2f} °C"),
            ("Drawing", "cross-section, both axes to scale"),
            ("Leak", "reactor cover leak to pool at 2.531 m, at 520 temperature"),
            ("Checks", "7 self-checks; above-core temp vs data RMSE 11.0 K"),
            ("Source", "Spec. 5.2.4, Fig. 5.2.4.1")]
    return g, kv_table(rows)


def detail_zpipe(s, m):
    z = s.c["zpipe"]
    Ltot = sum(c.L for c in z.cells)
    kx = 380 / Ltot
    g = Svg(460, 330, zmax=5.25, k=66.0, top=22)
    x0 = 56
    g.ruler(42, 1.0, 5.2, 1.0, 0.5)
    g.text(4, 12, "Elevation [m]", 10)
    yb = g.Y(1.0) + 22
    g.add(f'<line x1="{x0}" x2="{x0+Ltot*kx:.1f}" y1="{yb-12:.1f}" y2="{yb-12:.1f}" stroke="#9ca3af"/>')
    for sx in range(0, int(Ltot) + 1, 2):
        xx = x0 + sx * kx
        g.add(f'<line x1="{xx:.1f}" x2="{xx:.1f}" y1="{yb-12:.1f}" y2="{yb-8:.1f}" stroke="#9ca3af"/>')
        g.text(xx, yb + 2, f"{sx}", 9, SUB, "middle")
    g.text(x0 + Ltot * kx, yb + 14, "length along pipe [m]", 9, SUB, "end")
    s0 = 0.0
    regs = {}
    for j, c in enumerate(z.cells):
        a, b = (x0 + s0 * kx, c.z0), (x0 + (s0 + c.L) * kx, c.z1)
        col = EMC if c.region == "S4" else HOT
        g.add(f'<g><title>610-{j+1:02d} / 650-{j+1:02d}: {c.region}, L {c.L:.3f} m, z {c.z0:.3f}→{c.z1:.3f} m, '
              f'{C(z.Tf[j]):.2f} °C</title>')
        g.line([a, b], col, 9)
        g.add('</g>')
        g.add(f'<circle cx="{a[0]:.1f}" cy="{g.Y(a[1]):.1f}" r="2.4" fill="#fff" stroke="{col}"/>')
        mx, mz = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        if abs(c.z1 - c.z0) < 1e-6:
            up = j % 2 == 0
            g.tz(mx, mz + (0.17 if up else -0.24), f"{j+1:02d}", 9, col, "middle", "bold")
        else:
            g.tz(mx + 8, mz, f"{j+1:02d}", 9, col, "start", "bold")
        regs.setdefault(c.region, []).append((a, b))
        s0 += c.L
    for rg, segs in regs.items():
        (a, _), (_, b) = segs[0], segs[-1]
        mx, mz = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        if abs(b[1] - a[1]) < 1e-6:
            g.tz(mx, mz + (0.38 if mz < 2 else 0.40), rg, 9, MUTE, "middle")
        else:
            g.tz(mx - 16, mz, rg, 9, MUTE, "end")
    g.tz(x0 + 2, 1.182 + 0.70, "inlet 1.182 m (from 520)", 9, HOT)
    g.tz(x0 + Ltot * kx, 4.908 - 0.55, "outlet 4.908 m → 710-01", 9, HOT, "end")
    g.tz(x0 + Ltot * kx, 4.908 - 0.75, "brown: S4 aux EM pump", 9, EMC, "end")
    rows = "".join(
        f'<tr><td>610-{j+1:02d}</td><td>650-{j+1:02d}</td><td>{c.region}</td><td>{c.L:.3f}</td><td>{c.z0:.3f}</td><td>{c.z1:.3f}</td>'
        f'<td>{z.A*c.L*1000:.1f}</td><td>{C(z.Tf[j]):.2f}</td><td>{C(z.Ts[j]):.2f}</td></tr>' for j, c in enumerate(z.cells))
    tbl = (f'<p class="small">Each cell has two temperatures: sodium (610-xx) and the double-wall structure (650-xx). '
           f'Wall heat loss to the pool {s.state["Q_zpipe_loss_W"]/1e6:.2f} MW. Total length {Ltot:.2f} m, flow area '
           f'{z.A:.4f} m². 14 self-checks.</p>'
           f'<div class="tbl scroll"><table><tr><th>Sodium</th><th>Structure</th><th>Region</th><th>L [m]</th><th>z in [m]</th>'
           f'<th>z out [m]</th><th>Na [L]</th><th>Na [°C]</th><th>Wall [°C]</th></tr>{rows}</table></div>')
    return g, tbl


def detail_ihx(s, m):
    ihx = s.c["ihx"].model
    st = s.state
    g = Svg(460, 600, zmax=5.12, k=190.0, top=28)
    g.ruler(42, 2.3, 5.1, 0.5, 0.1)
    g.text(4, 12, "Elevation [m]", 10)
    cols = [(150, 230, "710", "primary (shell) ↓", ihx.T1), (234, 250, "750", "wall", ihx.Tw), (254, 334, "790", "secondary (tube) ↑", ihx.T2)]
    for xa, xb, lab, name, T in cols:
        for j in range(ihx.N):
            zt = ihx.z_top - j * ihx.dz
            g.add(f'<rect x="{xa}" y="{g.Y(zt):.2f}" width="{xb-xa}" height="{ihx.dz*g.k:.2f}" fill="{tcolor(C(T[j]))}" '
                  f'stroke="#ffffff" stroke-width="0.3"><title>{lab}-{j+1:02d}: z {zt-ihx.dz/2:.3f} m, '
                  f'{C(T[j]):.2f} °C</title></rect>')
        g.rect(xa, ihx.z_bot, xb, ihx.z_top, "none", IHXC, 1.2)
    g.text(190, 18, "710", 11, IHXC, "middle", "bold")
    g.text(242, 18, "750", 11, IHXC, "middle", "bold")
    g.text(294, 18, "790", 11, IHXC, "middle", "bold")
    g.text(190, g.Y(ihx.z_top) - 6, "primary ↓", 9, IHXC, "middle")
    g.text(294, g.Y(ihx.z_top) - 6, "secondary ↑", 9, IHXC, "middle")
    for j in list(range(0, ihx.N, 10)) + [ihx.N - 1]:
        zc = ihx.z_nodes[j]
        g.tz(146, zc, f"710-{j+1:02d}", 9, IHXC, "end", dy=3)
        g.tz(338, zc, f"790-{j+1:02d}", 9, IHXC, "start", dy=3)
        g.add(f'<line x1="{150}" x2="{334}" y1="{g.Y(zc):.1f}" y2="{g.Y(zc):.1f}" stroke="{IHXC}" stroke-width="0.6" opacity=".5"/>')
    g.tz(338, ihx.z_top + 0.03, f"top {ihx.z_top:.3f} m", 9, SUB, dy=0)
    g.tz(338, ihx.z_bot - 0.06, f"bottom {ihx.z_bot:.3f} m", 9, SUB)
    g.line([(190, 5.10), (190, ihx.z_top + 0.01)], HOT, 2, mk="ah")
    g.tz(196, 5.06, f"from 610-18, {C(st['T_zpipe_out_K']):.1f} °C", 9, HOT)
    g.line([(190, ihx.z_bot), (190, 2.31)], COLD, 2, mk="ac")
    g.tz(196, 2.33, f"to 100, {C(st['T_ihx1_out_K']):.1f} °C", 9, COLD)
    g.line([(294, 2.31), (294, ihx.z_bot - 0.005)], COLD, 2, "4 3", "ac")
    g.line([(294, ihx.z_top), (294, 5.10)], HOT, 2, "4 3", "ah")
    # colour scale
    for i in range(40):
        Tc = 300 + i * 155 / 39
        g.add(f'<rect x="{370 + i*2}" y="{g.H-26}" width="2.2" height="8" fill="{tcolor(Tc)}"/>')
    g.text(370, g.H - 6, "300 °C", 8, SUB)
    g.text(450, g.H - 6, "455 °C", 8, SUB, "end")
    g.text(150, g.H - 8, f"layer {ihx.dz*1000:.1f} mm · hover a layer for its value", 9, MUTE)
    rows = "".join(
        f'<tr><td>{k+1:02d}</td><td>{ihx.z_nodes[k]:.3f}</td><td>{C(ihx.T1[k]):.2f}</td><td>{C(ihx.Tw[k]):.2f}</td><td>{C(ihx.T2[k]):.2f}</td></tr>'
        for k in range(ihx.N))
    tbl = (f'<p class="small">80 layers × 3 temperatures: 710-kk primary (shell side, flows down), 750-kk tube wall, '
           f'790-kk secondary (tube side, flows up, boundary condition at inlet). Per layer: primary {ihx.V1_node*1000:.1f} L, '
           f'wall {ihx.Vw_node*1000:.2f} L, secondary {ihx.V2_node*1000:.1f} L, {ihx.N_tubes} tubes. '
           f'Mikityuk (shell) / Seban (tube). Steady state vs spec. −0.2 %.</p>'
           f'<div class="tbl scroll"><table><tr><th>Layer kk</th><th>z centre [m]</th><th>710 [°C]</th><th>750 [°C]</th>'
           f'<th>790 [°C]</th></tr>{rows}</table></div>')
    return g, tbl


def kv_table(rows, hl=False):
    tr = "".join(f'<tr{" class=hl" if hl and a == "Status" else ""}><th>{esc(a)}</th><td>{esc(b)}</td></tr>' for a, b in rows)
    return f'<div class="tbl"><table class="kv">{tr}</table></div>'


DETAILS = {"100": detail_pool, "200": detail_pumps, "300": detail_lp, "400": detail_core,
           "500": detail_up, "600": detail_zpipe, "700": detail_ihx}


# ---- node table rows -----------------------------------------------------------------------------
def node_rows(s, m):
    c, st = s.c, s.state
    z, ihx = c["zpipe"], c["ihx"].model
    rows = []

    def add(nid, legacy, sec, part, n, V, zin, zout, mdot, T, model, src, status):
        rows.append(dict(id=nid, legacy=legacy, section=sec, part=part, n=n, V_m3=V, z_in_m=zin, z_out_m=zout,
                         mdot_kg_s=mdot, T0_C=T, model=model, source=src, status=status))

    add("100", "P", "Cold pool", "Cold pool (well mixed)", 1, CP.POOL_VOLUME_M3, "2.340 (IHX outlet) + leaks", "3.694 (suction)",
        m["pump_total"], C(st["T_pool_K"]), "M cp dT/dt = Σ ṁᵢ cp (Tᵢ − T) + Σ Q", "Spec. 5.2.1", "Done")
    add("101-01…24", "P1~P24", "Cold pool", "Option: 24 stratified layers", 24, 328.6, "−2.161", "5.484", m["pump_total"],
        C(st["T_pool_K"]), "layer energy + buoyant plume + diffusion", "Spec. 5.2.1, 5.2.5, 5.2.7", "Option")
    for i in (1, 2):
        add(f"2{i}0", f"PU{i}", "Pumps", f"Pump #{i} + inlet pipe", 0, None, "3.694 (suction)", "→ 310", s.flow.w[i],
            C(st["T_pool_K"]), f"head eqs 3.1–3.7, pipe L {LM.BRANCH_L_M:.2f} m, D {LM.BRANCH_ID_M:.3f} m",
            "Table 3.1.4.1.1, 5.2.6", "Done (momentum only)")
    add("310", "LH", "Lower plenum", "High-pressure plenum (85 %)", 1, LP.V_HP_M3, "← 210, 220", "→ core rows 1–7",
        m["lower_plenum"] * LP.HP_FLOW_FRACTION, C(c["lower_plenum"].T_HP), "mixing tank", "Fig. 5.2.3.2", "Done")
    add("320", "LL", "Lower plenum", "Low-pressure plenum (15 %)", 1, LP.V_LP_M3, "← 210, 220", "→ core rows 8–16",
        m["lower_plenum"] * (1 - LP.HP_FLOW_FRACTION), C(c["lower_plenum"].T_LP), "mixing tank", "Fig. 5.2.3.2", "Done")
    add("410", "C", "Core", "Core (one channel)", 1, None, "0.000", "1.182", m["core_outlet"], C(st["T_core_out_K"]),
        "T_out = T_in + P/(ṁ cp), no heat capacity", "Table 3.1.4.2.1", "Temporary")
    add("510", "UA", "Upper plenum", "Zone A (cylinder above core)", 1, UP.V_A_M3, "1.182", "1.655", m["core_outlet"],
        C(c["upper_plenum"].T_A), "mixing tank", "Spec. 5.2.4", "Done")
    add("520", "UB", "Upper plenum", "Zone B (annulus)", 1, UP.V_B_M3, "1.655", "1.182 (→ 610-01)", m["core_outlet"],
        C(st["T_zpipe_in_K"]), "mixing tank", "Spec. 5.2.4", "Done")
    for k, cell in enumerate(z.cells):
        add(f"610-{k+1:02d} / 650-{k+1:02d}", f"Z{k+1}", "Z-pipe", f"{cell.region}: sodium + structure", 2, z.A * cell.L,
            f"{cell.z0:.3f}", f"{cell.z1:.3f}", m["ihx_inlet"], C(z.Tf[k]),
            f"Tf, Ts, L {cell.L:.3f} m" + (", aux EM pump" if cell.region == "S4" else ""), "Spec. 5.2.6", "Done")
    for k in range(ihx.N):
        add(f"710/750/790-{k+1:02d}", f"I{k+1}", "IHX", "primary + wall + secondary layer", 3, ihx.V1_node,
            f"{ihx.z_nodes[k]+ihx.dz/2:.3f}", f"{ihx.z_nodes[k]-ihx.dz/2:.3f}", m["ihx_outlet"], C(ihx.T1[k]),
            f"counter-flow, layer {ihx.dz*1000:.1f} mm", "Table 5.2.7.1", "Done")
    return rows


def write_csv(s, m):
    c, z, ihx = s.c, s.c["zpipe"], s.c["ihx"].model
    path = os.path.join(OUT, "노드표.csv")
    m2 = c["ihx"].last.get("m2_kg_s", "")
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["node", "legacy", "section", "kind", "volume_m3", "z_in_m", "z_out_m", "mdot_kg_s", "T0_C"])
        w.writerow(["100", "P", "cold_pool", "fluid", CP.POOL_VOLUME_M3, CP.Z_IHX_OUTLET_M, CP.Z_PUMP_SUCTION_M, m["pump_total"], C(s.state["T_pool_K"])])
        for i in (1, 2):
            w.writerow([f"2{i}0", f"PU{i}", "pump", "momentum only", "", CP.Z_PUMP_SUCTION_M, "", s.flow.w[i], C(s.state["T_pool_K"])])
        w.writerow(["310", "LH", "lower_plenum", "fluid", LP.V_HP_M3, "", LP_Z["HP"][1], m["lower_plenum"] * LP.HP_FLOW_FRACTION, C(c["lower_plenum"].T_HP)])
        w.writerow(["320", "LL", "lower_plenum", "fluid", LP.V_LP_M3, "", LP_Z["LP"][1], m["lower_plenum"] * (1 - LP.HP_FLOW_FRACTION), C(c["lower_plenum"].T_LP)])
        w.writerow(["410", "C", "core", "fluid (no volume)", "", 0.0, UP.Z_OUTLET_M, m["core_outlet"], C(s.state["T_core_out_K"])])
        w.writerow(["510", "UA", "upper_plenum", "fluid", UP.V_A_M3, UP.Z_OUTLET_M, UP.Z_TOP_M, m["core_outlet"], C(c["upper_plenum"].T_A)])
        w.writerow(["520", "UB", "upper_plenum", "fluid", UP.V_B_M3, UP.Z_TOP_M, UP.Z_OUTLET_M, m["core_outlet"], C(s.state["T_zpipe_in_K"])])
        for k, cell in enumerate(z.cells):
            w.writerow([f"610-{k+1:02d}", f"Z{k+1}f", "zpipe", "fluid", z.A * cell.L, cell.z0, cell.z1, m["ihx_inlet"], C(z.Tf[k])])
            w.writerow([f"650-{k+1:02d}", f"Z{k+1}s", "zpipe", "structure", "", cell.z0, cell.z1, "", C(z.Ts[k])])
        for k in range(ihx.N):
            zt, zb = ihx.z_nodes[k] + ihx.dz / 2, ihx.z_nodes[k] - ihx.dz / 2
            w.writerow([f"710-{k+1:02d}", f"I{k+1}p", "ihx", "primary fluid", ihx.V1_node, zt, zb, m["ihx_outlet"], C(ihx.T1[k])])
            w.writerow([f"750-{k+1:02d}", f"I{k+1}w", "ihx", "tube wall", ihx.Vw_node, zt, zb, "", C(ihx.Tw[k])])
            w.writerow([f"790-{k+1:02d}", f"I{k+1}s", "ihx", "secondary fluid", ihx.V2_node, zb, zt, m2, C(ihx.T2[k])])
    print("saved:", os.path.relpath(path, ROOT))


# ---- static figure (report / slides) -------------------------------------------------------------
def static_figure(s, m):
    ov = overview(s, m, detail=True)
    zp, _ = detail_zpipe(s, m)
    ih, _ = detail_ihx(s, m)
    W, H = 1900, 960
    o = [f'<rect width="{W}" height="{H}" fill="#fff"/>',
         f'<text x="20" y="28" font-size="20" font-weight="bold" fill="{ACC}">EBR-II primary system nodalization</text>',
         f'<text x="20" y="48" font-size="12" fill="{SUB}">1D system code, 282 temperature nodes, 2 flow unknowns. '
         f'Values: SHRT-17, t = 0 steady state.</text>',
         f'<svg x="0" y="60" width="{ov.W}" height="{ov.H}" viewBox="0 0 {ov.W} {ov.H}">{ov.inner()}</svg>']
    zx, zy, zs = 920, 40, 1.25
    o.append(f'<text x="{zx}" y="{zy}" font-size="15" font-weight="bold" fill="{HOT}">600 Z-pipe: 18 cells (unfolded: x = length along pipe, y = elevation)</text>')
    o.append(f'<svg x="{zx}" y="{zy+6}" width="{zp.W*zs:.0f}" height="{zp.H*zs:.0f}" viewBox="0 0 {zp.W} {zp.H}">{zp.inner()}</svg>')
    up, _ = detail_up(s, m)
    ux, uy, us = 1500, 520, 0.85
    o.append(f'<text x="{ux}" y="{uy-8}" font-size="15" font-weight="bold" fill="{HOT}">500 Upper plenum (cross-section to scale)</text>')
    o.append(f'<svg x="{ux}" y="{uy}" width="{up.W*us:.0f}" height="{up.H*us:.0f}" viewBox="0 0 {up.W} {up.H}">{up.inner()}</svg>')
    ix, iy, isc = 920, 500, 0.75
    o.append(f'<text x="{ix}" y="{iy-8}" font-size="15" font-weight="bold" fill="{IHXC}">700 IHX: 80 layers × 3</text>')
    o.append(f'<svg x="{ix}" y="{iy}" width="{ih.W*isc:.0f}" height="{ih.H*isc:.0f}" viewBox="0 0 {ih.W} {ih.H}">{ih.inner()}</svg>')
    # numbering box
    bx, by = 1500, 46
    o.append(f'<rect x="{bx}" y="{by}" width="380" height="270" rx="8" fill="#f9fafb" stroke="#e5e7eb"/>')
    o.append(f'<text x="{bx+14}" y="{by+24}" font-size="14" font-weight="bold" fill="{ACC}">Node numbering</text>')
    lines = [("100", "cold pool (option 101-01…24 layers)", COLD), ("210, 220", "pump #1, #2 branches (momentum)", PUMPC),
             ("310, 320", "high / low-pressure lower plenum", COLD), ("410", "core (temporary, one channel)", HOT),
             ("510, 520", "upper plenum zone A, zone B", HOT), ("610-01…18", "Z-pipe sodium", HOT),
             ("650-01…18", "Z-pipe structure", HOT), ("710-01…80", "IHX primary (shell)", IHXC),
             ("750-01…80", "IHX tube wall", IHXC), ("790-01…80", "IHX secondary (boundary condition)", IHXC)]
    for i, (a, b, col) in enumerate(lines):
        yy = by + 48 + i * 22
        o.append(f'<text x="{bx+14}" y="{yy}" font-size="12" font-weight="bold" fill="{col}">{esc(a)}</text>'
                 f'<text x="{bx+104}" y="{yy}" font-size="12" fill="{SUB}">{esc(b)}</text>')
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" {FONT}>'
           + Svg(1, 1, 0, 1).head()
           + "".join(o) + "</svg>")
    os.makedirs(FIG, exist_ok=True)
    p_svg = os.path.join(FIG, "nodalization.svg")
    with open(p_svg, "w", encoding="utf-8") as f:
        f.write(svg)
    print("saved:", os.path.relpath(p_svg, ROOT))
    png(p_svg, W, H)


def png(p_svg, W, H):
    exe = next((p for p in (shutil.which("chrome"), shutil.which("msedge"),
                            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe") if p and os.path.exists(p)), None)
    if not exe:
        print("PNG skipped: no Chrome/Edge found")
        return
    p_png = p_svg[:-4] + ".png"
    subprocess.run([exe, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=2",
                    f"--window-size={W},{H}", f"--screenshot={p_png}", "file:///" + p_svg.replace("\\", "/")],
                   check=False, capture_output=True, timeout=120)
    print("saved:" if os.path.exists(p_png) else "PNG failed:", os.path.relpath(p_png, ROOT))


# ---- page ----------------------------------------------------------------------------------------
def fmt(x, d=3):
    if x is None or x == "":
        return "–"
    if isinstance(x, str):
        return x
    return f"{x:.{d}f}"


def page(s, m, rows):
    css = re.search(r"<style>.*?</style>", open(os.path.join(ROOT, "components", "zpipe", "Zpipe_결과정리.html"),
                                                 encoding="utf-8").read(), re.S).group(0)
    css = css.replace("</style>", """
  main { max-width: 1340px; }
  header .wrap, nav .wrap { max-width: 1340px; }
  .nodal { display: grid; grid-template-columns: minmax(0, 1.4fr) minmax(360px, 1fr); gap: 14px; align-items: start; }
  @media (max-width: 1000px) { .nodal { grid-template-columns: minmax(0, 1fr); } }
  .nodal svg { width: 100%; height: auto; display: block; }
  #panel { position: sticky; top: 56px; max-height: calc(100vh - 70px); overflow: auto; }
  #panel h3 { font-size: 18px; margin: 0 0 4px; }
  #panel .small, .small { font-size: 13px; color: var(--sub); margin: 8px 0; }
  .part { cursor: pointer; outline: none; }
  .part:hover .shape { filter: brightness(.95); }
  .part.sel .shape { filter: drop-shadow(0 0 2.5px rgba(17,24,39,.95)); }
  .part:focus-visible .shape { filter: drop-shadow(0 0 3px #2563eb); }
  .pbtns { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 10px; }
  .pbtn { border: 1px solid var(--line); background: #fff; border-radius: 999px; padding: 4px 12px; font: inherit;
    font-size: 13px; cursor: pointer; color: var(--sub); }
  .pbtn:hover { border-color: var(--accent); color: var(--ink); }
  .pbtn.on { background: var(--accent); color: #fff; border-color: var(--accent); }
  .scroll { max-height: 340px; overflow: auto; }
  table.kv th { text-align: left; width: 34%; background: #f9fafb; }
  table.kv td { text-align: left; }
</style>""")
    c, st, z, ihx = s.c, s.state, s.c["zpipe"], s.c["ihx"].model
    n_thermal = 1 + 2 + 1 + 2 + 2 * z.n + 3 * ihx.N
    ov = overview(s, m)
    tpls = []
    for pid, name in PARTS:
        g, tbl = DETAILS[pid](s, m)
        tpls.append(f'<template id="d-{pid}"><h3>{pid} {esc(name)}</h3>{g.svg()}{tbl}</template>')
    btns = "".join(f'<button class="pbtn" data-part="{pid}">{pid} {esc(n)}</button>' for pid, n in PARTS)
    show = {"100", "101-01…24", "210", "220", "310", "320", "410", "510", "520", "610-01 / 650-01", "610-07 / 650-07",
            "610-09 / 650-09", "610-13 / 650-13", "610-18 / 650-18", "710/750/790-01", "710/750/790-80"}
    tr = []
    for r in rows:
        if r["id"] not in show:
            continue
        cls = ' class="hl"' if r["status"].startswith("Temporary") else ""
        tr.append(f'<tr{cls}><td><b>{esc(r["id"])}</b></td><td>{r["legacy"]}</td><td>{r["section"]}</td><td>{esc(r["part"])}</td><td>{r["n"]}</td>'
                  f'<td>{fmt(r["V_m3"])}</td><td>{esc(r["z_in_m"])}</td><td>{esc(r["z_out_m"])}</td><td>{fmt(r["mdot_kg_s"], 1)}</td>'
                  f'<td>{fmt(r["T0_C"], 2)}</td><td style="text-align:left">{esc(r["model"])}</td><td>{r["source"]}</td><td>{r["status"]}</td></tr>')
    f = s.frac
    ltr = "".join(f'<tr><td>{esc(L["name"])}</td><td>{esc(L["where"])}</td><td>{L["gpm"]:.1f}</td><td>{L["kg"]:.2f}</td>'
                  f'<td>{esc(L["T"])}</td><td>{L["z"]:.3f}</td></tr>' for L in leaks(s, m))
    hc, hz, hi = c["core"].hydraulics(m["core_outlet"]), c["zpipe"].hydraulics(m["ihx_inlet"]), c["ihx"].hydraulics(m["ihx_outlet"])
    d = s.flow.diag
    mtr = "".join(f"<tr><td>{a}</td><td>{b}</td><td>{x}</td><td>{y}</td><td>{zz}</td></tr>" for a, b, x, y, zz in [
        ("210, 220 (pump + inlet pipe)", "pump head − pipe loss = plenum pressure", f"{LM.BRANCH_L_M/(math.pi/4*LM.BRANCH_ID_M**2):.1f}",
         f"{d['dp_branch1_Pa']/1e3:.2f}", "–"),
        ("410 core (rod bundle)", "Cheng-Todreas friction (127-assembly average)", f"{hc['L_over_A_m_inv']:.1f}", f"{hc['dp_loss_Pa']/1e3:.2f}", f"{hc['dz_m']:.3f}"),
        ("510 above-core column", "core outlet temperature column", "–", "–", f"{c['upper_plenum'].hydraulics(m['core_outlet'])['dz_m']:.3f}"),
        ("610 Z-pipe", "friction + bends + plenum exit, + EM pump head", f"{hz['L_over_A_m_inv']:.1f}", f"{hz['dp_loss_Pa']/1e3:.2f}",
         f"{hz['z_out_m']-hz['z_in_m']:.3f}"),
        ("710 IHX shell side", "bundle friction", f"{hi['L_over_A_m_inv']:.1f}", f"{hi['dp_loss_Pa']/1e3:.2f}", f"{hi['dz_m']:.3f}"),
        ("Remaining local losses (lumped)", "R ṁ|ṁ| fitted to t = 0 pressure", "–", f"{d['dp_rest_Pa']/1e3:.2f}", "–"),
        ("Buoyancy (sum)", "Σ (ρ_pool − ρ) g Δz", "–", f"−{d['B_Pa']/1e3:.2f}", "–")])

    body = f'''
<section id="summary">
  <h2>Summary</h2>
  <p class="lead">The primary system is split in flow order: <b>100 cold pool → 210/220 pumps → 310/320 lower plenum → 410 core → 510/520 upper plenum → 610 Z-pipe → 710 IHX → 100</b>. The code solves <b>{n_thermal} temperature nodes</b>; flow comes from one loop momentum equation (two pump branches + common loop). Only the core is still a temporary model.</p>
  <div class="grid kpis">
    <div class="card kpi"><div class="label">Temperature nodes</div><div class="value">{n_thermal}</div><div class="note">pool 1, lower plenum 2, core 1, upper plenum 2, Z-pipe 18×2, IHX 80×3</div></div>
    <div class="card kpi"><div class="label">Flow unknowns</div><div class="value">2</div><div class="note">pump #1, #2 branch flows (common loop = sum)</div></div>
    <div class="card kpi"><div class="label">Leak paths</div><div class="value">4</div><div class="note">Spec. Table 5.3.1.1, straight to the pool</div></div>
    <div class="card kpi"><div class="label">Time step</div><div class="value">0.1 / 0.5 <small>s</small></div><div class="note">to 100 s / after, backward Euler</div></div>
  </div>
</section>

<section id="figure">
  <h2>Nodalization <span class="tag">click a part</span></h2>
  <p class="lead">Left: outline of the whole primary system, true elevation on the left axis (0 m = core bottom). Click a part (or a button) to see how it is divided into nodes, with elevations and t = 0 values. Static figure for the report and slides: <a href="도면/nodalization.png">PNG</a>, <a href="도면/nodalization.svg">SVG</a>.</p>
  <div class="pbtns">{btns}</div>
  <div class="nodal">
    <div class="card" style="padding:10px">{ov.svg('role="img" aria-label="EBR-II primary system outline"')}</div>
    <div class="card" id="panel" aria-live="polite"></div>
  </div>
  {"".join(tpls)}
</section>

<section id="numbering">
  <h2>Numbering</h2>
  <div class="card tbl"><table class="left">
    <tr><th>Number</th><th>Part</th><th>Cells</th><th>Code name (legacy)</th></tr>
    <tr><td>100</td><td>Cold pool</td><td>1 (option 101-01…24: 24 layers, bottom to top)</td><td>P, P1~P24</td></tr>
    <tr><td>210, 220</td><td>Pump #1, #2 + inlet pipe</td><td>momentum only, no thermal volume</td><td>PU1, PU2</td></tr>
    <tr><td>310, 320</td><td>High- / low-pressure lower plenum</td><td>1 each</td><td>LH, LL</td></tr>
    <tr><td>410</td><td>Core</td><td>1 channel (temporary)</td><td>C</td></tr>
    <tr><td>510, 520</td><td>Upper plenum zone A, zone B</td><td>1 each</td><td>UA, UB</td></tr>
    <tr><td>610-kk, 650-kk</td><td>Z-pipe sodium, structure</td><td>18 each, kk = 01 at inlet</td><td>Z1~Z18</td></tr>
    <tr><td>710-kk, 750-kk, 790-kk</td><td>IHX primary, tube wall, secondary</td><td>80 each, kk = 01 at top</td><td>I1~I80</td></tr>
  </table></div>
</section>

<section id="table">
  <h2>Node table (SHRT-17, t = 0)</h2>
  <p>Z-pipe and IHX show representative cells; every cell is in the side panel and in <code>결과/노드표.csv</code> ({7 + 2*z.n + 3*ihx.N} rows). Highlighted row: temporary model.</p>
  <div class="card tbl" style="overflow-x:auto"><table>
    <tr><th>Node</th><th>Legacy</th><th>Part</th><th>Content</th><th>Temps</th><th>Volume [m³]</th><th>In at z [m]</th><th>Out at z [m]</th><th>Flow [kg/s]</th><th>t = 0 [°C]</th><th>Model</th><th>Source</th><th>Status</th></tr>
    {"".join(tr)}
  </table></div>
</section>

<section id="links">
  <h2>Flow paths and leaks</h2>
  <p>Flow at each location = total pump flow × fraction (Spec. Tables 5.3.1.1, 5.3.2.1), assumed constant in the transient. Fractions: lower plenum {f['lower_plenum']:.4f}, core {f['core_outlet']:.4f}, Z-pipe {f['ihx_inlet']:.4f}, IHX bundle {f['ihx_outlet']:.4f}.</p>
  <div class="card tbl"><table>
    <tr><th>Leak</th><th>Location</th><th>[gpm]</th><th>[kg/s]</th><th>Temperature carried</th><th>Enters pool at z [m]</th></tr>
    {ltr}
  </table></div>
  <p>Z-pipe wall heat ({st['Q_zpipe_loss_W']/1e6:.2f} MW) is added to the pool at each cell's elevation. Total energy is conserved.</p>
</section>

<section id="momentum">
  <h2>Momentum (what sets the flow)</h2>
  <div class="eq">Branch i (210, 220):  (L/A)_b dw_i/dt = H_i(s_i, w_i) − ΔP_pipe(w_i) − P_plenum
Common loop:          (L/A)_c dṁ/dt  = P_plenum − ΔP_core − ΔP_Z − ΔP_IHX − R ṁ|ṁ| + B (buoyancy) + ΔP_EM,   ṁ = w_1 + w_2</div>
  <div class="card tbl"><table>
    <tr><th>Section</th><th>Content</th><th>L/A [1/m]</th><th>t = 0 loss [kPa]</th><th>Δz [m]</th></tr>
    {mtr}
  </table></div>
  <p>t = 0 plenum pressure {d['P_plenum_Pa']/1e3:.1f} kPa. Remaining-loss coefficient R = {s.flow.R_rest:.4f} Pa/(kg/s)² and pump #2 speed scale {c['pump'].speed_scale[2]:.4f} are fixed at the t = 0 operating point.</p>
</section>

<section id="core">
  <h2>Core interface (for the teammate core code)</h2>
  <p>The core model replaces node <b>410</b>. Inlet: lower plenum <b>310, 320</b>. Outlet: upper plenum <b>510</b>.</p>
  <div class="grid two">
    <div class="card tbl"><table class="left">
      <tr><th>System gives the core</th><th>Unit</th></tr>
      <tr><td>time t, step dt (0.1 s, 0.5 s after 100 s)</td><td>s</td></tr>
      <tr><td>core flow (= pump flow × {f['core_outlet']:.4f}), t = 0 {m['core_outlet']:.1f} kg/s</td><td>kg/s</td></tr>
      <tr><td>310 temperature T_HP (rows 1–7 inlet, 85 % of flow)</td><td>K</td></tr>
      <tr><td>320 temperature T_LP (rows 8–16 inlet, 15 %)</td><td>K</td></tr>
      <tr><td>510 temperature (control-rod drive expansion feedback, SHRT-45R)</td><td>K</td></tr>
      <tr><td>sodium properties <code>common.rho_na, cp_na</code></td><td></td></tr>
    </table></div>
    <div class="card tbl"><table class="left">
      <tr><th>Core returns to the system</th><th>Unit</th></tr>
      <tr><td><b>mixed core outlet temperature</b> (enthalpy-weighted, to 510)</td><td>K</td></tr>
      <tr><td>total power P (SHRT-17: spec. table, SHRT-45R: point kinetics)</td><td>W</td></tr>
      <tr><td>pressure loss ΔP_core(ṁ): lower plenum → assembly outlet (1.182 m)</td><td>Pa</td></tr>
      <tr><td>gravity Σ ρ g Δz (0 → 1.182 m, at channel temperatures)</td><td>Pa</td></tr>
      <tr><td>inertia L/A (parallel channels combined)</td><td>1/m</td></tr>
      <tr><td>benchmark outputs: peak clad/fuel/coolant temperatures, boiling margin, XX09/XX10 temperature and flow, (45R) reactivity components, fission power</td><td></td></tr>
    </table></div>
  </div>
  <div class="eq">class Core:
    def init_steady(self, T_in_K, mdot_kg_s, t_s=0.0) -> T_out_K       # steady state, mixed outlet temperature
    def step(self, dt_s, T_in_K, mdot_kg_s, t_s) -> T_out_K            # backward Euler recommended (stable at dt 0.5 s)
    def hydraulics(self, mdot_kg_s) -> {{"dp_loss_Pa", "dp_grav_Pa", "dz_m", "L_over_A_m_inv"}}
    last_P_W                                                           # power this step [W]
    T_HP_K, T_LP_K, T_upper_K  (set by the system before step; now T_in_K is the 85/15 mix)</div>
  <div class="callout"><b>Steady-state check.</b> In init_steady, (outlet − inlet) × ṁ × cp = P within 0.1 %. SHRT-17: 57.29 MW, core inlet 351.56 °C, mixed outlet about 450 °C (spec.). SHRT-45R: 60.0 MW.</div>
</section>
'''
    nav = [("summary", "Summary"), ("figure", "Nodalization"), ("numbering", "Numbering"), ("table", "Node table"),
           ("links", "Flow, leaks"), ("momentum", "Momentum"), ("core", "Core interface")]
    js = """
<script>
(function(){
  const panel = document.getElementById('panel');
  const ids = %s;
  function show(id){
    if(!ids.includes(id)) return;
    document.querySelectorAll('.part').forEach(p => p.classList.toggle('sel', p.dataset.part === id));
    document.querySelectorAll('.guide').forEach(g => g.style.display = g.dataset.for === id ? '' : 'none');
    document.querySelectorAll('.pbtn').forEach(b => b.classList.toggle('on', b.dataset.part === id));
    panel.replaceChildren(document.getElementById('d-' + id).content.cloneNode(true));
    history.replaceState(null, '', '#n' + id);
  }
  document.querySelectorAll('.part, .pbtn').forEach(el => {
    el.addEventListener('click', () => show(el.dataset.part));
    el.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); show(el.dataset.part); } });
  });
  const h = location.hash.startsWith('#n') ? location.hash.slice(2) : '';
  show(ids.includes(h) ? h : '700');
})();
</script>""" % str([p for p, _ in PARTS])
    page_html = f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>EBR-II primary system nodalization</title>
<meta name="claude:search" content="EBR-II primary system nodalization, clickable node diagram with elevations, node table, cold pool, pumps, lower plenum, core, upper plenum, Z-pipe, IHX, core interface">
{css}
</head>
<body>
<header>
  <div class="wrap">
    <div class="eyebrow">EBR-II primary system · nodalization</div>
    <h1>Primary system nodalization (all parts)</h1>
    <p>Every node the system code solves, in flow order. Numbers are read from the code: SHRT-17, t = 0 steady state.</p>
  </div>
</header>
<nav><div class="wrap">
{"".join(f'  <a href="#{a}">{b}</a>' for a, b in nav)}
</div></nav>
<main>
{body}
</main>
<footer>Generated by <code>python 결과/스크립트/make_node_page.py</code>. Reference: ANL-ARC-226 Rev.1 (2012) Sec. 5.2, Tables 5.3.1.1, 5.3.2.1, 5.2.7.1. Updated 2026-12-11.</footer>
{js}
</body>
</html>
'''
    with open(os.path.join(OUT, "노드_전체.html"), "w", encoding="utf-8") as fh:
        fh.write(page_html)
    print("saved: 결과/노드_전체.html")


def main():
    s, m = model_state()
    rows = node_rows(s, m)
    write_csv(s, m)
    static_figure(s, m)
    page(s, m, rows)


if __name__ == "__main__":
    main()
