"""루프 운동량 검증: SHRT-17 펌프 #2 유량을 실측과 비교하고, 민감도 케이스를 돌린다.

실행: python components/loop_momentum/스크립트/loop_validation.py   (저장소 최상위에서)
결과: components/loop_momentum/loop_validation_결과.csv, components/loop_momentum/도면/loop_shrt17_pump2.svg
"""
import csv
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, ROOT)

import system as S  # noqa: E402

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MEAS = os.path.join(ROOT, "실측", "SHRT17_pump2_flow_판독.csv")


def run(flow_model="momentum", dt_fine=0.1, dt_coarse=0.5, t_end=900.0, pump_blend=0.1, **kw):
    s = S.PrimarySystem("SHRT17", flow_model=flow_model, **kw)
    s.c["pump"].blend = pump_blend
    s.init_steady()
    out = {0.0: (s.flow.pump_flow(0.0), s.flow.pump_flow(0.0) / 2, s.state["T_core_out_K"])}
    t = 0.0
    while t < t_end - 1e-9:
        dt = dt_fine if t < 100 - 1e-9 else dt_coarse
        t = round(t + dt, 6)
        s.step(dt, t)
        w2 = s.state.get("w2_kg_s", s.state["mdot_pump_kg_s"] / 2)   # 예전 모델은 두 펌프 같은 유량
        out[t] = (s.state["mdot_pump_kg_s"], w2, s.state["T_core_out_K"])
    return out


def at(res, t):
    ts = sorted(res)
    for a, b in zip(ts, ts[1:]):
        if a <= t <= b:
            f = (t - a) / (b - a)
            return [x + f * (y - x) for x, y in zip(res[a], res[b])]
    return list(res[ts[-1]])


