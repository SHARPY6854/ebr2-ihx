"""ANL/NSE-22/11 (SAS4A/SASSYS-1 Validation with the EBR-II Tests SHRT-17 and SHRT-45R, 2022) 그림의
벡터 선 좌표를 그대로 뽑아 실측값 CSV로 만든다. 눈으로 읽는 판독보다 정확하다(그림 해상도 한계만 남음).

실행: python 실측/스크립트/extract_anl_vector.py   (저장소 최상위, 보고서/에 PDF가 있어야 함)
PDF는 저장소에 넣지 않는다.
"""
import csv
import os
import sys

import pymupdf

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PDF = os.path.join(ROOT, "보고서", "SAS4A,SASSYS-1 Validation with the EBR-II.pdf")
GRID = (0.69, 0.69, 0.69)


def rc(c):
    return tuple(round(x, 2) for x in c) if c else None


def axes(page, xticks, yticks, ylim=None):
    """회색 격자선에서 축 변환을 만든다. xticks/yticks: 격자선이 나타내는 값 (작은 값부터).
    ylim=(위, 아래) 쪽 좌표: 한 쪽에 그림이 두 개일 때 그 범위의 격자만 쓴다."""
    xs, ys = set(), set()
    for g in page.get_drawings():
        if rc(g.get("color")) != GRID:
            continue
        if ylim and not (ylim[0] <= g["rect"].y0 and g["rect"].y1 <= ylim[1]):
            continue
        for it in g["items"]:
            if it[0] != "l":
                continue
            a, b = it[1], it[2]
            if abs(a.x - b.x) < 0.01:
                xs.add(round(a.x, 2))
            elif abs(a.y - b.y) < 0.01:
                ys.add(round(a.y, 2))
    xs, ys = sorted(xs), sorted(ys, reverse=True)
    assert len(xs) == len(xticks) and len(ys) == len(yticks), (xs, ys)
    fx = lambda px: xticks[0] + (px - xs[0]) * (xticks[-1] - xticks[0]) / (xs[-1] - xs[0])  # noqa: E731
    fy = lambda py: yticks[0] + (py - ys[0]) * (yticks[-1] - yticks[0]) / (ys[-1] - ys[0])  # noqa: E731
    return fx, fy, (xs[0], xs[-1], ys[-1], ys[0])


def series(page, color, fx, fy, box, min_pts=20, dashed=None):
    """같은 색 선을 모두 모아 (x, y) 점 목록으로. 범례 샘플(짧은 선)은 버린다.
    dashed=True/False면 점선(실측)/실선(계산)만 고른다 (같은 색을 둘 다 쓰는 그림)."""
    pts = []
    for g in page.get_drawings():
        if rc(g.get("color")) != color:
            continue
        if dashed is not None and (bool(g.get("dashes")) and g["dashes"] != "[] 0") != dashed:
            continue
        seg = [(it[1], it[2]) for it in g["items"] if it[0] == "l"]
        if len(seg) < min_pts:
            continue
        for a, b in seg:
            for q in (a, b):
                if box[0] - 0.5 <= q.x <= box[1] + 0.5 and box[2] - 0.5 <= q.y <= box[3] + 0.5:
                    pts.append((fx(q.x), fy(q.y)))
    pts = sorted(set((round(x, 5), round(y, 4)) for x, y in pts))
    return pts


