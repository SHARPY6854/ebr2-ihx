"""Z-pipe 결과정리 페이지용 그림 3장 (SVG).

실행: python components/zpipe/스크립트/make_zpipe_figures.py   (저장소 최상위에서)
결과: components/zpipe/도면/zpipe_profile.svg, zpipe_cell.svg, zpipe_shrt17_transient.svg,
      zpipe_nodalization.svg, zpipe_node_sensitivity.svg
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, ROOT)

import system as S  # noqa: E402
from components.loop_momentum.loop_momentum import PrescribedFlow  # noqa: E402
from components.zpipe.zpipe import BEND_DEG, LENGTH_M, ORDER, ZPipe, elevation_at, region_lengths  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "도면")
os.makedirs(OUT, exist_ok=True)
HOT, COLD, ACC, SUB, LINE, WARN = "#dc2626", "#2563eb", "#1e3a5f", "#4b5563", "#e5e7eb", "#b45309"
FONT = 'font-family="Malgun Gothic, Apple SD Gothic Neo, sans-serif"'


def save(name, w, h, body):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" {FONT}>'
           f'<style>text{{paint-order:stroke;stroke:#fff;stroke-width:3px;stroke-linejoin:round}}</style>'
           f'<rect width="{w}" height="{h}" fill="#fff"/>{body}</svg>')
    with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
        f.write(svg)
    print("저장:", name)


# ---- 1) 펼친 높이 단면: 가로 = 중심선 거리, 세로 = 높이 -------------------------------------
def profile():
    W, H, l, r, t, b = 900, 360, 70, 30, 40, 60
    sx = lambda s: l + (W - l - r) * s / LENGTH_M          # noqa: E731
    sz = lambda z: H - b - (H - t - b) * (z - 0.8) / (5.4 - 0.8)  # noqa: E731
    out = []
    for zz in (1.0, 2.0, 3.0, 4.0, 5.0):
        out.append(f'<line x1="{l}" x2="{W-r}" y1="{sz(zz):.1f}" y2="{sz(zz):.1f}" stroke="{LINE}"/>'
                   f'<text x="{l-8}" y="{sz(zz)+4:.1f}" text-anchor="end" font-size="12" fill="{SUB}">{zz:.0f} m</text>')
    for ss in range(0, 13, 2):
        out.append(f'<text x="{sx(ss):.1f}" y="{H-b+18}" text-anchor="middle" font-size="12" fill="{SUB}">{ss}</text>')
    out.append(f'<text x="{(l+W-r)/2}" y="{H-14}" text-anchor="middle" font-size="12" fill="{SUB}">중심선 거리 s [m] (펼친 그림)</text>')
    # 구간 색 띠
    L = region_lengths()
    s0 = 0.0
    for reg in ORDER:
        s1 = s0 + L[reg]
        fill = "#fde68a" if reg == "S4" else ("#f3f4f6" if reg in BEND_DEG else "#ffffff")
        out.append(f'<rect x="{sx(s0):.1f}" y="{t}" width="{sx(s1)-sx(s0):.1f}" height="{H-t-b}" fill="{fill}" opacity=".7"/>'
                   f'<text x="{(sx(s0)+sx(s1))/2:.1f}" y="{t-8}" text-anchor="middle" font-size="12" fill="{SUB}">{reg}</text>')
        s0 = s1
    # 관 중심선
    pts = " ".join(f"{sx(LENGTH_M*i/300):.1f},{sz(elevation_at(LENGTH_M*i/300)):.1f}" for i in range(301))
    out.append(f'<polyline points="{pts}" fill="none" stroke="{HOT}" stroke-width="10" stroke-linecap="round" opacity=".25"/>'
               f'<polyline points="{pts}" fill="none" stroke="{HOT}" stroke-width="3"/>')
    # 18칸 경계
    z = ZPipe(2)
    for i, c in enumerate(z.cells):
        out.append(f'<circle cx="{sx(c.s0):.1f}" cy="{sz(c.z0):.1f}" r="3.5" fill="#fff" stroke="{ACC}" stroke-width="1.5"/>')
        xm, zm = sx(0.5 * (c.s0 + c.s1)), sz(0.5 * (c.z0 + c.z1))
        out.append(f'<text x="{xm:.1f}" y="{zm+20:.1f}" text-anchor="middle" font-size="11" fill="{ACC}">{i+1}</text>')
    out.append(f'<circle cx="{sx(LENGTH_M):.1f}" cy="{sz(4.908):.1f}" r="3.5" fill="#fff" stroke="{ACC}" stroke-width="1.5"/>')
    out.append(f'<text x="{sx(0)+4:.1f}" y="{sz(1.182)-14:.1f}" font-size="12" font-weight="bold" fill="{HOT}">상부 플레넘에서 (1.182 m)</text>'
               f'<text x="{sx(LENGTH_M)-4:.1f}" y="{sz(4.908)-14:.1f}" text-anchor="end" font-size="12" font-weight="bold" fill="{HOT}">IHX로 (4.908 m)</text>'
               f'<text x="{sx(8.5):.1f}" y="{sz(4.908)+40:.1f}" text-anchor="middle" font-size="12" fill="{WARN}">보조 EM 펌프 구간</text>'
               f'<text x="{sx(4.6):.1f}" y="{sz(3.0)-12:.1f}" text-anchor="end" font-size="12" fill="{SUB}">45° 상승 (3.726 m 오름)</text>')
    save("zpipe_profile.svg", W, H, "".join(out))


# ---- 2) 한 칸 단면과 열저항 ---------------------------------------------------------------
def cell():
    W, H = 900, 330
    cx, cy = 165, 165
    rings = [(150, "#bfdbfe", "저온풀 (약 353 °C)"), (118, "#9ca3af", "외관 벽 18\" Sch10"),
             (112, "#fcd34d", "정체 소듐 4.4 cm"), (87, "#9ca3af", "내관 벽 14\" Sch10"), (81, "#fca5a5", "흐르는 소듐 (약 452 °C)")]
    out = []
    for rr, col, _ in rings:
        out.append(f'<circle cx="{cx}" cy="{cy}" r="{rr}" fill="{col}" stroke="#fff" stroke-width="1"/>')
    out.append(f'<text x="{cx}" y="{cy-4}" text-anchor="middle" font-size="13" font-weight="bold" fill="#7f1d1d">Tf</text>'
               f'<text x="{cx}" y="{cy+14}" text-anchor="middle" font-size="11" fill="#7f1d1d">흐르는 소듐</text>'
               f'<text x="{cx}" y="{cy-96}" text-anchor="middle" font-size="12" font-weight="bold" fill="#78350f">Ts</text>'
               f'<text x="{cx}" y="{cy+140}" text-anchor="middle" font-size="12" fill="#1e3a8a">저온풀 Tpool</text>')
    # 직렬 저항 막대 (정격 / 자연순환)
    labels = ["안쪽 대류", "내관 벽", "정체 소듐", "외관 벽", "바깥 자연대류"]
    cols = ["#fca5a5", "#9ca3af", "#fcd34d", "#6b7280", "#93c5fd"]
    cases = [("정격 452 kg/s", [4, 24, 39, 19, 16], "UA 9.2 kW/K"), ("자연순환 20 kg/s", [22, 19, 31, 15, 13], "UA 7.4 kW/K")]
    x0, x1 = 360, 860
    out.append(f'<text x="{x0}" y="40" font-size="14" font-weight="bold" fill="{ACC}">열이 지나가는 길: 저항 다섯 개가 직렬 (비율)</text>')
    for k, (name, pct, ua) in enumerate(cases):
        y = 80 + k * 95
        out.append(f'<text x="{x0}" y="{y-8}" font-size="13" fill="{SUB}">{name}  ·  {ua}</text>')
        xx = x0
        for p, c, lab in zip(pct, cols, labels):
            w = (x1 - x0) * p / 100
            out.append(f'<rect x="{xx:.1f}" y="{y}" width="{w:.1f}" height="34" fill="{c}" stroke="#fff"/>')
            if w > 34:
                out.append(f'<text x="{xx+w/2:.1f}" y="{y+22}" text-anchor="middle" font-size="12" fill="#111">{p}%</text>')
            xx += w
    lx = x0
    for c, lab in zip(cols, labels):
        out.append(f'<rect x="{lx}" y="282" width="12" height="12" fill="{c}"/><text x="{lx+16}" y="292" font-size="12" fill="{SUB}">{lab}</text>')
        lx += 100
    out.append(f'<text x="{x0}" y="316" font-size="12" fill="{SUB}">R1 = 안쪽 대류 + 내관 벽 + 정체 소듐 절반,  R2 = 정체 소듐 절반 + 외관 벽 + 바깥 자연대류</text>')
    save("zpipe_cell.svg", W, H, "".join(out))


# ---- 3) SHRT-17 결합 계산: Z-pipe 입구/출구 온도와 온도차 ------------------------------------
def run(zkw, flow="momentum"):
    s = S.PrimarySystem("SHRT17", flow_model="momentum" if flow == "momentum" else "prescribed")
    s.c["zpipe"] = ZPipe(**zkw)
    if flow != "momentum":
        s.flow = PrescribedFlow("SHRT17", floor_fraction=flow)
    s.init_steady()
    ts, Tin, Tout, Q = [0.0], [s.state["T_zpipe_in_K"]], [s.state["T_zpipe_out_K"]], [s.state["Q_zpipe_loss_W"]]
    t = 0.0
    while t < 900 - 1e-9:
        dt = 0.1 if t < 100 - 1e-9 else 0.5
        t = round(t + dt, 6)
        s.step(dt, t)
        if abs(t * 2 - round(t * 2)) < 1e-6:
            ts.append(t)
            Tin.append(s.state["T_zpipe_in_K"])
            Tout.append(s.state["T_zpipe_out_K"])
            Q.append(s.state["Q_zpipe_loss_W"])
    return ts, Tin, Tout, Q


def transient():
    base = run({})
    adia = run({"heat_loss": False, "structure_heat_capacity": False})
    old = run({}, 0.045)
    W, H = 900, 380
    out = []
    # 왼쪽: 온도 (기준 케이스)
    l, r, t, b = 60, 470, 30, 50
    sx = lambda x: l + (r - l) * x / 900          # noqa: E731
    sy = lambda T: H - b - (H - t - b) * (T - 360) / (160)   # noqa: E731  360~520 °C
    for TT in range(360, 521, 40):
        out.append(f'<line x1="{l}" x2="{r}" y1="{sy(TT):.1f}" y2="{sy(TT):.1f}" stroke="{LINE}"/>'
                   f'<text x="{l-6}" y="{sy(TT)+4:.1f}" text-anchor="end" font-size="12" fill="{SUB}">{TT}</text>')
    for xx in range(0, 901, 300):
        out.append(f'<text x="{sx(xx):.1f}" y="{H-b+18}" text-anchor="middle" font-size="12" fill="{SUB}">{xx}</text>')
    out.append(f'<text x="{(l+r)/2}" y="{H-12}" text-anchor="middle" font-size="12" fill="{SUB}">시간 [s]</text>'
               f'<text x="{l}" y="{t-12}" font-size="13" font-weight="bold" fill="{ACC}">기준 케이스 온도 [°C]</text>')
    ts, Ti, To, _ = base
    for arr, col, w in ((Ti, "#f59e0b", 2), (To, HOT, 2.5)):
        pts = " ".join(f"{sx(x):.1f},{sy(T-273.15):.1f}" for x, T in zip(ts, arr))
        out.append(f'<polyline points="{pts}" fill="none" stroke="{col}" stroke-width="{w}"/>')
    out.append(f'<text x="{sx(560):.1f}" y="{sy(Ti[-1]-273.15)-24:.1f}" font-size="12" fill="#b45309">Z-pipe 입구 (상부 플레넘 출구)</text>'
               f'<text x="{sx(560):.1f}" y="{sy(To[-1]-273.15)+22:.1f}" font-size="12" fill="{HOT}">Z-pipe 출구 = IHX 1차 입구</text>')
    # 오른쪽: 온도차 세 케이스
    l2, r2 = 540, 880
    sx2 = lambda x: l2 + (r2 - l2) * x / 900     # noqa: E731
    sy2 = lambda d: H - b - (H - t - b) * (d + 30) / 45          # noqa: E731  -30~+15 K
    for dd in (-30, -20, -10, 0, 10):
        out.append(f'<line x1="{l2}" x2="{r2}" y1="{sy2(dd):.1f}" y2="{sy2(dd):.1f}" stroke="{LINE if dd else "#9ca3af"}"/>'
                   f'<text x="{l2-6}" y="{sy2(dd)+4:.1f}" text-anchor="end" font-size="12" fill="{SUB}">{dd:+d}</text>')
    for xx in range(0, 901, 300):
        out.append(f'<text x="{sx2(xx):.1f}" y="{H-b+18}" text-anchor="middle" font-size="12" fill="{SUB}">{xx}</text>')
    out.append(f'<text x="{(l2+r2)/2}" y="{H-12}" text-anchor="middle" font-size="12" fill="{SUB}">시간 [s] (200 s 이후)</text>'
               f'<text x="{l2}" y="{t-12}" font-size="13" font-weight="bold" fill="{ACC}">출구 − 입구 [K]</text>')
    for (ts_, Ti_, To_, _), col, lab in ((adia, "#9ca3af", "단열 (예전 Z-pipe)"), (base, HOT, "기준"), (old, COLD, "예전 임시 유량")):
        pts = " ".join(f"{sx2(x):.1f},{sy2(o-i):.1f}" for x, i, o in zip(ts_, Ti_, To_) if x >= 200)
        out.append(f'<polyline points="{pts}" fill="none" stroke="{col}" stroke-width="2.5"/>')
        yl = sy2(To_[-1] - Ti_[-1])
        out.append(f'<text x="{r2-4}" y="{yl + (-16 if col == "#9ca3af" else -7):.1f}" text-anchor="end" font-size="12" fill="{col}">{lab} {To_[-1]-Ti_[-1]:+.1f} K</text>')
    save("zpipe_shrt17_transient.svg", W, H, "".join(out))
    print(f"기준 900 s: 입구 {base[1][-1]-273.15:.2f}, 출구 {base[2][-1]-273.15:.2f} °C, 열손실 {base[3][-1]/1e6:.3f} MW")


# ---- 4) 노드 구조도: 18칸을 두 줄로, 칸마다 Tf(소듐)와 Ts(배관), 저온풀로 가는 열 ------------------------
def nodalization():
    z = ZPipe(2)
    W, H = 900, 470
    out = ['<defs><marker id="ar" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto">'
           '<path d="M0 1L10 5L0 9z" fill="#dc2626"/></marker>'
           '<marker id="ab" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto">'
           '<path d="M0 1L10 5L0 9z" fill="#2563eb"/></marker></defs>']
    out.append(f'<text x="20" y="26" font-size="15" font-weight="bold" fill="{ACC}">Z-pipe 노드 구조 (18칸 x 온도 2개 = 상태변수 36개)</text>'
               f'<text x="20" y="46" font-size="12" fill="{SUB}">칸 i: 흐르는 소듐 Tf,i 와 이중관 덩어리 Ts,i. Tf,i-1 -> Tf,i 상류 차분, Tf -R1- Ts -R2- 저온풀</text>')
    cw, gap, x0 = 84, 10, 30
    rows = [(list(range(0, 9)), 80, False), (list(range(9, 18)), 290, True)]
    for idx, y0, rev in rows:
        order = idx[::-1] if rev else idx
        for k, i in enumerate(order):
            c = z.cells[i]
            x = x0 + k * (cw + gap)
            em = c.region == "S4"
            out.append(f'<text x="{x+cw/2}" y="{y0-8}" text-anchor="middle" font-size="12" fill="{WARN if em else SUB}">'
                       f'{c.region}{" EM" if em else ""}</text>')
            out.append(f'<rect x="{x}" y="{y0}" width="{cw}" height="40" rx="5" fill="#fee2e2" stroke="{HOT}"/>'
                       f'<text x="{x+cw/2}" y="{y0+17}" text-anchor="middle" font-size="12" font-weight="bold" fill="#7f1d1d">Tf,{i+1}</text>'
                       f'<text x="{x+cw/2}" y="{y0+32}" text-anchor="middle" font-size="11" fill="#7f1d1d">{c.L:.3f} m</text>')
            out.append(f'<line x1="{x+cw/2}" x2="{x+cw/2}" y1="{y0+40}" y2="{y0+58}" stroke="#6b7280" stroke-width="2"/>'
                       f'<text x="{x+cw/2+5}" y="{y0+53}" font-size="10" fill="{SUB}">R1</text>')
            out.append(f'<rect x="{x}" y="{y0+58}" width="{cw}" height="34" rx="5" fill="#fef3c7" stroke="#d97706"/>'
                       f'<text x="{x+cw/2}" y="{y0+79}" text-anchor="middle" font-size="12" font-weight="bold" fill="#78350f">Ts,{i+1}</text>')
            out.append(f'<line x1="{x+cw/2}" x2="{x+cw/2}" y1="{y0+92}" y2="{y0+116}" stroke="#2563eb" stroke-width="2" marker-end="url(#ab)"/>'
                       f'<text x="{x+cw/2+5}" y="{y0+108}" font-size="10" fill="{SUB}">R2</text>')
            if k < len(order) - 1:
                xa = x + cw if not rev else x + cw + gap
                xb = x + cw + gap if not rev else x + cw
                out.append(f'<line x1="{xa}" x2="{xb}" y1="{y0+20}" y2="{y0+20}" stroke="{HOT}" stroke-width="2" marker-end="url(#ar)"/>')
        out.append(f'<rect x="{x0}" y="{y0+118}" width="{9*(cw+gap)-gap}" height="20" rx="4" fill="#dbeafe"/>'
                   f'<text x="{x0+6}" y="{y0+132}" font-size="11" fill="#1e3a8a">저온풀 (T_pool, 매 스텝 system.py가 넣음) -> 칸별 열 합 = Q_to_pool</text>')
    xe = x0 + 8 * (cw + gap) + cw
    out.append(f'<path d="M{xe} 100 C {xe+40} 100 {xe+40} 310 {xe} 310" fill="none" stroke="{HOT}" stroke-width="2" marker-end="url(#ar)"/>')
    out.append(f'<text x="{x0}" y="{H-12}" font-size="12" fill="{SUB}">입구: 칸 1 (상부 플레넘 출구 1.182 m)   출구: 칸 18 Tf = IHX 1차 입구 (4.908 m)   '
               f'칸마다 2x2 식, 1번부터 차례로 풂</text>')
    save("zpipe_nodalization.svg", W, H, "".join(out))


# ---- 5) 노드 민감도: 9/18/36/72칸 -----------------------------------------------------------
def node_sensitivity():
    res = {n: run({"parts_per_region": p}) for n, p in ((9, 1), (18, 2), (36, 4), (72, 8))}
    W, H, t, b = 900, 380, 32, 50
    cols = {9: "#fbbf24", 18: HOT, 36: "#7c3aed", 72: "#111827"}
    out = []
    l, r = 60, 430
    sx = lambda x: l + (r - l) * x / 300          # noqa: E731
    sy = lambda d: H - b - (H - t - b) * (min(max(d, -130), 90) + 130) / 220   # noqa: E731  -130~+90
    for dd in (-120, -80, -40, 0, 40, 80):
        out.append(f'<line x1="{l}" x2="{r}" y1="{sy(dd):.1f}" y2="{sy(dd):.1f}" stroke="{LINE}"/>'
                   f'<text x="{l-6}" y="{sy(dd)+4:.1f}" text-anchor="end" font-size="12" fill="{SUB}">{dd}</text>')
    for xx in range(0, 301, 100):
        out.append(f'<text x="{sx(xx):.1f}" y="{H-b+18}" text-anchor="middle" font-size="12" fill="{SUB}">{xx}</text>')
    for n, (ts, Ti, To, _) in res.items():
        pts = " ".join(f"{sx(x):.1f},{sy(o-i):.1f}" for x, i, o in zip(ts, Ti, To) if x <= 300)
        out.append(f'<polyline points="{pts}" fill="none" stroke="{cols[n]}" stroke-width="{2.6 if n == 18 else 1.6}"/>')
    out.append(f'<text x="{(l+r)/2}" y="{H-12}" text-anchor="middle" font-size="12" fill="{SUB}">시간 [s]</text>'
               f'<text x="{l}" y="{t-14}" font-size="13" font-weight="bold" fill="{ACC}">출구 - 입구 [K], 0~300 s</text>')
    for k, n in enumerate((9, 18, 36, 72)):
        xx, yy = r - 170 + (k % 2) * 85, H - b - 40 + (k // 2) * 18
        out.append(f'<line x1="{xx}" x2="{xx+20}" y1="{yy}" y2="{yy}" stroke="{cols[n]}" stroke-width="2.5"/>'
                   f'<text x="{xx+25}" y="{yy+4}" font-size="12" fill="{SUB}">{n}칸</text>')
    l2, r2 = 510, 880
    sx2 = lambda x: l2 + (r2 - l2) * x / 900      # noqa: E731
    sy2 = lambda d: H - b - (H - t - b) * d / 10   # noqa: E731  0~10 K
    for dd in range(0, 11, 2):
        out.append(f'<line x1="{l2}" x2="{r2}" y1="{sy2(dd):.1f}" y2="{sy2(dd):.1f}" stroke="{LINE}"/>'
                   f'<text x="{l2-6}" y="{sy2(dd)+4:.1f}" text-anchor="end" font-size="12" fill="{SUB}">{dd}</text>')
    for xx in range(0, 901, 300):
        out.append(f'<text x="{sx2(xx):.1f}" y="{H-b+18}" text-anchor="middle" font-size="12" fill="{SUB}">{xx}</text>')
    ref = res[72]
    for n in (9, 18, 36):
        ts, Ti, To, _ = res[n]
        pts = " ".join(f"{sx2(x):.1f},{sy2(min(abs((o-i)-(o2-i2)), 10)):.1f}"
                       for x, i, o, i2, o2 in zip(ts, Ti, To, ref[1], ref[2]))
        out.append(f'<polyline points="{pts}" fill="none" stroke="{cols[n]}" stroke-width="{2.6 if n == 18 else 1.6}"/>')
    out.append(f'<text x="{(l2+r2)/2}" y="{H-12}" text-anchor="middle" font-size="12" fill="{SUB}">시간 [s]</text>'
               f'<text x="{l2}" y="{t-14}" font-size="13" font-weight="bold" fill="{ACC}">72칸 결과와의 차이 [K]</text>')
    save("zpipe_node_sensitivity.svg", W, H, "".join(out))


if __name__ == "__main__":
    profile()
    cell()
    transient()
    nodalization()
    node_sensitivity()
