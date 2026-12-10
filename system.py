"""EBR-II 1차계통 계통 구동기 (뼈대).

부품을 흐름 순서대로 이어서 매 시간 스텝마다 돌린다.

    저온풀 -> 1차 펌프 -> 하부 플레넘 -> 노심 -> 상부 플레넘 -> Z-pipe -> IHX -> 저온풀
                 (누설은 각 위치의 온도로 저온풀에 바로 돌아간다)

한 스텝 순서
  1. 루프 운동량: 1차 펌프 유량 mdot(t)  (지금은 임시: 회전수 비례)
  2. 위치별 유량 = 펌프 유량 x 표 5.3.1.1 비율 (누설 비율 일정 가정)
  3. 흐름 순서대로 각 부품 step(dt, T_in, mdot, t) -> T_out 을 다음 부품의 입구로
  4. 저온풀이 IHX 출구와 누설을 모두 받아 섞는다

부품은 components/ 아래에 있고, 각자 같은 함수 모양을 지킨다 (연동_규약.md).
팀원 코드가 오면 아래 build_components()에서 해당 임시 부품만 바꿔 끼운다.

실행: python system.py            (SHRT-17, 0~900 s, 결과는 결과/system_shrt17.csv)
     python system.py --test SHRT45R (출력은 실측 총출력 경계조건, 결과는 결과/system_shrt45r.csv)
     python system.py --t-end 100
"""

import argparse
import csv
import os
import sys
from typing import Dict, List

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from components.cold_pool.cold_pool import Z_IHX_OUTLET_M, Z_LEAK, ColdPool, StratifiedPool  # noqa: E402
from components.common import CORE_INLET_F, FLOW_GPM, f_to_k, flow_fractions, k_to_c  # noqa: E402
from components.core.core import Core  # noqa: E402
from components.ihx.ihx_component import IHXComponent  # noqa: E402
from components.loop_momentum.loop_momentum import LoopMomentum, PrescribedFlow  # noqa: E402
from components.lower_plenum.lower_plenum import LowerPlenum  # noqa: E402
from components.pump.pump import PrimaryPumps  # noqa: E402
from components.upper_plenum.upper_plenum import UpperPlenum  # noqa: E402
from components.zpipe.zpipe import ZPipe  # noqa: E402

T_POOL_SPEC_K = f_to_k(CORE_INLET_F["SHRT17"])  # 사양서 SHRT-17 노심 입구 351.56 °C (정상상태 반복의 시작값)


def build_components(test: str, upper_mode: str = "two_zone", upper_wall_h: float = 0.0,
                     lower_volume_scale: float = 1.0) -> Dict[str, object]:
    """흐름 순서의 부품 목록. 팀원 코드가 오면 여기서 바꿔 끼운다."""
    return {
        "pump": PrimaryPumps(test),
        "lower_plenum": LowerPlenum(volume_scale=lower_volume_scale),
        "core": Core(test),
        "upper_plenum": UpperPlenum(mode=upper_mode, wall_h_W_m2K=upper_wall_h),
        "zpipe": ZPipe(),
        "ihx": IHXComponent(test),
    }


