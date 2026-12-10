"""5단계 확장 (1순위): SHRT-45R 과도 구간(0 ~ 900 s) 2차측 유량 스케일링 민감도 비교.

5단계(07_SHRT45R_초기유량_판정.md)에서 제안한 두 가지 과도 경계조건 처리안을 N = 80, active 모델로
0 ~ 900초 동안 직접 적분해 열교환량(Q)과 출구 온도(T1_out, T2_out) 차이를 정량 비교한다.

- 권장안 (비율 스케일링): t = 0 s 초기값(5474.5 gpm = 302.82 kg/s)에 맞춰 표 3.2.4.2.1 전 구간에
  배율 5474.5 / 5079.5 = 1.07776 (+7.78%)을 일괄 적용 (0초 불연속 점프 없음)
- 대안 (원본 과도표 유지): t = 0 s 정상상태만 302.82 kg/s로 초기화하고, t > 0 s 구간은 표 3.2.4.2.1
  원본 CSV(flow_scale = 1.0)를 그대로 적용

주의: 4단계와 마찬가지로 전체 루프 결합 전 IHX 단독 민감도 시험이므로 1차 입구 온도는 초기값(444.05 C)으로
고정하고, 1차 유량은 사양서 SHRT-45R 펌프 회전수(표 3.2.4.1.1, p.29) 비례 감속 + 4.5% 자연순환 하한(가정)을 사용한다.
"""

from __future__ import annotations

import csv
import os
import sys
from typing import Callable, Dict, List, Tuple

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import ihx

GPM_TO_M3S = 6.30901964e-5


def f_to_k(temp_f: float) -> float:
    return (temp_f - 32.0) * 5.0 / 9.0 + 273.15


