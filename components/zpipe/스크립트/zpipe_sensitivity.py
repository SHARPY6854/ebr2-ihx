"""Z-pipe 민감도: 격자 수, 불확실한 열전달 입력, 유량을 바꿔 SHRT-17 결합 계산을 다시 돌린다.

보는 값: (IHX 1차 입구 - Z-pipe 입구) 온도차 = Z-pipe가 만드는 차이 [K], 정상상태 열손실 [MW]
실행: python components/zpipe/스크립트/zpipe_sensitivity.py   (저장소 최상위에서)
결과: components/zpipe/스크립트/zpipe_sensitivity_결과.csv
"""
import csv
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, ROOT)

import system as S  # noqa: E402
from components.loop_momentum.loop_momentum import PrescribedFlow  # noqa: E402
from components.zpipe.zpipe import ZPipe  # noqa: E402

MARKS = [0, 30, 60, 100, 200, 300, 600, 900]
CASES = [
    # 이름, ZPipe 인자, 유량 모델 ("momentum" = 루프 운동량, 숫자 = 예전 임시 모델의 하한 비율)
    ("기준 (18칸)", {}, "momentum"),
    ("9칸", {"parts_per_region": 1}, "momentum"),
    ("36칸", {"parts_per_region": 4}, "momentum"),
    ("72칸", {"parts_per_region": 8}, "momentum"),
    ("단열 (예전 모델)", {"heat_loss": False, "structure_heat_capacity": False}, "momentum"),
    ("구조물 열용량 없음", {"structure_heat_capacity": False}, "momentum"),
    ("정체 소듐 대류 x3", {"ann_k_factor": 3.0}, "momentum"),
    ("바깥 h 500 W/m2K", {"h_out_W_m2K": 500.0}, "momentum"),
    ("바깥 h 10000 W/m2K", {"h_out_W_m2K": 10000.0}, "momentum"),
    ("예전 임시 유량 (회전수 비례, 4.5 % 하한)", {}, 0.045),
]


def run(zkw, flow):
    sysm = S.PrimarySystem("SHRT17", flow_model="momentum" if flow == "momentum" else "prescribed")
    sysm.c["zpipe"] = ZPipe(**zkw)
    if flow != "momentum":
        sysm.flow = PrescribedFlow("SHRT17", floor_fraction=flow)
    sysm.init_steady()
    out = {0: dict(sysm.state)}
    t = 0.0
    while t < 900.0 - 1e-9:
        dt = 0.1 if t < 100.0 - 1e-9 else 0.5
        t = round(t + dt, 6)
        sysm.step(dt, t)
        if abs(t - round(t)) < 1e-6 and round(t) in MARKS:
            out[round(t)] = dict(sysm.state)
    return out


def main():
    rows = []
    print("Z-pipe가 만드는 온도차 = IHX1 입구 - Z-pipe 입구 [K]")
    print(f"{'케이스':24s}" + "".join(f"{m:>7d}s" for m in MARKS) + "   열손실[MW] 저온풀[°C] 유량900s")
    for name, zkw, flow in CASES:
        res = run(zkw, flow)
        d = {m: res[m]["T_zpipe_out_K"] - res[m]["T_zpipe_in_K"] for m in MARKS}
        q0 = res[0]["Q_zpipe_loss_W"] / 1e6
        tp0 = res[0]["T_pool_K"] - 273.15
        mz = res[900].get("mdot_ihx_kg_s", float("nan"))
        print(f"{name:24s}" + "".join(f"{d[m]:+8.2f}" for m in MARKS) + f"   {q0:9.2f} {tp0:9.2f} {mz:7.1f}")
        rows.append({"case": name, **{f"dT_{m}s_K": round(d[m], 3) for m in MARKS},
                     "Q_loss_t0_MW": round(q0, 4), "T_pool_t0_C": round(tp0, 3),
                     "T_ihx1_in_900s_C": round(res[900]["T_zpipe_out_K"] - 273.15, 3),
                     "mdot_zpipe_900s_kg_s": round(mz, 2)})
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "zpipe_sensitivity_결과.csv")
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print("저장:", path)


if __name__ == "__main__":
    main()
