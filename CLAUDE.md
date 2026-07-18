# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

过程系统工程 (PSE) 案例库 — 积累和测试化学反应工程与聚合反应工程的建模、模拟、优化（稳态/动态）、参数估计和状态估计案例，最终形成完善全面的过程系统工程案例集合。

## Tool stack

- **Modeling & Optimization:** Pyomo (pyomo.dae for DAE systems), IDAES, GEKKO
- **Numerical:** SciPy, IPOPT (NLP solver; must be on `PATH`)
- **Testing:** pytest

## Project structure

Each case lives in its own directory with a standard modular layout:
`configs/` (YAML run configurations), `src/<pkg>/` (kinetics, properties, balances, model, discretization, initialization, solver, validation, runner, cli), `tests/`.

## Current cases

| Case | Reactor | Chemistry | Stack |
|------|---------|-----------|-------|
| `idaes_examples/pfr-config` | 1D ideal PFR | EO + H₂O → EG (H₂SO₄) | Pure Pyomo OCFE + IPOPT |

## Key conventions

- Model variants follow the `physics` flags in `reaction_config.yaml` (radial_gradients, axial_dispersion, energy_balance, etc.)
- Config schema: `reaction_system_config_schema_v0.3.0`
- Discretization: OCFE Lagrange–Radau via `pyomo.dae.collocation`
- State basis: molar flows (not concentrations); constant density unless specified otherwise
- All scientific parameters must be traceable to source (paper section / table / equation)
