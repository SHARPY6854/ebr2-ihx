"""루프 운동량: 펌프 수두, 압력손실, 부력으로 1차 유량을 계산한다.

구조 (팀 자료조사 2-4절): 펌프 두 대가 각자 입구 배관을 지나 같은 입구 플레넘에서 합쳐진다.
    펌프 분기 i (i = 1, 2):  (L/A)_b dw_i/dt = H_i(s_i, w_i) - dP_b(w_i) - P_pl
    공통 루프:              (L/A)_c dm/dt   = P_pl - dP_c(m) + B + dP_EM,    m = w_1 + w_2
  P_pl : 입구 플레넘 압력 (펌프 흡입 기준, 차가운 기둥의 정수압은 루프를 돌면 사라지므로 뺀 값)
  H_i  : 팀원 펌프 수두 (사양서 식 3.1~3.7). 회전자가 멈추면 음수가 되어 저항으로 작동한다
  dP_b : 12" Sch40 고압 배관 마찰(Filonenko) + 90° 곡관 3개(Idelchik, R/D 0.5) + 플레넘 입구 K 1.0
  dP_c : 노심 봉다발(Cheng-Todreas) + Z-pipe(마찰, 곡관) + IHX(마찰) + 나머지 국부손실 R_rest m|m|
  B    : 부력 = sum over 뜨거운 구간 [rho_pool g dz - sum(rho g dz)]  (노심, 상부 플레넘, Z-pipe, IHX)
         저온풀, 펌프, 입구 배관, 입구 플레넘은 저온풀 온도라 기여 0
  dP_EM: 보조 EM 펌프 (SHRT-17은 0)

시간적분: 후방 오일러(새 유량으로 손실과 펌프 수두를 계산, 완전 암시적).
  부력과 Z-pipe, IHX 손실계수는 직전 온도로 고정 (열과 유량을 번갈아 푸는 반암시적 결합).
  미지수 (w_1, w_2)에 대해 Newton, 실패하면 이분법.

보정 (calibrate, t = 0에서 한 번):
  1. P_pl = H_1(CSV 회전수, 233.2 kg/s) - dP_b  -> 펌프 #1은 CSV 회전수 그대로
  2. 펌프 #2 회전수 배율: 232.8 kg/s에서 같은 P_pl을 내도록 (CSV 초기 회전수로는 269 kPa, 7 % 부족)
  3. R_rest: t = 0 정상상태 P_pl + B = dP_c(466 kg/s)가 되도록
  노심 오리피스와 노즐 형상이 사양서에 없어서 생긴 미지수 하나를 초기 실측 압력으로 정한다
  (팀 자료조사 7장, 정상상태 정합의 표준 방법). 저유량 거동은 보정하지 않는다 -> 자연순환 유량은 예측값이다.

PrescribedFlow(예전 임시 모델)는 비교용으로 남긴다.
"""

import math
from typing import Callable, Dict, Optional

from components.common import FLOW_GPM, PUMP_FLOW_GPM, gpm_to_kgs, pump_speed_ratio, rho_na
from components.ihx.ihx import mu_na
from components.zpipe.zpipe import friction_factor

G = 9.80665

# 펌프별 초기 유량은 common.PUMP_FLOW_GPM (SHRT-17 233.2 / 232.8 kg/s, SHRT-45R 240.5 / 240.2 kg/s)
PUMP_FLOW_GPM_SHRT17 = PUMP_FLOW_GPM["SHRT17"]   # 예전 이름

# 고압 입구 배관 (사양서 5.2.6절 p.118~123, 팀 자료조사 표 6), 펌프 한 대당
BRANCH_ID_M = 0.30323            # 12" Sch40 내경 (12.75 in - 2 x 0.406 in)
BRANCH_A_M2 = math.pi / 4 * BRANCH_ID_M ** 2
BRANCH_L_M = 4.311 + 0.647 + 2.223 + 1.185
BRANCH_K = 3 * 0.21 / 0.5 ** 2.5 + 1.0   # 90° 곡관 3개 (Idelchik, R/D = 0.5) + 플레넘 입구(급확대) 1.0


