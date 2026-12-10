"""1차계통 전체 노드 구조 페이지 (모든 구간): 노드 그림, 노드 표, 흐름 연결, 운동량 구간, 노심 연결 규약.

숫자는 모델 객체에서 직접 읽는다 (SHRT-17 t = 0 정상상태). 모델을 바꾸면 다시 돌린다.
실행: python 결과/스크립트/make_node_page.py   (저장소 최상위에서)
결과: 결과/노드_전체.html, 결과/도면/node_overview.svg, 결과/노드표.csv
"""
import csv
import math
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

import system as S  # noqa: E402
from components.cold_pool import cold_pool as CP  # noqa: E402
from components.common import FLOW_GPM, rho_na  # noqa: E402
from components.loop_momentum import loop_momentum as LM  # noqa: E402
from components.lower_plenum import lower_plenum as LP  # noqa: E402
from components.upper_plenum import upper_plenum as UP  # noqa: E402

OUT = os.path.join(ROOT, "결과")
HOT, COLD, ACC, SUB, LINE, WARN, OK = "#dc2626", "#2563eb", "#1e3a5f", "#4b5563", "#e5e7eb", "#b45309", "#15803d"
FONT = 'font-family="Malgun Gothic, Apple SD Gothic Neo, sans-serif"'
C = lambda T: T - 273.15  # noqa: E731


def model_state():
    s = S.PrimarySystem("SHRT17")
    s.init_steady()
    m = s.flows(s.flow.pump_flow(0.0))
    return s, m


