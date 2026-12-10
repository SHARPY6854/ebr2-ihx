"""저온풀 (1차 탱크 나트륨): 완전 혼합 모델(ColdPool)과 높이 방향 층 모델(StratifiedPool).

공통 함수 모양 (system.py가 부른다)
    step(dt, inflows, heat_sources) -> 펌프가 빨아가는 온도 [K]
        inflows: [(mdot, T, z), ...]   저온풀로 들어오는 흐름 (IHX 출구, 누설), z는 들어오는 높이
        heat_sources: [(Q_W, z), ...]   흐름이 아닌 열 (Z-pipe 벽을 통해 빠진 열, 칸별 높이)
    T          펌프 흡입 온도 (흡입구 3.694 m 높이의 온도)
    T_at(z)    높이 z의 저온풀 온도 (Z-pipe 바깥 온도로 쓴다)
    column_excess_head_Pa(z0, z1, T_ref)  z0→z1 기둥의 Σ (rho - rho_ref) g dz (부력 계산용)

1) ColdPool: 340 m3 전체를 한 덩어리로 섞는다 (ANL SAS4A/SASSYS-1 Phase 1/2와 같은 가정).
       M cp dT/dt = Σ mdot_i cp (T_i - T) + Σ Q

2) StratifiedPool: 탱크를 높이 방향으로 N층으로 나눈다 (Phase 2 참가자의 "3-level 1-D" 같은 계열).
   - 층 단면적 = 탱크 단면 − 원자로 용기/차폐체(반지름 1.797 m, −1.551 ~ 2.531 m)
                 − IHX 외통(지름 1.346 m, 1.559 m 위) − 펌프 2대(반지름 0.343 m, 3.446 m 위)
   - 들어오는 흐름은 자기 높이에서 시작해, 주변보다 차가우면 가라앉고 뜨거우면 떠올라
     같은 온도의 층에 놓인다 (부력 플룸, 주변 흡입(entrainment)은 무시).
   - 층 사이 세로 흐름은 질량 보존으로 정해지고(펌프 흡입층으로 모인다), 상류 차분으로 열을 옮긴다.
   - 층 사이 혼합: 유효 확산계수 D_eff [m2/s] (제트, 대류 혼합을 한 숫자로). 근거 자료가 없어 민감도로 본다.
   - 위층이 아래층보다 차가우면(불안정) 두 층을 바로 섞는다 (대류 조정).
   - 시간적분: 후방 오일러, 세 대각 행렬.
   - t = 0은 모든 층이 같은 온도라고 둔다 (참가자 대부분의 가정). 상부 열원(Z-pipe 열손실, 뜨거운 누설)이
     흡입구 위층에 쌓이므로 정상운전에서도 위층이 천천히 데워진다 (검산에서 크기를 보인다).

형상 (사양서 5.2.1, 5.2.5, 5.2.7절): 탱크 안지름 7.925 m, 바닥 −2.161 m. 나트륨 총량 약 340 m3(90,000 gal)에서
부품 안 나트륨(약 12 m3, 추정)을 뺀 양으로 자유 표면 높이를 정한다. 펌프 흡입구 3.694 m.
빠진 것: 탱크 벽, 덮개 열손실 (사양서 모델에 없음), 저압 배관과 풀 사이 열교환.
"""

import math
from typing import Iterable, List, Sequence, Tuple

from components.common import cp_na, rho_na

G = 9.80665
POOL_VOLUME_M3 = 340.0
NA_TOTAL_M3 = 340.7           # 90,000 gal (사양서 5.2.1)
NA_IN_COMPONENTS_M3 = 12.0    # 노심, 플레넘, Z-pipe, IHX 쉘, 배관, 펌프 안 나트륨 (추정)
Z_TANK_BOTTOM_M = -2.161
Z_TANK_TOP_M = 5.827
D_TANK_M = 7.925
R_SHIELD_M, Z_SHIELD = 1.797, (-1.551, 2.531)
D_IHX_OUT_M, Z_IHX_BOTTOM_M = 1.3462, 1.559
R_PUMP_M, Z_PUMP_BOTTOM_M = 0.343, 3.446
Z_PUMP_SUCTION_M = 3.694
Z_IHX_OUTLET_M = 2.34         # 하부 관판(2.302 m) 바로 위 고리 출구
# 누설이 저온풀로 들어오는 높이 (사양서 5.3.1절의 위치)
Z_LEAK = {"pump_to_plenum": 3.446, "core_bypass": -0.75, "upper_plenum": 2.531, "ihx_inlet": 4.939}

Inflow = Tuple[float, float, float]


