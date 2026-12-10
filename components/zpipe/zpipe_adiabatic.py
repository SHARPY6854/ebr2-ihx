"""Z-pipe (임시 모델): 단열 배관 N칸, 온도를 바꾸지 않고 늦춰서 전달한다.

팀원 원본(components/zpipe/팀원_원본/)에서 가져온 것:
- 중심선 길이 11.652 m (ANL-ARC-226 Rev.1 §5.2.6)
- 강의자료와 같은 식 구조: 칸마다 rho*V*cp dT/dt = mdot*cp*(T_up - T) - UA*(T - T_pool), 후방 오일러 + 상류차분

이 파일에서 정한 것 (IHX 기준 맞춤):
- 열손실 UA = 0 (단열). IHX 정상상태 검증과 같은 가정이고, 이때 cp는 식에서 지워진다
- 밀도는 ihx.py의 SAS4A 식 (팀원 원본의 강의 근사식과 0.1% 이내로 같다)
- 유동면적: 내관 NPS 14 Schedule 10, 외경 355.6 mm, 벽 6.35 mm (ASME B36.10) -> 내경 342.9 mm, A = 0.09235 m2
  스테인리스 10S(B36.19, 벽 4.78 mm)라면 A = 0.0943 m2. 단열이면 이 차이는 체류시간(약 2초)에만 2% 영향
- 유량: IHX 입구 유량 (표 5.3.1.1, 8,438.5 gpm). 노심 출구와의 차이 61.5 gpm은 Z-pipe 바깥 누설로 본다

팀원 코드가 완성되면 바꿀 것: 이중관 열손실 UA, 곡관 손실계수 K, 칸별 높이 z(s) (자연순환 부력)
"""

import math
from typing import List

from components.common import rho_na

LENGTH_M = 11.652
INNER_DIAMETER_M = 0.3556 - 2.0 * 0.00635
FLOW_AREA_M2 = 0.25 * math.pi * INNER_DIAMETER_M ** 2


class ZPipeAdiabatic:
    name = "Z-pipe"
    status = "임시: 단열 지연 (팀원 형상 사용)"

    def __init__(self, n_cells: int = 9, area_m2: float = FLOW_AREA_M2, length_m: float = LENGTH_M) -> None:
        self.n = n_cells
        self.V_cell = area_m2 * length_m / n_cells
        self.L_over_A = length_m / area_m2
        self.T: List[float] = [700.0] * n_cells

    def init_steady(self, T_in_K: float, mdot_kg_s: float, t_s: float = 0.0) -> float:
        self.T = [T_in_K] * self.n
        return T_in_K

    def step(self, dt_s: float, T_in_K: float, mdot_kg_s: float, t_s: float) -> float:
        m = abs(mdot_kg_s)
        T_up = T_in_K
        new: List[float] = []
        for T_old in self.T:  # 상류부터 차례로 풀면 후방 오일러 해가 바로 나온다
            M_dt = rho_na(T_old) * self.V_cell / dt_s
            T_new = (M_dt * T_old + m * T_up) / (M_dt + m)
            new.append(T_new)
            T_up = T_new
        self.T = new
        return new[-1]

    def residence_time_s(self, mdot_kg_s: float) -> float:
        return sum(rho_na(T) * self.V_cell for T in self.T) / abs(mdot_kg_s)

    def hydraulics(self, mdot_kg_s: float) -> dict:
        return {"L_over_A_m_inv": self.L_over_A}
