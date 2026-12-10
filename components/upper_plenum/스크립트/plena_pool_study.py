"""상부 플레넘, 하부 플레넘, 저온풀: SHRT-17 계통 결합 민감도와 그림.

실행: python components/upper_plenum/스크립트/plena_pool_study.py   (저장소 최상위에서)
결과: components/upper_plenum/plena_pool_결과.csv (케이스별 지표)
      components/upper_plenum/도면/upper_plenum_nodalization.svg, upper_plenum_shrt17.svg
      components/lower_plenum/도면/lower_plenum_nodalization.svg, lower_plenum_shrt17.svg
      components/cold_pool/도면/cold_pool_nodalization.svg, cold_pool_shrt17.svg
"""
import csv
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "components", "loop_momentum", "스크립트"))

import system as S  # noqa: E402
from components.cold_pool import cold_pool as CP  # noqa: E402
from components.lower_plenum import lower_plenum as LP  # noqa: E402
from components.upper_plenum import upper_plenum as UP  # noqa: E402
from make_loop_figures import ACC, COLD, HOT, LINE, SUB, axes, save  # noqa: E402

C = os.path.join(ROOT, "components")
GRAY, ORANGE, GREEN, PURPLE = "#9ca3af", "#f97316", "#15803d", "#7c3aed"


def load(name, col):
    rows = list(csv.DictReader(open(os.path.join(ROOT, "실측", name), encoding="utf-8")))
    k = list(rows[0].keys())
    return [float(r[k[0]]) for r in rows], [float(r[col if col else k[1]]) for r in rows]


MT, MW = load("SHRT17_pump2_flow_판독.csv", None)
CT, CTK = load("SHRT17_core_outlet_판독.csv", "T_core_outlet_K")
# ANL/NSE-22/11 (2022) 그림 5.4 벡터 추출: 입구 플레넘 실측, ANL Z-pipe 입구 계산값
IT, IHP = load("SHRT17_inlet_plena_ANL22.csv", "T_HP_inlet_K")
_, ILP = load("SHRT17_inlet_plena_ANL22.csv", "T_LP_inlet_K")
AT, AZ = load("SHRT17_ANL22_predicted.csv", "T_zpipe_inlet_pred_K")
# 실측 기준값: 0~30 s 평균 (한 점은 잡음이 0.5 K 넘게 튄다. 30 s까지 저온풀은 아직 변하지 않음)
IHP0 = sum(v for t, v in zip(IT, IHP) if t <= 30) / sum(1 for t in IT if t <= 30)
ILP0 = sum(v for t, v in zip(IT, ILP) if t <= 30) / sum(1 for t in IT if t <= 30)


def run(dt_scale=1.0, n_layers=None, profiles=(), **kw):
    s = S.PrimarySystem("SHRT17", **kw)
    if n_layers:
        s.pool = CP.StratifiedPool(S.T_POOL_SPEC_K, n_layers=n_layers, D_eff_m2_s=kw.get("pool_D_eff", 1e-3))
        s.c["cold_pool"] = s.pool
        s.flow.c["cold_pool"] = s.pool
    s.init_steady()
    H = [(0.0, dict(s.state, **s.flow.diag))]
    prof = {}
    if 0.0 in profiles and hasattr(s.pool, "Tl"):
        prof[0.0] = list(s.pool.Tl)
    t = 0.0
    while t < 900 - 1e-9:
        dt = (0.1 if t < 100 - 1e-9 else 0.5) * dt_scale
        t = round(t + dt, 6)
        s.step(dt, t)
        H.append((t, dict(s.state)))
        for tp in profiles:
            if abs(t - tp) < 1e-6 and hasattr(s.pool, "Tl"):
                prof[tp] = list(s.pool.Tl)
    return s, H, prof


def at(H, tt, k):
    return min(H, key=lambda h: abs(h[0] - tt))[1][k]