def binned(pts, dt, t_end, scale_t=60.0):
    """시간 dt [s] 칸마다 중앙값 (잡음 섞인 측정선을 고르게)."""
    out = []
    t = 0.0
    while t <= t_end + 1e-9:
        v = sorted(y for x, y in pts if abs(x * scale_t - t) <= dt / 2)
        if v:
            out.append((t, v[len(v) // 2]))
        t += dt
    return out


def interpolated(pts, dt, t_end, scale_t=60.0):
    """매끈한 계산선(실선)용: 꼭짓점이 드문 선이라 칸 중앙값 대신 꼭짓점 사이를 선형 보간한다."""
    xs, ys = [], []
    for x, y in sorted(pts):
        if xs and abs(x - xs[-1]) < 1e-9:
            continue
        xs.append(x)
        ys.append(y)
    out = []
    t = 0.0
    while t <= t_end + 1e-9:
        x = t / scale_t
        if xs and xs[0] <= x <= xs[-1]:
            i = max(1, next(k for k, v in enumerate(xs) if v >= x))
            a = (x - xs[i - 1]) / (xs[i] - xs[i - 1])
            out.append((t, ys[i - 1] + a * (ys[i] - ys[i - 1])))
        t += dt
    return out


def write(name, header, rows):
    p = os.path.join(ROOT, "실측", name)
    with open(p, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    print("저장:", os.path.relpath(p, ROOT), len(rows), "행")


def main():
    if not os.path.exists(PDF):
        sys.exit("보고서/ 에 ANL/NSE-22/11 PDF가 없습니다")
    d = pymupdf.open(PDF)
    # ---- 그림 5.4 SHRT-17 노심 입구(입구 플레넘), 출구 온도 [K] vs 시간 [min] (PDF 101쪽)
    p = d[100]
    fx, fy, box = axes(p, list(range(0, 15, 2)), list(range(600, 801, 25)))
    hp = series(p, (0.7, 0.4, 0.7), fx, fy, box)
    lp = series(p, (0.4, 0.7, 0.7), fx, fy, box)
    co = series(p, (0.76, 0.31, 0.31), fx, fy, box)
    zp = series(p, (0.8, 0.52, 0.0), fx, fy, box, min_pts=5)
    ic = series(p, (0.56, 0.11, 0.11), fx, fy, box, min_pts=5)
    bhp, blp, bco = binned(hp, 10, 900), binned(lp, 10, 900), binned(co, 10, 900)
    T = sorted(set(t for t, _ in bhp) & set(t for t, _ in blp) & set(t for t, _ in bco))
    g = lambda b, t: dict(b)[t]  # noqa: E731
    write("SHRT17_inlet_plena_ANL22.csv", ["time_s", "T_HP_inlet_K", "T_LP_inlet_K", "T_core_outlet_K"],
          [(t, round(g(bhp, t), 2), round(g(blp, t), 2), round(g(bco, t), 2)) for t in T])
    write("SHRT17_ANL22_predicted.csv", ["time_s", "T_zpipe_inlet_pred_K", "T_inner_core_outlet_pred_K"],
          [(t, round(z, 2), round(dict(binned(ic, 10, 900)).get(t, float("nan")), 2)) for t, z in binned(zp, 10, 900)])
    # ---- 그림 5.3 SHRT-17 펌프 #2 고압/저압 배관 유량 [kg/s] vs 시간 [min] (PDF 100쪽)
    p = d[99]
    fx, fy, box = axes(p, list(range(0, 15, 2)), list(range(0, 11, 2)))
    cols = {}
    for gdr in p.get_drawings():
        c = rc(gdr.get("color"))
        if c and c != GRID and gdr.get("dashes") and gdr["dashes"] != "[] 0":
            cols[c] = cols.get(c, 0) + len(gdr["items"])
    dash = sorted(cols, key=lambda c: -cols[c])[:2]
    red = max(dash, key=lambda c: c[0])
    blue = min(dash, key=lambda c: c[0])
    bh, bl = binned(series(p, red, fx, fy, box), 10, 900), binned(series(p, blue, fx, fy, box), 10, 900)
    T = sorted(set(t for t, _ in bh) & set(t for t, _ in bl))
    write("SHRT17_pump2_HP_LP_ANL22.csv", ["time_s", "w2_HP_kg_s", "w2_LP_kg_s", "w2_total_kg_s"],
          [(t, round(dict(bh)[t], 3), round(dict(bl)[t], 3), round(dict(bh)[t] + dict(bl)[t], 3)) for t in T])

    shrt45r(d)


def shrt45r(d):
    """SHRT-45R, 실측 출력을 경계조건으로 쓴 ANL 계산 (그림 5.10, 5.18~5.20)."""
    # ---- 그림 5.10 총출력, 핵분열 출력 [MW] (PDF 106쪽). 실측은 점선
    p = d[105]
    fx, fy, box = axes(p, list(range(0, 15, 2)), list(range(0, 61, 10)))
    raw = series(p, (0.2, 0.6, 0.2), fx, fy, box)
    tot = binned(raw, 1, 60) + [(t, v) for t, v in binned(raw, 5, 900) if t > 60]   # 처음 1분은 급히 떨어져 1초 칸
    fis = dict(binned(series(p, (1.0, 0.2, 0.2), fx, fy, box), 5, 900))
    dec = dict(binned(series(p, (0.3, 0.3, 1.0), fx, fy, box, min_pts=5), 5, 900))
    ptot = dict(interpolated(series(p, (0.0, 0.4, 0.0), fx, fy, box), 5, 900))
    nan = float("nan")
    write("SHRT45R_power_ANL22.csv",
          ["time_s", "P_total_meas_MW", "P_fission_meas_MW", "P_decay_meas_MW", "P_total_pred_MW"],
          [(t, round(v, 3), round(fis.get(t, nan), 3), round(dec.get(t, nan), 3), round(ptot.get(t, nan), 3))
           for t, v in tot])
    # 계통 계산용 출력 경계조건: 실측 총출력 모양 그대로, t = 0을 사양서 열수지 60.0 MW(표 3.2.1.1)에 맞춘다
    # (그림 판독 0초 값과의 차이는 선 두께 수준, 0.5 % 안팎)
    k = 60.0e6 / (tot[0][1] * 1e6)
    path = os.path.join(ROOT, "경계조건_CSV", "bc_power_SHRT45R.csv")
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["time_s", "total_W"])   # 출처: ANL/NSE-22/11 그림 5.10 실측 총출력
        for t, v in tot:
            w.writerow([t, round(v * 1e6 * k, 1)])
    print("저장: 경계조건_CSV/bc_power_SHRT45R.csv", len(tot), "행, 배율", round(k, 5))
    # ---- 그림 5.18 (위, 0~200 kg/s)과 5.19 (아래, 0~20 kg/s) 펌프 #2 고압/저압 배관 유량 (PDF 113쪽)
    p = d[112]
    fxa, fya, boxa = axes(p, list(range(0, 15, 2)), list(range(0, 201, 25)), ylim=(60, 340))
    fxb, fyb, boxb = axes(p, list(range(0, 15, 2)), list(range(0, 21, 5)), ylim=(390, 660))
    R, B = (0.8, 0.0, 0.0), (0.0, 0.0, 0.8)
    hp_a = dict(binned(series(p, R, fxa, fya, boxa, dashed=True), 5, 900))
    lp_a = dict(binned(series(p, B, fxa, fya, boxa, dashed=True), 5, 900))
    hp_b = dict(binned(series(p, R, fxb, fyb, boxb, dashed=True), 5, 900))
    lp_b = dict(binned(series(p, B, fxb, fyb, boxb, dashed=True), 5, 900))
    php = dict(interpolated(series(p, (1.0, 0.2, 0.2), fxb, fyb, boxb, dashed=False), 5, 900))
    plp = dict(interpolated(series(p, (0.3, 0.3, 1.0), fxb, fyb, boxb, dashed=False), 5, 900))
    rows = []
    for t in sorted(set(hp_a) | set(hp_b)):
        # 아래 그림(확대)이 범위 안이면 그 값을, 아니면 위 그림 값을 쓴다
        hp = hp_b[t] if (t in hp_b and hp_b[t] < 19.5) else hp_a.get(t, nan)
        lp = lp_b[t] if (t in lp_b and lp_b[t] < 19.5) else lp_a.get(t, nan)
        rows.append((t, round(hp, 3), round(lp, 3), round(hp + lp, 3),
                     round(php.get(t, nan), 3), round(plp.get(t, nan), 3)))
    write("SHRT45R_pump2_HP_LP_ANL22.csv",
          ["time_s", "w2_HP_kg_s", "w2_LP_kg_s", "w2_total_kg_s", "w2_HP_pred_kg_s", "w2_LP_pred_kg_s"], rows)
    # ---- 그림 5.20 Z-pipe 입구 온도 [K] (PDF 114쪽). 실측 점선은 1~3분 사이가 비어 있다
    p = d[113]
    fx, fy, box = axes(p, list(range(0, 15, 2)), list(range(650, 851, 25)))
    zm = binned(series(p, (0.76, 0.31, 0.31), fx, fy, box), 5, 900)
    zpred = dict(interpolated(series(p, (0.56, 0.11, 0.11), fx, fy, box, min_pts=5), 5, 900))
    write("SHRT45R_zpipe_inlet_ANL22.csv", ["time_s", "T_zpipe_inlet_meas_K", "T_zpipe_inlet_pred_K"],
          [(t, round(dict(zm).get(t, nan), 2), round(zpred.get(t, nan), 2))
           for t in sorted(set(dict(zm)) | set(zpred))])   # 실측이 없는 70~200 s는 계산값만


if __name__ == "__main__":
    main()
