"""IHX 노드(층) 수 민감도와 80층 노드표.

1) 단독 정상상태: SHRT-17 t = 0 경계조건(1차 450.39 °C, 451.13 kg/s)으로 N = 10~320 열량, e-NTU 해석해와 비교
2) 계통 결합 과도: system.py(루프 운동량 포함)에서 IHX만 N = 20/40/80/160으로 바꿔 0~900 s
3) 80층 노드표: 계통 t = 0 정상상태의 층별 높이, 온도 (노드표/ihx_nodes_80.csv)

실행: python components/ihx/스크립트/ihx_node_study.py   (저장소 최상위에서)
결과: 스크립트/ihx_node_study_결과.csv, 노드표/ihx_nodes_80.csv, 도면/ihx_node_sensitivity.svg
"""
import csv
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, ROOT)

import system as S  # noqa: E402
from components.ihx import ihx as I  # noqa: E402
from components.ihx.ihx_component import IHXComponent  # noqa: E402

IHX_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T1_IN, M1 = 450.39 + 273.15, 451.13
MARKS = [0, 30, 60, 100, 300, 600, 900]


def steady_study():
    T2_in, m2 = I.load_secondary_bc("SHRT17")(0.0)
    rows = []
    for n in (10, 20, 40, 80, 160, 320):
        h = I.create_ihx(n_nodes=n)
        r = I.solve_ihx_steady(h, T1_IN, M1, T2_in, m2)
        rows.append({"N": n, "Q_MW": r["Q_W"] / 1e6, "T1_out_C": r["T1_out_K"] - 273.15, "T2_out_C": r["T2_out_K"] - 273.15})
    return rows


def transient(n):
    s = S.PrimarySystem("SHRT17")
    s.c["ihx"] = IHXComponent("SHRT17", n_nodes=n)
    s.init_steady()
    out = {0: dict(s.state)}
    t = 0.0
    hist = [(0.0, s.state["T_ihx1_out_K"], s.state["Q_ihx_W"])]
    while t < 900 - 1e-9:
        dt = 0.1 if t < 100 - 1e-9 else 0.5
        t = round(t + dt, 6)
        s.step(dt, t)
        if abs(t * 2 - round(t * 2)) < 1e-6:
            hist.append((t, s.state["T_ihx1_out_K"], s.state["Q_ihx_W"]))
        if abs(t - round(t)) < 1e-6 and round(t) in MARKS:
            out[round(t)] = dict(s.state)
    return out, hist, s


def node_table(s):
    h = s.c["ihx"].model
    path = os.path.join(IHX_DIR, "노드표", "ihx_nodes_80.csv")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["layer", "z_top_m", "z_bottom_m", "T1_primary_C", "Tw_wall_C", "T2_secondary_C"])
        for j in range(h.N):
            zt = h.z_top - j * h.dz
            w.writerow([j + 1, round(zt, 4), round(zt - h.dz, 4), round(h.T1[j] - 273.15, 3),
                        round(h.Tw[j] - 273.15, 3), round(h.T2[j] - 273.15, 3)])
    print("저장:", path)


