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
| `runner.py` | Module composition |
| `cli.py` | Command-line interface |

## Install and test

```powershell
cd E:\projects\pfr-config
python -m pip install -e ".[test]"
pytest
```

IPOPT must be installed separately and available on `PATH`.

## Run

```powershell
eg-pfr --config configs/isothermal_reference.yaml
```

The isothermal reference solves for cross-sectional area at:

- `z ∈ [0, 5.0] m`
- `T = 328.15 K`
- `X_EO(L) = 0.90`
- OCFE (`nfe=20`, `ncp=3`, Lagrange–Radau)

`configs/jacket_example.yaml` demonstrates the explicit `U(T-Tj)` energy model.
Its `U` and `Tj` are illustrative because the IDAES tutorial uses a free
`heat_duty[z]` profile and does not publish jacket coefficients.

## Source traceability

Scientific source files are archived under:

`E:\obsidian\.raw\notebooklm\idaes_eg_pfr\`

The case specification and schema-filled config are documented under:

`E:\obsidian\wiki\workspace\pfr-config\`
