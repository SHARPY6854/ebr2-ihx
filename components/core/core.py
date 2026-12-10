"""노심 (임시 모델: 노심 담당 팀원 코드가 오면 바꾼다).

열: 사양서 출력 시간표 P(t)를 열수지로만 나트륨에 더한다. 연료와 피복관의 열용량은 없다.
    T_out = T_in + P(t) / (mdot * cp)
SHRT-17 초기값에서 노심 출구 450.39 °C가 나오며, IHX 05번 문서의 계산과 같다.

수력 (루프 운동량용, hydraulics):
  - 구동 집합체 봉다발 마찰: Cheng-Todreas Detailed 형태 (Upgraded, Chen et al. 2018) 층류-천이-난류 전 영역
      f = C_fL/Re                                  Re <= Re_L
      f = C_fL/Re (1-psi)^(1/3) + C_fT/Re^0.18 psi^(1/3)    Re_L < Re < Re_T
      f = C_fT/Re^0.18                             Re >= Re_T
      Re_L = 320·10^(P/D-1), Re_T = 10^4·10^(0.7(P/D-1)), psi = log(Re/Re_L)/log(Re_T/Re_L)
      C_fL = (-974.6 + 1612.0 P/D - 598.5 (P/D)^2) (H/D)^(0.06 - 0.085 P/D)
      C_fT = (0.8063 - 0.9022 log10(H/D) + 0.3526 log10(H/D)^2) (P/D)^9.7 (H/D)^(1.78 - 2.0 P/D)
    형상 (사양서 표 4.1.1, 4.1.2, 팀 자료조사 표 2): 91봉, D 4.41 mm, P/D 1.281, H/D 34.6, Dh 2.71 mm,
    유동면적 1226 mm². 높은압력 플레넘(1~7열 127자리)이 노심 유량의 85 %를 받는다고 보고
    "같은 집합체 127개"로 대표한다 (가정). 봉다발 길이 0.61 m (연료봉 전체 길이, 가정)
  - 오리피스, 노즐, 차폐블록 같은 나머지 국부손실은 형상 자료가 없어 루프 운동량이 t = 0 실측
    압력에 맞춰 한 덩어리 계수로 보정한다 (팀 자료조사 7장의 방법)
  - 중력: 가열 구간 0~0.3429 m에서 온도가 선형으로 오른다고 보고 sum(rho g dz)

팀원 코드가 오면 바꿀 것: 채널별 연료/피복관/냉각재 열전달과 열용량, SHRT-45R 점동특성, 채널별 압력손실
"""

import math
from typing import Callable, Dict

from components.common import cp_na, power_schedule, rho_na
from components.ihx.ihx import mu_na

G = 9.80665
FUEL_TOP_M = 0.3429             # 활성 노심 높이 (사양서 표 4.1.1), 바닥이 높이 기준 0
N_HP_SA = 127                   # 1~7열 집합체 자리 수 (1+6+12+18+24+30+36)
HP_FLOW_FRACTION = 0.85         # 높은압력 플레넘 몫 (사양서 2장, 약 85 %)
P_OVER_D = 1.281
H_OVER_D = 34.6
DH_BUNDLE_M = 2.71e-3
A_BUNDLE_M2 = 1226e-6
L_BUNDLE_M = 0.61               # 가정
L_SA_M = 2.34                   # 집합체 전체 길이 (관성 L/A 추정용, 가정)


def _ctd_coeffs(pd: float = P_OVER_D, hd: float = H_OVER_D):
    cfl = (-974.6 + 1612.0 * pd - 598.5 * pd ** 2) * hd ** (0.06 - 0.085 * pd)
    lg = math.log10(hd)
    cft = (0.8063 - 0.9022 * lg + 0.3526 * lg ** 2) * pd ** 9.7 * hd ** (1.78 - 2.0 * pd)
    re_l = 320.0 * 10.0 ** (pd - 1.0)
    re_t = 1.0e4 * 10.0 ** (0.7 * (pd - 1.0))
    return cfl, cft, re_l, re_t


CFL, CFT, RE_L, RE_T = _ctd_coeffs()


def ctd_friction(Re: float) -> float:
    """와이어랩 봉다발 Darcy 마찰계수 (Upgraded Cheng-Todreas)."""
    if Re <= 1e-9:
        return 0.0
    if Re <= RE_L:
        return CFL / Re
    if Re >= RE_T:
        return CFT / Re ** 0.18
    psi = math.log(Re / RE_L) / math.log(RE_T / RE_L)
    return CFL / Re * (1.0 - psi) ** (1.0 / 3.0) + CFT / Re ** 0.18 * psi ** (1.0 / 3.0)


class Core:
    name = "노심"
    status = "임시: 출력 시간표 + 열수지 (열용량 없음), 봉다발 마찰 Cheng-Todreas"

    def __init__(self, test: str = "SHRT17") -> None:
        self.power_W: Callable[[float], float] = power_schedule(test)
        self.last_P_W = 0.0
        self.T_in = self.T_out = 700.0

    def _outlet(self, T_in_K: float, mdot_kg_s: float, t_s: float) -> float:
        P = self.power_W(t_s)
        self.last_P_W = P
        T_out = T_in_K + 50.0
        for _ in range(4):  # cp를 입출구 평균온도에서 다시 계산 (몇 번이면 수렴)
            T_out = T_in_K + P / (mdot_kg_s * cp_na(0.5 * (T_in_K + T_out)))
        self.T_in, self.T_out = T_in_K, T_out
        return T_out

    def init_steady(self, T_in_K: float, mdot_kg_s: float, t_s: float = 0.0) -> float:
        return self._outlet(T_in_K, mdot_kg_s, t_s)

    def step(self, dt_s: float, T_in_K: float, mdot_kg_s: float, t_s: float) -> float:
        return self._outlet(T_in_K, mdot_kg_s, t_s)

    def bundle_dp_Pa(self, mdot_kg_s: float) -> float:
        """구동 집합체 하나의 봉다발 마찰 [Pa] (유동 방향 +)."""
        T = 0.5 * (self.T_in + self.T_out)
        m_sa = HP_FLOW_FRACTION * mdot_kg_s / N_HP_SA
        Re = abs(m_sa) * DH_BUNDLE_M / (A_BUNDLE_M2 * mu_na(T))
        q = m_sa * abs(m_sa) / (2.0 * rho_na(T) * A_BUNDLE_M2 ** 2)
        return ctd_friction(Re) * L_BUNDLE_M / DH_BUNDLE_M * q

    def bundle_Re(self, mdot_kg_s: float) -> float:
        T = 0.5 * (self.T_in + self.T_out)
        return abs(HP_FLOW_FRACTION * mdot_kg_s / N_HP_SA) * DH_BUNDLE_M / (A_BUNDLE_M2 * mu_na(T))

    def hydraulics(self, mdot_kg_s: float) -> Dict[str, float]:
        n = 10   # 가열 구간을 10칸으로 나눠 sum(rho g dz)
        dz = FUEL_TOP_M / n
        dp_g = sum(rho_na(self.T_in + (self.T_out - self.T_in) * (k + 0.5) / n) * G * dz for k in range(n))
        dp_f = self.bundle_dp_Pa(mdot_kg_s)
        return {"L_over_A_m_inv": L_SA_M / (N_HP_SA * A_BUNDLE_M2) / HP_FLOW_FRACTION,
                "dp_fric_Pa": dp_f, "dp_loss_Pa": dp_f, "dp_grav_Pa": dp_g, "dz_m": FUEL_TOP_M}
