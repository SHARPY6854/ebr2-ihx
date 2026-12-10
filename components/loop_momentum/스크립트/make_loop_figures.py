"""펌프, 루프 운동량 결과정리 페이지용 그림과 표 값.

실행: python components/loop_momentum/스크립트/make_loop_figures.py   (저장소 최상위에서)
결과: components/pump/도면/pump_head_curve.svg, pump_speed_shrt17.svg
      components/loop_momentum/도면/loop_schematic.svg, loop_forces_shrt17.svg
      components/loop_momentum/loop_history_shrt17.csv (매 1 s 진단값)
"""
import csv
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, ROOT)

import system as S  # noqa: E402
from components.pump.pump import smooth_head  # noqa: E402
from components.pump.팀원_원본 import pump as tm  # noqa: E402

LOOP = os.path.join(ROOT, "components", "loop_momentum")
PUMP = os.path.join(ROOT, "components", "pump")
HOT, COLD, ACC, SUB, LINE, WARN = "#dc2626", "#2563eb", "#1e3a5f", "#4b5563", "#e5e7eb", "#b45309"
FONT = 'font-family="Malgun Gothic, Apple SD Gothic Neo, sans-serif"'


def save(path, w, h, body):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" {FONT}>'
                f'<style>text{{paint-order:stroke;stroke:#fff;stroke-width:3px;stroke-linejoin:round}}</style>'
                f'<rect width="{w}" height="{h}" fill="#fff"/>{body}</svg>')
    print("저장:", os.path.relpath(path, ROOT))


def axes(out, l, r, t, b, H, xs, ys, fx, fy, xlab, title, yfmt=str):
    for y in ys:
        out.append(f'<line x1="{l}" x2="{r}" y1="{fy(y):.1f}" y2="{fy(y):.1f}" stroke="{"#9ca3af" if y == 0 else LINE}"/>'
                   f'<text x="{l-6}" y="{fy(y)+4:.1f}" text-anchor="end" font-size="12" fill="{SUB}">{yfmt(y)}</text>')
    for x in xs:
        out.append(f'<text x="{fx(x):.1f}" y="{H-b+18}" text-anchor="middle" font-size="12" fill="{SUB}">{x}</text>')
    out.append(f'<text x="{(l+r)/2}" y="{H-12}" text-anchor="middle" font-size="12" fill="{SUB}">{xlab}</text>'
               f'<text x="{l}" y="{t-14}" font-size="13" font-weight="bold" fill="{ACC}">{title}</text>')


# ---- 계통 계산 한 번, 진단값 기록 ------------------------------------------------------------
def simulate():
    s = S.PrimarySystem("SHRT17")
    s.init_steady()
    d0 = dict(s.flow.diag)
    hist = [dict(t=0.0, **d0)]
    t = 0.0
    while t < 900 - 1e-9:
        dt = 0.1 if t < 100 - 1e-9 else 0.5
        t = round(t + dt, 6)
        s.step(dt, t)
        if (t <= 100 and abs(t * 2 - round(t * 2)) < 1e-6) or abs(t - round(t)) < 1e-6:
            hist.append(dict(t=t, **s.flow.diag, T_core_out_C=s.state["T_core_out_K"] - 273.15))
    hist[0]["T_core_out_C"] = hist[1]["T_core_out_C"]
    path = os.path.join(LOOP, "loop_history_shrt17.csv")
    keys = ["t", "w1_kg_s", "w2_kg_s", "m_kg_s", "s1_rpm", "s2_rpm", "H1_Pa", "H2_Pa", "P_plenum_Pa",
            "dp_branch1_Pa", "dp_core_Pa", "dp_zpipe_Pa", "dp_ihx_Pa", "dp_rest_Pa", "B_Pa",
            "B_core", "B_upper_plenum", "B_zpipe", "B_ihx", "Re_core", "T_core_out_C"]
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(keys)
        for h in hist:
            if abs(h["t"] - round(h["t"])) < 1e-6:
                w.writerow([f"{h[k]:.6g}" for k in keys])
    print("저장:", os.path.relpath(path, ROOT))
    return s, d0, hist


