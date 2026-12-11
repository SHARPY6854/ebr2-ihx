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
  pump/                   1차 펌프 #1, #2 + 보조 EM 펌프 (팀원_원본/ 에 팀원 코드)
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
| Z-pipe | `zpipe.py`: 18칸 × (소듐, 이중관 구조물), 저온풀로 열손실, 마찰/곡관/중력, 칸별 높이 | **완료**, 자체 검산 14항목, 민감도 (`components/zpipe/README.md`) | 역류 |
| 펌프 | `pump.py`: 팀원 수두 모델(사양서 식 3.1~3.7) + 회전수 CSV, EM 펌프 | **완료**, 정격점, 정지 회전자 검산, SHRT-45R EM 펌프 유량 증가 재현 | |
| 루프 운동량 | `loop_momentum.py`: 펌프 2분기 + 공통 루프, 후방 오일러, 부력 | **완료**, 자체 검산 11항목, 펌프 #2 실측 비교 (`components/loop_momentum/README.md`) | 노심 담당 압력손실로 교체 |
| 노심 | 출력 시간표 + 열수지 (열용량 없음), 봉다발 마찰 Cheng-Todreas. SHRT-45R은 실측 총출력 경계조건 | 임시 | 연료/피복관 열용량 (SHRT-45R 처음 1분 Z-pipe 입구 +59 K의 원인), 점동특성 |
| 상부 플레넘 | `upper_plenum.py`: 완전 혼합 탱크 2개 직렬 (A 1.11 + B 1.56 m³), 벽 열용량 선택 | **완료**, 자체 검산 7항목, 노심 위 온도 실측 RMSE 11.0 K, Z-pipe 입구 최대값 ANL 2022 계산과 2 K | 열성층 |
| 하부 플레넘 | `lower_plenum.py`: 고압(85 %) 0.53, 저압(15 %) 0.72 m³ 혼합 탱크 | **완료**, 자체 검산 5항목, 고압 플레넘 실측 변화 RMSE 0.61 K | 저압 배관-저온풀 열교환 (저압 실측 −2.3 K) |
| 저온풀 | `cold_pool.py`: 완전 혼합(기준) + 24층 성층 옵션 (부력 플룸, 세로 흐름, 확산, 대류 조정) | **완료**, 자체 검산 10항목, 입구 플레넘 실측으로 혼합 선택 | 성층 실측(SHRT-45R 탐침)이 생기면 다시 보기 |

## 결과 페이지 (브라우저로 열기)

- `결과/노드_전체.html` (계통 전체 노드 구조: 부품을 누르면 칸별 노드 그림, 노드 번호 100~700, 노드 표, 노심 연결 규약. 영어)
- `결과/도면/nodalization.png`, `.svg` (보고서, 발표용 전체 노드 그림)
- `components/ihx/09_결과정리.html`
- `components/zpipe/Zpipe_결과정리.html`
- `components/pump/펌프_결과정리.html`
- `components/loop_momentum/루프운동량_결과정리.html`
- `components/upper_plenum/상부플레넘_결과정리.html`
- `components/lower_plenum/하부플레넘_결과정리.html`
- `components/cold_pool/저온풀_결과정리.html`
- `결과/SHRT45R_결과정리.html` (계통 전체, SHRT-45R 실측 비교)

## 실행

```bash
python system.py                                  # 계통 결합 계산 (SHRT-17, 0~900 s) -> 결과/system_shrt17.csv
python system.py --test SHRT45R                   # SHRT-45R (실측 총출력 경계조건) -> 결과/system_shrt45r.csv
python 결과/스크립트/shrt45r_validation.py         # SHRT-45R 실측 비교, 민감도, 그림
python 결과/스크립트/make_node_page.py              # 전체 노드 페이지, 결과/노드표.csv
python components/ihx/ihx.py                      # IHX 단독 검산 7항목
python -m components.zpipe.zpipe                  # Z-pipe 단독 검산 14항목
python -m components.loop_momentum.loop_momentum  # 펌프 + 루프 운동량 검산 11항목
python components/loop_momentum/스크립트/loop_validation.py   # 펌프 #2 유량 실측 비교, 민감도
python system.py --flow prescribed                # 예전 임시 유량 모델로 비교
python components/zpipe/스크립트/zpipe_sensitivity.py   # Z-pipe 민감도 (격자, 열전달, 유량)
python components/ihx/스크립트/check_steady_shrt17.py
python -m components.upper_plenum.upper_plenum   # 상부 플레넘 검산 7항목 (하부, 저온풀도 같은 방식)
python system.py --pool stratified              # 저온풀 성층 옵션으로 비교
python 실측/스크립트/extract_anl_vector.py         # ANL 2022 보고서 그림에서 실측선 추출 (보고서/에 PDF 필요)
python components/upper_plenum/스크립트/plena_pool_study.py   # 플레넘, 저온풀 민감도와 그림
```

## 현재 결합 계산 결과 (뼈대, SHRT-17)

t = 0 정상상태: 출력 57.29 MW, IHX 열량 57.32 MW, 저온풀 353.52 °C (사양서 351.56 °C), 노심 출구 452.38 °C, Z-pipe 열손실 0.90 MW (1.58 K), IHX 1차 입구 450.80 °C.

저온풀이 사양서보다 2.0 K 높은 이유는 다음과 같다. IHX 2차측 조건이 사양서로 고정돼 있어서, 57.29 MW를 빼려면 IHX 1차 입구가 약 450.8 °C여야 한다. 그 위쪽은 모두 그만큼 올라간다.
- 뜨거운 누설 79 gpm(원자로 덮개 61.5, IHX 입구 17.6)이 IHX를 거치지 않는다: 약 0.4 K
- Z-pipe 열손실 1.58 K (빠진 열은 저온풀로 돌아오지만 결국 IHX가 빼야 한다)

유량은 루프 운동량이 계산한다. SHRT-17 펌프 #2 유량은 실측과 RMSE 1.11 kg/s(60~900 s), 0.87 kg/s(400~900 s)다. 상부 플레넘 체적을 넣으면서 60~200 s가 실측에 가까워졌고(60 s 6.05 → 4.32, 실측 3.5), 400 s 무렵은 계산이 약 1.3 kg/s 크다(ANL SAS4A 2022도 같은 구간을 0.5~1 kg/s 크게 계산). 노심 위 온도(상부 플레넘 구역 A)는 실측 core outlet과 RMSE 11.0 K, 고압 입구 플레넘 온도 변화는 실측과 RMSE 0.61 K. 노심이 아직 열용량 없는 임시 모델이라 온도 과도는 예측이 아니라 거동 확인이다.

## 공개 범위

공개 저장소라서 원본 사양서 PDF, 벤치마크 논문, 팀 내부 자료는 넣지 않는다 (`.gitignore` 참고).