def area_at(z: float) -> float:
    A = math.pi / 4.0 * D_TANK_M ** 2
    if Z_SHIELD[0] <= z <= Z_SHIELD[1]:
        A -= math.pi * R_SHIELD_M ** 2
    if z >= Z_IHX_BOTTOM_M:
        A -= math.pi / 4.0 * D_IHX_OUT_M ** 2
    if z >= Z_PUMP_BOTTOM_M:
        A -= 2.0 * math.pi * R_PUMP_M ** 2
    return A


def volume_between(z0: float, z1: float, n: int = 400) -> float:
    dz = (z1 - z0) / n
    return sum(area_at(z0 + (i + 0.5) * dz) for i in range(n)) * dz


def free_surface_m(pool_volume_m3: float = NA_TOTAL_M3 - NA_IN_COMPONENTS_M3) -> float:
    lo, hi = 0.0, Z_TANK_TOP_M + 1.0
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        if volume_between(Z_TANK_BOTTOM_M, mid) < pool_volume_m3:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def _norm(inflows) -> List[Inflow]:
    out = []
    for f in inflows:
        out.append((f[0], f[1], f[2] if len(f) > 2 else Z_IHX_OUTLET_M))
    return out


class ColdPool:
    name = "저온풀"
    status = "비교용: 340 m3 완전 혼합"

    def __init__(self, T_init_K: float, volume_m3: float = POOL_VOLUME_M3) -> None:
        self.V = volume_m3
        self.T = T_init_K

    def init_uniform(self, T_K: float) -> None:
        self.T = T_K

    @staticmethod
    def mixed_temperature(inflows: Iterable, Q_extra_W: float = 0.0) -> float:
        """정상상태: 들어오는 흐름과 추가 열이 섞인 온도 (= 펌프가 빨아가는 온도)."""
        flows = _norm(inflows)
        m_sum = sum(f[0] for f in flows)
        T_mix = sum(f[0] * f[1] for f in flows) / m_sum
        return T_mix + Q_extra_W / (m_sum * cp_na(T_mix))

    def T_at(self, z: float) -> float:
        return self.T

    def column_excess_head_Pa(self, z0: float, z1: float, T_ref: float) -> float:
        return (rho_na(self.T) - rho_na(T_ref)) * G * (z1 - z0)

    def stored_energy_J(self, T_ref: float = 600.0) -> float:
        return rho_na(self.T) * self.V * cp_na(self.T) * (self.T - T_ref)

    def step(self, dt_s: float, inflows: Iterable, heat_sources: Sequence[Tuple[float, float]] = (),
             Q_extra_W: float = 0.0) -> float:
        flows = _norm(inflows)
        Q = Q_extra_W + sum(q for q, _ in heat_sources)
        M_dt = rho_na(self.T) * self.V / dt_s
        m_sum = sum(f[0] for f in flows)
        self.T = (M_dt * self.T + sum(f[0] * f[1] for f in flows) + Q / cp_na(self.T)) / (M_dt + m_sum)
        return self.T