# ---- 펌프 수두 곡선 -------------------------------------------------------------------------
def head_curve(d0):
    W, H, l, r, t, b = 900, 400, 70, 640, 34, 50
    fx = lambda w: l + (r - l) * (w + 50) / 350          # noqa: E731  -50~300 kg/s
    fy = lambda p: H - b - (H - t - b) * (min(max(p, -300), 450) + 300) / 750  # noqa: E731
    out = []
    axes(out, l, r, t, b, H, range(0, 301, 50), range(-300, 451, 150), fx, fy, "펌프 한 대 유량 w [kg/s]",
         "펌프 한 대 수두 H [kPa] (사양서 식 3.1, 팀원 코드)")
    out.append(f'<line x1="{fx(0):.1f}" x2="{fx(0):.1f}" y1="{t}" y2="{H-b}" stroke="#9ca3af"/>')
    cases = [(870, "#111827", "870 rpm (정격)"), (799, HOT, "799 rpm (t = 0)"), (435, "#f97316", "435 rpm (50 %)"),
             (174, "#eab308", "174 rpm (20 %)"), (0, COLD, "0 rpm (멈춤)")]
    for rpm, col, lab in cases:
        pts = " ".join(f"{fx(w):.1f},{fy(smooth_head(rpm, w)/1e3):.1f}" for w in [x * 1.0 for x in range(-50, 301, 2)])
        out.append(f'<polyline points="{pts}" fill="none" stroke="{col}" stroke-width="{2.6 if rpm == 799 else 1.8}"/>')
        we = 300
        while smooth_head(rpm, we) / 1e3 < -290:
            we -= 2
        out.append(f'<text x="{fx(we)+6:.1f}" y="{fy(smooth_head(rpm, we)/1e3)+{174: -14, 0: 10}.get(rpm, 4):.1f}" font-size="12" fill="{col}">{lab}</text>')
    # 운전점
    out.append(f'<circle cx="{fx(233.2):.1f}" cy="{fy(299.9):.1f}" r="6" fill="{HOT}" stroke="#fff" stroke-width="2"/>'
               f'<text x="{fx(233.2)-10:.1f}" y="{fy(299.9)+24:.1f}" text-anchor="end" font-size="12" fill="{HOT}">t = 0 운전점 233 kg/s, 300 kPa</text>'
               f'<circle cx="{fx(250.2):.1f}" cy="{fy(358.5):.1f}" r="5" fill="#111827"/>'
               f'<text x="{fx(250.2)-4:.1f}" y="{fy(358.5)-14:.1f}" text-anchor="start" font-size="12" fill="#111827">정격점 250.2 kg/s, 358.5 kPa</text>')
    out.append(f'<text x="{fx(-40):.1f}" y="{fy(-200):.1f}" font-size="12" fill="{COLD}">멈춘 펌프(0 rpm)는 흐름을 막는 저항 (수두 음수)</text>'
               f'<text x="{fx(-40):.1f}" y="{fy(-235):.1f}" font-size="12" fill="{SUB}">꺾이는 곳: 사양서 식 3.5의 영역 경계 (s = 0.55 w)</text>')
    save(os.path.join(PUMP, "도면", "pump_head_curve.svg"), W, H, "".join(out))


# ---- 펌프 회전수와 수두 시간이력 ------------------------------------------------------------
def speed_fig(s, hist):
    W, H, t, b = 900, 380, 34, 50
    p = s.c["pump"]
    out = []
    l, r = 70, 430
    fx = lambda x: l + (r - l) * x / 60             # noqa: E731
    fy = lambda v: H - b - (H - t - b) * v / 900    # noqa: E731
    axes(out, l, r, t, b, H, range(0, 61, 10), range(0, 901, 150), fx, fy, "시간 [s]", "펌프 회전수 [rpm], 0~60 s")
    ts = [x * 0.25 for x in range(0, 241)]
    for i, col in ((1, HOT), (2, COLD)):
        pts = " ".join(f"{fx(x):.1f},{fy(p.csv_speed_rpm(x, i)):.1f}" for x in ts)
        out.append(f'<polyline points="{pts}" fill="none" stroke="{col}" stroke-width="2.4"/>')
    pts = " ".join(f"{fx(x):.1f},{fy(p.speed_rpm(x, 2)):.1f}" for x in ts)
    out.append(f'<polyline points="{pts}" fill="none" stroke="{COLD}" stroke-width="1.6" stroke-dasharray="6 4"/>')
    out.append(f'<text x="{fx(14):.1f}" y="{fy(560):.1f}" font-size="12" fill="{HOT}">펌프 #1 (CSV)</text>'
               f'<text x="{fx(14):.1f}" y="{fy(500):.1f}" font-size="12" fill="{COLD}">펌프 #2 CSV (실선), x1.044 (점선)</text>'
               f'<text x="{fx(36):.1f}" y="{fy(120):.1f}" font-size="12" fill="{SUB}">#1은 42 s, #2는 51 s에 멈춤</text>')
    l2, r2 = 510, 880
    fx2 = lambda x: l2 + (r2 - l2) * x / 60          # noqa: E731
    fy2 = lambda v: H - b - (H - t - b) * (v + 20) / 320   # noqa: E731  -20~300 kPa
    axes(out, l2, r2, t, b, H, range(0, 61, 10), range(0, 301, 50), fx2, fy2, "시간 [s]", "펌프 수두 [kPa], 0~60 s")
    for key, col in (("H1_Pa", HOT), ("H2_Pa", COLD)):
        pts = " ".join(f"{fx2(h['t']):.1f},{fy2(h[key]/1e3):.1f}" for h in hist if h["t"] <= 60)
        out.append(f'<polyline points="{pts}" fill="none" stroke="{col}" stroke-width="2.4"/>')
    pts = " ".join(f"{fx2(h['t']):.1f},{fy2(h['P_plenum_Pa']/1e3):.1f}" for h in hist if h["t"] <= 60)
    out.append(f'<polyline points="{pts}" fill="none" stroke="#111827" stroke-width="1.6" stroke-dasharray="5 4"/>')
    out.append(f'<text x="{fx2(12):.1f}" y="{fy2(200):.1f}" font-size="12" fill="{SUB}">빨강 #1, 파랑 #2 수두</text>'
               f'<text x="{fx2(12):.1f}" y="{fy2(180):.1f}" font-size="12" fill="#111827">점선: 입구 플레넘 압력</text>')
    save(os.path.join(PUMP, "도면", "pump_speed_shrt17.svg"), W, H, "".join(out))


