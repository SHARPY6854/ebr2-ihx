# IHX (중간 열교환기) 파트

SMR 안전해석 팀프로젝트. EBR-II 1차계통 1D 열수력 코드 중 **IHX(중간 열교환기)** 파트 폴더. 계통 전체 설명은 저장소 최상위 `README.md`를 본다.

> 폴더 정리(2026-12-10) 뒤 위치: IHX 파일은 `components/ihx/`, `경계조건_CSV/`, `보고서/`, `01_프로젝트_컨텍스트.md`는 계통 공통이라 저장소 최상위에 있다. 02~08번 문서 안의 실행 명령은 `components/ihx/` 폴더에서 실행하는 기준이다.

- 대상 시험: SHRT-17 (보호 유량상실, PLOF) → SHRT-45R (무보호 유량상실, ULOF)
- 기준 자료: ANL-ARC-226 Rev.1, *Benchmark Specifications and Data Requirements for EBR-II Shutdown Heat Removal Tests SHRT-17 and SHRT-45R* (2012)

---

## 진행 현황

| 단계 | 내용 | 상태 | 결과물 |
|---|---|---|---|
| **1단계** | IHX 1D 모델 설계서 및 노달라이제이션 작성 | 완료 | `03_IHX_모델_설계서.md`, `도면/ihx_nodalization.svg` |
| **2단계** | 파이썬 모듈 `ihx.py` 구현 및 단위 검산 | 완료 | `ihx.py`, `04_IHX_코드_사용법_및_검산.md` |
| **3단계** | SHRT-17 정상상태 점검 (기본 $N=80$: 57.18 MW, -0.2%; 격자 수렴 및 $\varepsilon$-NTU 대조 포함) | 완료 | `05_SHRT17_정상상태_점검.md`, `스크립트/check_steady_shrt17.py` |
| **4단계** | IHX 모듈 과도 동작 시험 (SHRT-17 2차측 경계조건, 1차 입구 온도 고정, 0~900 s) | 완료 (실측 검증은 다음 단계) | `06_SHRT17_과도계산_결과.md`, `스크립트/run_transient_shrt17.py` |
| **5단계** | SHRT-45R 2차측 초기 유량 판정 (`5474.5 gpm` 권장) 및 과도 보정 민감도 비교 | 완료 | `07_SHRT45R_초기유량_판정.md`, `스크립트/check_shrt45r_flow.py`, `스크립트/run_transient_shrt45r.py` |

---

## 파일 및 폴더 구성

| 경로 | 내용 |
|---|---|
| `01_프로젝트_컨텍스트.md` | 프로젝트 결정 사항, 물리 배경, 검증된 수치, 사양서 오류 정리. **먼저 읽을 것** |
| `02_IHX_작업지시_프롬프트.md` | 단계별 작업 지시서 |
| `03_IHX_모델_설계서.md` | **IHX 대향류 모델 설계서 (기본 80층, 유효 전열길이 2.567 m)** (구조도, 80층 노달라이제이션, 지배방정식, 물성식, 상관식, 수치해법) |
| `04_IHX_코드_사용법_및_검산.md` | **`ihx.py` 입출력 설명, 타 파트 연결 예시, 단위 검산 결과** |
| `05_SHRT17_정상상태_점검.md` | **SHRT-17 초기 정상상태 검증 결과 및 높이별 온도 분포 그래프** |
| `06_SHRT17_과도계산_결과.md` | **IHX 모듈 과도 동작 시험 (0~900초) 결과 및 한계** |
| `07_SHRT45R_초기유량_판정.md` | **SHRT-45R 2차측 초기 유량 불일치 판정 및 0~900초 보정 배율 민감도 비교** |
| `ihx.py` | **IHX 1D 정상상태 및 과도 해석 파이썬 모듈** (외부 라이브러리 불필요) |
| `도면/` | WebGL 3D CAD 단면 탐색기(`ihx_3d_geometry.html`), 구조도(`ihx_geometry_structure.svg`), 80층 노달라이제이션(`ihx_nodalization.svg`), 정상상태/과도/유량비교 그래프 |
| `경계조건_CSV/` | 사양서 표를 SI 단위로 변환한 시간별 경계조건 8개 (원본 표 대조 완료) |
| `스크립트/` | 형상(`ihx_geometry.json`), 도면 생성(`make_ihx_geometry_svg.py`, `make_nodalization_svg.py`), 3~5단계 실행 스크립트(`check_steady_shrt17.py`, `run_transient_shrt17.py`, `check_shrt45r_flow.py`, `run_transient_shrt45r.py`) |
| `보고서/` | 노심, 펌프, 루프 운동량 자료조사 보고서 (docx, pdf) |

### 경계조건 CSV 목록

| 파일 | 원본 출처 (사양서) |
|---|---|
| `bc_ihx_secondary_flow_SHRT17.csv`, `bc_ihx_secondary_temp_SHRT17.csv` | 표 3.1.4.2.1~2, p.21 |
| `bc_ihx_secondary_flow_SHRT45R.csv`, `bc_ihx_secondary_temp_SHRT45R.csv` | 표 3.2.4.2.1 p.36, 3.2.4.2.2 p.37 |
| `bc_pump_speed_SHRT17.csv`, `bc_pump_speed_SHRT45R.csv` | 표 3.1.4.1.1 p.14, 3.2.4.1.1 p.29 |
| `bc_power_SHRT17.csv` | 표 3.1.4.2.1, p.19 |
| `bc_em_pump_current_SHRT45R.csv` | 표 3.2.4.1.2, p.31 |

유량은 gpm 기준온도(1차측 800°F, 중간 루프 582°F)의 나트륨 밀도(SAS4A/SASSYS-1 식 12.13-5)로 질량유량 변환.

---

## 바로 실행해 보기

```bash
python3 components/ihx/ihx.py                              # IHX 모듈 자체 단위 확인 및 물리 검산
python3 components/ihx/스크립트/check_steady_shrt17.py     # 3단계: SHRT-17 정상상태 검증 및 그래프 생성
python3 components/ihx/스크립트/run_transient_shrt17.py    # 4단계: IHX 모듈 과도 동작 시험 (SHRT-17, 0~900 s)
python3 components/ihx/스크립트/check_shrt45r_flow.py      # 5단계: SHRT-45R 초기 유량 불일치 열수지 판정
python3 components/ihx/스크립트/run_transient_shrt45r.py   # 5단계 확장: SHRT-45R 과도 구간(0~900 s) 보정 배율 비교
```

---

## 주의 사항 및 참고 출처

- 공개 저장소라서 원본 사양서 PDF(`ANL-ARC-226 Rev.1`), 벤치마크 논문(`NURETH-16`, `IAEA-TECDOC-1819`), 팀 내부 문서는 제외되어 있다.
- SHRT-45R IHX 2차측 초기 유량 불일치(유량표 `5079.5 gpm` vs 초기조건 표 `5474.5 gpm`)는 5단계 열수지 검산 결과 **`5079.5 gpm`으로는 60 MW 열수지가 성립하지 않아(IHX 열량 60 MW, 입구 = 노심 혼합 출구 전제) `5474.5 gpm`(`302.82 kg/s`) 채택을 권장**한다 (`07_SHRT45R_초기유량_판정.md` 참고).
- 펌프 정격 수두는 실측 토출압과 일치하는 358,530 Pa를 쓴다 (37.7 m 표기값과 불일치).