class PrescribedFlow:
    """예전 임시 모델: 펌프 유량 = 초기 유량 x max(회전수 비, 하한). 비교용."""
    name = "루프 운동량 (임시)"
    status = "임시: 회전수 비례 + 4.5 % 하한"

    def __init__(self, test: str = "SHRT17", floor_fraction: float = 0.045) -> None:
        self.mdot0 = gpm_to_kgs(FLOW_GPM[test]["pump_total"])
        self.ratio: Callable[[float], float] = pump_speed_ratio(test)
        self.floor = floor_fraction

    def pump_flow(self, t_s: float) -> float:
        return self.mdot0 * max(self.ratio(t_s), self.floor)


class LoopMomentum:
    name = "루프 운동량"
    status = "완료: 펌프 2분기 + 공통 루프, 후방 오일러, 부력 포함"

    def __init__(self, pumps, comps: Dict[str, object], frac: Dict[str, float],
                 rest_linear_below: float = 0.0, branch_k_extra: float = 0.0, test: str = "SHRT17") -> None:
        """pumps: PrimaryPumps, comps: system의 부품 사전, frac: 위치별 유량 비율 (펌프 총유량 기준).
        rest_linear_below: 나머지 국부손실을 m < x*m0에서 m에 비례(층류형)로 바꾸는 비율 (민감도용, 기본 0)
        branch_k_extra: 펌프 분기에 더할 국부손실 (민감도용, ANL의 잠긴 회전자 K 3.6 등)"""
        self.p = pumps
        self.c = comps
        self.frac = frac
        self.rest_lin = rest_linear_below
        self.k_extra = branch_k_extra
        self.w = {i: gpm_to_kgs(PUMP_FLOW_GPM[test][i]) for i in (1, 2)}
        self.m0 = self.w[1] + self.w[2]
        self.R_rest = 0.0
        self.T_pool = 626.0
        self.diag: Dict[str, float] = {}
        self._lag: Dict[str, float] = {}

    # ---- 손실과 부력 ---------------------------------------------------------------------
    def branch_dp(self, w: float) -> float:
        rho, mu = rho_na(self.T_pool), mu_na(self.T_pool)
        Re = abs(w) * BRANCH_ID_M / (BRANCH_A_M2 * mu)
        k = friction_factor(Re) * BRANCH_L_M / BRANCH_ID_M + BRANCH_K + self.k_extra
        return k * w * abs(w) / (2.0 * rho * BRANCH_A_M2 ** 2)

    def _rest_dp(self, m: float) -> float:
        m_lin = self.rest_lin * self.m0
        if abs(m) >= m_lin:
            return self.R_rest * m * abs(m)
        return self.R_rest * m * m_lin

    def _update_lagged(self, m_ref: float) -> None:
        """Z-pipe, IHX 손실을 m|m| 계수로 고정하고 부력을 직전 온도로 계산한다."""
        m_ref = m_ref if abs(m_ref) > 1e-3 else 1e-3
        mz, mi = m_ref * self.frac["ihx_inlet"], m_ref * self.frac["ihx_outlet"]
        hz = self.c["zpipe"].hydraulics(mz)
        hi = self.c["ihx"].hydraulics(mi)
        hc = self.c["core"].hydraulics(m_ref * self.frac["core_outlet"])
        hu = self.c["upper_plenum"].hydraulics(m_ref * self.frac["core_outlet"])
        dz_z = hz["z_out_m"] - hz["z_in_m"]
        rp = rho_na(self.T_pool)
        parts = {"core": rp * G * hc["dz_m"] - hc["dp_grav_Pa"],
                 "upper_plenum": rp * G * hu["dz_m"] - hu["dp_grav_Pa"],
                 "zpipe": rp * G * dz_z - hz["dp_grav_Pa"],
                 "ihx": rp * G * hi["dz_m"] - hi["dp_grav_Pa"]}
        pool = self.c.get("cold_pool")
        if pool is not None and hasattr(pool, "column_excess_head_Pa"):
            # 성층 저온풀: IHX 출구(2.34 m)에서 펌프 흡입구(3.694 m)까지 풀 안을 지나는 기둥이 흡입 온도와 다르면
            # 그 차이만큼 부력이 바뀐다 (완전 혼합이면 0)
            from components.cold_pool.cold_pool import Z_IHX_OUTLET_M, Z_PUMP_SUCTION_M
            parts["pool"] = -pool.column_excess_head_Pa(Z_IHX_OUTLET_M, Z_PUMP_SUCTION_M, self.T_pool)
        self._lag = {
            "a_z": hz["dp_loss_Pa"] / (m_ref * abs(m_ref)),
            "a_i": hi["dp_loss_Pa"] / (m_ref * abs(m_ref)),
            "B": sum(parts.values()),
            "LA_c": (hc["L_over_A_m_inv"] + hz["L_over_A_m_inv"] + hi["L_over_A_m_inv"]),
        }
        self._lag.update({f"B_{k}": v for k, v in parts.items()})

    def loop_dp(self, m: float) -> Dict[str, float]:
        """공통 루프 손실 [Pa] (유동 방향 +), 구성별."""
        f = self.frac
        d = {"core": self.c["core"].bundle_dp_Pa(m * f["core_outlet"]),
             "zpipe": self._lag["a_z"] * (m * f["ihx_inlet"]) * abs(m * f["ihx_inlet"]),
             "ihx": self._lag["a_i"] * (m * f["ihx_outlet"]) * abs(m * f["ihx_outlet"]),
             "rest": self._rest_dp(m)}
        d["total"] = sum(d.values())
        return d

    # ---- 보정 -----------------------------------------------------------------------
    def calibrate(self, T_pool_K: float, t_s: float = 0.0) -> Dict[str, float]:
        """system.init_steady() 뒤 t = 0 온도에서 한 번 부른다."""
        self.T_pool = T_pool_K
        w1, w2 = self.w[1], self.w[2]
        self.p.speed_scale = {1: 1.0, 2: 1.0}
        P_pl = self.p.head_Pa(t_s, 1, w1) - self.branch_dp(w1)
        from components.pump.팀원_원본.pump import speed_for
        s2_need = speed_for(w2, P_pl + self.branch_dp(w2))
        self.p.speed_scale[2] = s2_need / self.p.csv_speed_rpm(t_s, 2)
        self._update_lagged(self.m0)
        self.R_rest = 0.0
        known = self.loop_dp(self.m0)["total"]
        self.R_rest = (P_pl + self._lag["B"] + self.p.em_dp_Pa(t_s) - known) / self.m0 ** 2
        if self.R_rest <= 0.0:
            raise ValueError("보정 실패: 나머지 손실 계수가 음수")
        self.p.w = dict(self.w)
        self._record(t_s, P_pl)
        return dict(self.diag)

    # ---- 시간 진행 ---------------------------------------------------------------------
    def _branch_p(self, i: int, w: float, t: float, dt: float, LA_b: float) -> float:
        """분기 i의 플레넘 압력 (유량 w일 때)."""
        return self.p.head_Pa(t, i, w) - self.branch_dp(w) - LA_b * (w - self.w[i]) / dt

    def _residual(self, w1: float, w2: float, t: float, dt: float, LA_b: float, m_old: float):
        P1 = self._branch_p(1, w1, t, dt, LA_b)
        P2 = self._branch_p(2, w2, t, dt, LA_b)
        m = w1 + w2
        r_loop = P1 - self.loop_dp(m)["total"] + self._lag["B"] + self.p.em_dp_Pa(t) \
            - self._lag["LA_c"] * (m - m_old) / dt
        return P1 - P2, r_loop

    def _newton(self, t, dt, LA_b, m_old) -> Optional[tuple]:
        w1, w2 = self.w[1], self.w[2]
        for _ in range(40):
            r1, r2 = self._residual(w1, w2, t, dt, LA_b, m_old)
            if abs(r1) < 1e-3 and abs(r2) < 1e-3:
                return w1, w2
            h = 1e-4 + 1e-6 * (abs(w1) + abs(w2))
            a11, a21 = [(x - y) / h for x, y in zip(self._residual(w1 + h, w2, t, dt, LA_b, m_old), (r1, r2))]
            a12, a22 = [(x - y) / h for x, y in zip(self._residual(w1, w2 + h, t, dt, LA_b, m_old), (r1, r2))]
            det = a11 * a22 - a12 * a21
            if det == 0.0 or not math.isfinite(det):
                return None
            d1 = (r1 * a22 - r2 * a12) / det
            d2 = (a11 * r2 - a21 * r1) / det
            lim = 0.2 * max(abs(w1) + abs(w2), 1.0)       # 한 번에 크게 뛰지 않게
            s = min(1.0, lim / max(abs(d1), abs(d2), 1e-30))
            w1, w2 = w1 - s * d1, w2 - s * d2
        return None

    def _bisect_w(self, i, P, t, dt, LA_b):
        lo, hi = -300.0, 400.0          # 관성항 때문에 w에 대해 단조 감소
        for _ in range(70):
            mid = 0.5 * (lo + hi)
            if self._branch_p(i, mid, t, dt, LA_b) > P:
                lo = mid
            else:
                hi = mid
        return 0.5 * (lo + hi)

    def _bisect(self, t, dt, LA_b, m_old):
        lo, hi = -5.0e5, 2.0e6
        for _ in range(70):
            P = 0.5 * (lo + hi)
            w1, w2 = self._bisect_w(1, P, t, dt, LA_b), self._bisect_w(2, P, t, dt, LA_b)
            m = w1 + w2
            r = P - self.loop_dp(m)["total"] + self._lag["B"] + self.p.em_dp_Pa(t) \
                - self._lag["LA_c"] * (m - m_old) / dt
            if r > 0:      # 플레넘 압력이 남는다 -> 더 높은 P를 시험 (분기 유량은 줄고 루프 유량 증가 여지)
                hi = P
            else:
                lo = P
        P = 0.5 * (lo + hi)
        return self._bisect_w(1, P, t, dt, LA_b), self._bisect_w(2, P, t, dt, LA_b)

    def step(self, dt: float, t_new: float, T_pool_K: float) -> float:
        """dt 진행 뒤 펌프 총유량 [kg/s]을 돌려준다. 온도는 직전 스텝 값을 쓴다."""
        self.T_pool = T_pool_K
        LA_b = BRANCH_L_M / BRANCH_A_M2
        m_old = self.w[1] + self.w[2]
        m_guess = m_old
        sol = None
        self.used_bisection = False
        for _ in range(3):                      # Picard: Z-pipe/IHX 손실계수를 새 유량으로 갱신
            self._update_lagged(m_guess)
            sol = self._newton(t_new, dt, LA_b, m_old)
            if sol is None:
                sol = self._bisect(t_new, dt, LA_b, m_old)
                self.used_bisection = True
                self.n_bisection = getattr(self, "n_bisection", 0) + 1
            if abs(sol[0] + sol[1] - m_guess) < 1e-4 * max(abs(m_guess), 1.0):
                break
            m_guess = sol[0] + sol[1]
        self.w = {1: sol[0], 2: sol[1]}
        self.p.w = dict(self.w)
        P_pl = self._branch_p(1, sol[0], t_new, dt, LA_b)
        self._record(t_new, P_pl)
        return sol[0] + sol[1]

    def _record(self, t: float, P_pl: float) -> None:
        m = self.w[1] + self.w[2]
        d = self.loop_dp(m)
        self.diag = {"w1_kg_s": self.w[1], "w2_kg_s": self.w[2], "m_kg_s": m,
                     "P_plenum_Pa": P_pl, "H1_Pa": self.p.head_Pa(t, 1, self.w[1]),
                     "H2_Pa": self.p.head_Pa(t, 2, self.w[2]), "dp_branch1_Pa": self.branch_dp(self.w[1]),
                     "dp_core_Pa": d["core"], "dp_zpipe_Pa": d["zpipe"], "dp_ihx_Pa": d["ihx"],
                     "dp_rest_Pa": d["rest"], "B_Pa": self._lag["B"], "dp_em_Pa": self.p.em_dp_Pa(t),
                     "s1_rpm": self.p.speed_rpm(t, 1), "s2_rpm": self.p.speed_rpm(t, 2),
                     "Re_core": self.c["core"].bundle_Re(m * self.frac["core_outlet"])}
        self.diag.update({k: v for k, v in self._lag.items() if k.startswith("B_")})

    def pump_flow(self, t_s: float) -> float:
        return self.w[1] + self.w[2]


