# Ethylene Glycol PFR — Pure Pyomo Reference

Modular reference port of the IDAES ethylene-glycol PFR example. The runtime
contains no IDAES imports.

## Architecture

| Module | Responsibility |
|--------|----------------|
| `config.py` | Typed runtime settings and YAML loading |
| `kinetics.py` | Arrhenius kinetics and exact source parameters |
| `properties.py` | Perry density/cp correlations |
| `balances.py` | Material/energy balance RHS expressions |
| `model.py` | Continuous 1D Pyomo.DAE model |
| `discretization.py` | OCFE Lagrange–Radau transformation |
| `initialization.py` | Initial profiles |
| `solver.py` | IPOPT adapter |
| `validation.py` | Result extraction and benchmark checks |
| `calibration.py` | Jacket U calibration orchestration |
| `runner.py` | Forward/design simulation composition |
| `cli.py` | Command-line interface |

## Environment

Conda env `pse`: `/home/admin/miniconda3/envs/pse/bin/`

```bash
conda activate pse
# or
export PATH="/home/admin/miniconda3/envs/pse/bin:$PATH"
```

IPOPT 3.14.19 included.

## Test

```bash
PYTHONPATH=src python -m pytest -v   # 14 tests
```

## Run

Three modes via `cli.py`:

```bash
# 1. Isothermal design: fix X=0.90, solve for cross-section area
PYTHONPATH=src python -m eg_pfr.cli --config configs/isothermal_reference.yaml

# 2. Jacket forward simulation: fix U, Tj, A → compute X and T(z)
PYTHONPATH=src python -m eg_pfr.cli --config configs/jacket_example.yaml

# 3. Jacket U calibration: fix X=0.90, Tj, A → solve for U_ht
PYTHONPATH=src python -m eg_pfr.cli --calibrate --config configs/jacket_calibration.yaml
```

| Config | Mode | U (W/m²·K) | T_j (K) | A (m²) | X target |
|--------|------|------------|---------|--------|----------|
| `isothermal_reference.yaml` | isothermal | — | — | free | 0.90 |
| `jacket_example.yaml` | jacket | 100 (fixed) | 298.15 | 2.7874 | free |
| `jacket_calibration.yaml` | jacket+calibrate | **1011.9** (solved) | 298.15 | 2.7874 | 0.90 |

## Calibration results

`U_ht = 1011.90 W/(m²·K)` satisfies `X_EO = 0.90` with `T_j = 298.15 K`,
`L = 5.0 m`, `A = 2.7874 m²`. Grid-independent across nfe=20/40/80.
14 tests pass.

The IDAES cooling target `−25.443 MJ` (nodal sum of free `heat_duty`) is
not simultaneously achievable with a single physical U. See the calibration
plan for the full audit.

## Source traceability

IDAES source files archived under `idaes_plug_flow_reactor_doc/`:
`plug_flow_reactor_doc.ipynb`, `plug_flow_reactor_testing.ipynb`,
`egprod_ideal.py`, `egprod_reaction.py`, `egprod_flowsheet.png`.
