"""SHRT-45R 계통 계산을 실측과 비교한다 (출력은 실측 총출력 경계조건, ANL/NSE-22/11과 같은 방식).

실측 (ANL/NSE-22/11, 2022 그림에서 벡터로 뽑음, 실측/README.md):
  - 펌프 #2 고압 + 저압 배관 유량 (그림 5.18, 5.19)
  - Z-pipe 입구 온도 (그림 5.20). 70~200 s는 기록이 없다.
같은 그림의 ANL SAS4A/SASSYS-1 계산값도 함께 그린다 (코드 대 코드 비교).

민감도 (노심 팀원 모델이 오기 전 원인 가르기용, 이 스크립트 안에서만 쓰는 임시 노심):
  - 상부 플레넘 한 구역 (ANL처럼 2.67 m3 완전 혼합)
  - 노심 덩어리 열용량 C: C dTs/dt = P - m cp (Ts - Tin), 노심 출구 = Ts

실행: python 결과/스크립트/shrt45r_validation.py   (저장소 최상위에서)
결과: 결과/shrt45r_비교.csv, 결과/도면/shrt45r_power.svg, shrt45r_pump2.svg, shrt45r_zpipe_inlet.svg
"""
import bisect
import csv
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

import system as S  # noqa: E402
from components.common import cp_na  # noqa: E402
from components.core.core import Core  # noqa: E402

OUT = os.path.join(ROOT, "결과")
FIG = os.path.join(OUT, "도면")
HOT, ANL, MEAS, ACC, SUB, LINE, WARN = "#dc2626", "#7c3aed", "#111827", "#1e3a5f", "#4b5563", "#e5e7eb", "#d97706"
FONT = 'font-family="Malgun Gothic, Apple SD Gothic Neo, sans-serif"'
GAP = (70.0, 200.0)   # Z-pipe 입구 실측이 없는 구간 [s]


class LumpedCore(Core):
    """민감도용: 노심 전체를 열용량 C 하나로 (후방 오일러)."""
    C_J_K = 0.0

    def init_steady(self, T_in_K, mdot_kg_s, t_s=0.0):
        self.Ts = super().init_steady(T_in_K, mdot_kg_s, t_s)
        return self.Ts

    def step(self, dt_s, T_in_K, mdot_kg_s, t_s):
        P = self.power_W(t_s)
        self.last_P_W = P
        a = mdot_kg_s * cp_na(0.5 * (T_in_K + self.Ts))
        self.Ts = (self.C_J_K * self.Ts / dt_s + P + a * T_in_K) / (self.C_J_K / dt_s + a)
        self.T_in, self.T_out = T_in_K, self.Ts
        return self.Ts


def run(C_J_K=0.0, upper="two_zone"):
    S.Core = LumpedCore
    LumpedCore.C_J_K = C_J_K
    s = S.PrimarySystem("SHRT45R", upper_mode=upper)
    s.init_steady()
    keys = ("T_zpipe_in_K", "T_core_out_K", "T_pool_K", "P_core_W")
    rows = [dict(t=0.0, w2=s.flow.w[2], **{k: s.state[k] for k in keys})]
    t = 0.0
    while t < 900 - 1e-9:
        dt = 0.1 if t < 100 - 1e-9 else 0.5
        t = round(min(t + dt, 900.0), 6)
        s.step(dt, t)
        rows.append(dict(t=t, w2=s.state["w2_kg_s"], **{k: s.state[k] for k in keys}))
    S.Core = Core
    return rows


def load(name):
    with open(os.path.join(ROOT, "실측", name), encoding="utf-8") as f:
        r = list(csv.DictReader(f))
    return {k: [float(x[k]) for x in r] for k in r[0]}


def at(ts, vs, t):
    i = bisect.bisect_left(ts, t)
    if i <= 0:
        return vs[0]
    if i >= len(ts):
        return vs[-1]
    a = (t - ts[i - 1]) / (ts[i] - ts[i - 1])
    return vs[i - 1] + a * (vs[i] - vs[i - 1])


def rmse(e):
    e = [x for x in e if not math.isnan(x)]
    return math.sqrt(sum(x * x for x in e) / len(e)) if e else math.nan


