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


def axes(page, xticks, yticks):
    """회색 격자선에서 축 변환을 만든다. xticks/yticks: 격자선이 나타내는 값 (작은 값부터)."""
    xs, ys = set(), set()
    for g in page.get_drawings():
        if rc(g.get("color")) != GRID:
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


def series(page, color, fx, fy, box, min_pts=20):
    """같은 색 선을 모두 모아 (x, y) 점 목록으로. 범례 샘플(짧은 선)은 버린다."""
    pts = []
    for g in page.get_drawings():
        if rc(g.get("color")) != color:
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


if __name__ == "__main__":
    main()
