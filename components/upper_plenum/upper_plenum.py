"""상부 플레넘 (임시 모델).

현재: 노심 출구 나트륨이 체적 없이 즉시 완전 혼합된다고 보고 그대로 Z-pipe 입구로 보낸다.
IHX 정상상태 검증(05번 문서)에서 쓴 "상부 플레넘 완전 혼합" 가정과 같다.

팀원 코드가 오면 바꿀 것:
- 플레넘 체적에 따른 혼합 지연, 열성층 (사고 때 Z-pipe 입구 온도를 늦추고 흐리게 만든다)
- 압력손실과 중력 수두 (hydraulics)
"""

from components.common import PassThrough


class UpperPlenum(PassThrough):
    name = "상부 플레넘"
    status = "임시: 즉시 완전 혼합"