def metrics(rows, W, Z):
    ts = [r["t"] for r in rows]
    f = lambda k, t: at(ts, [r[k] for r in rows], t)  # noqa: E731
    ew = [(t, f("w2", t) - v) for t, v in zip(W["time_s"], W["w2_total_kg_s"])]
    ez = [(t, f("T_zpipe_in_K", t) - v) for t, v in zip(Z["time_s"], Z["T_zpipe_inlet_meas_K"])]
    pk = max(rows, key=lambda r: r["T_zpipe_in_K"])
    return {
        "RMSE_w2_60_900_kg_s": rmse([e for t, e in ew if 60 <= t <= 900]),
        "RMSE_w2_300_900_kg_s": rmse([e for t, e in ew if 300 <= t <= 900]),
        "RMSE_Tz_0_70_K": rmse([e for t, e in ez if t <= GAP[0]]),
        "RMSE_Tz_200_900_K": rmse([e for t, e in ez if t >= GAP[1]]),
        "RMSE_Tz_all_K": rmse([e for _, e in ez]),
        "Tz_0s_minus_meas_K": ez[0][1],
        "Tz_60s_K": f("T_zpipe_in_K", 60.0),
        "Tz_peak_K": pk["T_zpipe_in_K"], "Tz_peak_time_s": pk["t"],
        "T_core_out_max_C": max(r["T_core_out_K"] for r in rows) - 273.15,
        "T_pool_0_C": rows[0]["T_pool_K"] - 273.15,
        "w2_100s_kg_s": f("w2", 100.0), "w2_600s_kg_s": f("w2", 600.0), "w2_900s_kg_s": f("w2", 900.0),
    }


# ---- 그림 ------------------------------------------------------------------------------------
def save(name, w, h, body):
    os.makedirs(FIG, exist_ok=True)
    with open(os.path.join(FIG, name), "w", encoding="utf-8") as f:
        f.write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" {FONT}>'
                f'<style>text{{paint-order:stroke;stroke:#fff;stroke-width:3px;stroke-linejoin:round}}</style>'
                f'<rect width="{w}" height="{h}" fill="#fff"/>{body}</svg>')
    print("저장:", os.path.relpath(os.path.join(FIG, name), ROOT))


class Panel:
    def __init__(self, out, l, r, t, b, x0, x1, y0, y1):
        self.o, self.l, self.r, self.t, self.b = out, l, r, t, b
        self.fx = lambda x: l + (x - x0) / (x1 - x0) * (r - l)
        self.fy = lambda y: b - (y - y0) / (y1 - y0) * (b - t)
        self.x0, self.x1, self.y0, self.y1 = x0, x1, y0, y1

    def frame(self, xs, ys, xlab, ylab, title, yfmt=lambda v: f"{v:g}"):
        o = self.o
        for y in ys:
            o.append(f'<line x1="{self.l}" x2="{self.r}" y1="{self.fy(y):.1f}" y2="{self.fy(y):.1f}" stroke="{LINE}"/>'
                     f'<text x="{self.l-6}" y="{self.fy(y)+4:.1f}" text-anchor="end" font-size="12" fill="{SUB}">{yfmt(y)}</text>')
        for x in xs:
            o.append(f'<text x="{self.fx(x):.1f}" y="{self.b+17}" text-anchor="middle" font-size="12" fill="{SUB}">{x:g}</text>')
        o.append(f'<line x1="{self.l}" x2="{self.r}" y1="{self.b}" y2="{self.b}" stroke="#9ca3af"/>'
                 f'<text x="{(self.l+self.r)/2}" y="{self.b+36}" text-anchor="middle" font-size="12" fill="{SUB}">{xlab}</text>'
                 f'<text x="{self.l}" y="{self.t-22}" font-size="13" font-weight="bold" fill="{ACC}">{title}</text>'
                 f'<text x="{self.l}" y="{self.t-7}" font-size="11" fill="{SUB}">{ylab}</text>')

    def line(self, xs, ys, color, width=2.0, dash=None, gap=None):
        segs, cur, xp = [], [], None
        for x, y in zip(xs, ys):
            jump = gap is not None and xp is not None and x - xp > gap   # 기록이 빈 구간은 잇지 않는다
            if jump or math.isnan(y) or not (self.x0 <= x <= self.x1) or not (self.y0 <= y <= self.y1):
                if cur:
                    segs.append(cur)
                cur = []
                if not jump and (math.isnan(y) or not (self.x0 <= x <= self.x1) or not (self.y0 <= y <= self.y1)):
                    xp = x
                    continue
            xp = x
            cur.append(f"{self.fx(x):.1f},{self.fy(y):.1f}")
        if cur:
            segs.append(cur)
        d = f' stroke-dasharray="{dash}"' if dash else ""
        for sgm in segs:
            if len(sgm) > 1:
                self.o.append(f'<polyline points="{" ".join(sgm)}" fill="none" stroke="{color}" stroke-width="{width}"{d}/>')

    def shade(self, x0, x1, label):
        self.o.append(f'<rect x="{self.fx(x0):.1f}" y="{self.t}" width="{self.fx(x1)-self.fx(x0):.1f}" '
                      f'height="{self.b-self.t}" fill="#f3f4f6"/>'
                      f'<text x="{(self.fx(x0)+self.fx(x1))/2:.1f}" y="{self.t+16}" text-anchor="middle" font-size="11" '
                      f'fill="{SUB}">{label}</text>')