# ---- 자체 검산 ------------------------------------------------------------------------------
def _run_self_checks() -> None:
    import os
    import sys
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    import system as S
    from components.pump.팀원_원본 import pump as tm

    ok_all = True

    def check(name, cond, detail):
        nonlocal ok_all
        ok_all &= bool(cond)
        print(f"  [{'통과' if cond else '실패'}] {name}: {detail}")

    print("루프 운동량 + 펌프 자체 검산")
    check("정격점 수두 (팀원 식 3.1)", abs(tm.pump_head(870.0, 250.2) - 358530.0) < 1.0,
          f"{tm.pump_head(870.0, 250.2):,.0f} Pa")
    check("정지 회전자 125 kg/s (팀원 문서 -56.9 kPa)", abs(tm.pump_head(0.0, 125.1) / 1e3 + 56.9) < 0.05,
          f"{tm.pump_head(0.0, 125.1)/1e3:.1f} kPa")

    s = S.PrimarySystem("SHRT17")
    s.init_steady()
    lm, d = s.flow, s.flow.diag
    LA_b = BRANCH_L_M / BRANCH_A_M2
    P1 = lm.p.head_Pa(0.0, 1, lm.w[1]) - lm.branch_dp(lm.w[1])
    P2 = lm.p.head_Pa(0.0, 2, lm.w[2]) - lm.branch_dp(lm.w[2])
    r_loop = P1 - lm.loop_dp(lm.m0)["total"] + lm._lag["B"]
    check("t = 0 두 분기 플레넘 압력 일치", abs(P1 - P2) < 1.0, f"{P1/1e3:.3f} / {P2/1e3:.3f} kPa")
    check("t = 0 루프 압력 균형", abs(r_loop) < 1.0, f"잔차 {r_loop:.2e} Pa")
    check("t = 0 펌프 #1 수두 vs 실측 토출압 295.8 kPa", abs(d["H1_Pa"] / 295.8e3 - 1) < 0.02,
          f"{d['H1_Pa']/1e3:.1f} kPa ({(d['H1_Pa']/295.8e3-1)*100:+.1f} %)")
    check("보정 계수 양수, 펌프 #2 배율 5 % 이내", lm.R_rest > 0 and abs(lm.p.speed_scale[2] - 1) < 0.05,
          f"R_rest {lm.R_rest:.4f}, 배율 {lm.p.speed_scale[2]:.4f}")

    # 시간을 0에 고정하고 진행하면 유량이 그대로여야 한다 (정상상태가 운동량식의 해인지)
    m0 = lm.m0
    for _ in range(40):
        m = lm.step(0.5, 0.0, s.pool.T)
    check("시간 고정 40스텝 유량 유지", abs(m - m0) < 1e-3, f"{m0:.4f} -> {m:.4f} kg/s")

    # Newton과 이분법이 같은 답을 내는지 (코스트다운 중, 자연순환 중)
    for t_chk in (6.5, 45.0, 300.0):
        s2 = S.PrimarySystem("SHRT17")
        s2.init_steady()
        t = 0.0
        while t < t_chk - 1e-9:
            dt = 0.1 if t < 100 - 1e-9 else 0.5
            t = round(t + dt, 6)
            s2.step(dt, t)
        f = s2.flow
        m_old = f.w[1] + f.w[2]
        f._update_lagged(m_old)
        a = f._newton(t + 0.1, 0.1, LA_b, m_old)
        bsol = f._bisect(t + 0.1, 0.1, LA_b, m_old)
        rb = f._residual(bsol[0], bsol[1], t + 0.1, 0.1, LA_b, m_old)
        if a is None:   # Newton이 못 풀면 이분법 해라도 잔차가 작아야 한다
            check(f"Newton 실패 -> 이분법 해의 잔차 (t = {t_chk:g} s)", max(map(abs, rb)) < 1.0,
                  f"w1 {bsol[0]:.4f}, w2 {bsol[1]:.4f}, 잔차 {max(map(abs, rb)):.2e} Pa")
        else:
            diff = max(abs(a[0] - bsol[0]), abs(a[1] - bsol[1]))
            check(f"Newton = 이분법 (t = {t_chk:g} s)", diff < 1e-3,
                  f"w1 {a[0]:.4f}/{bsol[0]:.4f}, w2 {a[1]:.4f}/{bsol[1]:.4f}")

    # 자연순환 정상해: 펌프 정지, 온도 고정이면 B = 손실 합이 되는 유량으로 수렴해야 한다
    f = s2.flow
    f.p._rpm = {1: (lambda t: 0.0), 2: (lambda t: 0.0)}
    m = f.w[1] + f.w[2]
    for _ in range(400):
        f._update_lagged(m)
        m = f.step(0.5, 1000.0, s2.pool.T)
    f._update_lagged(m)
    wb = m / 2
    resist = f.loop_dp(m)["total"] + f.branch_dp(wb) - tm.pump_head(0.0, wb)
    check("자연순환 정상해: 부력 = 손실", abs(resist - f._lag["B"]) < 0.5,
          f"{m:.3f} kg/s, 부력 {f._lag['B']:.1f} Pa, 손실 {resist:.1f} Pa")
    print("모두 통과" if ok_all else "실패 항목 있음")


if __name__ == "__main__":
    _run_self_checks()
