"""루프 운동량 (임시 모델): 1차 유량 시간이력을 정한다.

원래 식 (01번 문서 3절):
    (sum L/A) dmdot/dt = dP_pump - sum dP_fric - sum dP_form - dP_core + dP_buoy
각 부품의 hydraulics()가 L/A, 압력손실, 중력 수두를 내주면 이 식으로 mdot(t)를 푼다.

현재 (임시): IHX 06번 문서의 케이스 B와 같은 가정
    mdot_pump(t) = mdot_pump(0) * max(펌프 회전수 비, 4.5 %)
- 유량이 회전수에 비례한다는 것과 4.5 % 자연순환 하한은 둘 다 가정이다
- 실측 비교: NURETH-16 Phase 2 논문 Fig. 3, 4 (펌프 #2 유량)

팀원 코드가 오면 바꿀 것: 위 운동량식으로 실제 계산 (펌프 수두, 관성, 부력 포함)
"""

from typing import Callable

from components.common import FLOW_GPM_SHRT17, gpm_to_kgs, pump_speed_ratio


class PrescribedFlow:
    name = "루프 운동량"
    status = "임시: 회전수 비례 + 4.5 % 하한"

    def __init__(self, test: str = "SHRT17", floor_fraction: float = 0.045) -> None:
        self.mdot0 = gpm_to_kgs(FLOW_GPM_SHRT17["pump_total"])  # 466.0 kg/s
        self.ratio: Callable[[float], float] = pump_speed_ratio(test)
        self.floor = floor_fraction

    def pump_flow(self, t_s: float) -> float:
        return self.mdot0 * max(self.ratio(t_s), self.floor)