def metrics(H):
    def rmse(ts, vs, k):
        e = [(at(H, a, k) - b) ** 2 for a, b in zip(ts, vs)]
        return (sum(e) / len(e)) ** 0.5
    w60 = [(a, b) for a, b in zip(MT, MW) if a >= 60]
    w400 = [(a, b) for a, b in zip(MT, MW) if a >= 400]
    c20 = [(a, b) for a, b in zip(CT, CTK) if a >= 20]
    h0, l0 = at(H, 0, "T_HP_K"), at(H, 0, "T_LP_K")

    def drmse(ts, vs, k, x0, m0):
        e = [((at(H, a, k) - x0) - (b - m0)) ** 2 for a, b in zip(ts, vs)]
        return (sum(e) / len(e)) ** 0.5
    return {
        "w2_60s": at(H, 60, "w2_kg_s"), "w2_100s": at(H, 100, "w2_kg_s"), "w2_200s": at(H, 200, "w2_kg_s"),
        "w2_400s": at(H, 400, "w2_kg_s"), "w2_900s": at(H, 900, "w2_kg_s"),
        "RMSE_w2_60_900": rmse(*zip(*w60), "w2_kg_s"), "RMSE_w2_400_900": rmse(*zip(*w400), "w2_kg_s"),
        "RMSE_TA_20_900_K": rmse(*zip(*c20), "T_upper_A_K"),
        "RMSE_dHP_K": drmse(IT, IHP, "T_HP_K", h0, IHP0), "RMSE_dLP_K": drmse(IT, ILP, "T_LP_K", l0, ILP0),
        "dHP_900s_K": at(H, 900, "T_HP_K") - h0, "dLP_900s_K": at(H, 900, "T_LP_K") - l0,
        "T_A_max_C": max(h[1]["T_upper_A_K"] for h in H) - 273.15,
        "T_zpipe_in_150s_C": at(H, 150, "T_zpipe_in_K") - 273.15,
        "T_suction_900s_C": at(H, 900, "T_pool_K") - 273.15,
        "T_HP_900s_C": at(H, 900, "T_HP_K") - 273.15, "T_LP_900s_C": at(H, 900, "T_LP_K") - 273.15,
        "T_pool_top_900s_C": at(H, 900, "T_pool_top_K") - 273.15 if "T_pool_top_K" in H[-1][1] else float("nan"),
        "T_pool_bottom_900s_C": at(H, 900, "T_pool_bottom_K") - 273.15 if "T_pool_bottom_K" in H[-1][1] else float("nan"),
    }


BASE = "기준 (상부 2구역, 하부 고압/저압, 혼합 풀)"
STRAT = "성층 풀 24층 D 1e-3"
CASES = [
    (BASE, {}),
    ("예전: 상부/하부 체적 없음, 혼합 풀", dict(upper_mode="none", lower_volume_scale=0.0)),
    ("상부만 바꿈 (하부 없음)", dict(lower_volume_scale=0.0, upper_mode="two_zone")),
    ("상부 1구역 (같은 부피)", dict(upper_mode="one_zone")),
    ("상부 부피 x0.5", dict(upper_volume_scale=0.5)),
    ("상부 부피 x1.5", dict(upper_volume_scale=1.5)),
    ("상부 벽 열용량 h 50", dict(upper_wall_h=50.0)),
    ("상부 벽 열용량 h 700 (ANL SHRT-45R)", dict(upper_wall_h=700.0)),
    ("하부 부피 x0", dict(lower_volume_scale=0.0)),
    ("하부 부피 x2", dict(lower_volume_scale=2.0)),
    ("하부 부피 x1.47 (ANL 2022 부피 근처)", dict(lower_volume_scale=1.47)),
    (STRAT, dict(pool_model="stratified")),
    ("성층 풀 D 0", dict(pool_model="stratified", pool_D_eff=0.0)),
    ("성층 풀 D 1e-2", dict(pool_model="stratified", pool_D_eff=1e-2)),
    ("성층 풀 D 1e-1", dict(pool_model="stratified", pool_D_eff=1e-1)),
    ("성층 풀 12층", dict(pool_model="stratified", n_layers=12)),
    ("성층 풀 48층", dict(pool_model="stratified", n_layers=48)),
    ("시간간격 절반", dict(dt_scale=0.5)),
]


