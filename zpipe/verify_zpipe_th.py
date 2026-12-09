"""Course-model mathematical tests, NOT EBR-II experimental validation."""
import numpy as np
from zpipe_thermal_hydraulics import ZPipe, CP_J_KG_K, course_loop_flow_step

# [검증용 시험조건, 실제 EBR-II 설계값 아님]
# A=1 is an artificial unit-area test. UA=0 is the explicitly adiabatic case.
AREA_TEST_M2 = 1.0
DT_TEST_S = 1.0


def check(msg, condition):
    if not condition:
        raise AssertionError(msg)
    print("PASS:", msg)


for split in (1, 2, 4):
    pipe = ZPipe(split, AREA_TEST_M2, 0.0, 400.0)
    check(f"N={pipe.n} total length", abs(sum(pipe.L) - 11.652) < 1e-10)
    check(f"N={pipe.n} total volume = A*L", abs(sum(pipe.V) - 11.652) < 1e-10)
    # At uniform initial & boundary temperatures, adiabatic flow does not change T.
    t_out = pipe.step(DT_TEST_S, 100.0, 400.0, 350.0)
    check(f"N={pipe.n} uniform adiabatic temperature", np.allclose(pipe.T, 400.0))
    check(f"N={pipe.n} energy residual", abs(pipe.last_energy_balance_j) < 1e-6)

# Heating pulse: no heat loss, temperature initially uniform 400 deg C.
# Energy balance must hold even when the inlet temperature changes.
for split in (1, 2, 4):
    pipe = ZPipe(split, AREA_TEST_M2, 0.0, 400.0)
    for t in range(8):
        pipe.step(0.2, 100.0, 450.0 if t >= 2 else 400.0, 350.0)
        check(f"N={pipe.n} pulse energy t={t}", abs(pipe.last_energy_balance_j) < 1e-5)
    check(f"N={pipe.n} temp bounds", np.all((pipe.T >= 400.0) & (pipe.T <= 450.0)))

# Nonzero UA is a *test parameter* only, not an EBR-II heat transfer coefficient.
pipe = ZPipe(1, AREA_TEST_M2, 3000.0, 450.0)
for i in range(10):
    pipe.step(1.0, 100.0, 450.0, 350.0)
    check(f"UA conservation step={i}", abs(pipe.last_energy_balance_j) < 1e-5)
check("UA cooling below inlet temperature", pipe.T[-1] < 450.0)

# Whole-loop one-step course formula test. For zero driving/dissipation, m stays fixed.
check("loop momentum equilibrium", abs(course_loop_flow_step(100., 1., 2., 0., 0., 0.) - 100.) < 1e-12)

# Production inputs cannot be absent.
for field, values in (("A", (None, 0., 400.)), ("UA", (1., None, 400.))):
    try:
        ZPipe(1, *values)
    except (TypeError, ValueError):
        print("PASS: missing/invalid input blocked", field)
    else:
        raise AssertionError("missing/invalid input accepted: " + field)
print("ALL LECTURE-MODEL UNIT TESTS PASSED; EBR-II VALIDATION NOT PERFORMED")

# [강의자료] Chapter 7 hydraulic terms, test-only K=0 meaning zero test loss.
pipe = ZPipe(1, AREA_TEST_M2, 0.0, 400.0)
pipe.step(1.0, 100.0, 400.0, 350.0)
regions = {n['region'] for n in pipe.nodes}
K_test = {r: 0.0 for r in regions}   # ONLY a mathematical verification case
terms = pipe.hydraulic_terms(K_test)
check('course hydraulic inertia', abs(terms['I_component_1_m'] - 11.652) < 1e-10)
check('zero-K test pressure loss', abs(terms['loss_dp_pa']) < 1e-10)
check('unknown local z disables gravity', terms['gravity_dp_pa'] is None)
try:
    pipe.hydraulic_terms()
except ValueError:
    print('PASS: actual K cannot silently default to zero')
else:
    raise AssertionError('Missing K was allowed')
print('HYDRAULIC CHECKS PASSED')
