# TUT-005 — Brief

## Scope
Build Case 2 tutorial: Ethylene Glycol PFR (EO + H2O → EG, H₂SO₄ catalyst).

## Pre-existing assets
- `src/eg_pfr/` — full pure-Pyomo: kinetics, balances, properties (Perrys/RPP4), model, runner, config
- `configs/` — isothermal_reference, jacket_example, jacket_calibration, jacket_calibration_nfe40
- `case_specification.md` — detailed spec with species, stoichiometry, kinetics, geometry
- `idaes_plug_flow_reactor_doc/plug_flow_reactor_doc.ipynb` — existing IDAES notebook (reference)
- `idaes_plug_flow_reactor_doc/egprod_ideal.py` — Perrys property correlations
- `idaes_plug_flow_reactor_doc/egprod_reaction.py` — IDAES reaction package
- `tests/` — 4 test files, all passing

## Key differences from Case 1
1. Single PFR only — no CSTR, no Mixer
2. Pseudo-first-order kinetics: r = k * C_EO
3. Negative Ea: k = 1.5638e-9 * exp(+40961.36/RT)
4. Real Perrys/RPP4 properties (not constant Cp/rho)
5. Geometry-based: z in [0, 5.0] m (not normalized volume)
6. Two thermal modes: isothermal + jacket

## Needed deliverables
1. `caseinstruction/instruction-01.md`
2. `ipynb/plan/gap_analysis_and_implementation_plan.md`
3. `ipynb/ethylene_glycol_pfr.ipynb` — self-contained, <100K tokens, 1e-6 accuracy