# ---- 루프 구조도 --------------------------------------------------------------------------
def schematic(d0, lm):
    W, H = 900, 430
    o = ['<defs><marker id="a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto">'
         '<path d="M0 1L10 5L0 9z" fill="#374151"/></marker></defs>']

    def box(x, y, w, h, fill, stroke, t1, t2="", t3=""):
        o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{fill}" stroke="{stroke}" stroke-width="1.6"/>'
                 f'<text x="{x+w/2}" y="{y+20}" text-anchor="middle" font-size="13" font-weight="bold" fill="#111827">{t1}</text>')
        if t2:
            o.append(f'<text x="{x+w/2}" y="{y+38}" text-anchor="middle" font-size="12" fill="{SUB}">{t2}</text>')
        if t3:
            o.append(f'<text x="{x+w/2}" y="{y+54}" text-anchor="middle" font-size="12" fill="{SUB}">{t3}</text>')

    def arr(x1, y1, x2, y2):
        o.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#374151" stroke-width="2" marker-end="url(#a)"/>')

    o.append(f'<text x="20" y="26" font-size="15" font-weight="bold" fill="{ACC}">루프 운동량: 펌프 분기 2개 + 공통 루프 1개 (t = 0 값)</text>')
    box(20, 170, 120, 70, "#dbeafe", COLD, "저온풀", f"{lm.T_pool-273.15:.1f} °C", "흡입 기준 압력 0")
    box(190, 70, 170, 64, "#fee2e2", HOT, "펌프 #1 분기", f"H {d0['H1_Pa']/1e3:.1f} − 배관 {d0['dp_branch1_Pa']/1e3:.1f} kPa", f"w1 = {d0['w1_kg_s']:.1f} kg/s")
    box(190, 276, 170, 64, "#fee2e2", HOT, "펌프 #2 분기", f"H {d0['H2_Pa']/1e3:.1f} − 배관 {lm.branch_dp(d0['w2_kg_s'])/1e3:.1f} kPa", f"w2 = {d0['w2_kg_s']:.1f} kg/s")
    box(410, 170, 140, 70, "#f3f4f6", "#6b7280", "입구 플레넘", f"P_pl = {d0['P_plenum_Pa']/1e3:.1f} kPa", "두 분기가 만나는 곳")
    box(600, 70, 280, 64, "#fef3c7", "#d97706", "노심 → 상부 플레넘 → Z-pipe → IHX", f"손실 {(d0['dp_core_Pa']+d0['dp_zpipe_Pa']+d0['dp_ihx_Pa']+d0['dp_rest_Pa'])/1e3:.1f} kPa", f"m = w1 + w2 = {d0['m_kg_s']:.1f} kg/s")
    box(600, 276, 280, 64, "#ecfdf5", "#15803d", "부력 B (뜨거운 다리가 가벼움)", f"B = {d0['B_Pa']/1e3:.2f} kPa (t = 0)", "자연순환 때는 이것이 유일한 구동력")
    arr(140, 195, 190, 110)
    arr(140, 215, 190, 300)
    arr(360, 102, 410, 190)
    arr(360, 308, 410, 222)
    arr(550, 190, 600, 110)
    o.append(f'<path d="M880 134 C 900 200 900 250 880 276" fill="none" stroke="#374151" stroke-width="2"/>')
    o.append(f'<path d="M600 330 C 400 400 200 400 80 242" fill="none" stroke="#374151" stroke-width="2" marker-end="url(#a)"/>'
             f'<text x="330" y="402" text-anchor="middle" font-size="12" fill="{SUB}">IHX 출구 → 저온풀 (돌아옴)</text>')
    o.append(f'<text x="410" y="270" font-size="12" fill="{SUB}">두 분기의 P_pl이 같아야 한다</text>')
    save(os.path.join(LOOP, "도면", "loop_schematic.svg"), W, H, "".join(o))