def legend(o, x, y, items):
    for i, (lab, col, dash) in enumerate(items):
        yy = y + 18 * i
        d = f' stroke-dasharray="{dash}"' if dash else ""
        o.append(f'<line x1="{x}" x2="{x+26}" y1="{yy}" y2="{yy}" stroke="{col}" stroke-width="2.2"{d}/>'
                 f'<text x="{x+32}" y="{yy+4}" font-size="12" fill="{SUB}">{lab}</text>')


def fig_power(base, P):
    o = []
    p = Panel(o, 70, 640, 60, 330, 0, 900, 0, 60)
    p.frame(range(0, 901, 100), range(0, 61, 10), "시간 [s]", "출력 [MW]", "SHRT-45R 출력 경계조건 (실측 총출력)")
    p.line(P["time_s"], P["P_total_meas_MW"], MEAS, 1.6, "5 3")
    p.line([r["t"] for r in base], [r["P_core_W"] / 1e6 for r in base], HOT, 2.0)
    q = Panel(o, 730, 1010, 60, 330, 0, 900, 0, 8)
    q.frame(range(0, 901, 300), range(0, 9, 2), "시간 [s]", "출력 [MW], 확대", "60 s 이후 확대")
    q.line(P["time_s"], P["P_total_meas_MW"], MEAS, 1.6, "5 3")
    q.line([r["t"] for r in base], [r["P_core_W"] / 1e6 for r in base], HOT, 2.0)
    legend(o, 380, 100, [("실측 총출력 (ANL 그림 5.10)", MEAS, "5 3"), ("우리 계산에 넣은 값 (t = 0을 60.0 MW로)", HOT, None)])
    save("shrt45r_power.svg", 1040, 380, "".join(o))


def fig_pump(cases, W):
    o = []
    base = cases[0][1]
    p = Panel(o, 70, 400, 60, 330, 0, 120, 0, 250)
    p.frame(range(0, 121, 20), range(0, 251, 50), "시간 [s]", "유량 [kg/s]", "펌프 #2 유량, 처음 2분")
    p.line(W["time_s"], W["w2_total_kg_s"], MEAS, 1.6, "5 3")
    p.line([r["t"] for r in base], [r["w2"] for r in base], HOT)
    q = Panel(o, 480, 1010, 60, 330, 60, 900, 0, 30)
    q.frame(range(100, 901, 100), range(0, 31, 5), "시간 [s]", "유량 [kg/s], 확대", "60 s 이후 (자연순환 + 보조 EM 펌프)")
    q.line(W["time_s"], W["w2_total_kg_s"], MEAS, 1.6, "5 3")
    q.line(W["time_s"], [a + b for a, b in zip(W["w2_HP_pred_kg_s"], W["w2_LP_pred_kg_s"])], ANL, 1.6, "2 3")
    q.line([r["t"] for r in base], [r["w2"] for r in base], HOT)
    o.append(f'<line x1="{q.fx(640):.1f}" x2="{q.fx(640):.1f}" y1="{q.fy(22):.1f}" y2="{q.fy(17):.1f}" stroke="{WARN}" '
             f'stroke-width="1.5"/><text x="{q.fx(640):.1f}" y="{q.fy(23):.1f}" text-anchor="middle" font-size="11" '
             f'fill="{WARN}">EM 펌프 전류 6.0→9.4 kA (623~672 s)</text>')
    legend(o, 700, 250, [("실측 (ANL 그림 5.18, 5.19)", MEAS, "5 3"), ("우리 계산", HOT, None),
                         ("ANL 계산 (실측 출력 경계조건)", ANL, "2 3")])
    save("shrt45r_pump2.svg", 1040, 380, "".join(o))


