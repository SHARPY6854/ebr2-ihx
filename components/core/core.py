"""노심 (임시 모델).

현재: 사양서 출력 시간표 P(t)를 열수지로만 나트륨에 더한다. 연료와 피복관의 열용량은 없다.
    T_out = T_in + P(t) / (mdot * cp)
SHRT-17 초기값에서 노심 출구 450.39 °C가 나오며, IHX 05번 문서의 계산과 같다.

팀원 코드가 오면 바꿀 것:
- 연료, 피복관, 냉각재 채널 열전달과 열용량 (스크램 직후 온도 변화가 늦어진다)
- SHRT-45R용 0D 점동특성 (반응도 피드백으로 P(t)를 계산)
- 압력손실과 중력 수두 (hydraulics)
"""

from typing import Callable

from components.common import cp_na, power_schedule


class Core:
    name = "노심"
    status = "임시: 출력 시간표 + 열수지 (열용량 없음)"

    def __init__(self, test: str = "SHRT17") -> None:
        self.power_W: Callable[[float], float] = power_schedule(test)
        self.last_P_W = 0.0

    def _outlet(self, T_in_K: float, mdot_kg_s: float, t_s: float) -> float:
        P = self.power_W(t_s)
        self.last_P_W = P
        T_out = T_in_K + 50.0
        for _ in range(4):  # cp를 입출구 평균온도에서 다시 계산 (몇 번이면 수렴)
            T_out = T_in_K + P / (mdot_kg_s * cp_na(0.5 * (T_in_K + T_out)))
        return T_out

    def init_steady(self, T_in_K: float, mdot_kg_s: float, t_s: float = 0.0) -> float:
        return self._outlet(T_in_K, mdot_kg_s, t_s)

    def step(self, dt_s: float, T_in_K: float, mdot_kg_s: float, t_s: float) -> float:
        return self._outlet(T_in_K, mdot_kg_s, t_s)

    def hydraulics(self, mdot_kg_s: float) -> dict:
        return {}