class StratifiedPool:
    name = "저온풀"

    def __init__(self, T_init_K: float, n_layers: int = 24, D_eff_m2_s: float = 1e-3,
                 z_suction_m: float = Z_PUMP_SUCTION_M) -> None:
        self.z_top = free_surface_m()
        self.n = n_layers
        self.dz = (self.z_top - Z_TANK_BOTTOM_M) / n_layers
        self.z_edges = [Z_TANK_BOTTOM_M + i * self.dz for i in range(n_layers + 1)]
        self.z_mid = [0.5 * (a + b) for a, b in zip(self.z_edges, self.z_edges[1:])]
        self.V = [volume_between(a, b, 40) for a, b in zip(self.z_edges, self.z_edges[1:])]
        self.A_iface = [area_at(z) for z in self.z_edges[1:-1]]      # 층 경계 면적 (n-1개)
        self.D = D_eff_m2_s
        self.k_suc = self.layer_of(z_suction_m)
        self.Tl = [T_init_K] * n_layers
        self.n_mix_events = 0
        self.status = f"완료: {n_layers}층 성층 모델 (D_eff {D_eff_m2_s:g} m2/s)"

    # ---- 조회 ----------------------------------------------------------------------------
    def layer_of(self, z: float) -> int:
        return min(max(int((z - Z_TANK_BOTTOM_M) / self.dz), 0), self.n - 1)

    @property
    def T(self) -> float:
        return self.Tl[self.k_suc]

    @T.setter
    def T(self, value: float) -> None:
        self.Tl = [value] * self.n

    def init_uniform(self, T_K: float) -> None:
        self.Tl = [T_K] * self.n

    mixed_temperature = staticmethod(ColdPool.mixed_temperature)

    def T_at(self, z: float) -> float:
        return self.Tl[self.layer_of(z)]

    def column_excess_head_Pa(self, z0: float, z1: float, T_ref: float) -> float:
        lo, hi, sgn = (z0, z1, 1.0) if z1 >= z0 else (z1, z0, -1.0)
        r_ref, total = rho_na(T_ref), 0.0
        for k in range(self.n):
            a, b = max(lo, self.z_edges[k]), min(hi, self.z_edges[k + 1])
            if b > a:
                total += (rho_na(self.Tl[k]) - r_ref) * G * (b - a)
        return sgn * total

    @property
    def V_total(self) -> float:
        return sum(self.V)

    def stored_energy_J(self, T_ref: float = 600.0) -> float:
        return sum(rho_na(T) * V * cp_na(T) * (T - T_ref) for T, V in zip(self.Tl, self.V))

    def mean_T(self) -> float:
        return sum(T * V for T, V in zip(self.Tl, self.V)) / self.V_total

    # ---- 한 스텝 ---------------------------------------------------------------------------
    def _plume_layer(self, T_in: float, z: float) -> int:
        k = self.layer_of(z)
        if T_in < self.Tl[k]:
            while k > 0 and T_in < self.Tl[k - 1]:
                k -= 1
        elif T_in > self.Tl[k]:
            while k < self.n - 1 and T_in > self.Tl[k + 1]:
                k += 1
        return k

    def step(self, dt_s: float, inflows: Iterable, heat_sources: Sequence[Tuple[float, float]] = (),
             Q_extra_W: float = 0.0) -> float:
        n, flows = self.n, _norm(inflows)
        cp = cp_na(self.mean_T())
        dep_m = [0.0] * n
        dep_mT = [0.0] * n
        for m, T_in, z in flows:
            k = self._plume_layer(T_in, z)
            dep_m[k] += m
            dep_mT[k] += m * T_in
        m_out = sum(dep_m)
        Q = [0.0] * n
        for q, z in heat_sources:
            Q[self.layer_of(z)] += q
        Q[self.k_suc] += Q_extra_W
        src = [dep_m[k] - (m_out if k == self.k_suc else 0.0) for k in range(n)]
        F = []                     # 경계 k(층 k와 k+1 사이)를 위로 지나는 질량유량
        acc = 0.0
        for k in range(n - 1):
            acc += src[k]
            F.append(acc)
        # 세 대각 행렬: a_k T_{k-1} + b_k T_k + c_k T_{k+1} = d_k
        a, b, c, d = [0.0] * n, [0.0] * n, [0.0] * n, [0.0] * n
        for k in range(n):
            C = rho_na(self.Tl[k]) * self.V[k] / dt_s
            b[k] = C + dep_m[k]
            d[k] = C * self.Tl[k] + dep_mT[k] + Q[k] / cp
            if k > 0:      # 아래 경계
                Fb = F[k - 1]
                g = rho_na(0.5 * (self.Tl[k] + self.Tl[k - 1])) * self.D * self.A_iface[k - 1] / self.dz
                up_in = max(Fb, 0.0)            # 아래층에서 올라오는 흐름
                a[k] -= up_in + g
                b[k] += up_in + g
            if k < n - 1:  # 위 경계
                Ft = F[k]
                g = rho_na(0.5 * (self.Tl[k] + self.Tl[k + 1])) * self.D * self.A_iface[k] / self.dz
                down_in = max(-Ft, 0.0)         # 위층에서 내려오는 흐름
                c[k] -= down_in + g
                b[k] += down_in + g
        self.Tl = _thomas(a, b, c, d)
        self._convective_adjust()
        return self.T

    def _convective_adjust(self) -> None:
        """위층이 아래층보다 차가우면 섞는다. 불안정한 층 묶음을 한 번에 섞는 방식
        (pool-adjacent-violators): 결과가 아래→위로 온도가 줄지 않게 되고, 질량 가중 평균이라 에너지가 보존된다."""
        blocks = []   # [질량, 질량*온도, 층 수]
        for k in range(self.n):
            m = rho_na(self.Tl[k]) * self.V[k]
            blocks.append([m, m * self.Tl[k], 1])
            while len(blocks) > 1 and blocks[-2][1] / blocks[-2][0] > blocks[-1][1] / blocks[-1][0] + 1e-12:
                m2, e2, c2 = blocks.pop()
                blocks[-1][0] += m2
                blocks[-1][1] += e2
                blocks[-1][2] += c2
                self.n_mix_events += 1
        out = []
        for m, e, cnt in blocks:
            out += [e / m] * cnt
        self.Tl = out


def _thomas(a, b, c, d):
    n = len(d)
    cp_, dp_ = [0.0] * n, [0.0] * n
    cp_[0], dp_[0] = c[0] / b[0], d[0] / b[0]
    for i in range(1, n):
        den = b[i] - a[i] * cp_[i - 1]
        cp_[i] = c[i] / den if i < n - 1 else 0.0
        dp_[i] = (d[i] - a[i] * dp_[i - 1]) / den
    x = [0.0] * n
    x[-1] = dp_[-1]
    for i in range(n - 2, -1, -1):
        x[i] = dp_[i] - cp_[i] * x[i + 1]
    return x