class PrimarySystem:
    def __init__(self, test: str = "SHRT17", flow_model: str = "momentum", pool_model: str = "mixed",
                 pool_D_eff: float = 1e-3, upper_mode: str = "two_zone", upper_wall_h: float = 0.0,
                 lower_volume_scale: float = 1.0, **loop_kwargs) -> None:
        if test not in FLOW_GPM:
            raise ValueError(f"시험 이름은 {list(FLOW_GPM)} 중 하나: {test}")
        self.test = test
        self.T_pool_spec = f_to_k(CORE_INLET_F[test])
        self.c = build_components(test, upper_mode, upper_wall_h, lower_volume_scale)
        # 저온풀: mixed (완전 혼합, 기본) / stratified (24층 성층, 민감도용)
        # SHRT-17 입구 플레넘 실측(ANL/NSE-22/11 그림 5.4)과 비교하면 완전 혼합이 가장 잘 맞는다
        # (고압 플레넘 변화 RMSE 0.77 K, 성층 D 1e-3은 1.36 K: 흡입 온도가 실측과 반대로 오름).
        self.pool = (StratifiedPool(self.T_pool_spec, D_eff_m2_s=pool_D_eff) if pool_model == "stratified"
                     else ColdPool(self.T_pool_spec))
        self.c["cold_pool"] = self.pool
        self.frac = flow_fractions(FLOW_GPM[test])
        # momentum: 펌프 수두 + 손실 + 부력으로 유량 계산 / prescribed: 예전 임시 모델 (회전수 비례)
        self.flow = (LoopMomentum(self.c["pump"], self.c, self.frac, test=test, **loop_kwargs)
                     if flow_model == "momentum" else PrescribedFlow(test))
        self.state: Dict[str, float] = {}

    def flows(self, m_pump: float) -> Dict[str, float]:
        return {k: m_pump * f for k, f in self.frac.items()}

    def _march(self, T_pool: float, m: Dict[str, float], t: float, dt: float = 0.0) -> List[tuple]:
        """흐름 순서대로 온도를 넘긴다. dt=0이면 정상상태, 아니면 과도 1스텝.
        반환: 저온풀로 돌아가는 (유량, 온도) 목록."""
        def run(name: str, T_in: float, mdot: float) -> float:
            comp = self.c[name]
            return comp.init_steady(T_in, mdot, t) if dt == 0.0 else comp.step(dt, T_in, mdot, t)

        T_pump = run("pump", T_pool, m["pump_total"])
        T_lp = run("lower_plenum", T_pump, m["lower_plenum"])
        T_core = run("core", T_lp, m["core_outlet"])
        T_up = run("upper_plenum", T_core, m["core_outlet"])
        zp = self.c["zpipe"]
        zp.T_ambient_K = T_pool   # Z-pipe 바깥은 저온풀 (성층이면 칸 높이의 층 온도)
        zp.T_ambient_cells = ([self.pool.T_at(z) for z in zp.cell_mid_elevations()]
                              if (dt > 0.0 and isinstance(self.pool, StratifiedPool)) else None)
        T_z = run("zpipe", T_up, m["ihx_inlet"])
        T_ihx = run("ihx", T_z, m["ihx_outlet"])

        ihx_res = self.c["ihx"].last
        self.state = {
            "T_pool_K": T_pool, "T_core_in_K": T_lp, "T_HP_K": self.c["lower_plenum"].T_HP,
            "T_LP_K": self.c["lower_plenum"].T_LP, "T_upper_A_K": self.c["upper_plenum"].T_A, "T_core_out_K": T_core, "T_zpipe_in_K": T_up,
            "Q_zpipe_loss_W": self.c["zpipe"].Q_to_pool_W,
            "T_zpipe_out_K": T_z, "T_ihx1_out_K": T_ihx,
            "T_ihx2_in_K": float(ihx_res["T2_in_K"]), "T_ihx2_out_K": float(ihx_res["T2_out_K"]),
            "Q_ihx_W": float(ihx_res["Q_W"]), "P_core_W": self.c["core"].last_P_W,
        }
        # 저온풀로 돌아가는 흐름 (유량, 온도, 들어오는 높이): IHX 번들 출구 + 누설 4곳 (표 5.3.1.1의 위치별 차이)
        return [
            (m["ihx_outlet"], T_ihx, Z_IHX_OUTLET_M),
            (m["pump_total"] - m["lower_plenum"], T_pump, Z_LEAK["pump_to_plenum"]),   # 펌프-플레넘 사이 (차가움)
            (m["lower_plenum"] - m["core_outlet"], T_lp, Z_LEAK["core_bypass"]),       # 노심 우회 (차가움)
            (m["core_outlet"] - m["ihx_inlet"], T_up, Z_LEAK["upper_plenum"]),         # 원자로 덮개 (뜨거움)
            (m["ihx_inlet"] - m["ihx_outlet"], T_z, Z_LEAK["ihx_inlet"]),              # IHX 입구 (뜨거움)
        ]

    def init_steady(self, tol_K: float = 1e-6, max_iter: int = 200) -> int:
        """t=0 정상상태: 저온풀 온도를 '돌아오는 흐름의 혼합온도'와 같아질 때까지 맞춘다."""
        m = self.flows(self.flow.pump_flow(0.0))
        T_pool = self.T_pool_spec
        for it in range(1, max_iter + 1):
            T_ret = ColdPool.mixed_temperature(self._march(T_pool, m, 0.0), self.c["zpipe"].Q_to_pool_W)
            if abs(T_ret - T_pool) < tol_K:
                break
            T_pool = T_ret
        self.pool.init_uniform(T_pool)        # t = 0: 저온풀 전체가 같은 온도 (성층 모델도)
        self._march(T_pool, m, 0.0)
        if isinstance(self.flow, LoopMomentum):
            self.flow.calibrate(T_pool, 0.0)     # t = 0 운전점에 펌프 #2 회전수 배율과 나머지 손실 계수를 맞춘다
        return it

    def step(self, dt: float, t_new: float) -> None:
        if isinstance(self.flow, LoopMomentum):
            m_pump = self.flow.step(dt, t_new, self.pool.T)   # 직전 온도로 부력 계산 -> 새 유량
        else:
            m_pump = self.flow.pump_flow(t_new)
        m = self.flows(m_pump)
        returns = self._march(self.pool.T, m, t_new, dt)
        self.pool.step(dt, returns, self.c["zpipe"].heat_to_pool_by_height())   # Z-pipe 벽으로 빠진 열도 칸 높이로
        self.state["T_pool_K"] = self.pool.T
        if isinstance(self.pool, StratifiedPool):
            self.state["T_pool_top_K"], self.state["T_pool_bottom_K"] = self.pool.Tl[-1], self.pool.Tl[0]
            self.state["T_pool_mean_K"] = self.pool.mean_T()
        self.state["mdot_pump_kg_s"] = m["pump_total"]
        self.state["mdot_ihx_kg_s"] = m["ihx_outlet"]
        if isinstance(self.flow, LoopMomentum):
            self.state.update(self.flow.diag)


