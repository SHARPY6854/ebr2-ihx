"""1차 펌프 두 대 (임시 모델).

현재: 펌프 발열을 무시하고 저온풀 온도를 그대로 하부 플레넘으로 보낸다.
유량은 펌프가 아니라 loop_momentum이 정한다.

팀원 코드가 오면 바꿀 것:
- hydraulics(): 회전수와 유량으로 펌프 수두 dP_pump [Pa] (사양서 표 3.1.4.1.2, 정격 358,530 Pa)
- 회전체 관성 감속 (펌프 회전수는 사양서 시간표로 주어짐)
"""

from components.common import PassThrough


class Pump(PassThrough):
    name = "1차 펌프 ×2"
    status = "임시: 온도 그대로 통과"