def fig_zpipe(cases, Z):
    o = []
    p = Panel(o, 70, 1010, 60, 380, 0, 900, 675, 900)
    p.frame(range(0, 901, 100), range(675, 901, 25), "시간 [s]", "온도 [K]", "SHRT-45R Z-pipe 입구 온도")
    p.shade(*GAP, "실측 기록 없음")
    p.line(Z["time_s"], Z["T_zpipe_inlet_pred_K"], ANL, 1.8, "2 3")
    styles = [(HOT, None, 2.2), (WARN, "6 3", 1.8), ("#0891b2", "6 3", 1.8)]
    for (lab, rows), (col, dash, wd) in zip(cases, styles):
        p.line([r["t"] for r in rows], [r["T_zpipe_in_K"] for r in rows], col, wd, dash)
    p.line(Z["time_s"], Z["T_zpipe_inlet_meas_K"], MEAS, 1.8, "5 3", gap=30.0)
    legend(o, 640, 110, [("실측 (ANL 그림 5.20)", MEAS, "5 3"), ("ANL 계산 (노심 열용량 포함)", ANL, "2 3")]
           + [(lab, col, dash) for (lab, _), (col, dash, _) in zip(cases, styles)])
    save("shrt45r_zpipe_inlet.svg", 1040, 430, "".join(o))


def main():
    W, Z, P = load("SHRT45R_pump2_HP_LP_ANL22.csv"), load("SHRT45R_zpipe_inlet_ANL22.csv"), load("SHRT45R_power_ANL22.csv")
    plan = [("기준 (노심 열용량 없음, 상부 2구역)", 0.0, "two_zone"),
            ("민감도: 노심 열용량 2 MJ/K", 2e6, "two_zone"),
            ("민감도: 노심 열용량 4 MJ/K", 4e6, "two_zone"),
            ("민감도: 상부 플레넘 한 구역", 0.0, "one_zone"),
            ("민감도: 노심 열용량 1 MJ/K", 1e6, "two_zone")]
    cases, table = [], []
    for lab, C, up in plan:
        rows = run(C, up)
        m = metrics(rows, W, Z)
        cases.append((lab, rows))
        table.append({"case": lab, **{k: round(v, 3) for k, v in m.items()}})
        print(f"{lab:32s} w2 RMSE {m['RMSE_w2_60_900_kg_s']:.2f} kg/s, Tz RMSE 0~70 s {m['RMSE_Tz_0_70_K']:.1f} K, "
              f"200~900 s {m['RMSE_Tz_200_900_K']:.1f} K, 정점 {m['Tz_peak_K']:.1f} K @ {m['Tz_peak_time_s']:.0f} s", flush=True)
    # ANL 계산값의 같은 지표 (같은 실측과)
    zp = [(t, v) for t, v in zip(Z["time_s"], Z["T_zpipe_inlet_pred_K"]) if not math.isnan(v)]
    ez = [at([a for a, _ in zp], [b for _, b in zp], t) - v for t, v in zip(Z["time_s"], Z["T_zpipe_inlet_meas_K"])]
    wp = [(t, a + b) for t, a, b in zip(W["time_s"], W["w2_HP_pred_kg_s"], W["w2_LP_pred_kg_s"]) if not math.isnan(a + b)]
    ew = [(t, at([a for a, _ in wp], [b for _, b in wp], t) - v) for t, v in zip(W["time_s"], W["w2_total_kg_s"])]
    table.append({"case": "ANL/NSE-22/11 SAS4A/SASSYS-1 (그림에서 뽑은 계산선)",
                  "RMSE_w2_60_900_kg_s": round(rmse([e for t, e in ew if 60 <= t <= 900]), 3),
                  "RMSE_w2_300_900_kg_s": round(rmse([e for t, e in ew if 300 <= t <= 900]), 3),
                  "RMSE_Tz_0_70_K": round(rmse([e for t, e in zip(Z["time_s"], ez) if t <= GAP[0]]), 3),
                  "RMSE_Tz_200_900_K": round(rmse([e for t, e in zip(Z["time_s"], ez) if t >= GAP[1]]), 3),
                  "RMSE_Tz_all_K": round(rmse(ez), 3),
                  "Tz_peak_K": round(max(v for _, v in zp), 2),
                  "Tz_peak_time_s": max(zp, key=lambda x: x[1])[0]})
    print(table[-1])
    with open(os.path.join(OUT, "shrt45r_비교.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(table[0]))
        w.writeheader()
        w.writerows(table)
    print("저장: 결과/shrt45r_비교.csv")
    fig_power(cases[0][1], P)
    fig_pump(cases, W)
    fig_zpipe(cases[:3], Z)


if __name__ == "__main__":
    main()