# ---- 노드 표 -----------------------------------------------------------------------------------
def node_rows(s, m):
    c, st = s.c, s.state
    z, ihx = c["zpipe"], c["ihx"].model
    rho = rho_na(st["T_pool_K"])
    rows = []

    def add(nid, sec, part, n, V, zin, zout, mdot, T, model, src, status):
        rows.append(dict(id=nid, section=sec, part=part, n=n, V_m3=V, z_in_m=zin, z_out_m=zout,
                         mdot_kg_s=mdot, T0_C=T, model=model, source=src, status=status))

    add("P", "1 저온풀", "저온풀 (완전 혼합)", 1, CP.POOL_VOLUME_M3, "IHX 출구 2.34 + 누설", "흡입 3.694",
        m["pump_total"], C(st["T_pool_K"]), "M cp dT/dt = Σ m_i cp (T_i − T) + Σ Q", "사양서 5.2.1절", "완료")
    add("P1~P24", "1 저온풀", "옵션: 성층 24층 (층 0.32 m)", 24, 328.6, "−2.161", "5.484", m["pump_total"],
        C(st["T_pool_K"]), "층별 에너지식 + 부력 플룸 + 확산 D + 대류 조정", "5.2.1, 5.2.5, 5.2.7절", "옵션")
    for i in (1, 2):
        add(f"PU{i}", "2 펌프", f"1차 펌프 #{i} + 고압 입구 배관", 0, None, "흡입 3.694", "하부 플레넘",
            s.flow.w[i], C(st["T_pool_K"]),
            f"수두 식 3.1~3.7 (회전수 CSV), 배관 L {LM.BRANCH_L_M:.2f} m, D {LM.BRANCH_ID_M:.3f} m, K {LM.BRANCH_K:.2f}",
            "표 3.1.4.1.1, 5.2.6절", "완료 (체적 없음, 운동량만)")
    add("LH", "3 하부 플레넘", f"고압 플레넘 (노심 유량 {LP.HP_FLOW_FRACTION*100:.0f} %)", 1, LP.V_HP_M3, "고압 배관", "노심 1~7열",
        m["lower_plenum"] * LP.HP_FLOW_FRACTION, C(c["lower_plenum"].T_HP), "혼합 탱크", "그림 5.2.3.2 (±30 %)", "완료")
    add("LL", "3 하부 플레넘", f"저압 플레넘 ({(1-LP.HP_FLOW_FRACTION)*100:.0f} %)", 1, LP.V_LP_M3, "저압 배관", "노심 8~16열",
        m["lower_plenum"] * (1 - LP.HP_FLOW_FRACTION), C(c["lower_plenum"].T_LP), "혼합 탱크", "그림 5.2.3.2", "완료")
    add("C", "4 노심", "노심 (임시 한 채널)", 1, None, "0.000", "1.182 (집합체 출구)", m["core_outlet"],
        C(st["T_core_out_K"]), "T_out = T_in + P(t)/(m cp), 열용량 없음, 봉다발 마찰 Cheng-Todreas",
        "표 3.1.4.2.1 (45R: 실측 출력)", "임시 → 팀원 코드")
    add("UA", "5 상부 플레넘", "구역 A (노심 바로 위 원통)", 1, UP.V_A_M3, "1.182", "1.655", m["core_outlet"],
        C(c["upper_plenum"].T_A), "혼합 탱크 (실측 core outlet과 비교)", "5.2.4절, 그림 5.2.4.1", "완료")
    add("UB", "5 상부 플레넘", "구역 B (A를 둘러싼 고리)", 1, UP.V_B_M3, "0.814", "1.182 (Z-pipe 입구)", m["core_outlet"],
        C(st["T_zpipe_in_K"]), "혼합 탱크", "5.2.4절", "완료")
    for k, cell in enumerate(z.cells):
        add(f"Z{k+1}", "6 Z-pipe", f"{cell.region} 칸 (소듐 + 이중관 구조물)", 2, z.A * cell.L, f"{cell.z0:.3f}", f"{cell.z1:.3f}",
            m["ihx_inlet"], C(z.Tf[k]), f"Tf, Ts 2온도, 길이 {cell.L:.3f} m" + (", 보조 EM 펌프" if cell.region == "S4" else ""),
            "5.2.6절", "완료")
    N = ihx.N
    for k in range(N):
        if k not in (0, 1, N // 2, N - 2, N - 1):
            continue
        add(f"I{k+1}", "7 IHX", "1차(쉘) + 벽 + 2차(튜브) 층", 3, ihx.V1_node, f"{ihx.z_nodes[k]+ihx.dz/2:.3f}",
            f"{ihx.z_nodes[k]-ihx.dz/2:.3f}", m["ihx_outlet"], C(ihx.T1[k]),
            f"대향류, 층 높이 {ihx.dz*1000:.1f} mm, Mikityuk(쉘)/Seban(튜브)", "표 5.2.7.1", "완료")
    return rows


def write_csv(s, m):
    c, z, ihx = s.c, s.c["zpipe"], s.c["ihx"].model
    path = os.path.join(OUT, "노드표.csv")
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["node", "section", "kind", "volume_m3", "z_in_m", "z_out_m", "mdot_kg_s", "T0_C"])
        w.writerow(["P", "cold_pool", "fluid", CP.POOL_VOLUME_M3, CP.Z_IHX_OUTLET_M, CP.Z_PUMP_SUCTION_M, m["pump_total"], C(s.state["T_pool_K"])])
        w.writerow(["LH", "lower_plenum", "fluid", LP.V_HP_M3, "", 0.0, m["lower_plenum"] * LP.HP_FLOW_FRACTION, C(c["lower_plenum"].T_HP)])
        w.writerow(["LL", "lower_plenum", "fluid", LP.V_LP_M3, "", 0.0, m["lower_plenum"] * (1 - LP.HP_FLOW_FRACTION), C(c["lower_plenum"].T_LP)])
        w.writerow(["C", "core", "fluid (no volume)", "", 0.0, UP.Z_OUTLET_M, m["core_outlet"], C(s.state["T_core_out_K"])])
        w.writerow(["UA", "upper_plenum", "fluid", UP.V_A_M3, UP.Z_OUTLET_M, UP.Z_TOP_M, m["core_outlet"], C(c["upper_plenum"].T_A)])
        w.writerow(["UB", "upper_plenum", "fluid", UP.V_B_M3, UP.Z_TOP_M, UP.Z_OUTLET_M, m["core_outlet"], C(s.state["T_zpipe_in_K"])])
        for k, cell in enumerate(z.cells):
            w.writerow([f"Z{k+1}f", "zpipe", "fluid", z.A * cell.L, cell.z0, cell.z1, m["ihx_inlet"], C(z.Tf[k])])
            w.writerow([f"Z{k+1}s", "zpipe", "structure", "", cell.z0, cell.z1, "", C(z.Ts[k])])
        for k in range(ihx.N):
            zt, zb = ihx.z_nodes[k] + ihx.dz / 2, ihx.z_nodes[k] - ihx.dz / 2
            w.writerow([f"I{k+1}p", "ihx", "primary fluid", ihx.V1_node, zt, zb, m["ihx_outlet"], C(ihx.T1[k])])
            w.writerow([f"I{k+1}w", "ihx", "tube wall", ihx.Vw_node, zt, zb, "", C(ihx.Tw[k])])
            w.writerow([f"I{k+1}s", "ihx", "secondary fluid", ihx.V2_node, zb, zt, float(c["ihx"].last["m2_kg_s"]) if "m2_kg_s" in c["ihx"].last else "", C(ihx.T2[k])])
    print("저장:", os.path.relpath(path, ROOT))