def main():
    with open(MEAS, encoding="utf-8") as f:
        meas = [(float(r["time_s"]), float(r["pump2_total_kg_s"])) for r in csv.DictReader(f)]
    cases = [
        ("기준", {}),
        ("시간간격 절반", {"dt_fine": 0.05, "dt_coarse": 0.25}),
        ("수두 경계 섞기 폭 +-20 %", {"pump_blend": 0.2}),
        ("수두 경계 섞기 없음 (원본)", {"pump_blend": 0.0}),
        ("잠긴 회전자 K +3.6 (ANL)", {"branch_k_extra": 3.6}),
        ("나머지 손실 저유량 층류형 (5 % 이하)", {"rest_linear_below": 0.05}),
        ("예전 임시 모델 (회전수 비례)", {"flow_model": "prescribed"}),
    ]
    rows, series = [], {}
    for name, kw in cases:
        res = run(**kw)
        series[name] = res
        err_all = [at(res, t)[1] - m for t, m in meas]
        err_late = [at(res, t)[1] - m for t, m in meas if t >= 400]
        row = {"case": name}
        for t in (0, 30, 60, 100, 200, 400, 600, 900):
            row[f"w2_{t}s"] = round(at(res, t)[1], 2)
        row["RMSE_60_900"] = round(math.sqrt(sum(e * e for e in err_all) / len(err_all)), 2)
        row["RMSE_400_900"] = round(math.sqrt(sum(e * e for e in err_late) / len(err_late)), 2)
        row["w2_mean_400_900"] = round(sum(at(res, t)[1] for t, _ in meas if t >= 400) / sum(1 for t, _ in meas if t >= 400), 3)
        row["T_core_out_max_C"] = round(max(v[2] for v in res.values()) - 273.15, 1)
        rows.append(row)
        print(row)
    with open(os.path.join(HERE, "loop_validation_결과.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    figure(series, meas)


def figure(series, meas):
    W, H = 900, 380
    ACC, SUB, LINE = "#1e3a5f", "#4b5563", "#e5e7eb"
    cols = {"기준": "#dc2626", "잠긴 회전자 K +3.6 (ANL)": "#7c3aed",
            "나머지 손실 저유량 층류형 (5 % 이하)": "#0891b2", "예전 임시 모델 (회전수 비례)": "#9ca3af"}
    out = []
    # 왼쪽: 펌프 총유량 0~100 s
    l, r, t, b = 60, 430, 30, 50
    sx = lambda x: l + (r - l) * x / 100          # noqa: E731
    sy = lambda y: H - b - (H - t - b) * y / 500  # noqa: E731
    for yy in range(0, 501, 100):
        out.append(f'<line x1="{l}" x2="{r}" y1="{sy(yy):.1f}" y2="{sy(yy):.1f}" stroke="{LINE}"/>'
                   f'<text x="{l-6}" y="{sy(yy)+4:.1f}" text-anchor="end" font-size="12" fill="{SUB}">{yy}</text>')
    for xx in range(0, 101, 20):
        out.append(f'<text x="{sx(xx):.1f}" y="{H-b+18}" text-anchor="middle" font-size="12" fill="{SUB}">{xx}</text>')
    out.append(f'<text x="{(l+r)/2}" y="{H-12}" text-anchor="middle" font-size="12" fill="{SUB}">시간 [s]</text>'
               f'<text x="{l}" y="{t-12}" font-size="13" font-weight="bold" fill="{ACC}">펌프 총유량 [kg/s], 코스트다운</text>')
    for name in ("예전 임시 모델 (회전수 비례)", "기준"):
        res = series[name]
        pts = " ".join(f"{sx(k):.1f},{sy(v[0]):.1f}" for k, v in sorted(res.items()) if k <= 100)
        out.append(f'<polyline points="{pts}" fill="none" stroke="{cols[name]}" stroke-width="2.5"/>')
    out.append(f'<text x="{sx(22):.1f}" y="{sy(180):.1f}" font-size="12" fill="#dc2626">루프 운동량 (계산)</text>'
               f'<text x="{sx(40):.1f}" y="{sy(60):.1f}" font-size="12" fill="#6b7280">예전: 회전수 비례 + 4.5 % 하한</text>')
    # 오른쪽: 펌프 #2 유량 0~900 s
    l2, r2 = 510, 880
    sx2 = lambda x: l2 + (r2 - l2) * x / 900      # noqa: E731
    sy2 = lambda y: H - b - (H - t - b) * y / 14  # noqa: E731
    for yy in range(0, 15, 2):
        out.append(f'<line x1="{l2}" x2="{r2}" y1="{sy2(yy):.1f}" y2="{sy2(yy):.1f}" stroke="{LINE}"/>'
                   f'<text x="{l2-6}" y="{sy2(yy)+4:.1f}" text-anchor="end" font-size="12" fill="{SUB}">{yy}</text>')
    for xx in range(0, 901, 300):
        out.append(f'<text x="{sx2(xx):.1f}" y="{H-b+18}" text-anchor="middle" font-size="12" fill="{SUB}">{xx}</text>')
    out.append(f'<text x="{(l2+r2)/2}" y="{H-12}" text-anchor="middle" font-size="12" fill="{SUB}">시간 [s]</text>'
               f'<text x="{l2}" y="{t-12}" font-size="13" font-weight="bold" fill="{ACC}">펌프 #2 유량 [kg/s], 실측 비교</text>')
    for name in ("예전 임시 모델 (회전수 비례)", "나머지 손실 저유량 층류형 (5 % 이하)", "기준"):
        res = series[name]
        pts = " ".join(f"{sx2(k):.1f},{sy2(min(v[1], 14.5)):.1f}" for k, v in sorted(res.items()) if k >= 20)
        out.append(f'<polyline points="{pts}" fill="none" stroke="{cols[name]}" stroke-width="{2.5 if name == "기준" else 1.6}"/>')
    for tt, m in meas:
        out.append(f'<circle cx="{sx2(tt):.1f}" cy="{sy2(m):.1f}" r="4.5" fill="#111" stroke="#fff" stroke-width="1.5"/>')
    lg = [("기준 (잠긴 회전자 K 3.6도 같음)", "#dc2626"), ("나머지 손실 층류형", "#0891b2"),
          ("예전 회전수 비례", "#9ca3af")]
    for k, (lab, c) in enumerate(lg):
        xx, yy = (l2 + 14, H - b - 44 + k * 17) if k < 2 else (l2 + 250, H - b - 44)
        out.append(f'<line x1="{xx}" x2="{xx+20}" y1="{yy}" y2="{yy}" stroke="{c}" stroke-width="2.5"/>'
                   f'<text x="{xx+25}" y="{yy+4}" font-size="12" fill="{SUB}">{lab}</text>')
    xx, yy = l2 + 260, H - b - 27
    out.append(f'<circle cx="{xx}" cy="{yy}" r="4.5" fill="#111"/><text x="{xx+15}" y="{yy+4}" font-size="12" fill="{SUB}">실측 (판독)</text>')
    os.makedirs(os.path.join(HERE, "도면"), exist_ok=True)
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
           f'font-family="Malgun Gothic, Apple SD Gothic Neo, sans-serif"><rect width="{W}" height="{H}" fill="#fff"/>'
           + "".join(out) + "</svg>")
    with open(os.path.join(HERE, "도면", "loop_shrt17_pump2.svg"), "w", encoding="utf-8") as f:
        f.write(svg)
    print("그림 저장: 도면/loop_shrt17_pump2.svg")


if __name__ == "__main__":
    main()
