"""EBR-II Z-pipe 1D thermal-hydraulic *component* model, THINK Lab Rev1.1.

Source hierarchy:
 [강의자료] THINK Lab SFR primer Rev1.1 Chapters 3, 5, 6, 7, 11;
            minilite_code_Rev1.0: minilite/loop.py.
 [ANL 공식자료] ANL-ARC-226 Rev.1 §5.2.6 (geometry).
 [프로젝트 설계안] 9/18/36 nodalization from zpipe_nodalization.py.

IMPORTANT: This component does NOT independently predict EBR-II pump coastdown,
whole-loop natural circulation, the double-wall heat transfer UA, or leak paths.
No EBR-II-specific unfounded dimension, UA, loss K or elevation is defaulted.
External correlations are NOT imported or used.
"""

import numpy as np
from zpipe_nodalization import make_nodes, verify_nodes, TOTAL_LENGTH_M

# [강의자료] minilite/loop.py: sodium density is a teaching approximation.
CP_J_KG_K = 1270.0
G_M_S2 = 9.81


def rho_course(T_c):
    """[강의자료] rho = 1014 - 0.235*T(K); T_c in degrees C."""
    return 1014.0 - 0.235 * (np.asarray(T_c) + 273.15)


def course_loop_flow_step(m_old, dt, inertia_loop, pump_dp, buoyancy_loop, resistance_loop):
    """[강의자료] Ch7 minilite/loop.py step_flow; needs WHOLE-loop inputs.

    I dm/dt = dp_pump + B - R m|m|. Do not insert Z-pipe-only buoyancy.
    """
    if dt <= 0 or inertia_loop <= 0 or resistance_loop < 0:
        raise ValueError("dt, I must be positive; R must be nonnegative")
    return ((inertia_loop / dt) * m_old + pump_dp + buoyancy_loop) / (
        inertia_loop / dt + resistance_loop * abs(m_old)
    )


