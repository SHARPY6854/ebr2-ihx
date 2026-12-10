# EBR-II 1차계통 1D 열수력 코드

SMR 안전해석 팀프로젝트. EBR-II 1차계통 1D 열수력 코드를 Python으로 만들고 실제 원자로 시험 SHRT-17(보호 유량상실), SHRT-45R(무보호 유량상실)로 검증한다.

- 기준 자료: ANL-ARC-226 Rev.1, *Benchmark Specifications and Data Requirements for EBR-II Shutdown Heat Removal Tests SHRT-17 and SHRT-45R* (2012)
- 계통도: `도면/ebr2_primary_system.html` (브라우저로 열기)

## 구조: 계통이 맨 위, 부품이 아래

```
system.py                 계통 구동기: 부품을 흐름 순서대로 잇고 시간 진행
연동_규약.md               부품이 지켜야 할 단위, 물성, 함수 모양, 유량/누설 기준
01_프로젝트_컨텍스트.md     프로젝트 결정 사항, 물리 배경, 사양서 오류 목록
경계조건_CSV/              사양서 표를 SI로 바꾼 시간표 (모든 부품 공통)
도면/                      계통 전체 도면
보고서/                    노심, 펌프, 루프 운동량 자료조사
결과/                      system.py 계산 결과
components/
  common.py               공통 물성, 단위 변환, 유량 분배표, 경계조건 읽기
  pump/                   1차 펌프 ×2
  lower_plenum/           하부 플레넘
  core/                   노심
  upper_plenum/           상부 플레넘
  zpipe/                  Z-pipe (팀원_원본/ 에 팀원 저장소 내용)
  ihx/                    IHX (모델, 문서 02~09, 스크립트, 도면)
  cold_pool/              저온풀
  loop_momentum/          루프 운동량 (1차 유량 결정)
```

흐름 순서: 저온풀 → 1차 펌프 → 하부 플레넘 → 노심 → 상부 플레넘 → Z-pipe → IHX → 저온풀

## 부품별 상태

| 부품 | 지금 쓰는 모델 | 상태 | 바꿀 것 |
|---|---|---|---|
| IHX | `ihx.py`: 80층 대향류 (1차, 벽, 2차), SAS4A 물성, Mikityuk/Seban 상관식 | **완료**, SHRT-17 정상상태 −0.2 % | Phase 2 실측 입력으로 단독 검증 |
| Z-pipe | `zpipe.py`: 18칸 × (소듐, 이중관 구조물), 저온풀로 열손실, 마찰/곡관/중력, 칸별 높이 | **완료**, 자체 검산 14항목, 민감도 (`components/zpipe/README.md`) | 역류, 루프 운동량에 수력값 연결 |
| 노심 | 사양서 출력 시간표 + 열수지 (열용량 없음) | 임시 | 연료/피복관 열용량, SHRT-45R 점동특성 |
| 상부 플레넘 | 즉시 완전 혼합 | 임시 | 체적, 열성층 |
| 하부 플레넘, 펌프 | 온도 그대로 통과 | 임시 | 체적, 펌프 수두 |
| 저온풀 | 340 m³ 완전 혼합 | 임시 | 성층, 부분 혼합 |
| 루프 운동량 | 펌프 회전수 비례 + 4.5 % 하한 (가정) | 임시 | 운동량식으로 실제 유량 계산 |

## 실행

```bash
python system.py                                  # 계통 결합 계산 (SHRT-17, 0~900 s) -> 결과/system_shrt17.csv
python components/ihx/ihx.py                      # IHX 단독 검산 7항목
python -m components.zpipe.zpipe                  # Z-pipe 단독 검산 14항목
python components/zpipe/스크립트/zpipe_sensitivity.py   # Z-pipe 민감도 (격자, 열전달, 유량)
python components/ihx/스크립트/check_steady_shrt17.py
```

## 현재 결합 계산 결과 (뼈대, SHRT-17)

t = 0 정상상태: 출력 57.29 MW, IHX 열량 57.32 MW, 저온풀 353.52 °C (사양서 351.56 °C), 노심 출구 452.38 °C, Z-pipe 열손실 0.90 MW (1.58 K), IHX 1차 입구 450.80 °C.

저온풀이 사양서보다 2.0 K 높은 이유는 다음과 같다. IHX 2차측 조건이 사양서로 고정돼 있어서, 57.29 MW를 빼려면 IHX 1차 입구가 약 450.8 °C여야 한다. 그 위쪽은 모두 그만큼 올라간다.
- 뜨거운 누설 79 gpm(원자로 덮개 61.5, IHX 입구 17.6)이 IHX를 거치지 않는다: 약 0.4 K
- Z-pipe 열손실 1.58 K (빠진 열은 저온풀로 돌아오지만 결국 IHX가 빼야 한다)

과도 결과는 임시 부품이 많아 **SHRT-17 예측이 아니라 연결 시험**이다. 실측 비교는 노심, 루프 운동량 부품이 들어온 뒤에 한다.

## 공개 범위

공개 저장소라서 원본 사양서 PDF, 벤치마크 논문, 팀 내부 자료는 넣지 않는다 (`.gitignore` 참고).
