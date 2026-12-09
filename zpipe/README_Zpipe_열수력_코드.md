# EBR-II Z-pipe — THINK Lab 강의자료 기반 1D 열수력 *컴포넌트* 코드

**주의:** 이것은 검증된 EBR-II 전체 SHRT-17 사고해석 코드가 아닙니다. Z-pipe 계산을 전체 계통코드에 연결할 수 있도록 만든 강의 기반 구성품입니다. **실제 설계값이 미확정인 부분은 입력을 강제하고 임의로 채우지 않습니다.**

## 적용된 자료와 출처

| 구현 | 근거 | 상태 |
|---|---|---|
| `rho_course(T_C)` = 1014 - 0.235(T_C+273.15) kg/m³ | THINK Lab 입문판 Rev1.1 Ch.3 / `minilite/loop.py` | **교육용 물성 근사값**, EBR-II 검증값 아님 |
| `cp=1270` J/(kg·K) | THINK Lab 입문판 Ch.6 / `minilite/loop.py` | 교육용 상수 |
| `M_i=ρ_i V_i`, 상류차분 | THINK Lab 입문판 Ch.5–6 | 사용 |
| `M_i cp dT_i/dt = mdot cp (T_up - T_i) - UA_i(T_i - T_CP)` | THINK Lab 입문판 Ch.6 | 사용, 연료봉 열원 Q=0 (Z-pipe) |
| 후진 오일러 + `numpy.linalg.solve` | THINK Lab 입문판 Ch.4,6 / `minilite/loop.py` | 사용 |
| `I = ΣV/A²`, `R = ΣK/(2ρA²)` | THINK Lab 입문판 Ch.7 / `minilite/loop.py` | 계산 기능 제공 |
| `I_loop dmdot/dt = ΔP_pump+B_loop-R_loop mdot|mdot|` | THINK Lab 입문판 Ch.7 | 전 계통 입력을 받는 함수만 제공 |
| 부력/중력 `-Σ ρgΔz` | THINK Lab 입문판 Ch.7 | 고도 전부 제공해야 계산 |
| 5직선+4곡관, 11.652 m | ANL-ARC-226 Rev.1 §5.2.6 | 형상 기준 |
| 곡관 `Rθ`, 길이 정규화, 9/18/36 노드, `UA_i = UA_total L_i/L_total` | **기존 프로젝트 설계안**, ANL 및 강의자료 고유값 아님 | 검토 가능한 선택. 추가 외부 상관식은 미적용 |

## 현재 제공하지 않는 기능 (사전 승인 또는 데이터 확보 후 추가)

- EBR-II NPS14 Schedule10 **실제 내경과 유동면적** — 미확정, 입력 필수
- 304SS 내부관·외부관·정체 소듐의 **개별 열전도 저항/축열 모델**, Cold Pool 경계의 대류 상관식 — 수업자료의 등가 `UA`로만 표현; 실제 UA는 미확정
- **배관 마찰계수, Reynolds 기반 상관식, 곡관 개별 K** — 강의자료는 통합 K 손실 모델을 사용하므로 K 입력만 제공
- 노드별 **실제 높이 `z(s)`** — 양끝 높이만 확보; 중간 값을 임의로 생성하지 않음
- SHRT-17 **전체 루프 펌프 coastdown과 자연순환 수치이력** — 별도 팀의 전체 루프 운동량 모델에서 `mdot(t)` 제공
- **누설유량** — 기본 Z-pipe 모델은 유로 전체 동일 `mdot`; Core Outlet과 IHX Inlet 8,500.0/8,438.5 gpm 차이를 배관에 임의로 배정하지 않음
- **GitHub ebr2-ihx 소스 함수 호출** — 외부자료이므로 사용자 사전 승인 전에는 미사용

## 파일

- `zpipe_nodalization.py` : 기존 노드화 코드 (9/18/36)
- `zpipe_thermal_hydraulics.py` : 강의 기반 Z-pipe 열수력 컴포넌트
- `verify_zpipe_th.py` : **수학적/기하학적 테스트**, EBR-II 실험 검증 아님
- `출처_및_미확정_입력.md` : 필요한 데이터와 승인 대상

## 계산 방식

입력: `parts_per_segment`(1/2/4), `flow_area_m2`(양의 실제값 필요), `ua_total_w_k`(검증된 실제값 필요), `initial_T_c`, 매 시간 단계 `dt_s`, `mdot_kg_s`, `Tin_c`, `Tcoldpool_c`.

출력: 새 축방향 온도배열 `ZPipe.T`, 출구온도, step별 `last_energy_balance_j`. Z-pipe 압력손실 계산은 추가로 `K_by_region`이 필요하고, 고도에 따른 중력항은 `N+1`개의 확인된 `z_boundary_m`이 필요합니다.

```python
from zpipe_thermal_hydraulics import ZPipe

# 반드시 확보/검증된 숫자로 바꾸어 입력합니다. 아래는 문법 예시입니다.
A_verified = ...        # m2 (EBR-II 공식 설계치/승인한 표준에서 환산)
UA_verified = ...       # W/K (사용자 승인한 열저항 또는 실제 검증값)
initial_T = ...         # deg C (SHRT-17 초기 경계조건)
mdot = ...              # kg/s (전체 1차 루프 모델에서 전달)
Tin = ...               # deg C (Upper Plenum 출구)
T_cp = ...              # deg C (Cold Pool 경계)
dt = ...                # s

zpipe = ZPipe(1, A_verified, UA_verified, initial_T)
T_ihx_in = zpipe.step(dt, mdot, Tin, T_cp)
print(T_ihx_in, zpipe.last_energy_balance_j)
```

`...`는 미확정 입력의 표시일 뿐이며 EBR-II 계산용 수치가 아닙니다. 강의자료의 교육용 rho/cp 역시 EBR-II 실험 적합성 검증이 필요합니다.

## 실행 및 검산

압축을 풀고 `python verify_zpipe_th.py`를 실행합니다. 검증은 **실제 EBR-II 수치가 아닌 명시된 가상의 테스트 입력**으로 다음을 확인합니다.

1. 9/18/36 노드 길이 보존과 단면적 일정 가정 시 체적 보존
2. 열손실이 0이고 입구·초기온도가 같은 경우 온도 유지
3. 입구 온도 변화 후 에너지 보존과 물리적 온도 범위
4. 가상의 `UA=3000 W/K`에서 에너지 수지와 냉각 방향
5. 강의 기반 루프 운동량의 외력 없는 균형, 0 손실계수의 수력 계산
6. 미확정 유동면적·UA·K에 대한 입력 누락 차단

에너지 잔차: `Σ(M_i cp (T_new-T_old)) - Δt[|mdot| cp(Tin-Tout) - ΣUA_i(Tnew-Tcp)]`. 이 값의 0 수렴은 *구현된 에너지식에 대한 대수적 검산*이며 실제 실험과의 validation은 아닙니다.

## 외부자료 적용 방침

기본 구현에는 **외부 열수력 상관식, 외부 Github IHX 모델, 임의의 EBR-II 수치**를 넣지 않았습니다. 향후 강의자료에 없는 식을 적용하려면 식·출처·필요성에 대해 먼저 사용자에게 보고하고, 승인 후 코드 내 `# [외부자료]`를 붙입니다.
