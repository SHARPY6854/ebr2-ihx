"""저온풀 (임시 모델): 1차 탱크 나트륨 전체를 완전 혼합 탱크 하나로 본다.

    M cp dT/dt = sum_i mdot_i cp (T_i - T) + Q_extra      (cp 일정, 탱크 벽 열손실 없음)

Q_extra: 흐름이 아닌 열 (예: Z-pipe 벽을 통해 저온풀로 빠진 열) [W]

들어오는 흐름: IHX 1차 출구 + 각 위치의 누설 (system.py가 모아서 넘긴다).
나가는 흐름: 펌프 흡입 (들어온 유량 합과 같다).
나트륨 부피 약 340 m3 (사양서 2장, 01번 문서). 실제로는 IHX 출구 주변만 먼저 섞이므로
완전 혼합은 온도 변화를 느리게 보이게 하는 근사다.

팀원 코드가 오면 바꿀 것: 성층 (Phase 2에서 입구 플레넘 온도 오차의 주원인으로 지목), 부분 혼합 구역, 탱크 열손실
"""

from typing import Iterable

from components.common import Inflow, cp_na, rho_na

POOL_VOLUME_M3 = 340.0


class ColdPool:
    name = "저온풀"
    status = "임시: 340 m3 완전 혼합"

    def __init__(self, T_init_K: float, volume_m3: float = POOL_VOLUME_M3) -> None:
        self.V = volume_m3
        self.T = T_init_K

    @staticmethod
    def mixed_temperature(inflows: Iterable[Inflow], Q_extra_W: float = 0.0) -> float:
        """정상상태: 들어오는 흐름과 추가 열이 섞인 온도 (= 펌프가 빨아가는 온도)."""
        flows = list(inflows)
        m_sum = sum(m for m, _ in flows)
        T_mix = sum(m * T for m, T in flows) / m_sum
        return T_mix + Q_extra_W / (m_sum * cp_na(T_mix))

    def step(self, dt_s: float, inflows: Iterable[Inflow], Q_extra_W: float = 0.0) -> float:
        flows = list(inflows)
        M_dt = rho_na(self.T) * self.V / dt_s
        m_sum = sum(m for m, _ in flows)
        self.T = (M_dt * self.T + sum(m * T for m, T in flows) + Q_extra_W / cp_na(self.T)) / (M_dt + m_sum)
        return self.T