# ---- 힘의 시간이력: 펌프 수두 vs 부력 vs 유량 -------------------------------------------------
def forces(hist):
    W, H, t, b = 900, 380, 34, 50
    out = []
    l, r = 70, 430
    fx = lambda x: l + (r - l) * x / 900            # noqa: E731
    fy = lambda v: H - b - (H - t - b) * (v + 0.4) / 1.8   # noqa: E731  -0.4~1.4 kPa
    axes(out, l, r, t, b, H, range(0, 901, 300), [-0.4, 0, 0.4, 0.8, 1.2], fx, fy, "시간 [s]",
         "부력 [kPa]과 구간별 몫", yfmt=lambda v: f"{v:.1f}")
    cols = {"B_Pa": "#111827", "B_zpipe": HOT, "B_ihx": COLD, "B_upper_plenum": "#f97316", "B_core": "#a855f7"}
    labs = {"B_Pa": "합계", "B_zpipe": "Z-pipe", "B_ihx": "IHX", "B_upper_plenum": "상부 플레넘", "B_core": "노심 가열부"}
    for k, c in cols.items():
        pts = " ".join(f"{fx(h['t']):.1f},{fy(h[k]/1e3):.1f}" for h in hist)
        out.append(f'<polyline points="{pts}" fill="none" stroke="{c}" stroke-width="{2.6 if k == "B_Pa" else 1.6}"/>')
    for n, k in enumerate(cols):
        out.append(f'<line x1="{l+10+(n%3)*120}" x2="{l+28+(n%3)*120}" y1="{t+8+(n//3)*17}" y2="{t+8+(n//3)*17}" stroke="{cols[k]}" stroke-width="2.5"/>'
                   f'<text x="{l+32+(n%3)*120}" y="{t+12+(n//3)*17}" font-size="12" fill="{SUB}">{labs[k]}</text>')
    l2, r2 = 510, 880
    fx2 = lambda x: l2 + (r2 - l2) * x / 900        # noqa: E731
    fy2 = lambda v: H - b - (H - t - b) * (v + 6) / 22    # noqa: E731  -6~16 kg/s
    axes(out, l2, r2, t, b, H, range(0, 901, 300), range(-4, 17, 4), fx2, fy2, "시간 [s]", "펌프별 유량 [kg/s] (확대)")
    for k, c, lab in (("w1_kg_s", HOT, "펌프 #1"), ("w2_kg_s", COLD, "펌프 #2")):
        pts = " ".join(f"{fx2(h['t']):.1f},{fy2(max(min(h[k], 16), -6)):.1f}" for h in hist if h["t"] >= 20)
        out.append(f'<polyline points="{pts}" fill="none" stroke="{c}" stroke-width="2.2"/>')
    mn = min(hist, key=lambda h: h["w1_kg_s"])
    out.append(f'<text x="{fx2(80):.1f}" y="{fy2(-2.4):.1f}" font-size="12" fill="{HOT}">{mn["t"]:.0f} s: #1로 역류 {mn["w1_kg_s"]:.1f} kg/s</text>'
               f'<text x="{fx2(450):.1f}" y="{fy2(9.5):.1f}" font-size="12" fill="{SUB}">자연순환: 두 펌프 각 약 6~7 kg/s</text>')
    save(os.path.join(LOOP, "도면", "loop_forces_shrt17.svg"), W, H, "".join(out))


def main():
    s, d0, hist = simulate()
    head_curve(d0)
    speed_fig(s, hist)
    schematic(d0, s.flow)
    forces(hist)
    late = [h for h in hist if h["t"] >= 400]
    print("t0 진단:", {k: round(v, 3) for k, v in d0.items()})
    print("후반 평균 B [Pa]", sum(h["B_Pa"] for h in late) / len(late), "Re_core 900 s", hist[-1]["Re_core"])
    mn = min(hist, key=lambda h: h["w1_kg_s"])
    print("w1 최소", mn["t"], mn["w1_kg_s"])
    for tt in (0, 10, 30, 45, 60, 100, 300, 900):
        h = min(hist, key=lambda x: abs(x["t"] - tt))
        print(tt, {k: round(h[k], 2) for k in ("m_kg_s", "P_plenum_Pa", "dp_core_Pa", "dp_zpipe_Pa", "dp_ihx_Pa", "dp_rest_Pa", "B_Pa", "Re_core", "H1_Pa", "H2_Pa")})


if __name__ == "__main__":
    main()
