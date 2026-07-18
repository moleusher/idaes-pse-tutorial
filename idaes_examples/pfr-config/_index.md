---
type: meta
status: developing
created: 2026-07-18
updated: 2026-07-18
tags: [workspace, pfr-config, ethylene-glycol, pyomo]
---

# PFR Config Workspace — Ethylene Glycol Benchmark

从 IDAES EG PFR 示例提取的 **pure-Pyomo** 可复现基准配置。

## Files

| File | Role |
|------|------|
| [[case_specification]] | 案例规格：物种、动力学、ΔHr/cp/ρ 映射、夹套机理、验证目标 |
| [[reaction_config.yaml]] | 符合 `reaction_system_config_schema_v0.3.0` 的填值实例 |

## Reference implementation

代码按 vault 分层规则保存在外部项目：

`E:\projects\pfr-config\`

- `src/eg_pfr/` — 动力学、物性、衡算、DAE 模型、OCFE、初始化、求解器和验证模块
- `configs/` — 等温基准与显式夹套运行配置
- `tests/` — 不依赖 IDAES 的单元/结构测试
- 验证状态：**7 tests passed**（Pyomo 6.10.1）；本机未检测到 IPOPT 可执行文件

## Raw sources (immutable)

`.raw/notebooklm/idaes_eg_pfr/`

- `plug_flow_reactor_doc.ipynb`
- `plug_flow_reactor_testing.ipynb`
- `egprod_ideal.py`
- `egprod_reaction.py`
- `egprod_flowsheet.png`

Upstream: [IDAES/examples-pse Reactors](https://github.com/IDAES/examples-pse/tree/main/src/Examples/UnitModels/Reactors)

## Quick facts

- **Reaction:** EO + H₂O → EG (H₂SO₄ catalyst)
- **Target X_EO:** **0.90** (IDAES assert; not 91.7%)
- **Geometry:** L = 5.0 m, A = 2.7874 m²
- **Kinetics:** \(k=1.5638\times10^{-9}\exp(+40961.36/RT)\) with **Ea = −40961.36 J/mol** (exact package sign)
- **ΔHr:** −48199.68 J/mol
- **Stack:** pyomo.dae OCFE (Lagrange–Radau) + IPOPT
