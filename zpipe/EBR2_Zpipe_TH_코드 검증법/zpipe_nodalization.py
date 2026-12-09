"""EBR-II Z-pipe 형상 기반 1D 노드화 및 기하학적 검증.

범위: 9 / 18 / 36 Control Volume 작성, 길이/경계/체적계수 검증.
미포함: 온도/유량/압력손실/열손실 계산, 개별 노드 고도 추정.

출처:
 [ANL 공식자료] ANL-ARC-226 Rev.1, §5.2.6, pp.118–121.
 [강의자료] THINK Lab SFR 안전해석 코드 입문판 Rev1.1, Ch.5 (노드와 접합부), Ch.11 (검증 개념).
 [본 프로젝트 설계안] 9/18/36 CV, 근사 곡관 길이 정규화 (ANL의 권장 격자가 아님).
"""

import numpy as np  # [강의자료] Ch.3: NumPy 배열 사용

# [ANL 공식자료] §5.2.6: Z-pipe 전체 길이와 양끝 고도 (m)
TOTAL_LENGTH_M = 11.652
Z_INLET_M = 1.182
Z_OUTLET_M = 4.908
BEND_RADIUS_M = 0.533

# [ANL 공식자료] 유동 순서의 직선관 및 곡관 형상 값.
# [본 프로젝트 설계안] 구간명을 S1~S5, B1~B4로 지정.
SEGMENTS = [
    {"id": "S1", "kind": "straight", "length_m": 0.446, "angle_deg": None},
    {"id": "B1", "kind": "bend",     "length_m": None,  "angle_deg": 90.0},
    {"id": "S2", "kind": "straight", "length_m": 1.182, "angle_deg": None},
    {"id": "B2", "kind": "bend",     "length_m": None,  "angle_deg": 135.0},
    {"id": "S3", "kind": "straight", "length_m": 2.737, "angle_deg": None},
    {"id": "B3", "kind": "bend",     "length_m": None,  "angle_deg": 135.0},
    {"id": "S4", "kind": "straight", "length_m": 1.572, "angle_deg": None},
    {"id": "B4", "kind": "bend",     "length_m": None,  "angle_deg": 69.0},
    {"id": "S5", "kind": "straight", "length_m": 1.712, "angle_deg": None},
]

# [본 프로젝트 설계안: 기하학적 계산, ANL의 개별 곡관 실측 길이가 아님]
# L_bend = R * theta(rad); 원문에서 각도/반경은 근삿값.
# 총 길이는 ANL 공식값에 맞추도록 곡관 길이를 같은 비율로 정규화.
straight_total = sum(item["length_m"] for item in SEGMENTS if item["kind"] == "straight")
bend_target = TOTAL_LENGTH_M - straight_total
bend_raw_total = sum(
    BEND_RADIUS_M * item["angle_deg"] * np.pi / 180.0
    for item in SEGMENTS if item["kind"] == "bend"
)
bend_scale = bend_target / bend_raw_total
for item in SEGMENTS:
    if item["kind"] == "bend":
        item["length_m"] = BEND_RADIUS_M * item["angle_deg"] * np.pi / 180.0 * bend_scale


def make_nodes(parts_per_segment):
    """형상 영역 하나를 동일한 길이의 여러 CV로 세분화한다."""
    nodes = []
    s = 0.0
    for segment in SEGMENTS:
        dx = segment["length_m"] / parts_per_segment
        for j in range(parts_per_segment):
            s_start = s
            s = s + dx
            node = {
                "node": len(nodes) + 1,
                "region": segment["id"],
                "kind": segment["kind"],
                "s_start_m": s_start,
                "s_end_m": s,
                "s_center_m": (s_start + s) / 2.0,
                "length_m": dx,
                # 실제 단면적 A가 미확정이므로 V = A*L 중 V/A = L만 저장한다.
                "volume_per_area_m": dx,
                # 내부 고도는 공식 형상 자료만으로 확정되지 않아 추정하지 않는다.
                "z_start_m": None,
                "z_end_m": None,
            }
            nodes.append(node)
    # 오직 알려진 시스템 양 끝만 기록한다. 중간 고도를 선형 보간하지 않는다.
    nodes[0]["z_start_m"] = Z_INLET_M
    nodes[-1]["z_end_m"] = Z_OUTLET_M
    return nodes


