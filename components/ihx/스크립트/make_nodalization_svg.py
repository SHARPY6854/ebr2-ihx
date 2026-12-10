"""EBR-II IHX 1D 대향류 80노드(N = 80, active = 2.567 m) 노달라이제이션 도면 생성 스크립트.

기존 N = 20 도면을 기본 설정(N = 80, length_mode = 'active', z = 4.939 ~ 2.372 m, dz = 0.03209 m)에 맞게
갱신하며, 좌측 눈금자에 실제 80등분 격자 눈금을 함께 시각화한다.
"""

from __future__ import annotations

import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main() -> None:
    out_svg = os.path.join(ROOT, "도면", "ihx_nodalization.svg")
    w, h = 940, 660

    lines: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" font-family="sans-serif">',
        "  <defs>",
        '    <marker id="arrRed" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto">',
        '      <path d="M 0 1 L 10 5 L 0 9 z" fill="#dc2626"/>',
        "    </marker>",
        '    <marker id="arrBlue" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto">',
        '      <path d="M 0 1 L 10 5 L 0 9 z" fill="#2563eb"/>',
        "    </marker>",
        '    <marker id="arrAmber" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto">',
        '      <path d="M 0 1 L 10 5 L 0 9 z" fill="#d97706"/>',
        "    </marker>",
        "  </defs>",
        f'  <rect width="{w}" height="{h}" fill="#ffffff"/>',
        '  <text x="440" y="30" text-anchor="middle" font-size="18" font-weight="bold" fill="#111827">EBR-II 중간열교환기(IHX) 1D 대향류 노달라이제이션 (N = 80, active)</text>',
        '  <text x="440" y="50" text-anchor="middle" font-size="12" fill="#4b5563">기준: ANL-ARC-226 Rev.1 (5.2.7절, 표 5.2.7.1 p.128) | 유효 열교환 구간 L = 2.567 m (z = 4.939 ~ 2.372 m, Δz = 3.21 cm)</text>',
    ]

    # 좌측 높이 눈금자 + 80층 미세 격자 바 (y = 175 ~ 515 구간을 실제 80칸으로 시각화)
    y_act_top = 175.0
    y_act_bot = 515.0
    lines.extend([
        # 상부 정체 구간 표시 (5.369 ~ 4.939 m)
        '  <line x1="96" y1="132" x2="96" y2="175" stroke="#d97706" stroke-width="1.5" stroke-dasharray="3,3"/>',
        '  <line x1="89" y1="132" x2="103" y2="132" stroke="#d97706" stroke-width="1.5"/>',
        '  <text x="84" y="136" text-anchor="end" font-size="10.5" fill="#b45309">z = 5.369 m</text>',
        '  <text x="84" y="150" text-anchor="end" font-size="9.5" fill="#92400e">(상부 관판)</text>',
        # 80등분 격자 미니 막대
        f'  <rect x="92" y="{y_act_top:.1f}" width="10" height="{y_act_bot - y_act_top:.1f}" fill="#ecfdf5" stroke="#059669" stroke-width="1.2"/>',
    ])
    for k in range(1, 80):
        yk = y_act_top + (y_act_bot - y_act_top) * (k / 80.0)
        sw = "1.1" if (k % 10 == 0) else "0.45"
        col = "#047857" if (k % 10 == 0) else "#6ee7b7"
        x2 = 106.0 if (k % 10 == 0) else 102.0
        lines.append(f'  <line x1="92" y1="{yk:.2f}" x2="{x2:.1f}" y2="{yk:.2f}" stroke="{col}" stroke-width="{sw}"/>')

    lines.extend([
        f'  <line x1="87" y1="{y_act_top:.1f}" x2="106" y2="{y_act_top:.1f}" stroke="#dc2626" stroke-width="1.8"/>',
        f'  <text x="84" y="{y_act_top + 4:.1f}" text-anchor="end" font-size="11" font-weight="bold" fill="#dc2626">z = 4.939 m</text>',
        '  <text x="84" y="334" text-anchor="end" font-size="11" font-weight="bold" fill="#065f46">L = 2.567 m</text>',
        '  <text x="84" y="350" text-anchor="end" font-size="10" font-weight="bold" fill="#047857">총 80층 등간격</text>',
        '  <text x="84" y="364" text-anchor="end" font-size="9.5" fill="#4b5563">(Δz = 0.03209 m)</text>',
        f'  <line x1="87" y1="{y_act_bot:.1f}" x2="106" y2="{y_act_bot:.1f}" stroke="#0284c7" stroke-width="1.8"/>',
        f'  <text x="84" y="{y_act_bot + 4:.1f}" text-anchor="end" font-size="11" font-weight="bold" fill="#0284c7">z = 2.372 m</text>',
        '  <line x1="96" y1="515" x2="96" y2="542" stroke="#6b7280" stroke-width="1.3" stroke-dasharray="3,3"/>',
        '  <line x1="89" y1="542" x2="103" y2="542" stroke="#6b7280" stroke-width="1.3"/>',
        '  <text x="84" y="546" text-anchor="end" font-size="10" fill="#4b5563">z = 2.232 m</text>',
    ])

    # 상부 2차측 출구 플레넘 + 상부 정체구간 안내
    lines.extend([
        '  <rect x="530" y="68" width="185" height="40" rx="6" fill="#dbeafe" stroke="#2563eb" stroke-width="1.5" stroke-dasharray="5,3"/>',
        '  <text x="622" y="86" text-anchor="middle" font-size="12" font-weight="bold" fill="#1e40af">상부 출구 플레넘 CV-pl,out</text>',
        '  <text x="622" y="101" text-anchor="middle" font-size="10" fill="#1e3a8a">V = 0.774 m³ (혼합지연 옵션)</text>',
        '  <line x1="715" y1="88" x2="795" y2="88" stroke="#2563eb" stroke-width="2.5" marker-end="url(#arrBlue)"/>',
        '  <text x="800" y="84" font-size="11" font-weight="bold" fill="#1e40af">2차측 출구</text>',
        '  <text x="800" y="99" font-size="10" fill="#1e3a8a">T2_out(t)</text>',
        # 상부 정체 구간 점선 박스 (1차측 열 위)
        '  <rect x="190" y="128" width="310" height="28" rx="4" fill="#fef3c7" stroke="#d97706" stroke-width="1.1" stroke-dasharray="4,3"/>',
        '  <text x="345" y="146" text-anchor="middle" font-size="10.5" font-weight="bold" fill="#92400e">상부 정체 구간 (4.939 ~ 5.369 m, 0.43 m): 1차측 유동 없음</text>',
        # 열 제목
        '  <text x="255" y="118" text-anchor="middle" font-size="12" font-weight="bold" fill="#b91c1c">1차측 (쉘측 나트륨, 하향류)</text>',
        '  <text x="440" y="118" text-anchor="middle" font-size="12" font-weight="bold" fill="#374151">304SS 전열관 벽 (3,026본)</text>',
        '  <text x="622" y="124" text-anchor="middle" font-size="12" font-weight="bold" fill="#1d4ed8" style="paint-order:stroke" stroke="#fff" stroke-width="5">2차측 (튜브측 나트륨, 상향류)</text>',
    ])

    # Z-pipe 유입 화살표 -> j = 1
    lines.extend([
        '  <line x1="118" y1="198" x2="183" y2="198" stroke="#dc2626" stroke-width="2.5" marker-end="url(#arrRed)"/>',
        '  <text x="112" y="170" font-size="11" font-weight="bold" fill="#b91c1c">Z-pipe 옆문 유입</text>',
        '  <text x="118" y="213" font-size="10" fill="#991b1b">T1_in, mdot1</text>',
    ])

    def add_node_row(y_top: float, j_idx: int, z_mid_str: str, w_sub: str, t2_sub: str, show_g_label: bool = False) -> None:
        yc = y_top + 24.0
        lines.extend([
            f'  <rect x="190" y="{y_top:.1f}" width="130" height="48" rx="4" fill="#fee2e2" stroke="#dc2626" stroke-width="1.5"/>',
            f'  <text x="255" y="{y_top + 20:.1f}" text-anchor="middle" font-size="12" font-weight="bold" fill="#991b1b">CV-1,{j_idx} (T1,{j_idx})</text>',
            f'  <text x="255" y="{y_top + 37:.1f}" text-anchor="middle" font-size="10" fill="#7f1d1d">{z_mid_str}</text>',
            f'  <rect x="385" y="{y_top:.1f}" width="110" height="48" rx="4" fill="#f3f4f6" stroke="#4b5563" stroke-width="1.5"/>',
            f'  <text x="440" y="{y_top + 20:.1f}" text-anchor="middle" font-size="12" font-weight="bold" fill="#1f2937">HS-w,{j_idx} (Tw,{j_idx})</text>',
            f'  <text x="440" y="{y_top + 37:.1f}" text-anchor="middle" font-size="10" fill="#4b5563">{w_sub}</text>',
            f'  <rect x="557" y="{y_top:.1f}" width="130" height="48" rx="4" fill="#dbeafe" stroke="#2563eb" stroke-width="1.5"/>',
            f'  <text x="622" y="{y_top + 20:.1f}" text-anchor="middle" font-size="12" font-weight="bold" fill="#1e40af">CV-2,{j_idx} (T2,{j_idx})</text>',
            f'  <text x="622" y="{y_top + 37:.1f}" text-anchor="middle" font-size="10" fill="#1e3a8a">{t2_sub}</text>',
            f'  <line x1="322" y1="{yc:.1f}" x2="381" y2="{yc:.1f}" stroke="#d97706" stroke-width="2" marker-end="url(#arrAmber)"/>',
            f'  <line x1="497" y1="{yc:.1f}" x2="553" y2="{yc:.1f}" stroke="#d97706" stroke-width="2" marker-end="url(#arrAmber)"/>',
        ])
        if show_g_label:
            lines.extend([
                f'  <text x="352" y="{yc - 7:.1f}" text-anchor="middle" font-size="9.5" fill="#b45309">G1w,{j_idx}</text>',
                f'  <text x="525" y="{yc - 7:.1f}" text-anchor="middle" font-size="9.5" fill="#b45309">Gw2,{j_idx}</text>',
            ])

    # j = 1 (최상단)
    add_node_row(175.0, 1, "z1 = 4.923 m", "δw = 1.24 mm", "고온단 (Pinch)", show_g_label=True)
    lines.append('  <line x1="622" y1="175" x2="622" y2="112" stroke="#2563eb" stroke-width="2.2" marker-end="url(#arrBlue)"/>')

    # 화살표 1 <-> 2
    lines.extend([
        '  <line x1="255" y1="223" x2="255" y2="244" stroke="#dc2626" stroke-width="2" marker-end="url(#arrRed)"/>',
        '  <line x1="622" y1="246" x2="622" y2="226" stroke="#2563eb" stroke-width="2" marker-end="url(#arrBlue)"/>',
    ])

    # j = 2
    add_node_row(247.0, 2, "z2 = 4.891 m", "Ao,j = 4.844 m²", "Ai,j = 4.088 m²", show_g_label=False)

    # 중간 생략 블록 j = 3 ~ 78
    lines.extend([
        '  <line x1="255" y1="295" x2="255" y2="318" stroke="#dc2626" stroke-width="2" marker-end="url(#arrRed)"/>',
        '  <line x1="622" y1="320" x2="622" y2="298" stroke="#2563eb" stroke-width="2" marker-end="url(#arrBlue)"/>',
        '  <rect x="190" y="322" width="497" height="54" rx="6" fill="#ecfdf5" stroke="#059669" stroke-width="1.3" stroke-dasharray="6,4"/>',
        '  <text x="438" y="344" text-anchor="middle" font-size="12" font-weight="bold" fill="#065f46">중간 반복 노드: j = 3, 4, ..., 78 (총 80층 균일 분할, Δz = 0.03209 m)</text>',
        '  <text x="438" y="363" text-anchor="middle" font-size="11" fill="#374151">1차측 A1 = 0.6354 m², Dh1 = 16.29 mm  |  2차측 A2 = 0.4267 m², Dh2 = 13.40 mm</text>',
        '  <line x1="255" y1="376" x2="255" y2="396" stroke="#dc2626" stroke-width="2" marker-end="url(#arrRed)"/>',
        '  <line x1="622" y1="398" x2="622" y2="379" stroke="#2563eb" stroke-width="2" marker-end="url(#arrBlue)"/>',
    ])

    # j = 79
    add_node_row(399.0, 79, "z79 = 2.420 m", "반벽 전도 포함", "1차 상류 차분", show_g_label=False)

    # 화살표 79 <-> 80
    lines.extend([
        '  <line x1="255" y1="447" x2="255" y2="465" stroke="#dc2626" stroke-width="2" marker-end="url(#arrRed)"/>',
        '  <line x1="622" y1="467" x2="622" y2="450" stroke="#2563eb" stroke-width="2" marker-end="url(#arrBlue)"/>',
    ])

    # j = 80 (최하단)
    add_node_row(468.0, 80, "z80 = 2.388 m", "rm = 7.294 mm", "저온단 유입", show_g_label=True)

    # 1차측 저온풀 배출 화살표
    lines.extend([
        '  <line x1="190" y1="492" x2="120" y2="492" stroke="#0284c7" stroke-width="2.5" marker-end="url(#arrBlue)"/>',
        '  <text x="112" y="462" font-size="11" font-weight="bold" fill="#0369a1">하단 옆창 배출</text>',
        '  <text x="112" y="532" font-size="10" fill="#075985">저온풀로 T1_out = T1,80</text>',
    ])

    # 하부 2차측 입구 플레넘
    lines.extend([
        '  <line x1="622" y1="560" x2="622" y2="520" stroke="#2563eb" stroke-width="2.2" marker-end="url(#arrBlue)"/>',
        '  <rect x="530" y="560" width="185" height="42" rx="6" fill="#dbeafe" stroke="#2563eb" stroke-width="1.5" stroke-dasharray="5,3"/>',
        '  <text x="622" y="578" text-anchor="middle" font-size="12" font-weight="bold" fill="#1e40af">하부 입구 플레넘 CV-pl,in</text>',
        '  <text x="622" y="594" text-anchor="middle" font-size="10" fill="#1e3a8a">V = 0.774 m³ (중앙관 하강 후 180° 유턴)</text>',
        '  <line x1="795" y1="581" x2="719" y2="581" stroke="#2563eb" stroke-width="2.5" marker-end="url(#arrBlue)"/>',
        '  <text x="800" y="577" font-size="11" font-weight="bold" fill="#1e40af">2차측 입구 (CSV)</text>',
        '  <text x="800" y="592" font-size="10" fill="#1e3a8a">T2_BC(t), mdot2(t)</text>',
        # 하단 요약 문구
        '  <text x="440" y="636" text-anchor="middle" font-size="11.5" font-weight="bold" fill="#1f2937">상태변수 총 개수: 기본 3N = 240개 (T1,j, Tw,j, T2,j, j = 1~80) + 플레넘 옵션 활성 시 2개 추가 = 242개</text>',
        "</svg>",
    ]
    )

    with open(out_svg, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"80노드 노달라이제이션 SVG 저장 완료: {out_svg}")


if __name__ == "__main__":
    main()