def load_pump_coastdown_45r(mdot1_init: float, nc_floor_frac: float = 0.045) -> Callable[[float], float]:
    """사양서 표 3.2.4.1.1 (p.29) SHRT-45R 펌프 회전수 CSV 기반 1차 유량 감속 + 자연순환 하한(가정)."""
    pump_csv = os.path.join(ihx.DEFAULT_BC_DIR, "bc_pump_speed_SHRT45R.csv")
    times, avg_rpm = [], []
    with open(pump_csv, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            times.append(float(row["time_s"]))
            r1 = max(0.0, float(row["pump1_rpm"]))
            r2 = max(0.0, float(row["pump2_rpm"]))
            avg_rpm.append(0.5 * (r1 + r2))
    rpm0 = avg_rpm[0]
    rel_speed = [r / rpm0 for r in avg_rpm]

    def mdot1_func(t_s: float) -> float:
        sr = ihx.interp_linear(t_s, times, rel_speed)
        return mdot1_init * max(sr, nc_floor_frac)

    return mdot1_func


def run_case(
    T1_in_0: float,
    mdot1_func: Callable[[float], float],
    T2_in_0: float,
    mdot2_init_steady: float,
    sec_bc_transient: Callable[[float], Tuple[float, float]],
    t_end: float = 900.0,
) -> Tuple[List[Dict[str, float]], float]:
    """t = 0 s 정상상태를 mdot2_init_steady로 맞춘 뒤 0 ~ t_end 초 과도 적분."""
    model = ihx.create_ihx()  # 기본 N = 80, active
    m1_0 = mdot1_func(0.0)
    res0 = ihx.solve_ihx_steady(model, T1_in_0, m1_0, T2_in_0, mdot2_init_steady)

    records: List[Dict[str, float]] = [
        {
            "time_s": 0.0,
            "mdot1_kg_s": m1_0,
            "T2_in_C": T2_in_0 - 273.15,
            "mdot2_kg_s": mdot2_init_steady,
            "Q_MW": float(res0["Q_W"]) / 1e6,
            "T1_out_C": float(res0["T1_out_K"]) - 273.15,
            "T2_out_C": float(res0["T2_out_K"]) - 273.15,
        }
    ]

    t_cur = 0.0
    next_save = 1.0
    max_res_W = abs(float(res0["energy_residual_W"]))

    while t_cur < t_end - 1.0e-9:
        dt = 0.1 if t_cur < 100.0 else 0.5
        if t_cur + dt > t_end:
            dt = t_end - t_cur
        t_next = round(t_cur + dt, 6)

        m1 = mdot1_func(t_next)
        T2_in, m2 = sec_bc_transient(t_next)
        res = ihx.step_ihx(model, dt, T1_in_0, m1, T2_in, m2)
        max_res_W = max(max_res_W, abs(float(res["energy_residual_W"])))
        t_cur = t_next

        if t_cur >= next_save - 1.0e-6 or abs(t_cur - t_end) < 1.0e-6:
            records.append(
                {
                    "time_s": t_cur,
                    "mdot1_kg_s": m1,
                    "T2_in_C": T2_in - 273.15,
                    "mdot2_kg_s": m2,
                    "Q_MW": float(res["Q_W"]) / 1e6,
                    "T1_out_C": float(res["T1_out_K"]) - 273.15,
                    "T2_out_C": float(res["T2_out_K"]) - 273.15,
                }
            )
            next_save += 1.0

    return records, max_res_W


def main() -> None:
    rho_800f = ihx.rho_na(f_to_k(800.0))
    rho_582f = ihx.rho_na(f_to_k(582.0))

    Q_target_W = 60.0e6
    T_core_in_K = f_to_k(650.8)  # 343.78 C
    mdot_core = 8766.6 * GPM_TO_M3S * rho_800f
    mdot1_init = 8685.1 * GPM_TO_M3S * rho_800f  # 465.28 kg/s (표 5.3.2.1 p.130 번들 유량)

    T1_in_0 = T_core_in_K + Q_target_W / (mdot_core * ihx.cp_na(T_core_in_K + 50.0))
    for _ in range(15):
        T1_in_0 = T_core_in_K + Q_target_W / (mdot_core * ihx.cp_na(0.5 * (T_core_in_K + T1_in_0)))

    mdot2_init_5474 = 5474.5 * GPM_TO_M3S * rho_582f  # 302.817 kg/s
    bc_scaled = ihx.load_secondary_bc("SHRT45R", flow_scale=ihx.SHRT45R_FLOW_SCALE)
    bc_raw = ihx.load_secondary_bc("SHRT45R", flow_scale=1.0)
    T2_in_0, _ = bc_scaled(0.0)

    mdot1_func = load_pump_coastdown_45r(mdot1_init, nc_floor_frac=0.045)

    rec_scaled, res_s = run_case(T1_in_0, mdot1_func, T2_in_0, mdot2_init_5474, bc_scaled)
    rec_raw, res_r = run_case(T1_in_0, mdot1_func, T2_in_0, mdot2_init_5474, bc_raw)

    out_csv = os.path.join(ROOT, "스크립트", "transient_shrt45r_results.csv")
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow([
            "time_s", "mdot1_kg_s", "T2_in_C",
            "mdot2_scaled_kg_s", "Q_scaled_MW", "T1_out_scaled_C", "T2_out_scaled_C",
            "mdot2_raw_kg_s", "Q_raw_MW", "T1_out_raw_C", "T2_out_raw_C",
        ])
        for rs, rr in zip(rec_scaled, rec_raw):
            w.writerow([
                f"{rs['time_s']:.1f}", f"{rs['mdot1_kg_s']:.3f}", f"{rs['T2_in_C']:.2f}",
                f"{rs['mdot2_kg_s']:.3f}", f"{rs['Q_MW']:.4f}", f"{rs['T1_out_C']:.2f}", f"{rs['T2_out_C']:.2f}",
                f"{rr['mdot2_kg_s']:.3f}", f"{rr['Q_MW']:.4f}", f"{rr['T1_out_C']:.2f}", f"{rr['T2_out_C']:.2f}",
            ])

    print("=" * 82)
    print("SHRT-45R 과도 구간(0 ~ 900 s) 2차측 유량 스케일링 민감도 비교 (N = 80, active)")
    print("=" * 82)
    print(f"최대 에너지 보존 잔차: 권장안(+7.78% 보정) = {res_s:.3e} W, 대안(원본표) = {res_r:.3e} W")
    print("\n시각[s] | 1차유량 | 권장안 mdot2 / Q[MW] / T1_out[C] | 대안(원본) mdot2 / Q[MW] / T1_out[C] | 차이(dQ / dT1_out)")
    print("-" * 82)
    by_t_s = {int(round(r["time_s"])): r for r in rec_scaled}
    by_t_r = {int(round(r["time_s"])): r for r in rec_raw}
    for ts in [0, 1, 5, 15, 30, 60, 100, 300, 600, 900]:
        a, b = by_t_s[ts], by_t_r[ts]
        print(
            f"  {ts:4d}  | {a['mdot1_kg_s']:6.2f}  | "
            f"{a['mdot2_kg_s']:6.2f} / {a['Q_MW']:5.2f} / {a['T1_out_C']:6.2f}  | "
            f"{b['mdot2_kg_s']:6.2f} / {b['Q_MW']:5.2f} / {b['T1_out_C']:6.2f}  | "
            f"{a['Q_MW'] - b['Q_MW']:+5.2f} MW / {a['T1_out_C'] - b['T1_out_C']:+5.2f} K"
        )

    max_dq = max(abs(a["Q_MW"] - b["Q_MW"]) for a, b in zip(rec_scaled, rec_raw))
    max_dt1 = max(abs(a["T1_out_C"] - b["T1_out_C"]) for a, b in zip(rec_scaled, rec_raw))
    max_dt2 = max(abs(a["T2_out_C"] - b["T2_out_C"]) for a, b in zip(rec_scaled, rec_raw))
    print("-" * 82)
    print(f"전 구간 최대 차이: |dQ| = {max_dq:.2f} MW, |dT1_out| = {max_dt1:.2f} K, |dT2_out| = {max_dt2:.2f} K")

    # 3단 비교 SVG 그래프 생성
    svg_path = os.path.join(ROOT, "도면", "shrt45r_transient_scaling.svg")
    w_svg, h_svg = 780, 620
    px0, px1 = 78.0, 740.0

    def sx(t_val: float) -> float:
        return px0 + (t_val / 900.0) * (px1 - px0)

    def panel_poly(recs: List[Dict[str, float]], key: str, y0: float, y1: float, vmin: float, vmax: float) -> str:
        pts = []
        for r in recs:
            xx = sx(r["time_s"])
            yy = y1 - (r[key] - vmin) / (vmax - vmin) * (y1 - y0)
            pts.append(f"{xx:.1f},{yy:.1f}")
        return " ".join(pts)

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w_svg} {h_svg}" width="{w_svg}" height="{h_svg}" font-family="sans-serif">',
        f'<rect width="{w_svg}" height="{h_svg}" fill="#ffffff"/>',
        '<text x="390" y="26" text-anchor="middle" font-size="16" font-weight="bold" fill="#111827">SHRT-45R 과도 구간(0 ~ 900 s) 2차측 유량 보정 배율 민감도 비교 (N = 80, active)</text>',
        '<text x="390" y="45" text-anchor="middle" font-size="11" fill="#4b5563">실선(파랑/빨강): 권장안 (+7.78% 전 구간 비율 보정)  |  점선(회색/주황): 대안 (0초만 302.8 kg/s, 이후 원본 표 그대로)</text>',
    ]

    panels = [
        ("[1] 2차측 질량유량 [kg/s]", 72.0, 205.0, 0.0, 320.0, [0, 80, 160, 240, 320], "mdot2_kg_s", "#2563eb", "#6b7280"),
        ("[2] IHX 열교환량 Q [MW]", 242.0, 375.0, 0.0, 62.0, [0, 15, 30, 45, 60], "Q_MW", "#059669", "#d97706"),
        ("[3] IHX 1차측 출구 온도 T1_out [°C] (저온풀 유입 온도)", 412.0, 565.0, 270.0, 380.0, [280, 300, 320, 340, 360, 380], "T1_out_C", "#dc2626", "#6b7280"),
    ]

    for title, y0, y1, vmin, vmax, yticks, key, col_s, col_r in panels:
        svg.append(f'<text x="{px0:.1f}" y="{y0 - 7:.1f}" font-size="12" font-weight="bold" fill="#1f2937">{title}</text>')
        svg.append(f'<rect x="{px0:.1f}" y="{y0:.1f}" width="{px1 - px0:.1f}" height="{y1 - y0:.1f}" fill="#f9fafb" stroke="#9ca3af" stroke-width="1"/>')
        for yt in yticks:
            yy = y1 - (yt - vmin) / (vmax - vmin) * (y1 - y0)
            svg.append(f'<line x1="{px0:.1f}" y1="{yy:.1f}" x2="{px1:.1f}" y2="{yy:.1f}" stroke="#e5e7eb" stroke-width="1"/>')
            svg.append(f'<text x="{px0 - 8:.1f}" y="{yy + 4:.1f}" text-anchor="end" font-size="10" fill="#374151">{yt}</text>')
        for xt in range(0, 901, 150):
            xx = sx(float(xt))
            svg.append(f'<line x1="{xx:.1f}" y1="{y0:.1f}" x2="{xx:.1f}" y2="{y1:.1f}" stroke="#e5e7eb" stroke-width="1"/>')
            if y1 > 500:
                svg.append(f'<text x="{xx:.1f}" y="{y1 + 16:.1f}" text-anchor="middle" font-size="10.5" fill="#374151">{xt}</text>')

        svg.append(f'<polyline fill="none" stroke="{col_r}" stroke-width="2.0" stroke-dasharray="5,4" points="{panel_poly(rec_raw, key, y0, y1, vmin, vmax)}"/>')
        svg.append(f'<polyline fill="none" stroke="{col_s}" stroke-width="2.3" points="{panel_poly(rec_scaled, key, y0, y1, vmin, vmax)}"/>')

    svg.append(f'<text x="{0.5 * (px0 + px1):.1f}" y="604" text-anchor="middle" font-size="12" font-weight="bold" fill="#111827">시간 t [s]</text>')
    svg.append("</svg>")

    with open(svg_path, "w", encoding="utf-8") as f:
        f.write("\n".join(svg))
    print(f"CSV 저장 완료 : {out_csv}")
    print(f"그래프 저장 완료: {svg_path}")


if __name__ == "__main__":
    main()