def verify_nodes(nodes):
    """열수력 해석이 아닌 1D 노드 형상의 일관성만 검사한다."""
    tol = 1.0e-10  # [검산 설정] m 단위 반올림오차 확인용, 물리적 정확도 기준 아님
    length_sum = sum(node["length_m"] for node in nodes)
    contiguous = abs(nodes[0]["s_start_m"]) < tol
    for i in range(len(nodes) - 1):
        if abs(nodes[i]["s_end_m"] - nodes[i + 1]["s_start_m"]) >= tol:
            contiguous = False
    contiguous = contiguous and abs(nodes[-1]["s_end_m"] - TOTAL_LENGTH_M) < tol
    positive = all(node["length_m"] > 0.0 for node in nodes)
    # 동일 단면적을 전제하면 총 V/A는 전체 길이와 동일해야 한다.
    volume_factor_sum = sum(node["volume_per_area_m"] for node in nodes)
    checks = {
        "total_length": abs(length_sum - TOTAL_LENGTH_M) < tol,
        "boundary_continuity": contiguous,
        "positive_lengths": positive,
        "volume_over_area": abs(volume_factor_sum - TOTAL_LENGTH_M) < tol,
        "endpoint_elevation_difference": abs((Z_OUTLET_M - Z_INLET_M) - 3.726) < tol,
    }
    return checks


def write_csv(filename, nodes):
    """외부 라이브러리 없이 GitHub/Excel에서 열 수 있는 CSV를 저장."""
    headers = ["node", "region", "kind", "s_start_m", "s_end_m", "s_center_m",
               "length_m", "volume_per_area_m", "z_start_m", "z_end_m"]
    with open(filename, "w", encoding="utf-8") as f:
        f.write(",".join(headers) + "\n")
        for node in nodes:
            values = []
            for key in headers:
                value = node[key]
                if value is None:
                    values.append("")  # 미확정값을 0으로 오해하지 않도록 공란 처리
                elif isinstance(value, float):
                    values.append(f"{value:.12f}")
                else:
                    values.append(str(value))
            f.write(",".join(values) + "\n")


def main():
    print("EBR-II Z-pipe 1D Nodalization — Geometry-only verification")
    print(f"Straight total : {straight_total:.9f} m")
    print(f"Bend arc total : {bend_raw_total:.9f} m (before normalization)")
    print(f"Bend target    : {bend_target:.9f} m")
    print(f"Bend scale     : {bend_scale:.12f} [project geometry adjustment]")
    print(f"End elevations : {Z_INLET_M:.3f} -> {Z_OUTLET_M:.3f} m")
    print("NOTE: Per-node elevations and actual sodium volumes are not yet verified.")
    for split in (1, 2, 4):
        nodes = make_nodes(split)
        checks = verify_nodes(nodes)
        filename = f"zpipe_nodes_{len(nodes):02d}.csv"
        write_csv(filename, nodes)
        print(f"\nN={len(nodes):2d}  file={filename}  mean_dx={TOTAL_LENGTH_M/len(nodes):.6f} m")
        print(f"  sum(length) = {sum(node['length_m'] for node in nodes):.9f} m")
        for name, passed in checks.items():
            print(f"  {name:33s}: {'PASS' if passed else 'FAIL'}")
        if not all(checks.values()):
            raise ValueError("Geometry verification failed")
    print("\nNOT VERIFIED: local z(s), absolute V (m3), thermal-hydraulic grid independence.")


if __name__ == "__main__":
    main()
