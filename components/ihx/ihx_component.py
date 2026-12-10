"""IHX를 계통 공통 규약(init_steady / step / hydraulics)에 맞춰 감싼 연결용 파일.

ihx.py 본체는 고치지 않는다. 2차측(중간 루프) 경계조건은 사양서 CSV에서 IHX가 직접 읽는다.
"""

from typing import Dict

from components.ihx import ihx as ihx_model


class IHXComponent:
    name = "IHX"
    status = "완료: 80층 대향류 모델, SHRT-17 정상상태 -0.2 %"

    def __init__(self, test: str = "SHRT17", **model_kwargs) -> None:
        self.model = ihx_model.create_ihx(**model_kwargs)
        self.secondary_bc = ihx_model.load_secondary_bc(test)
        self.last: Dict[str, object] = {}

    def init_steady(self, T_in_K: float, mdot_kg_s: float, t_s: float = 0.0) -> float:
        T2_in, m2 = self.secondary_bc(t_s)
        self.last = ihx_model.solve_ihx_steady(self.model, T_in_K, mdot_kg_s, T2_in, m2)
        return float(self.last["T1_out_K"])

    def step(self, dt_s: float, T_in_K: float, mdot_kg_s: float, t_s: float) -> float:
        T2_in, m2 = self.secondary_bc(t_s)
        self.last = ihx_model.step_ihx(self.model, dt_s, T_in_K, mdot_kg_s, T2_in, m2)
        return float(self.last["T1_out_K"])

    def hydraulics(self, mdot_kg_s: float) -> Dict[str, float]:
        return self.model.hydraulics(mdot_kg_s)
