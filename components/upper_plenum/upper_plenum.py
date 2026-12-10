"""상부 플레넘 (임시 모델).

현재: 노심 출구 나트륨이 체적 없이 즉시 완전 혼합된다고 보고 그대로 Z-pipe 입구로 보낸다.
IHX 정상상태 검증(05번 문서)에서 쓴 "상부 플레넘 완전 혼합" 가정과 같다.

수력 (루프 운동량용): 활성 노심 위(0.3429 m)부터 Z-pipe 입구(1.182 m)까지 뜨거운 기둥의 중력 수두.
압력손실은 루프 운동량의 보정 계수 덩어리에 들어간다.

팀원 코드가 오면 바꿀 것:
- 플레넘 체적에 따른 혼합 지연, 열성층 (사고 때 Z-pipe 입구 온도를 늦추고 흐리게 만든다)
"""

from typing import Dict

from components.common import rho_na

G = 9.80665
Z_BOTTOM_M = 0.3429   # 활성 노심 위
Z_TOP_M = 1.182       # Z-pipe 입구 (사양서 §5.2.6)


class UpperPlenum:
    name = "상부 플레넘"
    status = "임시: 즉시 완전 혼합"

    def __init__(self) -> None:
        self.T = 720.0

    def init_steady(self, T_in_K: float, mdot_kg_s: float, t_s: float = 0.0) -> float:
        self.T = T_in_K
        return T_in_K

    def step(self, dt_s: float, T_in_K: float, mdot_kg_s: float, t_s: float) -> float:
        self.T = T_in_K
        return T_in_K

    def hydraulics(self, mdot_kg_s: float) -> Dict[str, float]:
        dz = Z_TOP_M - Z_BOTTOM_M
        return {"dp_grav_Pa": rho_na(self.T) * G * dz, "dz_m": dz}
