"""하부 플레넘 (임시 모델).

현재: 체적과 혼합 지연 없이 펌프 토출 온도를 그대로 노심 입구로 보낸다.

팀원 코드가 오면 바꿀 것:
- 고압, 저압 플레넘 체적에 따른 혼합 지연
- 압력손실과 중력 수두 (hydraulics)
"""

from components.common import PassThrough


class LowerPlenum(PassThrough):
    name = "하부 플레넘"
    status = "임시: 온도 그대로 통과"