def run_cases():
    out, keep = [], {}
    for name, kw in CASES:
        kw = dict(kw)
        uvs = kw.pop("upper_volume_scale", None)
        if uvs is not None:
            orig = UP.UpperPlenum.__init__

            def patched(self, *a, _o=orig, _v=uvs, **k):
                k["volume_scale"] = _v
                _o(self, *a, **k)
            UP.UpperPlenum.__init__ = patched
        try:
            s, H, prof = run(profiles=(0.0, 60.0, 300.0, 900.0), **kw)
        finally:
            if uvs is not None:
                UP.UpperPlenum.__init__ = orig
        m = metrics(H)
        out.append({"case": name, **{k: round(v, 3) for k, v in m.items()}})
        print(name, {k: round(v, 2) for k, v in m.items()})
        keep[name] = (s, H, prof)
    path = os.path.join(C, "upper_plenum", "plena_pool_결과.csv")
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    print("저장:", os.path.relpath(path, ROOT))
    return keep


# ---- 그림 -------------------------------------------------------------------------------------
def up_nodal():
    W, H = 900, 400
    sx = lambda r: 450 + r * 150          # noqa: E731  반지름 m -> px
    sz = lambda z: 355 - (z - 0.3) * 130  # noqa: E731
    o = [f'<text x="20" y="26" font-size="15" font-weight="bold" fill="{ACC}">상부 플레넘: 구역 2개 직렬 (사양서 그림 5.2.4.1)</text>',
         '<defs><marker id="a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto">'
         '<path d="M0 1L10 5L0 9z" fill="#374151"/></marker></defs>']
    rA, rB = UP.D_A_M / 2, UP.D_B_M / 2
    # 차폐체
    o.append(f'<rect x="{sx(-1.797)}" y="{sz(2.531)}" width="{sx(1.797)-sx(-1.797)}" height="{sz(0.3)-sz(2.531)}" fill="#f3f4f6" stroke="#d1d5db"/>')
    # 노심
    o.append(f'<rect x="{sx(-rA)}" y="{sz(1.182)}" width="{sx(rA)-sx(-rA)}" height="{sz(0.3)-sz(1.182)}" fill="#fde68a" stroke="#d97706"/>'
             f'<text x="450" y="{sz(0.6)}" text-anchor="middle" font-size="13" fill="#92400e">노심 집합체</text>')
    for side in (-1, 1):
        x0, x1 = sorted((sx(side * rA), sx(side * rB)))
        o.append(f'<rect x="{x0}" y="{sz(1.655)}" width="{x1-x0}" height="{sz(0.814)-sz(1.655)}" fill="#fed7aa" stroke="{ORANGE}" stroke-width="1.6"/>')
    o.append(f'<rect x="{sx(-rA)}" y="{sz(1.655)}" width="{sx(rA)-sx(-rA)}" height="{sz(1.182)-sz(1.655)}" fill="#fecaca" stroke="{HOT}" stroke-width="1.6"/>'
             f'<text x="450" y="{sz(1.48)}" text-anchor="middle" font-size="13" font-weight="bold" fill="#111827">구역 A  {UP.V_A_M3:.2f} m³</text>'
             f'<text x="450" y="{sz(1.30)}" text-anchor="middle" font-size="12" fill="{SUB}">노심 바로 위 (T_A, 실측 "core outlet"과 비교)</text>'
             f'<text x="{sx(1.01)}" y="{sz(1.0)}" text-anchor="middle" font-size="12" font-weight="bold" fill="#111827">구역 B</text>'
             f'<text x="{sx(1.01)}" y="{sz(0.9)}" text-anchor="middle" font-size="12" fill="{SUB}">{UP.V_B_M3:.2f} m³</text>')
    # Z-pipe 출구
    o.append(f'<rect x="{sx(rB)}" y="{sz(1.35)}" width="{sx(1.797)-sx(rB)+60}" height="{sz(1.01)-sz(1.35)}" fill="#fee2e2" stroke="{HOT}"/>'
             f'<text x="{sx(1.797)+8}" y="{sz(1.182)+4}" font-size="12" fill="{HOT}">Z-pipe 입구 (T_B)</text>')
    o.append(f'<line x1="450" y1="{sz(0.95)}" x2="450" y2="{sz(1.25)}" stroke="#374151" stroke-width="2" marker-end="url(#a)"/>'
             f'<line x1="{sx(0.5)}" y1="{sz(1.55)}" x2="{sx(0.98)}" y2="{sz(1.55)}" stroke="#374151" stroke-width="2" marker-end="url(#a)"/>'
             f'<line x1="{sx(1.01)}" y1="{sz(1.48)}" x2="{sx(1.01)}" y2="{sz(1.25)}" stroke="#374151" stroke-width="2" marker-end="url(#a)"/>')
    for z in (0.814, 1.182, 1.655, 2.531):
        o.append(f'<line x1="{sx(-1.797)-6}" x2="{sx(-1.797)}" y1="{sz(z)}" y2="{sz(z)}" stroke="{SUB}"/>'
                 f'<text x="{sx(-1.797)-10}" y="{sz(z)+4}" text-anchor="end" font-size="12" fill="{SUB}">{z:.3f} m</text>')
    o.append(f'<text x="{sx(-1.6)}" y="{sz(2.2)}" font-size="12" fill="{SUB}">차폐체/덮개</text>'
             f'<text x="20" y="{H-12}" font-size="12" fill="{SUB}">지름 A 1.727 m, B 2.311 m (그림 값, 본문의 86.36/115.57 cm는 반지름). 노심 출구 → A → B → Z-pipe, 각 구역 완전 혼합</text>')
    save(os.path.join(C, "upper_plenum", "도면", "upper_plenum_nodalization.svg"), W, H, "".join(o))


