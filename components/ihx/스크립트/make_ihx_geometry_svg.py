"""EBR-II IHX 상세 구조도(수직 단면 + 수평 단면 + 튜브 확대도) SVG 생성 스크립트.

사양서(ANL-ARC-226 Rev.1, 5.2.7절 p.124~128, 표 5.2.7.1, 그림 5.2.7.3)의 실제 치수 비례를 반영하여
왜 전체 튜브 길이(full = 3.137 m)와 실제 열교환 길이(active = 2.567 m)가 다른지,
그리고 1차측(쉘측)과 2차측(중앙관 + 3,026개 튜브 내부)이 어떻게 흐르는지 한눈에 보여준다.
"""

from __future__ import annotations

import math
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main() -> None:
    out_svg = os.path.join(ROOT, "도면", "ihx_geometry_structure.svg")
    w, h = 920, 540

    # 좌측 패널: 수직 단면도 (z = 1.40 ~ 6.35 m)
    cx = 265.0
    py_top, py_bot = 68.0, 500.0
    z_min, z_max = 1.40, 6.35

    def sy(z_m: float) -> float:
        return py_bot - (z_m - z_min) / (z_max - z_min) * (py_bot - py_top)

    # 반경 스케일 (내경 1.295 m -> 반경 0.6475 m -> 화면 반폭 86 px)
    r_casing = 86.0
    r_center = r_casing * (0.324 / 1.295)  # 21.5 px (실제 비례 25%)

    z_bowl_bot = 1.559
    z_ts_bot_low = 2.232
    z_ts_bot_top = 2.308
    z_out_win = 2.372
    z_in_win = 4.939
    z_ts_top_low = 5.293
    z_ts_top_high = 5.369
    z_dome_top = 5.950
    z_pipe_top = 6.250

    y_ts_top = sy(z_ts_top_high)
    y_ts_top_low = sy(z_ts_top_low)
    y_in = sy(z_in_win)
    y_out = sy(z_out_win)
    y_ts_bot_top = sy(z_ts_bot_top)
    y_ts_bot = sy(z_ts_bot_low)
    y_bowl = sy(z_bowl_bot)
    y_pipe_top = sy(z_pipe_top)

    lines: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" font-family="sans-serif">',
        "<defs>",
        '  <marker id="arrRed" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="6" markerHeight="6" orient="auto">',
        '    <path d="M 0 1 L 10 5 L 0 9 z" fill="#dc2626"/>',
        "  </marker>",
        '  <marker id="arrBlue" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="6" markerHeight="6" orient="auto">',
        '    <path d="M 0 1 L 10 5 L 0 9 z" fill="#2563eb"/>',
        "  </marker>",
        '  <marker id="arrSky" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="6" markerHeight="6" orient="auto">',
        '    <path d="M 0 1 L 10 5 L 0 9 z" fill="#0284c7"/>',
        "  </marker>",
        '  <marker id="arrOrange" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="6" markerHeight="6" orient="auto">',
        '    <path d="M 0 1 L 10 5 L 0 9 z" fill="#d97706"/>',
        "  </marker>",
        "</defs>",
        f'<rect width="{w}" height="{h}" fill="#ffffff"/>',
        '<text x="460" y="28" text-anchor="middle" font-size="17" font-weight="bold" fill="#111827">EBR-II 중간열교환기(IHX) 내부 구조 및 실제 열교환 구간 (ANL-ARC-226 5.2.7절 기준)</text>',
        '<text x="460" y="47" text-anchor="middle" font-size="11.5" fill="#4b5563">좌측: 수직 절개 단면도 (왜 3.137 m 중 2.567 m만 열교환에 쓰이는가?)  |  우측: 위에서 본 수평 단면 및 삼각 배열 튜브 확대도</text>',
        # 구분선
        '<line x1="555" y1="62" x2="555" y2="520" stroke="#e5e7eb" stroke-width="1.5"/>',
        '<text x="275" y="68" text-anchor="middle" font-size="13" font-weight="bold" fill="#1f2937">[1] 수직 절개 단면도 (높이 z: 노심 하단 기준)</text>',
    ]

    # 저온풀 수조 배경 (IHX가 잠겨 있는 공간)
    y_pool = sy(5.65)
    lines.extend([
        f'<rect x="18" y="{y_pool:.1f}" width="522" height="{py_bot - y_pool + 16:.1f}" rx="6" fill="#eff6ff" stroke="#bfdbfe" stroke-width="1"/>',
        f'<text x="28" y="{py_bot + 8:.1f}" font-size="10.5" font-weight="bold" fill="#1d4ed8">1차계통 저온풀 (Cold Pool, 약 351 °C 액체 나트륨 수조 속에 IHX가 잠겨 있음)</text>',
    ])

    # 상부 정체 구간 (4.939 ~ 5.369 m) 및 하부 관판 위 틈새 (2.232 ~ 2.372 m) 노란 음영
    lines.extend([
        f'<rect x="{cx - r_casing:.1f}" y="{y_ts_top:.1f}" width="{2 * r_casing:.1f}" height="{y_in - y_ts_top:.1f}" fill="#fef3c7"/>',
        f'<rect x="{cx - r_casing:.1f}" y="{y_out:.1f}" width="{2 * r_casing:.1f}" height="{y_ts_bot - y_out:.1f}" fill="#fef3c7"/>',
        # 실제 유효 열교환 구간 (2.372 ~ 4.939 m = 2.567 m) 초록 음영
        f'<rect x="{cx - r_casing:.1f}" y="{y_in:.1f}" width="{2 * r_casing:.1f}" height="{y_out - y_in:.1f}" fill="#ecfdf5"/>',
    ])

    # 하부 반구형 플레넘 (2차측 180도 유턴 공간) 및 상부 반구형 플레넘
    r_dome_y_bot = y_bowl - y_ts_bot
    r_dome_y_top = y_ts_top - sy(z_dome_top)
    lines.extend([
        f'<path d="M {cx - r_casing:.1f} {y_ts_bot:.1f} A {r_casing:.1f} {r_dome_y_bot:.1f} 0 0 0 {cx + r_casing:.1f} {y_ts_bot:.1f} Z" fill="#dbeafe" stroke="#334155" stroke-width="2.2"/>',
        f'<path d="M {cx - r_casing:.1f} {y_ts_top:.1f} A {r_casing:.1f} {r_dome_y_top:.1f} 0 0 1 {cx + r_casing:.1f} {y_ts_top:.1f} Z" fill="#ffedd5" stroke="#334155" stroke-width="2.2"/>',
    ])

    # 상부 2차측 출구 노즐 (우측 상단 배출)
    lines.extend([
        f'<rect x="{cx + 26:.1f}" y="{y_pipe_top:.1f}" width="22" height="{sy(z_dome_top - 0.12) - y_pipe_top:.1f}" fill="#fed7aa" stroke="#c2410c" stroke-width="1.8"/>',
    ])

    # 좌측 옆구리 Z-pipe 수평 유입 배관 (z = 4.939 m, 반높이 14 px)
    h_noz = 14.0
    lines.extend([
        f'<rect x="{cx - r_casing - 76:.1f}" y="{y_in - h_noz:.1f}" width="76" height="{2 * h_noz:.1f}" fill="#fee2e2"/>',
        f'<line x1="{cx - r_casing - 76:.1f}" y1="{y_in - h_noz:.1f}" x2="{cx - r_casing:.1f}" y2="{y_in - h_noz:.1f}" stroke="#dc2626" stroke-width="2.2"/>',
        f'<line x1="{cx - r_casing - 76:.1f}" y1="{y_in + h_noz:.1f}" x2="{cx - r_casing:.1f}" y2="{y_in + h_noz:.1f}" stroke="#dc2626" stroke-width="2.2"/>',
    ])

    # 대표 전열 튜브 6가닥 (2.232 ~ 5.369 m 관판 사이 관통)
    for frac in (-0.80, -0.60, -0.40, 0.40, 0.60, 0.80):
        tx = cx + frac * r_casing
        lines.append(
            f'<line x1="{tx:.1f}" y1="{y_ts_top:.1f}" x2="{tx:.1f}" y2="{y_ts_bot:.1f}" stroke="#64748b" stroke-width="2.2" stroke-opacity="0.65"/>'
        )

    # 상부 관판 & 하부 관판 (304SS 두꺼운 원판, 두께 7.62 cm)
    lines.extend([
        f'<rect x="{cx - r_casing:.1f}" y="{y_ts_top:.1f}" width="{r_casing - r_center:.1f}" height="{y_ts_top_low - y_ts_top:.1f}" fill="#475569"/>',
        f'<rect x="{cx + r_center:.1f}" y="{y_ts_top:.1f}" width="{r_casing - r_center:.1f}" height="{y_ts_top_low - y_ts_top:.1f}" fill="#475569"/>',
        f'<rect x="{cx - r_casing:.1f}" y="{y_ts_bot_top:.1f}" width="{r_casing - r_center:.1f}" height="{y_ts_bot - y_ts_bot_top:.1f}" fill="#475569"/>',
        f'<rect x="{cx + r_center:.1f}" y="{y_ts_bot_top:.1f}" width="{r_casing - r_center:.1f}" height="{y_ts_bot - y_ts_bot_top:.1f}" fill="#475569"/>',
    ])

    # 외벽 케이싱 선 (Z-pipe 입구 창과 하단 2.372 m 출구 창은 열려 있음!)
    h_out = 11.0
    lines.extend([
        # 좌벽 (상부관판 ~ Z-pipe 위, Z-pipe 아래 ~ 하단 출구창 위)
        f'<line x1="{cx - r_casing:.1f}" y1="{y_ts_top:.1f}" x2="{cx - r_casing:.1f}" y2="{y_in - h_noz:.1f}" stroke="#1e293b" stroke-width="2.8"/>',
        f'<line x1="{cx - r_casing:.1f}" y1="{y_in + h_noz:.1f}" x2="{cx - r_casing:.1f}" y2="{y_out - h_out:.1f}" stroke="#1e293b" stroke-width="2.8"/>',
        # 우벽 (상부관판 ~ 하단 출구창 위)
        f'<line x1="{cx + r_casing:.1f}" y1="{y_ts_top:.1f}" x2="{cx + r_casing:.1f}" y2="{y_out - h_out:.1f}" stroke="#1e293b" stroke-width="2.8"/>',
    ])

    # 한가운데 2차측 하강 중앙관 (외경 0.324 m, 꼭대기부터 하부 반구 안까지 직하강)
    y_center_end = y_bowl - 16.0
    lines.extend([
        f'<rect x="{cx - r_center:.1f}" y="{y_pipe_top:.1f}" width="{2 * r_center:.1f}" height="{y_center_end - y_pipe_top:.1f}" fill="#93c5fd" stroke="#1d4ed8" stroke-width="2.2"/>',
    ])

    # 유동 경로 화살표 (1차측 빨강/하늘, 2차측 파랑/주황)
    lines.extend([
        # 1차측: Z-pipe 진입 -> 아래로 하강 -> 좌우 하단 출구창으로 배출
        f'<path d="M {cx - r_casing - 70:.1f} {y_in:.1f} L {cx - 44:.1f} {y_in:.1f} L {cx - 44:.1f} {y_out - 2:.1f}" fill="none" stroke="#dc2626" stroke-width="2.6" marker-end="url(#arrRed)"/>',
        f'<path d="M {cx - 44:.1f} {y_out - 2:.1f} L {cx - r_casing - 34:.1f} {y_out + 4:.1f}" fill="none" stroke="#0284c7" stroke-width="2.4" marker-end="url(#arrSky)"/>',
        f'<path d="M {cx + 44:.1f} {y_in + 12:.1f} L {cx + 44:.1f} {y_out - 2:.1f} L {cx + r_casing + 34:.1f} {y_out + 4:.1f}" fill="none" stroke="#0284c7" stroke-width="2.2" stroke-dasharray="5,3" marker-end="url(#arrSky)"/>',
        # 2차측: 중앙관 직하강 -> 하부 반구 180도 유턴 -> 튜브 내부 상승 -> 상부 출구 배출
        f'<line x1="{cx:.1f}" y1="{y_pipe_top + 4:.1f}" x2="{cx:.1f}" y2="{y_bowl - 10:.1f}" stroke="#1d4ed8" stroke-width="2.6" marker-end="url(#arrBlue)"/>',
        f'<path d="M {cx + 4:.1f} {y_bowl - 6:.1f} Q {cx + 52:.1f} {y_bowl + 4:.1f} {cx + 52:.1f} {y_ts_bot - 6:.1f}" fill="none" stroke="#2563eb" stroke-width="2.3" marker-end="url(#arrBlue)"/>',
        f'<line x1="{cx + 52:.1f}" y1="{y_ts_bot - 10:.1f}" x2="{cx + 52:.1f}" y2="{y_ts_top - 8:.1f}" stroke="#d97706" stroke-width="2.4" marker-end="url(#arrOrange)"/>',
        f'<line x1="{cx + 37:.1f}" y1="{sy(z_dome_top - 0.16):.1f}" x2="{cx + 37:.1f}" y2="{y_pipe_top + 2:.1f}" stroke="#d97706" stroke-width="2.4" marker-end="url(#arrOrange)"/>',
    ])

    # 좌측 치수선: 튜브 전체 길이 full = 3.137 m (2.232 ~ 5.369 m)
    x_dim_l = 92.0
    lines.extend([
        f'<line x1="{x_dim_l:.1f}" y1="{y_ts_top:.1f}" x2="{cx - r_casing - 4:.1f}" y2="{y_ts_top:.1f}" stroke="#94a3b8" stroke-width="1" stroke-dasharray="3,3"/>',
        f'<line x1="{x_dim_l:.1f}" y1="{y_ts_bot:.1f}" x2="{cx - r_casing - 4:.1f}" y2="{y_ts_bot:.1f}" stroke="#94a3b8" stroke-width="1" stroke-dasharray="3,3"/>',
        f'<line x1="{x_dim_l + 6:.1f}" y1="{y_ts_top:.1f}" x2="{x_dim_l + 6:.1f}" y2="{y_ts_bot:.1f}" stroke="#475569" stroke-width="1.6"/>',
        f'<line x1="{x_dim_l:.1f}" y1="{y_ts_top:.1f}" x2="{x_dim_l + 12:.1f}" y2="{y_ts_top:.1f}" stroke="#475569" stroke-width="1.6"/>',
        f'<line x1="{x_dim_l:.1f}" y1="{y_ts_bot:.1f}" x2="{x_dim_l + 12:.1f}" y2="{y_ts_bot:.1f}" stroke="#475569" stroke-width="1.6"/>',
        f'<text x="{x_dim_l - 4:.1f}" y="{0.5 * (y_ts_top + y_ts_bot) - 18:.1f}" text-anchor="end" font-size="10.5" font-weight="bold" fill="#334155">튜브 전체 길이</text>',
        f'<text x="{x_dim_l - 4:.1f}" y="{0.5 * (y_ts_top + y_ts_bot) - 4:.1f}" text-anchor="end" font-size="11" font-weight="bold" fill="#1e293b">(full = 3.137 m)</text>',
        f'<text x="{x_dim_l - 4:.1f}" y="{y_ts_top + 4:.1f}" text-anchor="end" font-size="9.5" fill="#475569">상부 관판 5.369 m</text>',
        f'<text x="{x_dim_l - 4:.1f}" y="{y_ts_bot + 4:.1f}" text-anchor="end" font-size="9.5" fill="#475569">하부 관판 2.232 m</text>',
        # Z-pipe 및 좌측 하단 출구 라벨
        f'<text x="{cx - r_casing - 6:.1f}" y="{y_in - 18:.1f}" text-anchor="end" font-size="10.5" font-weight="bold" fill="#b91c1c">Z-pipe 1차 입구 창 (4.939 m)</text>',
        f'<text x="{cx - r_casing - 6:.1f}" y="{y_in + 26:.1f}" text-anchor="end" font-size="9.5" fill="#991b1b">뜨거운 1차 나트륨 유입 (~450 °C)</text>',
        f'<text x="{cx - r_casing - 10:.1f}" y="{y_out + 20:.1f}" text-anchor="end" font-size="10" font-weight="bold" fill="#0369a1">1차 출구 창 (2.372 m)</text>',
    ])

    # 우측 치수선: 실제 유효 열교환 길이 active = 2.567 m (2.372 ~ 4.939 m) + 정체구간 설명
    x_dim_r = cx + r_casing + 18.0
    lines.extend([
        f'<line x1="{cx + r_casing + 2:.1f}" y1="{y_in:.1f}" x2="{x_dim_r + 12:.1f}" y2="{y_in:.1f}" stroke="#059669" stroke-width="1.2" stroke-dasharray="3,3"/>',
        f'<line x1="{cx + r_casing + 2:.1f}" y1="{y_out:.1f}" x2="{x_dim_r + 12:.1f}" y2="{y_out:.1f}" stroke="#059669" stroke-width="1.2" stroke-dasharray="3,3"/>',
        f'<line x1="{x_dim_r + 6:.1f}" y1="{y_in:.1f}" x2="{x_dim_r + 6:.1f}" y2="{y_out:.1f}" stroke="#059669" stroke-width="2.0"/>',
        f'<line x1="{x_dim_r:.1f}" y1="{y_in:.1f}" x2="{x_dim_r + 12:.1f}" y2="{y_in:.1f}" stroke="#059669" stroke-width="2.0"/>',
        f'<line x1="{x_dim_r:.1f}" y1="{y_out:.1f}" x2="{x_dim_r + 12:.1f}" y2="{y_out:.1f}" stroke="#059669" stroke-width="2.0"/>',
        # 우측 설명 텍스트들
        f'<text x="{cx - 4:.1f}" y="{y_pipe_top - 5:.1f}" text-anchor="end" font-size="10" font-weight="bold" fill="#1d4ed8">2차 입구 (301 °C 직하강)</text>',
        f'<text x="{cx + 54:.1f}" y="{y_pipe_top + 10:.1f}" font-size="10" font-weight="bold" fill="#c2410c">2차 출구 (~445 °C)</text>',
        f'<text x="{x_dim_r + 16:.1f}" y="{0.5 * (y_ts_top + y_in) - 2:.1f}" font-size="10" font-weight="bold" fill="#b45309">상부 정체 구간 (0.43 m)</text>',
        f'<text x="{x_dim_r + 16:.1f}" y="{0.5 * (y_ts_top + y_in) + 11:.1f}" font-size="9.5" fill="#92400e">위쪽이 막혀 1차 유동 없음</text>',
        f'<text x="{x_dim_r + 16:.1f}" y="{0.5 * (y_in + y_out) - 14:.1f}" font-size="11" font-weight="bold" fill="#047857">실제 열교환 길이 (active)</text>',
        f'<text x="{x_dim_r + 16:.1f}" y="{0.5 * (y_in + y_out) + 1:.1f}" font-size="11.5" font-weight="bold" fill="#065f46">= 2.567 m (기본 80층 분할)</text>',
        f'<text x="{x_dim_r + 16:.1f}" y="{0.5 * (y_in + y_out) + 16:.1f}" font-size="9.5" fill="#374151">1차(하강)와 2차(상승)가 스치는 구간</text>',
        f'<text x="{x_dim_r + 16:.1f}" y="{y_out + 4:.1f}" font-size="10" font-weight="bold" fill="#0369a1">하단 옆창 -> 저온풀 배출</text>',
        f'<text x="{x_dim_r + 4:.1f}" y="{y_bowl - 12:.1f}" font-size="10" font-weight="bold" fill="#1d4ed8">하부 반구 플레넘 (180도 유턴)</text>',
        f'<text x="{x_dim_r + 4:.1f}" y="{y_bowl + 1:.1f}" font-size="9.5" fill="#374151">중앙관 -> 3,026개 튜브 안으로 분배</text>',
    ])

    # =========================================================================
    # 우측 상단 패널: 위에서 가로로 자른 수평 단면도 (실제 지름 비례)
    # =========================================================================
    tx_c, ty_c = 738.0, 192.0
    r_top_casing = 92.0
    r_top_center = r_top_casing * (0.324 / 1.295)  # 23.0 px

    lines.extend([
        '<text x="738" y="68" text-anchor="middle" font-size="13" font-weight="bold" fill="#1f2937">[2] 위에서 본 수평 단면 (내경 1.295 m 비례)</text>',
        f'<circle cx="{tx_c:.1f}" cy="{ty_c:.1f}" r="{r_top_casing + 12:.1f}" fill="#eff6ff"/>',
        f'<circle cx="{tx_c:.1f}" cy="{ty_c:.1f}" r="{r_top_casing:.1f}" fill="#fee2e2" stroke="#1e293b" stroke-width="3"/>',
    ])

    # 도넛 영역 안 대표 삼각 배열 튜브 묘사
    pitch_px = 9.2
    row_h = pitch_px * math.sin(math.pi / 3.0)
    for row in range(-11, 12):
        yy = row * row_h
        x_off = 0.5 * pitch_px if (row % 2 != 0) else 0.0
        for col in range(-11, 12):
            xx = col * pitch_px + x_off
            dist = math.hypot(xx, yy)
            if r_top_center + 5.5 < dist < r_top_casing - 5.5:
                lines.append(
                    f'<circle cx="{tx_c + xx:.1f}" cy="{ty_c + yy:.1f}" r="2.7" fill="#3b82f6" stroke="#475569" stroke-width="0.6"/>'
                )

    lines.extend([
        f'<circle cx="{tx_c:.1f}" cy="{ty_c:.1f}" r="{r_top_center:.1f}" fill="#2563eb" stroke="#1e293b" stroke-width="2.2"/>',
        f'<text x="{tx_c:.1f}" y="{ty_c - 2:.1f}" text-anchor="middle" font-size="8.5" font-weight="bold" fill="#ffffff">중앙관</text>',
        f'<text x="{tx_c:.1f}" y="{ty_c + 8:.1f}" text-anchor="middle" font-size="8" fill="#dbeafe">0.324 m</text>',
        f'<text x="{tx_c:.1f}" y="{ty_c + r_top_casing + 24:.1f}" text-anchor="middle" font-size="10" fill="#374151">도넛 공간(환형부)에 3,026개 튜브가 빽빽하게 배치됨</text>',
    ])

    # =========================================================================
    # 우측 하단 패널: 삼각 배열 튜브 7개 확대도 (P/D = 1.30, 벽 두께 1.24 mm)
    # =========================================================================
    zx, zy = 738.0, 412.0
    zr = 74.0
    lines.extend([
        '<text x="738" y="324" text-anchor="middle" font-size="13" font-weight="bold" fill="#1f2937">[3] 튜브 다발 확대도 (삼각 배열, P/D = 1.30)</text>',
        f'<circle cx="{zx:.1f}" cy="{zy:.1f}" r="{zr:.1f}" fill="#fee2e2" stroke="#94a3b8" stroke-width="1.5"/>',
    ])

    p_zoom = 38.0
    r_to = (p_zoom / 1.30) * 0.5         # 외경 반지름 14.6 px
    r_ti = r_to * (13.40 / 15.88)        # 내경 반지름 12.3 px
    centers = [(0.0, 0.0)] + [
        (p_zoom * math.cos(k * math.pi / 3.0), p_zoom * math.sin(k * math.pi / 3.0))
        for k in range(6)
    ]
    for dx, dy in centers:
        lines.append(f'<circle cx="{zx + dx:.1f}" cy="{zy + dy:.1f}" r="{r_to:.1f}" fill="#64748b"/>')
        lines.append(f'<circle cx="{zx + dx:.1f}" cy="{zy + dy:.1f}" r="{r_ti:.1f}" fill="#3b82f6"/>')

    # 피치 표시선
    lines.extend([
        f'<line x1="{zx:.1f}" y1="{zy:.1f}" x2="{zx + p_zoom:.1f}" y2="{zy:.1f}" stroke="#111827" stroke-width="1.4"/>',
        f'<circle cx="{zx:.1f}" cy="{zy:.1f}" r="2" fill="#111827"/>',
        f'<circle cx="{zx + p_zoom:.1f}" cy="{zy:.1f}" r="2" fill="#111827"/>',
        f'<text x="{zx:.1f}" y="{zy + zr + 16:.1f}" text-anchor="middle" font-size="10" fill="#1f2937">파랑(튜브 안, 내경 13.40 mm): 2차측 상승  |  빨강(바깥 틈새): 1차측 하강</text>',
        f'<text x="{zx:.1f}" y="{zy + zr + 30:.1f}" text-anchor="middle" font-size="10" fill="#4b5563">회색 테두리: 304SS 튜브 벽 (두께 1.24 mm, 피치 P = 20.64 mm)</text>',
        "</svg>",
    ])

    with open(out_svg, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"구조도 SVG 생성 완료: {out_svg}")


if __name__ == "__main__":
    main()