def record(t: float, s: Dict[str, float]) -> Dict[str, float]:
    return {
        "time_s": round(t, 4),
        "mdot_pump_kg_s": s.get("mdot_pump_kg_s", float("nan")),
        "mdot_ihx_kg_s": s.get("mdot_ihx_kg_s", float("nan")),
        "w_pump1_kg_s": s.get("w1_kg_s", float("nan")),
        "w_pump2_kg_s": s.get("w2_kg_s", float("nan")),
        "buoyancy_kPa": s.get("B_Pa", float("nan")) / 1e3,
        "P_plenum_kPa": s.get("P_plenum_Pa", float("nan")) / 1e3,
        "P_core_MW": s["P_core_W"] / 1e6,
        "dp_em_kPa": s.get("dp_em_Pa", float("nan")) / 1e3,
        "Q_ihx_MW": s["Q_ihx_W"] / 1e6,
        "T_pool_C": k_to_c(s["T_pool_K"]),
        "T_HP_C": k_to_c(s["T_HP_K"]),
        "T_LP_C": k_to_c(s["T_LP_K"]),
        "T_core_out_C": k_to_c(s["T_core_out_K"]),
        "T_upper_A_C": k_to_c(s["T_upper_A_K"]),
        "T_zpipe_in_C": k_to_c(s["T_zpipe_in_K"]),
        "Q_zpipe_loss_MW": s["Q_zpipe_loss_W"] / 1e6,
        "T_pool_top_C": k_to_c(s.get("T_pool_top_K", s["T_pool_K"])),
        "T_pool_bottom_C": k_to_c(s.get("T_pool_bottom_K", s["T_pool_K"])),
        "T_ihx1_in_C": k_to_c(s["T_zpipe_out_K"]),
        "T_ihx1_out_C": k_to_c(s["T_ihx1_out_K"]),
        "T_ihx2_in_C": k_to_c(s["T_ihx2_in_K"]),
        "T_ihx2_out_C": k_to_c(s["T_ihx2_out_K"]),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="EBR-II 1차계통 결합 계산 (뼈대)")
    ap.add_argument("--test", default="SHRT17", choices=list(FLOW_GPM))
    ap.add_argument("--t-end", type=float, default=900.0)
    ap.add_argument("--flow", default="momentum", choices=["momentum", "prescribed"])
    ap.add_argument("--pool", default="mixed", choices=["mixed", "stratified"])
    args = ap.parse_args()

    sysm = PrimarySystem(args.test, flow_model=args.flow, pool_model=args.pool)
    n_iter = sysm.init_steady()
    s = sysm.state
    m0 = sysm.flows(sysm.flow.pump_flow(0.0))
    print("=" * 72)
    print(f"[t = 0 정상상태] 저온풀 온도 맞춤 {n_iter}회 반복")
    print(f"  노심 출력 {s['P_core_W']/1e6:.2f} MW / IHX 열량 {s['Q_ihx_W']/1e6:.2f} MW")
    print(f"  저온풀(노심 입구) {k_to_c(s['T_pool_K']):.2f} °C  (사양서 {k_to_c(sysm.T_pool_spec):.2f} °C)")
    print(f"  노심 출구 {k_to_c(s['T_core_out_K']):.2f} °C -> Z-pipe 출구 = IHX 1차 입구 {k_to_c(s['T_zpipe_out_K']):.2f} °C "
          f"(Z-pipe 열손실 {s['Q_zpipe_loss_W']/1e6:.2f} MW)")
    print(f"  IHX 1차 출구 {k_to_c(s['T_ihx1_out_K']):.2f} °C, 2차 출구 {k_to_c(s['T_ihx2_out_K']):.2f} °C")
    print(f"  펌프 {m0['pump_total']:.1f} kg/s, 노심 {m0['core_outlet']:.1f}, Z-pipe {m0['ihx_inlet']:.1f}, "
          f"IHX 번들 {m0['ihx_outlet']:.1f} kg/s")
    print(f"  Z-pipe 체류시간 {sysm.c['zpipe'].residence_time_s(m0['ihx_inlet']):.2f} s")

    s["mdot_pump_kg_s"], s["mdot_ihx_kg_s"] = m0["pump_total"], m0["ihx_outlet"]
    if isinstance(sysm.flow, LoopMomentum):
        s.update(sysm.flow.diag)
        d = sysm.flow.diag
        print(f"  루프 보정: 플레넘 {d['P_plenum_Pa']/1e3:.1f} kPa = 노심 봉다발 {d['dp_core_Pa']/1e3:.1f} + Z-pipe "
              f"{d['dp_zpipe_Pa']/1e3:.1f} + IHX {d['dp_ihx_Pa']/1e3:.1f} + 나머지 {d['dp_rest_Pa']/1e3:.1f} - 부력 "
              f"{d['B_Pa']/1e3:.2f} kPa")
        print(f"  펌프 #2 회전수 배율 {sysm.c['pump'].speed_scale[2]:.4f} (CSV 초기 {sysm.c['pump'].csv_speed_rpm(0.0, 2):.1f} rpm -> "
              f"{d['s2_rpm']:.1f} rpm), 나머지 손실계수 {sysm.flow.R_rest:.4f} Pa/(kg/s)^2")
    rows = [record(0.0, s)]
    t = 0.0
    while t < args.t_end - 1e-9:
        dt = 0.1 if t < 100.0 - 1e-9 else 0.5
        t = min(t + dt, args.t_end)
        sysm.step(dt, t)
        rows.append(record(t, sysm.state))

    out_dir = os.path.join(ROOT, "결과")
    os.makedirs(out_dir, exist_ok=True)
    out_csv = os.path.join(out_dir, f"system_{args.test.lower()}.csv")
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        for r in rows:
            w.writerow({k: (f"{v:.6g}" if isinstance(v, float) else v) for k, v in r.items()})

    print("-" * 72)
    print(" 시각   펌프유량  출력    IHX열량  저온풀  노심출구  IHX1입구  IHX1출구  IHX2출구")
    print("  [s]   [kg/s]   [MW]    [MW]     [°C]    [°C]      [°C]      [°C]      [°C]")
    marks = {0, 5, 15, 30, 50, 100, 300, 600, 900}
    for r in rows:
        if r["time_s"] in marks:
            print(f"{r['time_s']:5.0f} {r['mdot_pump_kg_s']:8.1f} {r['P_core_MW']:7.2f} {r['Q_ihx_MW']:7.2f} "
                  f"{r['T_pool_C']:8.2f} {r['T_core_out_C']:8.2f} {r['T_ihx1_in_C']:9.2f} "
                  f"{r['T_ihx1_out_C']:9.2f} {r['T_ihx2_out_C']:9.2f}")
    print(f"결과 저장: {out_csv}")


if __name__ == "__main__":
    main()