# ---- 노드 그림 ---------------------------------------------------------------------------------
def figure(s, m):
    st, z, ihx = s.state, s.c["zpipe"], s.c["ihx"].model
    W, H = 1180, 800
    k, zb = 78.0, -2.4                       # px/m, 그림 바닥 높이
    Y = lambda zz: H - 50 - (zz - zb) * k     # noqa: E731
    o = []
    tx = lambda x, y, t, sz=12, col=SUB, a="start", w="normal": o.append(  # noqa: E731
        f'<text x="{x:.1f}" y="{y:.1f}" font-size="{sz}" fill="{col}" text-anchor="{a}" font-weight="{w}">{t}</text>')
    rect = lambda x0, z0, x1, z1, fill, stroke="#374151", sw=1.2, extra="": o.append(  # noqa: E731
        f'<rect x="{x0:.1f}" y="{Y(z1):.1f}" width="{x1-x0:.1f}" height="{Y(z0)-Y(z1):.1f}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{extra}/>')
    line = lambda pts, col, sw=2.0, dash=None, mk="": o.append(  # noqa: E731
        f'<polyline points="{" ".join(f"{x:.1f},{Y(zz):.1f}" for x, zz in pts)}" fill="none" stroke="{col}" stroke-width="{sw}"'
        + (f' stroke-dasharray="{dash}"' if dash else "") + (f' marker-end="url(#{mk})"' if mk else "") + "/>")
    badge = lambda x, zz, t, col=ACC: o.append(  # noqa: E731
        f'<rect x="{x-16:.1f}" y="{Y(zz)-10:.1f}" width="32" height="20" rx="10" fill="{col}"/>'
        f'<text x="{x:.1f}" y="{Y(zz)+4:.1f}" font-size="11" fill="#fff" text-anchor="middle" font-weight="bold" '
        f'style="stroke:none">{t}</text>')
    o.append('<defs>' + "".join(
        f'<marker id="{n}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto">'
        f'<path d="M0,0 L10,5 L0,10 z" fill="{col}"/></marker>' for n, col in (("ah", HOT), ("ac", COLD), ("al", WARN))) + '</defs>')

    # 높이 눈금
    for zz in range(-2, 6):
        o.append(f'<line x1="58" x2="64" y1="{Y(zz):.1f}" y2="{Y(zz):.1f}" stroke="#9ca3af"/>')
        tx(54, Y(zz) + 4, f"{zz}", 11, SUB, "end")
    tx(20, 50, "높이 [m], 노심 바닥 0", 11)
    # 탱크와 저온풀
    x0, x1 = 80, 1060
    rect(x0, CP.Z_TANK_BOTTOM_M, x1, CP.Z_TANK_TOP_M, "#fff", "#111827", 2)
    rect(x0, CP.Z_TANK_BOTTOM_M, x1, 5.484, "#eff6ff", "none", 0)
    for zz in [CP.Z_TANK_BOTTOM_M + i * (5.484 - CP.Z_TANK_BOTTOM_M) / 24 for i in range(1, 24)]:
        o.append(f'<line x1="{x1-34}" x2="{x1-4}" y1="{Y(zz):.1f}" y2="{Y(zz):.1f}" stroke="#bfdbfe"/>')
    tx(x1 - 38, Y(-1.95) + 4, "오른쪽 눈금: 성층 옵션 24층", 10, COLD, "end")
    o.append(f'<line x1="{x0}" x2="{x1}" y1="{Y(5.484):.1f}" y2="{Y(5.484):.1f}" stroke="{COLD}" stroke-dasharray="4 3"/>')
    tx(420, Y(5.484) + 14, "자유 표면 5.484 m", 10, COLD)
    badge(x0 + 40, -1.95, "P", COLD)
    tx(x0 + 62, Y(-1.95) + 4, f"저온풀 {CP.POOL_VOLUME_M3:.0f} m³, 완전 혼합, {C(st['T_pool_K']):.1f} °C", 12, COLD, w="bold")

    # 원자로 용기/차폐체
    rect(330, CP.Z_SHIELD[0], 620, CP.Z_SHIELD[1], "#f9fafb", "#9ca3af", 1, ' stroke-dasharray="5 3"')
    tx(336, Y(CP.Z_SHIELD[1]) + 14, "원자로 용기 + 차폐체", 10)
    # 하부 플레넘 (높이는 개념도)
    rect(390, -0.95, 560, -0.50, "#dbeafe")
    rect(390, -0.48, 560, -0.02, "#bfdbfe")
    badge(415, -0.25, "LH")
    tx(437, Y(-0.25) + 4, f"고압 {LP.V_HP_M3:.2f} m³, 85 %", 11)
    badge(415, -0.72, "LL")
    tx(437, Y(-0.72) + 4, f"저압 {LP.V_LP_M3:.2f} m³, 15 %", 11)
    # 노심
    rect(430, 0.0, 520, UP.Z_FUEL_TOP_M, "#fecaca", HOT)
    rect(430, UP.Z_FUEL_TOP_M, 520, UP.Z_OUTLET_M, "#fff1f2", HOT)
    badge(475, 0.17, "C", HOT)
    tx(526, Y(0.12), "가열 0~0.343", 10, HOT)
    tx(526, Y(0.65), "집합체 위", 10, HOT)
    tx(526, Y(0.52), "(노심 온도 기둥)", 10, HOT)
    # 상부 플레넘
    rect(430, UP.Z_OUTLET_M, 520, UP.Z_TOP_M, "#fee2e2", HOT)
    rect(395, UP.Z_B_BOTTOM_M, 430, UP.Z_TOP_M, "#ffedd5", WARN)
    rect(520, UP.Z_B_BOTTOM_M, 560, UP.Z_TOP_M, "#ffedd5", WARN)
    badge(475, 1.42, "UA", HOT)
    badge(540, 1.42, "UB", WARN)
    tx(390, Y(1.74), f"상부 플레넘 A {UP.V_A_M3:.2f} + B {UP.V_B_M3:.2f} m³", 11, ACC, w="bold")

    # 펌프 2대, 고압 배관
    for i, px in ((1, 150), (2, 230)):
        rect(px - 22, CP.Z_PUMP_BOTTOM_M, px + 22, 5.6, "#e0e7ff", "#4338ca")
        badge(px, 4.6, f"PU{i}", "#4338ca")
        line([(px - 40, CP.Z_PUMP_SUCTION_M), (px - 24, CP.Z_PUMP_SUCTION_M)], COLD, 2, mk="ac")
        line([(px, CP.Z_PUMP_BOTTOM_M), (px, -1.30 + 0.1 * i), (390, -1.30 + 0.1 * i), (390, -0.7)], COLD, 2.2, mk="ac")
    tx(110, Y(CP.Z_TANK_TOP_M) - 8, "1차 펌프 2대 (체적 없음, 운동량 분기)", 11, "#4338ca", w="bold")
    tx(108, Y(CP.Z_PUMP_SUCTION_M) - 6, "흡입 3.694", 10, COLD, "end")
    tx(160, Y(-1.62), f"고압 입구 배관 ×2: L {LM.BRANCH_L_M:.2f} m, D {LM.BRANCH_ID_M:.3f} m", 10, COLD)

    # Z-pipe 18칸: 상부 플레넘 B 오른쪽 1.182 m에서 출발
    pts = []
    xcur = 560.0
    for k2, cell in enumerate(z.cells):
        dzc = cell.z1 - cell.z0
        if abs(dzc) < 1e-6:
            dxc = 15.0
        else:
            dxc = 16.0
        a, b = (xcur, cell.z0), (xcur + dxc, cell.z1)
        pts.append((a, b, k2))
        xcur += dxc
    for (a, b, k2) in pts:
        col = "#7c2d12" if z.cells[k2].region == "S4" else HOT
        line([a, b], col, 7 if z.cells[k2].region != "S4" else 9)
        o.append(f'<circle cx="{a[0]:.1f}" cy="{Y(a[1]):.1f}" r="2.2" fill="#fff"/>')
    for (a, b, k2) in pts:
        if k2 in (0, 5, 8, 11, 17):
            mx, mz = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
            off = 0.28 if mz < 2 or mz > 4.5 else 0
            tx(mx + (14 if off == 0 else 0), Y(mz + off) + 4, f"Z{k2+1}", 10, HOT, "start" if off == 0 else "middle", "bold")
    s4 = [p for p in pts if z.cells[p[2]].region == "S4"]
    tx(s4[0][0][0] - 4, Y(4.62), "보조 EM 펌프 (S4)", 10, "#7c2d12", w="bold")
    tx(560, Y(0.85), "Z-pipe 18칸 × (소듐, 구조물), 1.182 → 4.908 m, 11.65 m", 11, HOT, w="bold")
    xz_end = pts[-1][1][0]

    # IHX
    xi0, xi1 = xz_end + 6, xz_end + 76
    rect(xi0 - 8, CP.Z_IHX_BOTTOM_M, xi1 + 8, 5.65, "#f8fafc", "#6b7280", 1)
    rect(xi0, ihx.z_bot, xi1, ihx.z_top, "#fff7ed", "#9a3412", 1.4)
    for j in range(0, ihx.N + 1, 10):
        zz = ihx.z_top - j * ihx.dz
        o.append(f'<line x1="{xi0}" x2="{xi1}" y1="{Y(zz):.1f}" y2="{Y(zz):.1f}" stroke="#fdba74" stroke-width="0.8"/>')
    for j in range(ihx.N + 1):
        zz = ihx.z_top - j * ihx.dz
        o.append(f'<line x1="{xi1-8}" x2="{xi1}" y1="{Y(zz):.1f}" y2="{Y(zz):.1f}" stroke="#fdba74" stroke-width="0.5"/>')
    line([(xz_end, 4.908), (xi0 + 10, 4.908), (xi0 + 10, ihx.z_top - 0.05)], HOT, 3, mk="ah")
    badge((xi0 + xi1) / 2, ihx.z_top - 0.25, "I1", "#9a3412")
    badge((xi0 + xi1) / 2, ihx.z_bot + 0.25, "I80", "#9a3412")
    tx(xi1 + 14, Y(4.2), "IHX 80층", 11, "#9a3412", w="bold")
    tx(xi1 + 14, Y(4.0), "× (1차, 벽, 2차)", 10, "#9a3412")
    tx(xi1 + 14, Y(3.8), f"{ihx.z_top:.3f} → {ihx.z_bot:.3f} m", 10, "#9a3412")
    tx(xi1 + 14, Y(3.6), f"층 {ihx.dz*1000:.0f} mm", 10, "#9a3412")
    line([(xi0 + 20, ihx.z_bot), (xi0 + 20, CP.Z_IHX_OUTLET_M), (xi0 - 30, CP.Z_IHX_OUTLET_M)], COLD, 2.4, mk="ac")
    tx(xi0 - 6, Y(1.35), f"IHX 출구 → 풀 2.34 m", 10, COLD)
    tx(xi0 - 6, Y(1.17), f"{C(st['T_ihx1_out_K']):.1f} °C", 10, COLD)
    # 2차측
    line([(xi1 - 15, 6.25), (xi1 - 15, ihx.z_bot + 0.1)], COLD, 1.6, "5 3", "ac")
    line([(xi0 + 45, ihx.z_top), (xi0 + 45, 6.25)], HOT, 1.6, "5 3", "ah")
    tx(xi0 + 30, 66, "(2차 입구 ↓, 출구 ↑, 탱크 밖 중간 루프)", 10, SUB)
    tx(xi0 + 30, 50, f"2차측 경계조건: 입구 {C(st['T_ihx2_in_K']):.1f} °C (CSV), 출구 {C(st['T_ihx2_out_K']):.1f} °C", 10, SUB)

    # 누설 4곳 (점선, 그 위치 온도로 풀에 바로)
    leaks = [((360, 3.0), (330, 2.6), "펌프-플레넘 누설"),
             ((475, -0.95), (475, -1.5), "노심 우회 누설 (−0.75 m)"),
             ((545, UP.Z_TOP_M), (545, 2.531 + 0.25), "덮개 누설 2.531 m"),
             ((xi0 + 50, ihx.z_top), (xi0 + 50, 5.25), "IHX 입구 누설")]
    for (a, b, lab) in leaks[1:]:
        line([a, b], WARN, 1.6, "3 3", "al")
    tx(480, Y(-1.62), "노심 우회 누설", 10, WARN)
    tx(551, Y(2.6), "원자로 덮개 누설", 10, WARN)
    tx(xi1 + 14, Y(5.25), "IHX 입구 누설", 10, WARN)
    line([(250, 3.2), (300, 3.2)], WARN, 1.6, "3 3", "al")
    tx(304, Y(3.2) + 4, "펌프-플레넘 누설", 10, WARN)

    # 범례
    lx, ly = 120, H - 22
    for i, (col, dash, lab) in enumerate([(HOT, None, "뜨거운 흐름 (노심 → IHX)"), (COLD, None, "차가운 흐름 (풀 → 노심)"),
                                          (WARN, "3 3", "누설: 그 위치 온도로 풀로")]):
        yy, lx2 = ly, lx + 280 * i
        o.append(f'<line x1="{lx2}" x2="{lx2+26}" y1="{yy}" y2="{yy}" stroke="{col}" stroke-width="2.2"'
                 + (f' stroke-dasharray="{dash}"' if dash else "") + "/>")
        tx(lx2 + 32, yy + 4, lab, 11)
    tx(20, 24, "EBR-II 1차계통 노드 구조 (높이는 축척, 가로는 개념도. 하부 플레넘 높이는 대략)", 14, ACC, w="bold")
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" {FONT}>'
           f'<style>text{{paint-order:stroke;stroke:#fff;stroke-width:3px;stroke-linejoin:round}}</style>'
           f'<rect width="{W}" height="{H}" fill="#fff"/>{"".join(o)}</svg>')
    os.makedirs(os.path.join(OUT, "도면"), exist_ok=True)
    with open(os.path.join(OUT, "도면", "node_overview.svg"), "w", encoding="utf-8") as f:
        f.write(svg)
    print("저장: 결과/도면/node_overview.svg")