def up_result(keep):
    base = keep[CASES[0][0]][1]
    old = keep[CASES[1][0]][1]
    W, H, t, b = 900, 380, 34, 50
    out = []
    l, r = 70, 430
    fx = lambda x: l + (r - l) * x / 900                  # noqa: E731
    fy = lambda v: H - b - (H - t - b) * (v - 360) / 220   # noqa: E731  360~580 °C
    axes(out, l, r, t, b, H, range(0, 901, 300), range(360, 581, 40), fx, fy, "시간 [s]", "온도 [°C]")
    def line(Hh, k, col, w=2.2, dash=""):
        pts = " ".join(f"{fx(h[0]):.1f},{fy(min(h[1][k]-273.15, 580)):.1f}" for h in Hh[::5])
        return f'<polyline points="{pts}" fill="none" stroke="{col}" stroke-width="{w}" {dash}/>'
    out.append(line(base, "T_core_out_K", GRAY, 1.4, 'stroke-dasharray="4 3"'))
    out.append(line(base, "T_upper_A_K", HOT, 2.4))
    out.append(line(base, "T_zpipe_in_K", ORANGE, 2.0))
    out.append(line(old, "T_zpipe_in_K", "#cbd5e1", 1.6))
    pts = " ".join(f"{fx(a):.1f},{fy(v-273.15):.1f}" for a, v in zip(AT, AZ))
    out.append(f'<polyline points="{pts}" fill="none" stroke="{PURPLE}" stroke-width="1.8" stroke-dasharray="6 3"/>')
    out += [f'<circle cx="{fx(a):.1f}" cy="{fy(v-273.15):.1f}" r="3" fill="#111827"/>' for a, v in zip(CT, CTK)]
    lg = [("#111827", "실측 core outlet (판독)"), (HOT, "구역 A"), (ORANGE, "구역 B = Z-pipe 입구"),
          (PURPLE, "ANL 2022 Z-pipe 입구 (계산)"), (GRAY, "노심 출구 (열용량 없음)"), ("#cbd5e1", "예전 Z-pipe 입구 (체적 없음)")]
    for i, (c, s) in enumerate(lg):
        out.append(f'<line x1="{r-175}" x2="{r-157}" y1="{t+6+i*16}" y2="{t+6+i*16}" stroke="{c}" stroke-width="2.5"/>'
                   f'<text x="{r-152}" y="{t+10+i*16}" font-size="11" fill="{SUB}">{s}</text>')
    l2, r2 = 510, 880
    fx2 = lambda x: l2 + (r2 - l2) * x / 900          # noqa: E731
    fy2 = lambda v: H - b - (H - t - b) * v / 14       # noqa: E731
    axes(out, l2, r2, t, b, H, range(0, 901, 300), range(0, 15, 2), fx2, fy2, "시간 [s]", "펌프 #2 유량 [kg/s]")
    for Hh, col, lab in ((old, "#cbd5e1", "예전 (체적 없음)"), (base, HOT, "기준 (플레넘, 성층 풀)")):
        pts = " ".join(f"{fx2(h[0]):.1f},{fy2(min(h[1]['w2_kg_s'], 14)):.1f}" for h in Hh[::5] if h[0] >= 20)
        out.append(f'<polyline points="{pts}" fill="none" stroke="{col}" stroke-width="2.2"/>')
    out += [f'<circle cx="{fx2(a):.1f}" cy="{fy2(v):.1f}" r="3" fill="#111827"/>' for a, v in zip(MT, MW)]
    out.append(f'<text x="{fx2(420):.1f}" y="{fy2(11.5):.1f}" font-size="12" fill="{SUB}">점: 실측, 회색: 예전, 빨강: 기준</text>')
    save(os.path.join(C, "upper_plenum", "도면", "upper_plenum_shrt17.svg"), W, H, "".join(out))


