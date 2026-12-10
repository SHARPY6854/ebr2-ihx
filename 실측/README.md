# 실측 판독값

`SHRT17_pump2_flow_판독.csv`: SHRT-17 펌프 #2 유량 실측 (Sumner & Moisseytsev, NURETH-16 2015, Fig. 3/4 왼쪽의 실선)을
그림에서 눈으로 읽은 값이다. 잡음 중심선을 읽었고 판독 불확도는 약 ±0.3 kg/s.
50초 이전은 그림의 세로축(14 kg/s)을 넘어 읽을 수 없다.
`SHRT17_core_outlet_판독.csv`: SHRT-17 노심 위(core outlet) 온도 실측 (Sumner & Moisseytsev 2015, Fig. 6 왼쪽)을
같은 방법으로 읽은 값 [K]. 판독 불확도 약 ±3 K. 상부 플레넘 구역 A 온도와 비교한다.

ANL/NSE-22/11 (T. Sumner, "SAS4A/SASSYS-1 Validation with the EBR-II Tests SHRT-17 and SHRT-45R", 2022)의 그림은
벡터 그래픽이라 선 좌표를 그대로 뽑았다 (`스크립트/extract_anl_vector.py`, 10 s 칸 중앙값). 판독 오차가 거의 없다.
- `SHRT17_inlet_plena_ANL22.csv`: 그림 5.4 고압(열전대 3개 평균)/저압(1개) 입구 플레넘 실측, core outlet 실측 [K]
- `SHRT17_pump2_HP_LP_ANL22.csv`: 그림 5.3 펌프 #2 고압/저압 배관 유량 실측 [kg/s]. 합은 위 판독값과 0.1 kg/s 안에서 같다
- `SHRT17_ANL22_predicted.csv`: 그림 5.4 ANL 계산값 (Z-pipe 입구, 안쪽 노심 출구). 실측이 아니라 코드 대 코드 비교용
- `SHRT45R_power_ANL22.csv`: 그림 5.10 SHRT-45R 총출력, 핵분열 출력, 붕괴열 실측 [MW] (처음 60 s는 1 s 칸, 뒤는 5 s 칸)와 ANL 점동특성 계산.
  총출력을 t = 0에서 60.0 MW(사양서 표 3.2.1.1)로 맞춰 `경계조건_CSV/bc_power_SHRT45R.csv`를 만든다 (배율 1.0001)
- `SHRT45R_pump2_HP_LP_ANL22.csv`: 그림 5.18(전체 범위)과 5.19(0~20 kg/s 확대) 펌프 #2 고압/저압 배관 유량 실측, ANL 계산.
  20 kg/s 아래는 확대 그림 값을 쓴다
- `SHRT45R_zpipe_inlet_ANL22.csv`: 그림 5.20 Z-pipe 입구 온도 실측 [K] (70~200 s는 기록 없음)와 ANL 계산 (실측 출력 경계조건)
- 실측은 점선, ANL 계산은 실선이다. 점선은 5 s(또는 10 s) 칸 중앙값, 꼭짓점이 드문 실선은 꼭짓점 사이 선형 보간

원 그림이 있는 논문 PDF는 저작권 때문에 저장소에 넣지 않는다 (보고서/ 폴더, .gitignore).
