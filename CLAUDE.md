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

## Reusable Workflows (`.claude/workflows/`)

Persistent multi-agent workflow scripts for common PSE tasks. Invoke via `/workflow <name>` or `Workflow({name: "<name>"})`.

| Workflow | Purpose | When to Use |
|----------|---------|-------------|
| `idaes-tutorial-build` | Fan-out IDAES API research → build self-contained .ipynb tutorial → verify against reference | Creating IDAES tutorial notebooks for reactor cases |
| `idaes-api-research` | Parallel read of IDAES property/reaction/unit-model source files → exact config_dict | Understanding IDAES GenericParameterBlock, GenericReactionParameterBlock, CSTR/PFR/Mixer APIs |

### Key IDAES Lessons Learned (from cstrpfrinseries tutorial build)

1. **IDAES unit models don't expose `heat_transfer_coefficient`/`coolant_temperature`** — `has_heat_transfer=True` creates a bare `heat` Var on the control volume. Users must add custom `Q = UA*(Tcool - T)` constraints. For exact 1e-6 matching with pure-Pyomo, prefer **manual reactor equations inside FlowsheetBlock**.
2. **PFR energy balance needs `/cp_flow` scaling** — `dT/dnu * cp_flow == (heat_gen - heat_rem) * V_total / cp_flow`, NOT `* V_total`. The `/cp_flow` prevents DAE stiffness when total flow approaches zero.
3. **Use `FpcTP`** (not `FTPx`) for single-phase liquid systems — simpler indexing: `flow_mol_phase_comp[t, phase, comp]`.
4. **CSTR optimization needs `Var`** (not `Param`) — declare volume as `Var(bounds=...)` then `fix()` for square solve, `unfix()` for optimization.
5. **Pipe 1e-6 verification into CI** — always run all 13 key metrics against reference at full precision.

### Notebook generation pattern

```bash
# Generate notebook from builder script
PYTHONPATH=src /home/admin/miniconda3/envs/pse/bin/python tutorial/ipynb/build_notebook.py

# Execute and verify
PYTHONPATH=src /home/admin/miniconda3/envs/pse/bin/python -c "
import nbformat, subprocess
nb = nbformat.read('output.ipynb', as_version=4)
code = '\n\n'.join(c.source for c in nb.cells if c.cell_type == 'code')
# ... run and diff against reference
"
```