def lp_nodal():
    W, H = 900, 260
    o = ['<defs><marker id="a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto">'
         '<path d="M0 1L10 5L0 9z" fill="#374151"/></marker></defs>',
         f'<text x="20" y="26" font-size="15" font-weight="bold" fill="{ACC}">하부(입구) 플레넘: 고압, 저압 두 탱크 나란히</text>']

    def box(x, y, w, h, fill, st, t1, t2="", t3=""):
        o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{fill}" stroke="{st}" stroke-width="1.6"/>'
                 f'<text x="{x+w/2}" y="{y+20}" text-anchor="middle" font-size="13" font-weight="bold" fill="#111827">{t1}</text>'
                 f'<text x="{x+w/2}" y="{y+38}" text-anchor="middle" font-size="12" fill="{SUB}">{t2}</text>'
                 f'<text x="{x+w/2}" y="{y+54}" text-anchor="middle" font-size="12" fill="{SUB}">{t3}</text>')

    def arr(x1, y1, x2, y2, lab=""):
        o.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#374151" stroke-width="2" marker-end="url(#a)"/>')
        if lab:
            o.append(f'<text x="{(x1+x2)/2}" y="{(y1+y2)/2-6}" text-anchor="middle" font-size="12" fill="{SUB}">{lab}</text>')
    box(20, 100, 150, 64, "#dbeafe", COLD, "펌프 토출", "T_흡입", "m = 펌프 유량 − 누설")
    box(300, 50, 220, 64, "#e0f2fe", COLD, "고압 플레넘 (1~7열)", f"부피 {LP.V_HP_M3:.2f} m³", "T_HP")
    box(300, 160, 220, 64, "#e0f2fe", COLD, "저압 플레넘 (8~16열)", f"부피 {LP.V_LP_M3:.2f} m³", "T_LP")
    box(660, 100, 220, 64, "#fef3c7", "#d97706", "노심 입구", "0.85 T_HP + 0.15 T_LP", "(노심이 한 채널이라 섞음)")
    arr(170, 120, 300, 82, "85 %")
    arr(170, 145, 300, 192, "15 %")
    arr(520, 82, 660, 122)
    arr(520, 192, 660, 145)
    o.append(f'<text x="20" y="{H-12}" font-size="12" fill="{SUB}">부피는 사양서 그림 5.2.3.2에서 읽은 대략값 (±30 %). 각 플레넘 완전 혼합. 배관 수송 지연, 배관-풀 열교환은 없음</text>')
    save(os.path.join(C, "lower_plenum", "도면", "lower_plenum_nodalization.svg"), W, H, "".join(o))


