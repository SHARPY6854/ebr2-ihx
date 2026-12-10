"""Z-pipe 노드표 (발표, 보고서용): 9/18/36칸의 위치, 길이, 높이, 체적, SHRT-17 초기 온도.

실행: python components/zpipe/스크립트/export_nodes.py   (저장소 최상위에서)
결과: components/zpipe/노드표/zpipe_nodes_{09,18,36}.csv
"""
import csv
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, ROOT)

from components.zpipe.zpipe import BEND_DEG, FLOW_AREA_M2, ZPipe  # noqa: E402

T_IN, T_POOL, MDOT = 725.53, 626.67, 452.1   # SHRT-17 t=0 결합 계산값 (상부 플레넘 출구, 저온풀, Z-pipe 유량)

out_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "노드표")
os.makedirs(out_dir, exist_ok=True)
for parts in (1, 2, 4):
    z = ZPipe(parts)
    z.T_ambient_K = T_POOL
    z.init_steady(T_IN, MDOT)
    path = os.path.join(out_dir, f"zpipe_nodes_{z.n:02d}.csv")
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["node", "region", "kind", "s_start_m", "s_end_m", "length_m", "z_start_m", "z_end_m",
                    "incline_deg", "flow_volume_m3", "em_pump", "T_fluid_t0_C", "T_struct_t0_C"])
        for i, (c, Tf, Ts) in enumerate(zip(z.cells, z.Tf, z.Ts), 1):
            dz = c.z1 - c.z0
            w.writerow([i, c.region, "bend" if c.region in BEND_DEG else "straight",
                        f"{c.s0:.4f}", f"{c.s1:.4f}", f"{c.L:.4f}", f"{c.z0:.4f}", f"{c.z1:.4f}",
                        f"{math.degrees(math.asin(max(-1.0, min(1.0, dz / c.L)))):.1f}",
                        f"{FLOW_AREA_M2 * c.L:.5f}", "yes" if c.region == "S4" else "",
                        f"{Tf - 273.15:.3f}", f"{Ts - 273.15:.3f}"])
    print("저장:", path)
