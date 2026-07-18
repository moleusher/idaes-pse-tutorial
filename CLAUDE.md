# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

过程系统工程 (PSE) 案例库 — 积累和测试化学反应工程与聚合反应工程的建模、模拟、优化（稳态/动态）、参数估计和状态估计案例，最终形成完善全面的过程系统工程案例集合。

## Runtime environment

专用 conda 环境 `pse`，所有二进制在此目录：

```
/home/admin/miniconda3/envs/pse/bin/
```

| Tool | Path |
|------|------|
| Python | `/home/admin/miniconda3/envs/pse/bin/python` |
| IPOPT | `/home/admin/miniconda3/envs/pse/bin/ipopt` |
| pytest | `/home/admin/miniconda3/envs/pse/bin/pytest` |

**运行命令模板：**

```bash
# 测试
PYTHONPATH=src /home/admin/miniconda3/envs/pse/bin/python -m pytest -v

# 运行案例
PYTHONPATH=src /home/admin/miniconda3/envs/pse/bin/python -m eg_pfr.cli --config configs/isothermal_reference.yaml
```

或在交互终端 `conda activate pse` 后直接用短命令。
后续案例将按需追加：GEKKO, IDAES, KIPET, SciPy 等。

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