def lp_result(keep):
    base = keep[BASE][1]
    strat = keep[STRAT][1]
    W, H, t, b = 900, 360, 34, 50
    out = []
    l, r = 70, 860
    fx = lambda x: l + (r - l) * x / 900                  # noqa: E731
    fy = lambda v: H - b - (H - t - b) * (v + 4) / 6       # noqa: E731  -4 ~ +2 K
    axes(out, l, r, t, b, H, range(0, 901, 150), [-4, -3, -2, -1, 0, 1, 2], fx, fy, "시간 [s]",
         "t = 0 대비 온도 변화 [K]", yfmt=lambda v: f"{v:+d}" if v else "0")
    out += [f'<circle cx="{fx(a):.1f}" cy="{fy(v-IHP0):.1f}" r="2.6" fill="{COLD}"/>' for a, v in zip(IT, IHP)]
    out += [f'<rect x="{fx(a)-2.3:.1f}" y="{fy(v-ILP0)-2.3:.1f}" width="4.6" height="4.6" fill="{PURPLE}"/>' for a, v in zip(IT, ILP)]
    for Hh, k, col, w, dash in ((base, "T_HP_K", COLD, 2.4, ""), (base, "T_LP_K", PURPLE, 2.4, ""),
                                (strat, "T_HP_K", "#93c5fd", 1.8, 'stroke-dasharray="6 3"'), (strat, "T_LP_K", "#c4b5fd", 1.8, 'stroke-dasharray="6 3"')):
        x0 = Hh[0][1][k]
        pts = " ".join(f"{fx(h[0]):.1f},{fy(h[1][k]-x0):.1f}" for h in Hh[::5])
        out.append(f'<polyline points="{pts}" fill="none" stroke="{col}" stroke-width="{w}" {dash}/>')
    lg = ((COLD, "고압: 실측 점, 계산 실선 (혼합 풀, 기준)"), (PURPLE, "저압: 실측 네모, 계산 실선 (기준)"),
          ("#93c5fd", "고압 계산, 성층 풀 D 1e-3 (점선)"), ("#c4b5fd", "저압 계산, 성층 풀 D 1e-3 (점선)"))
    for i, (c, s_) in enumerate(lg):
        out.append(f'<line x1="{l+16}" x2="{l+34}" y1="{t+8+i*16}" y2="{t+8+i*16}" stroke="{c}" stroke-width="2.5"/>'
                   f'<text x="{l+40}" y="{t+12+i*16}" font-size="12" fill="{SUB}">{s_}</text>')
    out.append(f'<text x="{r-4}" y="{H-b-8}" text-anchor="end" font-size="11" fill="{SUB}">실측: ANL/NSE-22/11 그림 5.4 (벡터 추출). 기준값(0~30 s 평균): 실측 고압 {IHP0:.1f}, 저압 {ILP0:.1f} K, 계산 {base[0][1]["T_HP_K"]:.1f} K</text>')
    save(os.path.join(C, "lower_plenum", "도면", "lower_plenum_shrt17.svg"), W, H, "".join(out))