class ZPipe:
    """Open-chain Z-pipe. Receives mass-flow history from the global loop.

    Heat sink is prescribed as per-cell UA*(T - T_coldpool). The required
    UA input has NO prescribed value because it is not verified for EBR-II.
    """

    def __init__(self, parts_per_segment, flow_area_m2, ua_total_w_k,
                 initial_T_c, initial_mdot_kg_s=None):
        if parts_per_segment not in (1, 2, 4):
            raise ValueError("Only inspected meshes 9/18/36 are enabled")
        if flow_area_m2 is None or flow_area_m2 <= 0:
            raise ValueError("Measured/verified Z-pipe inner flow area A (m2) is required")
        if ua_total_w_k is None or ua_total_w_k < 0:
            raise ValueError("UA_total must be provided. Use zero ONLY for explicit adiabatic tests")
        self.nodes = make_nodes(parts_per_segment)
        if not all(verify_nodes(self.nodes).values()):
            raise ValueError("Geometry check failed")
        self.n = len(self.nodes)
        self.L = np.array([x["length_m"] for x in self.nodes])
        self.A = np.full(self.n, flow_area_m2, dtype=float)
        self.V = self.A * self.L
        self.UA = ua_total_w_k * self.L / TOTAL_LENGTH_M  # [프로젝트 설계안] uniform per length
        self.T = np.full(self.n, float(initial_T_c))
        self.mdot = initial_mdot_kg_s
        self.last_energy_balance_j = None

    def step(self, dt_s, mdot_kg_s, Tin_c, Tcoldpool_c):
        """[강의자료] Ch6 backward Euler/upwind; open inlet at fixed Tin.

        For mdot >=0 inlet is Upper Plenum; for reverse flow inlet is IHX side.
        Density/mass frozen at previous temperatures, matching primer's linearization.
        Returns temperature at the downstream end in the current flow direction.
        """
        if dt_s <= 0 or not np.isfinite(dt_s):
            raise ValueError("dt must be finite and positive")
        vals = (mdot_kg_s, Tin_c, Tcoldpool_c)
        if any(not np.isfinite(v) for v in vals):
            raise ValueError("Inputs must be finite")
        t0 = self.T.copy()
        M = rho_course(t0) * self.V
        if np.any(M <= 0):
            raise ValueError("Sodium density must be positive")
        mc = M * CP_J_KG_K
        w = abs(mdot_kg_s) * CP_J_KG_K
        mat = np.diag(mc / dt_s + w + self.UA)
        rhs = mc / dt_s * t0 + self.UA * Tcoldpool_c
        if mdot_kg_s >= 0:
            order = range(self.n)
            inlet_index = 0
            outlet_index = -1
        else:
            order = range(self.n - 1, -1, -1)
            inlet_index = self.n - 1
            outlet_index = 0
        for i in order:
            if i == inlet_index:
                rhs[i] += w * Tin_c
            else:
                upstream = i - 1 if mdot_kg_s >= 0 else i + 1
                mat[i, upstream] -= w
        # [강의자료] minilite/loop.py: np.linalg.solve for implicit energy equations.
        self.T = np.linalg.solve(mat, rhs)
        self.mdot = float(mdot_kg_s)
        T_out = float(self.T[outlet_index])
        # [강의자료] Ch6,11: storage = advective input - output - heat lost.
        storage_j = float(np.sum(mc * (self.T - t0)))
        advective_j = dt_s * w * (Tin_c - T_out)
        sink_j = dt_s * float(np.sum(self.UA * (self.T - Tcoldpool_c)))
        self.last_energy_balance_j = storage_j - (advective_j - sink_j)
        return T_out

    def hydraulic_terms(self, K_by_region=None, z_boundary_m=None):
        """[강의자료] Ch7: resistance R=sum(K/(2 rho A^2)), I=sum(V/A^2).

        No K is silently set to zero. Elevations are optional because ANL does
        not supply per-cell center elevations; gravity term is only returned if
        user supplies a complete (N+1) array of VERIFIED boundary heights.
        rho is evaluated at current nodal temperatures.
        """
        if K_by_region is None:
            raise ValueError("K_by_region required: K values are NOT verified for EBR-II")
        expected = set(x["region"] for x in self.nodes)
        if set(K_by_region) != expected:
            raise ValueError(f"K values needed for all geometric regions {sorted(expected)}")
        # Region-equivalent K distributed over subdivisions, preserving sum(K).
        # [프로젝트 설계안] This K allocation is an input organization rule, not a correlation.
        subdivisions = self.n // len(expected)
        K = np.array([K_by_region[x["region"]] / subdivisions for x in self.nodes])
        if np.any(K < 0):
            raise ValueError("K must be nonnegative")
        rho = rho_course(self.T)
        R = float(np.sum(K / (2.0 * rho * self.A ** 2)))
        I = float(np.sum(self.V / self.A ** 2))
        mdot = self.mdot
        loss_dp = None if mdot is None else R * mdot * abs(mdot)
        gravity_dp = None
        if z_boundary_m is not None:
            z = np.asarray(z_boundary_m, dtype=float)
            if z.shape != (self.n + 1,) or not np.all(np.isfinite(z)):
                raise ValueError("Provide verified heights at all N+1 volume boundaries")
            # [강의자료] Ch7 sign: -rho*g*delta_z along the flow-positive direction.
            gravity_dp = float(-np.sum(rho * G_M_S2 * np.diff(z)))
        return {"I_component_1_m": I, "R_component": R,
                "loss_dp_pa": loss_dp, "gravity_dp_pa": gravity_dp}


if __name__ == "__main__":
    print("This module is not an EBR-II calibrated simulation.")
    print("Supply actual A, equivalent UA, K, z(s), and external loop mdot(t).")
    print("For lecture-based verification: python verify_zpipe_th.py")