def figure(steady, hists):
    W, H, b, t = 900, 380, 50, 32
    SUB, LINE, ACC = "#4b5563", "#e5e7eb", "#1e3a5f"
    out = []
    # 왼쪽: 정상상태 Q vs N (로그 가로축)
    import math
    l, r = 70, 420
    ns = [x["N"] for x in steady]
    sx = lambda n: l + (r - l) * (math.log2(n) - math.log2(10)) / (math.log2(320) - math.log2(10))  # noqa: E731
    sy = lambda q: H - b - (H - t - b) * (q - 54.0) / 4.0  # noqa: E731  54~58 MW
    for q in (54, 55, 56, 57, 58):
        out.append(f'<line x1="{l}" x2="{r}" y1="{sy(q):.1f}" y2="{sy(q):.1f}" stroke="{LINE}"/>'
                   f'<text x="{l-6}" y="{sy(q)+4:.1f}" text-anchor="end" font-size="12" fill="{SUB}">{q}</text>')
    for n in ns:
        out.append(f'<text x="{sx(n):.1f}" y="{H-b+18}" text-anchor="middle" font-size="12" fill="{SUB}">{n}</text>')
    out.append(f'<line x1="{l}" x2="{r}" y1="{sy(57.29):.1f}" y2="{sy(57.29):.1f}" stroke="#15803d" stroke-dasharray="6 4"/>'
               f'<text x="{l+6}" y="{sy(57.29)-7:.1f}" font-size="12" fill="#15803d">사양서 출력 57.29 MW</text>')
    pts = " ".join(f"{sx(x['N']):.1f},{sy(x['Q_MW']):.1f}" for x in steady)
    out.append(f'<polyline points="{pts}" fill="none" stroke="#dc2626" stroke-width="2.5"/>')
    for x in steady:
        big = x["N"] == 80
        out.append(f'<circle cx="{sx(x["N"]):.1f}" cy="{sy(x["Q_MW"]):.1f}" r="{6 if big else 4}" fill="{"#dc2626" if big else "#fff"}" stroke="#dc2626" stroke-width="2"/>')
    out.append(f'<text x="{sx(80)+10:.1f}" y="{sy(57.18)+34:.1f}" font-size="12" fill="#dc2626">N = 80 (기본) 57.17 MW</text>'
               f'<text x="{(l+r)/2}" y="{H-12}" text-anchor="middle" font-size="12" fill="{SUB}">층 수 N (로그 눈금)</text>'
               f'<text x="{l}" y="{t-14}" font-size="13" font-weight="bold" fill="{ACC}">정상상태 IHX 열량 [MW]</text>')
    # 오른쪽: 과도 1차 출구 온도 N별
    l2, r2 = 500, 880
    sx2 = lambda x: l2 + (r2 - l2) * x / 900   # noqa: E731
    sy2 = lambda T: H - b - (H - t - b) * (T - 280) / 100   # noqa: E731  280~380 °C
    for T in range(280, 381, 20):
        out.append(f'<line x1="{l2}" x2="{r2}" y1="{sy2(T):.1f}" y2="{sy2(T):.1f}" stroke="{LINE}"/>'
                   f'<text x="{l2-6}" y="{sy2(T)+4:.1f}" text-anchor="end" font-size="12" fill="{SUB}">{T}</text>')
    for x in range(0, 901, 300):
        out.append(f'<text x="{sx2(x):.1f}" y="{H-b+18}" text-anchor="middle" font-size="12" fill="{SUB}">{x}</text>')
    cols = {20: "#fbbf24", 40: "#f97316", 80: "#dc2626", 160: "#7f1d1d"}
    for n, hist in hists.items():
        pts = " ".join(f"{sx2(tt):.1f},{sy2(T - 273.15):.1f}" for tt, T, _ in hist)
        out.append(f'<polyline points="{pts}" fill="none" stroke="{cols[n]}" stroke-width="{2.6 if n == 80 else 1.6}"/>')
    for k, n in enumerate((20, 40, 80, 160)):
        x0 = l2 + 150 + (k % 2) * 110
        y0 = t + 6 + (k // 2) * 18
        out.append(f'<line x1="{x0}" x2="{x0+20}" y1="{y0}" y2="{y0}" stroke="{cols[n]}" stroke-width="2.5"/>'
                   f'<text x="{x0+25}" y="{y0+4}" font-size="12" fill="{SUB}">N = {n}</text>')
    out.append(f'<text x="{(l2+r2)/2}" y="{H-12}" text-anchor="middle" font-size="12" fill="{SUB}">시간 [s]</text>'
               f'<text x="{l2}" y="{t-14}" font-size="13" font-weight="bold" fill="{ACC}">계통 과도: IHX 1차 출구 [°C]</text>')
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
           f'font-family="Malgun Gothic, Apple SD Gothic Neo, sans-serif"><rect width="{W}" height="{H}" fill="#fff"/>'
           + "".join(out) + "</svg>")
    with open(os.path.join(IHX_DIR, "도면", "ihx_node_sensitivity.svg"), "w", encoding="utf-8") as f:
        f.write(svg)
    print("저장: 도면/ihx_node_sensitivity.svg")


def main():
    steady = steady_study()
    for x in steady:
        print(f"N={x['N']:4d}  Q {x['Q_MW']:.3f} MW  T1out {x['T1_out_C']:.2f}  T2out {x['T2_out_C']:.2f}")
    rows, hists = [], {}
    for n in (20, 40, 80, 160):
        out, hist, _ = transient(n)
        hists[n] = hist
        row = {"N": n}
        for m in MARKS:
            row[f"T1_out_{m}s_C"] = round(out[m]["T_ihx1_out_K"] - 273.15, 3)
        row["Q_t0_MW"] = round(out[0]["Q_ihx_W"] / 1e6, 4)
        row["T_pool_t0_C"] = round(out[0]["T_pool_K"] - 273.15, 3)
        row["w2_900s_kg_s"] = round(out[900].get("w2_kg_s", float("nan")), 3)
        rows.append(row)
        print(row)
    # 80층 노드표는 t = 0 정상상태에서 뽑는다
    s0 = S.PrimarySystem("SHRT17")
    s0.init_steady()
    node_table(s0)
    with open(os.path.join(IHX_DIR, "스크립트", "ihx_node_study_결과.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    figure(steady, hists)


if __name__ == "__main__":
    main()