def pool_nodal(sp):
    W, H = 900, 470
    z0, z1 = CP.Z_TANK_BOTTOM_M, CP.Z_TANK_TOP_M
    sz = lambda z: 440 - (z - z0) / (z1 - z0) * 400     # noqa: E731
    sx = lambda r: 330 + r * 38                          # noqa: E731
    R = CP.D_TANK_M / 2
    o = [f'<text x="20" y="22" font-size="15" font-weight="bold" fill="{ACC}">저온풀: {sp.n}층 성층 모델 (높이 단면, 축척 대략)</text>',
         '<defs><marker id="a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto">'
         '<path d="M0 1L10 5L0 9z" fill="#374151"/></marker></defs>']
    o.append(f'<rect x="{sx(-R)}" y="{sz(sp.z_top)}" width="{sx(R)-sx(-R)}" height="{sz(z0)-sz(sp.z_top)}" fill="#dbeafe" stroke="{COLD}" stroke-width="1.6"/>')
    for ze in sp.z_edges[1:-1]:
        o.append(f'<line x1="{sx(-R)}" x2="{sx(R)}" y1="{sz(ze):.1f}" y2="{sz(ze):.1f}" stroke="#93c5fd" stroke-width="0.7"/>')
    o.append(f'<rect x="{sx(-1.797)}" y="{sz(2.531)}" width="{sx(1.797)-sx(-1.797)}" height="{sz(-1.551)-sz(2.531)}" fill="#e5e7eb" stroke="#6b7280"/>'
             f'<text x="{sx(0)}" y="{sz(0.6)}" text-anchor="middle" font-size="12" fill="#374151">원자로 용기 + 차폐체</text>'
             f'<text x="{sx(0)}" y="{sz(0.3)}" text-anchor="middle" font-size="11" fill="{SUB}">(노심, 플레넘)</text>')
    o.append(f'<rect x="{sx(2.6)}" y="{sz(sp.z_top)}" width="{CP.D_IHX_OUT_M*38}" height="{sz(1.559)-sz(sp.z_top)}" fill="#fee2e2" stroke="{HOT}"/>'
             f'<text x="{sx(2.6)+25}" y="{sz(4.0)}" text-anchor="middle" font-size="12" fill="{HOT}">IHX</text>')
    o.append(f'<rect x="{sx(-3.25)}" y="{sz(sp.z_top)}" width="{2*CP.R_PUMP_M*38}" height="{sz(3.446)-sz(sp.z_top)}" fill="#f3f4f6" stroke="#6b7280"/>'
             f'<text x="{sx(-3.25)+13}" y="{sz(4.6)}" text-anchor="middle" font-size="11" fill="#374151">펌프</text>')
    o.append(f'<text x="{sx(-R)+6}" y="{sz(sp.z_top)-6}" font-size="12" fill="{COLD}">자유 표면 {sp.z_top:.2f} m</text>')
    marks = [(CP.Z_IHX_OUTLET_M, "IHX 1차 출구 2.34 m (차가운 플룸)", COLD), (CP.Z_PUMP_SUCTION_M, "펌프 흡입 3.694 m", "#111827"),
             (CP.Z_LEAK["upper_plenum"], "원자로 덮개 누설 2.531 m (뜨거움)", HOT), (CP.Z_LEAK["ihx_inlet"], "IHX 입구 누설 4.939 m (뜨거움)", HOT),
             (CP.Z_LEAK["pump_to_plenum"], "펌프-플레넘 누설 3.446 m", COLD), (CP.Z_LEAK["core_bypass"], "노심 우회 누설 −0.75 m", COLD),
             (1.182, "Z-pipe 열손실 1.2 ~ 5.5 m (칸 높이로)", ORANGE)]
    ys = []
    for z, lab, col in sorted(marks, key=lambda m: -m[0]):
        y = sz(z)
        if ys and y - ys[-1] < 18:
            y = ys[-1] + 18
        ys.append(y)
        o.append(f'<line x1="{sx(R)}" x2="{sx(R)+40}" y1="{sz(z):.1f}" y2="{y:.1f}" stroke="{col}"/>'
                 f'<circle cx="{sx(R)}" cy="{sz(z):.1f}" r="3" fill="{col}"/>'
                 f'<text x="{sx(R)+46}" y="{y+4:.1f}" font-size="12" fill="{col}">{lab}</text>')
    for z in (z0, 0.0, 2.531, z1):
        o.append(f'<text x="{sx(-R)-8}" y="{sz(z)+4:.1f}" text-anchor="end" font-size="11" fill="{SUB}">{z:.2f} m</text>')
    o.append(f'<text x="20" y="{H-8}" font-size="12" fill="{SUB}">탱크 안지름 7.925 m, 층 {sp.n}개 × {sp.dz:.2f} m, 풀 부피 {sp.V_total:.0f} m³. 들어온 흐름은 같은 온도 층까지 가라앉거나 떠오른다</text>')
    save(os.path.join(C, "cold_pool", "도면", "cold_pool_nodalization.svg"), W, H, "".join(o))