# ---- 페이지 ------------------------------------------------------------------------------------
def fmt(x, d=3):
    if x is None or x == "":
        return "–"
    if isinstance(x, str):
        return x
    return f"{x:.{d}f}"


def page(s, m, rows):
    css = re.search(r"<style>.*?</style>", open(os.path.join(ROOT, "components", "zpipe", "Zpipe_결과정리.html"),
                                                 encoding="utf-8").read(), re.S).group(0)
    c, st, z, ihx = s.c, s.state, s.c["zpipe"], s.c["ihx"].model
    n_thermal = 1 + 2 + 1 + 2 + 2 * z.n + 3 * ihx.N
    tr = []
    for r in rows:
        if r["id"].startswith("I") and r["id"] not in ("I1",):
            if r["id"] not in (f"I{ihx.N}",):
                continue
        if r["id"].startswith("Z") and r["id"] not in ("Z1", "Z7", "Z9", "Z13", "Z18"):
            continue
        cls = ' class="hl"' if r["status"].startswith("임시") else ""
        tr.append(f'<tr{cls}><td><b>{r["id"]}</b></td><td>{r["section"]}</td><td>{r["part"]}</td><td>{r["n"]}</td>'
                  f'<td>{fmt(r["V_m3"])}</td><td>{r["z_in_m"]}</td><td>{r["z_out_m"]}</td><td>{fmt(r["mdot_kg_s"], 1)}</td>'
                  f'<td>{fmt(r["T0_C"], 2)}</td><td style="text-align:left">{r["model"]}</td><td>{r["source"]}</td><td>{r["status"]}</td></tr>')
    ztr = "".join(
        f'<tr><td>Z{k+1}</td><td>{cell.region}</td><td>{cell.L:.3f}</td><td>{cell.z0:.3f}</td><td>{cell.z1:.3f}</td>'
        f'<td>{z.A*cell.L*1000:.1f}</td><td>{C(z.Tf[k]):.2f}</td><td>{C(z.Ts[k]):.2f}</td></tr>' for k, cell in enumerate(z.cells))
    itr = "".join(
        f'<tr><td>I{k+1}</td><td>{ihx.z_nodes[k]:.3f}</td><td>{C(ihx.T1[k]):.2f}</td><td>{C(ihx.Tw[k]):.2f}</td><td>{C(ihx.T2[k]):.2f}</td></tr>'
        for k in range(ihx.N) if k % 10 == 0 or k == ihx.N - 1)
    f = s.frac
    g17 = FLOW_GPM["SHRT17"]
    leak = [("펌프 출구 → 하부 플레넘 입구", "펌프-플레넘 사이 (고압 배관 시작, 스로틀 밸브)", g17["pump_total"] - g17["lower_plenum"],
             m["pump_total"] - m["lower_plenum"], "펌프 출구 = 풀 온도", "3.446"),
            ("하부 플레넘 → 노심 출구", "집합체 어댑터 (노심, 제어/안전, 확장 노심)", g17["lower_plenum"] - g17["core_outlet"],
             m["lower_plenum"] - m["core_outlet"], "노심 입구 온도", "−0.75"),
            ("노심 출구 → Z-pipe", "원자로 덮개", g17["core_outlet"] - g17["ihx_inlet"], m["core_outlet"] - m["ihx_inlet"],
             "상부 플레넘 B 온도", "2.531"),
            ("Z-pipe → IHX 번들", "IHX 입구", g17["ihx_inlet"] - g17["ihx_outlet"], m["ihx_inlet"] - m["ihx_outlet"],
             "Z-pipe 출구 온도", "4.939")]
    ltr = "".join(f"<tr><td>{a}</td><td>{b}</td><td>{g:.1f}</td><td>{kg:.2f}</td><td>{T}</td><td>{zz}</td></tr>" for a, b, g, kg, T, zz in leak)
    hc, hz, hi = c["core"].hydraulics(m["core_outlet"]), c["zpipe"].hydraulics(m["ihx_inlet"]), c["ihx"].hydraulics(m["ihx_outlet"])
    d = s.flow.diag
    mtr = "".join(f"<tr><td>{a}</td><td>{b}</td><td>{x}</td><td>{y}</td><td>{zz}</td></tr>" for a, b, x, y, zz in [
        ("분기 #1, #2 (펌프 + 고압 배관)", "각 펌프 수두 − 배관 손실 = 플레넘 압력", f"{LM.BRANCH_L_M/(math.pi/4*LM.BRANCH_ID_M**2):.1f}",
         f"{d['dp_branch1_Pa']/1e3:.2f}", "–"),
        ("노심 (봉다발)", "Cheng-Todreas 마찰 (127 집합체 대표)", f"{hc['L_over_A_m_inv']:.1f}", f"{hc['dp_loss_Pa']/1e3:.2f}", f"{hc['dz_m']:.3f}"),
        ("상부 플레넘 (집합체 위 기둥)", "노심 출구 온도 기둥", "–", "–", f"{c['upper_plenum'].hydraulics(m['core_outlet'])['dz_m']:.3f}"),
        ("Z-pipe", "마찰 + 곡관 + 플레넘 출구, + EM 펌프 양정", f"{hz['L_over_A_m_inv']:.1f}", f"{hz['dp_loss_Pa']/1e3:.2f}",
         f"{hz['z_out_m']-hz['z_in_m']:.3f}"),
        ("IHX 쉘측", "번들 마찰", f"{hi['L_over_A_m_inv']:.1f}", f"{hi['dp_loss_Pa']/1e3:.2f}", f"{hi['dz_m']:.3f}"),
        ("나머지 국부손실 (한 덩어리)", "t = 0 실측 압력에 맞춘 계수 R m|m|", "–", f"{d['dp_rest_Pa']/1e3:.2f}", "–"),
        ("부력 (합)", "Σ (ρ_풀 − ρ) g Δz", "–", f"−{d['B_Pa']/1e3:.2f}", "–")])

    body = f'''
<section id="summary">
  <h2>한 줄 요약</h2>
  <p class="lead">1차계통을 흐름 순서대로 <b>저온풀 → 펌프 2대 → 하부 플레넘 → 노심 → 상부 플레넘 → Z-pipe → IHX → 저온풀</b>로 나눴다. 온도를 푸는 노드는 모두 <b>{n_thermal}개</b>이고, 유량은 루프 운동량식 하나(펌프 분기 2개 + 공통 루프)로 정한다. 노심만 임시 모델(한 채널, 열용량 없음)이고 나머지는 완료다.</p>
  <div class="grid kpis">
    <div class="card kpi"><div class="label">온도 노드</div><div class="value">{n_thermal}</div><div class="note">풀 1, 하부 2, 노심 1, 상부 2, Z-pipe 18×2, IHX 80×3</div></div>
    <div class="card kpi"><div class="label">유량 미지수</div><div class="value">2</div><div class="note">펌프 #1, #2 분기 유량 (공통 루프 = 합)</div></div>
    <div class="card kpi"><div class="label">누설 경로</div><div class="value">4</div><div class="note">사양서 표 5.3.1.1 위치별 차이, 풀로 바로</div></div>
    <div class="card kpi"><div class="label">시간 간격</div><div class="value">0.1 / 0.5 <small>s</small></div><div class="note">100 s까지 / 이후, 후방 오일러</div></div>
  </div>
</section>

<section id="figure">
  <h2>노드 그림</h2>
  <figure class="card"><img src="도면/node_overview.svg" alt="EBR-II 1차계통 전체 노드 구조"><figcaption>세로는 실제 높이(노심 바닥 0 m 기준), 가로는 배치 개념도. 동그라미 표시는 아래 노드 표의 이름. 숫자는 SHRT-17 t = 0 정상상태. 하부 플레넘의 높이는 그림 5.2.3.2에서 읽은 대략값이라 개념적으로 그렸다.</figcaption></figure>
</section>

<section id="table">
  <h2>노드 표 (SHRT-17 t = 0)</h2>
  <p>Z-pipe와 IHX는 대표 칸만 보였다. 전체는 아래 두 표와 <code>결과/노드표.csv</code>(모든 노드 {6 + 2*z.n + 3*ihx.N}개)에 있다. 노란 줄은 임시 모델.</p>
  <div class="card tbl" style="overflow-x:auto"><table>
    <tr><th>노드</th><th>구간</th><th>내용</th><th>온도 수</th><th>부피 [m³]</th><th>들어오는 높이 [m]</th><th>나가는 높이 [m]</th><th>유량 [kg/s]</th><th>t = 0 온도 [°C]</th><th>모델</th><th>근거</th><th>상태</th></tr>
    {"".join(tr)}
  </table></div>
</section>

<section id="zpipe">
  <h2>Z-pipe 18칸, IHX 80층</h2>
  <div class="grid two">
    <div class="card tbl"><table>
      <tr><th>칸</th><th>구간</th><th>길이 [m]</th><th>z 입구</th><th>z 출구</th><th>소듐 [L]</th><th>소듐 [°C]</th><th>구조물 [°C]</th></tr>
      {ztr}
    </table></div>
    <div>
      <div class="card tbl"><table>
        <tr><th>층</th><th>중심 높이 [m]</th><th>1차 [°C]</th><th>벽 [°C]</th><th>2차 [°C]</th></tr>
        {itr}
      </table></div>
      <p>IHX 층 하나: 1차 {ihx.V1_node*1000:.1f} L, 벽 {ihx.Vw_node*1000:.2f} L, 2차 {ihx.V2_node*1000:.1f} L, 튜브 {ihx.N_tubes}개. 1차는 위(I1)에서 아래(I{ihx.N})로, 2차는 아래에서 위로 흐른다. 2차 입출구 플레넘(각 0.774 m³)은 옵션이며 기본은 끔.</p>
    </div>
  </div>
</section>

<section id="links">
  <h2>흐름 연결과 누설</h2>
  <p>유량은 펌프 총유량 × 위치별 비율(사양서 표 5.3.1.1, 5.3.2.1)이고, 과도 중에도 비율이 같다고 가정한다. 비율: 하부 플레넘 {f['lower_plenum']:.4f}, 노심 {f['core_outlet']:.4f}, Z-pipe {f['ihx_inlet']:.4f}, IHX 번들 {f['ihx_outlet']:.4f}.</p>
  <div class="card tbl"><table>
    <tr><th>구간</th><th>누설 위치</th><th>[gpm]</th><th>[kg/s]</th><th>풀로 가는 온도</th><th>풀에 들어가는 높이 [m]</th></tr>
    {ltr}
  </table></div>
  <p>Z-pipe 벽으로 빠진 열({st['Q_zpipe_loss_W']/1e6:.2f} MW)은 칸 높이별로 저온풀에 더한다. 계통 전체 에너지는 보존된다.</p>
</section>

<section id="momentum">
  <h2>운동량 (유량을 정하는 식)</h2>
  <div class="eq">펌프 i 분기:  (L/A)_b dw_i/dt = H_i(s_i, w_i) − ΔP_배관(w_i) − P_플레넘
공통 루프:    (L/A)_c dm/dt  = P_플레넘 − ΔP_노심 − ΔP_Z − ΔP_IHX − R m|m| + B(부력) + ΔP_EM,   m = w_1 + w_2</div>
  <div class="card tbl"><table>
    <tr><th>구간</th><th>내용</th><th>L/A [1/m]</th><th>t = 0 손실 [kPa]</th><th>높이 변화 [m]</th></tr>
    {mtr}
  </table></div>
  <p>t = 0 플레넘 압력 {d['P_plenum_Pa']/1e3:.1f} kPa. 나머지 손실 계수 R = {s.flow.R_rest:.4f} Pa/(kg/s)² 와 펌프 #2 회전수 배율 {c['pump'].speed_scale[2]:.4f}는 t = 0 운전점에서 정한다.</p>
</section>

<section id="core">
  <h2>노심 연결 규약 (팀원 코드가 지킬 것)</h2>
  <p>노심은 노드 <b>C</b> 자리에 들어간다. 위 그림에서 하부 플레넘 <b>LH, LL</b>이 입구, 상부 플레넘 <b>UA</b>가 출구다.</p>
  <div class="grid two">
    <div class="card tbl"><table class="left">
      <tr><th>계통이 노심에 주는 것</th><th>단위</th></tr>
      <tr><td>시각 t, 시간 간격 dt (0.1 s, 100 s 뒤 0.5 s)</td><td>s</td></tr>
      <tr><td>노심 총유량 (= 펌프 유량 × {f['core_outlet']:.4f}), t = 0 {m['core_outlet']:.1f} kg/s</td><td>kg/s</td></tr>
      <tr><td>고압 플레넘 온도 T_HP (1~7열 입구, 유량 85 %)</td><td>K</td></tr>
      <tr><td>저압 플레넘 온도 T_LP (8~16열 입구, 15 %)</td><td>K</td></tr>
      <tr><td>상부 플레넘 A 온도 (제어봉 구동축 팽창 반응도용, SHRT-45R)</td><td>K</td></tr>
      <tr><td>나트륨 물성 함수 <code>common.rho_na, cp_na</code></td><td></td></tr>
    </table></div>
    <div class="card tbl"><table class="left">
      <tr><th>노심이 계통에 돌려줄 것</th><th>단위</th></tr>
      <tr><td><b>노심 혼합 출구 온도</b> (엔탈피 가중, 상부 플레넘 A로 감)</td><td>K</td></tr>
      <tr><td>총출력 P (SHRT-17: 사양서 표, SHRT-45R: 점동특성)</td><td>W</td></tr>
      <tr><td>압력손실 ΔP_노심(m): 하부 플레넘 → 집합체 출구(1.182 m)</td><td>Pa</td></tr>
      <tr><td>중력 Σ ρ g Δz (0 → 1.182 m, 채널 온도로)</td><td>Pa</td></tr>
      <tr><td>관성 L/A (병렬 채널 합)</td><td>1/m</td></tr>
      <tr><td>벤치마크 출력값: 최고 피복관/연료/냉각재 온도, 비등 여유, XX09·XX10 온도와 유량, (45R) 반응도 성분, 핵분열 출력</td><td></td></tr>
    </table></div>
  </div>
  <div class="eq">class Core:
    def init_steady(self, T_in_K, mdot_kg_s, t_s=0.0) -> T_out_K       # 정상상태로 맞추고 혼합 출구 온도
    def step(self, dt_s, T_in_K, mdot_kg_s, t_s) -> T_out_K            # 후방 오일러 권장 (dt 0.5 s에서 안정)
    def hydraulics(self, mdot_kg_s) -> {{"dp_loss_Pa", "dp_grav_Pa", "dz_m", "L_over_A_m_inv"}}
    last_P_W                                                           # 이번 스텝 출력 [W]
    T_HP_K, T_LP_K, T_upper_K  (계통이 step 전에 넣어 줌. 지금은 T_in_K 하나가 85/15 혼합값)</div>
  <div class="callout"><b>정상상태 확인.</b> init_steady에서 (출구 − 입구) × m × cp = P 이어야 한다 (오차 0.1 % 안). SHRT-17은 57.29 MW, 노심 입구 351.56 °C에서 혼합 출구 약 450 °C (사양서), SHRT-45R은 60.0 MW.</div>
</section>
'''
    nav = [("summary", "요약"), ("figure", "노드 그림"), ("table", "노드 표"), ("zpipe", "Z-pipe, IHX"),
           ("links", "흐름, 누설"), ("momentum", "운동량"), ("core", "노심 연결")]
    html = f'''<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>EBR-II 1차계통 전체 노드 구조</title>
<meta name="claude:search" content="EBR-II 1차계통 노드 구조, 노드 표, 저온풀 펌프 하부 플레넘 노심 상부 플레넘 Z-pipe IHX, 노심 연결 규약">
{css}
</head>
<body>
<header>
  <div class="wrap">
    <div class="eyebrow">EBR-II 1차계통 · 노드 구조</div>
    <h1>전체 노드 구조 (모든 구간)</h1>
    <p>계통 코드가 실제로 푸는 노드를 흐름 순서대로 모았다. 숫자는 코드에서 직접 읽은 SHRT-17 t = 0 값</p>
  </div>
</header>
<nav><div class="wrap">
{"".join(f'  <a href="#{a}">{b}</a>' for a, b in nav)}
</div></nav>
<main>
{body}
</main>
<footer>생성: <code>python 결과/스크립트/make_node_page.py</code>. 기준 자료: ANL-ARC-226 Rev.1 (2012) 5.2절, 표 5.3.1.1, 5.3.2.1, 5.2.7.1. 2026-12-11 작성.</footer>
</body>
</html>
'''
    with open(os.path.join(OUT, "노드_전체.html"), "w", encoding="utf-8") as fh:
        fh.write(html)
    print("저장: 결과/노드_전체.html")


def main():
    s, m = model_state()
    rows = node_rows(s, m)
    figure(s, m)
    write_csv(s, m)
    page(s, m, rows)


if __name__ == "__main__":
    main()