# ---- 자체 검산 ------------------------------------------------------------------------------
def _run_self_checks() -> None:
    ok = True

    def check(name, cond, detail=""):
        nonlocal ok
        ok &= bool(cond)
        print(f"  [{'통과' if cond else '실패'}] {name}: {detail}")

    print("저온풀 검산")
    zs = free_surface_m()
    sp = StratifiedPool(625.0)
    check("자유 표면 높이 (탱크 덮개 5.827 m 아래)", 4.5 < zs < Z_TANK_TOP_M,
          f"{zs:.3f} m, 풀 부피 {sp.V_total:.1f} m3 (총 {NA_TOTAL_M3} − 부품 안 {NA_IN_COMPONENTS_M3})")
    check("층 부피 합", abs(sp.V_total - (NA_TOTAL_M3 - NA_IN_COMPONENTS_M3)) < 0.5, f"{sp.V_total:.2f} m3")
    check("펌프 흡입층", sp.z_edges[sp.k_suc] <= Z_PUMP_SUCTION_M < sp.z_edges[sp.k_suc + 1],
          f"{sp.k_suc}층 ({sp.z_edges[sp.k_suc]:.2f} ~ {sp.z_edges[sp.k_suc + 1]:.2f} m)")
    # 균일 + 같은 온도 유입 = 그대로
    sp.init_uniform(625.0)
    for i in range(100):
        sp.step(0.5, [(450.0, 625.0, Z_IHX_OUTLET_M), (4.0, 625.0, 2.531)])
    check("균일 풀 + 같은 온도 유입 = 변화 없음", max(abs(T - 625.0) for T in sp.Tl) < 1e-9, "")
    # 에너지 보존 (물성 고정 기준): 저장 변화 = 들어온 엔탈피 - 흡입 엔탈피 + 열
    for D in (0.0, 1e-3):
        sp = StratifiedPool(625.0, D_eff_m2_s=D)
        cpp = cp_na(625.0)
        E = lambda p: sum(rho_na(625.0) * V * cpp * T for T, V in zip(p.Tl, p.V))   # noqa: E731
        E0, net, dt = E(sp), 0.0, 1.0
        for i in range(300):
            fl = [(12.0, 565.0 + 0.1 * i, Z_IHX_OUTLET_M), (0.5, 720.0, 2.531), (0.2, 650.0, 4.939)]
            hs = [(2e5, 3.0), (1e5, 4.5)]
            Ts = sp.step(dt, fl, hs)
            net += dt * (sum(m * cpp * T for m, T, _ in fl) - 12.7 * cpp * Ts + 3e5)
        dE = E(sp) - E0
        check(f"에너지 보존 (D_eff {D:g})", abs(dE - net) / abs(net) < 0.01,
              f"저장 변화 {dE/1e6:.3f} MJ, 순유입 {net/1e6:.3f} MJ")
    sp = StratifiedPool(625.0, D_eff_m2_s=0.0)
    for i in range(200):
        sp.step(1.0, [(12.0, 565.0, Z_IHX_OUTLET_M)])
    check("차가운 IHX 출구는 바닥으로 가라앉는다", sp.Tl[0] < 620.0 and abs(sp.T - 625.0) < 1e-6,
          f"바닥층 {sp.Tl[0]-273.15:.1f} °C, 흡입층 {sp.T-273.15:.2f} °C (200 s)")
    check("성층이 안정 (위로 갈수록 뜨겁거나 같음)", all(sp.Tl[k] <= sp.Tl[k + 1] + 1e-9 for k in range(sp.n - 1)), "")
    sp = StratifiedPool(625.0, D_eff_m2_s=0.0)
    for i in range(200):
        sp.step(1.0, [(12.0, 625.0, Z_IHX_OUTLET_M)], [(5e5, 0.0)])
    check("아래에서 가열하면 대류 조정으로 섞인다", sp.n_mix_events > 0 and
          all(sp.Tl[k] <= sp.Tl[k + 1] + 1e-9 for k in range(sp.n - 1)), f"섞임 {sp.n_mix_events}회")
    mp = ColdPool(625.0, volume_m3=sp.V_total)
    s2 = StratifiedPool(625.0, D_eff_m2_s=1e6)
    for i in range(300):
        fl = [(30.0, 600.0, Z_IHX_OUTLET_M)]
        mp.step(1.0, fl)
        s2.step(1.0, fl)
    check("혼합이 아주 크면 완전 혼합과 같다", abs(s2.T - mp.T) < 0.05, f"층 모델 {s2.T:.3f} K, 완전 혼합 {mp.T:.3f} K")
    print("모두 통과" if ok else "실패 있음")
    if not ok:
        raise SystemExit(1)


if __name__ == "__main__":
    _run_self_checks()