def pool_result(keep):
    s, Hb, prof = keep[STRAT]
    W, H, t, b = 900, 400, 34, 50
    out = []
    l, r = 70, 400
    fx = lambda v: l + (r - l) * (v - 335) / 25          # noqa: E731  335~360 °C
    z0, z1 = CP.Z_TANK_BOTTOM_M, s.pool.z_top
    fy = lambda z: H - b - (H - t - b) * (z - z0) / (z1 - z0)   # noqa: E731
    for v in range(335, 361, 5):
        out.append(f'<line x1="{fx(v):.1f}" x2="{fx(v):.1f}" y1="{t}" y2="{H-b}" stroke="{LINE}"/>'
                   f'<text x="{fx(v):.1f}" y="{H-b+18}" text-anchor="middle" font-size="12" fill="{SUB}">{v}</text>')
    for z in (-2, 0, 2, 4):
        out.append(f'<text x="{l-6}" y="{fy(z)+4:.1f}" text-anchor="end" font-size="12" fill="{SUB}">{z}</text>')
    out.append(f'<text x="{(l+r)/2}" y="{H-12}" text-anchor="middle" font-size="12" fill="{SUB}">층 온도 [°C]</text>'
               f'<text x="{l}" y="{t-14}" font-size="13" font-weight="bold" fill="{ACC}">높이 [m]별 저온풀 온도 (성층 D 1e-3)</text>')
    cols = {0.0: GRAY, 60.0: COLD, 300.0: ORANGE, 900.0: HOT}
    for tp, Tl in sorted(prof.items()):
        pts = " ".join(f"{fx(T-273.15):.1f},{fy(z):.1f}" for T, z in zip(Tl, s.pool.z_mid))
        out.append(f'<polyline points="{pts}" fill="none" stroke="{cols[tp]}" stroke-width="2.2"/>')
    for i, tp in enumerate(sorted(prof)):
        out.append(f'<line x1="{l+10}" x2="{l+28}" y1="{t+8+i*16}" y2="{t+8+i*16}" stroke="{cols[tp]}" stroke-width="2.5"/>'
                   f'<text x="{l+32}" y="{t+12+i*16}" font-size="12" fill="{SUB}">{tp:.0f} s</text>')
    for z, lab in ((CP.Z_PUMP_SUCTION_M, "펌프 흡입"), (CP.Z_IHX_OUTLET_M, "IHX 출구")):
        out.append(f'<line x1="{l}" x2="{r}" y1="{fy(z):.1f}" y2="{fy(z):.1f}" stroke="#111827" stroke-dasharray="4 3"/>'
                   f'<text x="{r-4}" y="{fy(z)-4:.1f}" text-anchor="end" font-size="11" fill="#111827">{lab}</text>')
    l2, r2 = 490, 880
    fx2 = lambda x: l2 + (r2 - l2) * x / 900              # noqa: E731
    fy2 = lambda v: H - b - (H - t - b) * (v + 2) / 4      # noqa: E731  -2 ~ +2 K
    axes(out, l2, r2, t, b, H, range(0, 901, 300), [-2, -1, 0, 1, 2], fx2, fy2, "시간 [s]", "고압 플레넘 온도 변화 [K]",
         yfmt=lambda v: f"{v:+d}" if v else "0")
    out += [f'<circle cx="{fx2(a):.1f}" cy="{fy2(max(min(v-IHP0, 2), -2)):.1f}" r="2.4" fill="#9ca3af"/>' for a, v in zip(IT, IHP)]
    lines = [(BASE, "#111827", "완전 혼합 (기준)"), ("성층 풀 D 0", PURPLE, "성층 D 0"), (STRAT, HOT, "성층 D 1e-3"),
             ("성층 풀 D 1e-2", ORANGE, "성층 D 1e-2"), ("성층 풀 D 1e-1", GREEN, "성층 D 1e-1")]
    for i, (k, col, lab) in enumerate(lines):
        Hh = keep[k][1]
        x0 = Hh[0][1]["T_HP_K"]
        pts = " ".join(f"{fx2(h[0]):.1f},{fy2(h[1]['T_HP_K']-x0):.1f}" for h in Hh[::5])
        out.append(f'<polyline points="{pts}" fill="none" stroke="{col}" stroke-width="2"/>'
                   f'<line x1="{l2+12}" x2="{l2+30}" y1="{t+8+i*16}" y2="{t+8+i*16}" stroke="{col}" stroke-width="2.5"/>'
                   f'<text x="{l2+36}" y="{t+12+i*16}" font-size="12" fill="{SUB}">{lab}</text>')
    out.append(f'<circle cx="{l2+21}" cy="{t+8+5*16}" r="2.6" fill="#9ca3af"/><text x="{l2+36}" y="{t+12+5*16}" font-size="12" fill="{SUB}">실측 (ANL 2022 그림 5.4)</text>')
    save(os.path.join(C, "cold_pool", "도면", "cold_pool_shrt17.svg"), W, H, "".join(out))


def main():
    keep = run_cases()
    up_nodal()
    up_result(keep)
    lp_nodal()
    lp_result(keep)
    pool_nodal(keep[STRAT][0].pool)
    pool_result(keep)
    base = keep[BASE][1]
    for tt in (0, 60, 125, 300, 900):
        print(tt, {k: round(at(base, tt, k) - 273.15, 2) for k in ("T_upper_A_K", "T_zpipe_in_K", "T_HP_K", "T_LP_K", "T_pool_K")})
    print("residence A+B at 455, 12 kg/s:", keep[CASES[0][0]][0].c["upper_plenum"].residence_time_s(455.4),
          keep[CASES[0][0]][0].c["upper_plenum"].residence_time_s(12.0))
    print("lower residence 12:", keep[CASES[0][0]][0].c["lower_plenum"].residence_time_s(12.0))


if __name__ == "__main__":
    main()
