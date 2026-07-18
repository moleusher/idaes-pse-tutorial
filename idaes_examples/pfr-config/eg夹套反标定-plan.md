---
name: EG夹套U反标定
overview: 固定夹套温度 T_j=298.15 K，仅反标定等效 U_ht，使 Pure-Pyomo 非等温 PFR 尽可能复现 IDAES 优化工况（X=0.90、L=5 m、A=2.7874 m²及冷却负荷）。同时区分 IDAES 节点热负荷求和与物理沿程积分，避免把网格相关量误当作总热负荷。
todos:
  - id: audit-duty-semantics
    content: 核实 IDAES heat_duty[z] 定义与 -25.443 指标的单位和离散语义
    status: done
  - id: implement-calibration
    content: 实现固定 Tj、反标定 U_ht 的配置、模型、目标和编排模块
    status: done
  - id: solve-validate
    content: 启用 IPOPT，运行标定、网格独立性与测试验证
    status: done
  - id: document-calibration
    content: 回写标定结果、残差和适用限制到 workspace 文档与 config
    status: done
isProject: false
---

# EG PFR 夹套 U 反标定

## 标定定义

- 固定：`T_j = 298.15 K`、`L = 5.0 m`、`A = 2.7874 m²`、入口 `T = 328.15 K`、原始动力学/物性参数。
- 待估参数：单一等效 `U_ht`，带合理正值边界。
- 目标：首先匹配 `X_EO = 0.90`；其次匹配 IDAES 优化冷却指标 `-25.443`。由于 IDAES 原 notebook 使用 `sum(heat_duty[z])`，先核实其单位/离散语义，再决定是否可与物理积分 `∫q'(z)dz` 直接比较。
- 数学模型保持 Pure Pyomo、OCFE Lagrange–Radau、IPOPT；不引入 IDAES 运行时依赖。

## 实现步骤

1. **澄清热负荷目标语义**
   - 对照原始 [`plug_flow_reactor_testing.ipynb`](idaes_plug_flow_reactor_doc/plug_flow_reactor_testing.ipynb) 与 IDAES PFR/ControlVolume1DBlock 的 `heat_duty[t,z]` 定义。
   - 在报告中明确 `-25.443` 是 MW、W 节点和，还是其他离散尺度；保留“IDAES 原始指标”和“物理积分冷却功率”两个独立字段。

2. **增加独立标定配置**
   - 扩展 [`config.py`](src/eg_pfr/config.py) 的热模型配置，加入 `calibrate_U`、U 初值/上下界、目标转化率、目标冷却指标和残差权重。
   - 新增 `configs/jacket_calibration.yaml`；不改变现有等温基准。

3. **使 U 可辨识并计算沿程热负荷**
   - 在 [`model.py`](src/eg_pfr/model.py) 中仅在 calibration 模式把 `heat_transfer_coefficient` 从 `Param` 切换为有界 `Var`。
   - 在 [`balances.py`](src/eg_pfr/balances.py) 中保留 `q'(z)=-U_ht P(T-T_j)`，增加物理积分冷却功率；固定几何，不再用面积吸收动力学/热模型误差。
   - 建立归一化加权最小二乘目标；若审计证明只有一个物理独立目标，则以 `X=0.90` 为硬约束、冷却负荷作为诊断量，避免过约束。

4. **增加标定编排和结果契约**
   - 新增 `calibration.py`，独立负责构造目标、调用现有 OCFE/初始化/solver 模块、输出 `U_ht`、X、T_out、T_max、物理总冷却功率及 IDAES 指标残差。
   - 扩展 [`validation.py`](src/eg_pfr/validation.py)，加入热负荷、温度边界、U 边界和网格独立性检查。
   - CLI 增加 calibration 入口或子命令，结果保存为 JSON/CSV，便于作为后续 benchmark 参照。

5. **求解与数值验证**
   - 当前环境 `IPOPT=False`；执行阶段先通过 conda-forge 安装/启用 IPOPT，再运行标定。
   - 用 `nfe=20,ncp=3` 标定，随后用 `nfe=40/80` 复算，要求 U、X、Q 的网格变化在预设容差内。
   - 新增单元测试（目标构造、U 模式切换、热负荷符号/量纲）和 IPOPT 可用时的集成测试；保留现有 7 项测试全部通过。

6. **回写基准文档与配置**
   - 将最终 `U_ht`、标定残差、可辨识性限制和网格收敛结果写入 [`case_specification.md`](case_specification.md) 与 [`reaction_config.yaml`](reaction_config.yaml)。
   - 更新 workspace `_index.md`、`wiki/hot.md`、`wiki/log.md`；不修改 `.raw` 原始文件。

## 验收标准

- `T_j=298.15 K` 固定且只标定一个 `U_ht`。
- `|X_EO-0.90| ≤ 1e-3`；冷却负荷误差按热负荷语义审计后的可比较指标报告。
- 质量/化学计量守恒继续通过，夹套热流在冷却工况下符号一致。
- nfe 加密后标定值稳定；所有单元测试通过。
- 若单一 U 无法同时满足 X 和 Q，明确报告不可辨识/模型结构误差，不通过调整动力学或密度常数掩盖差异。

## 标定结果（2026-07-18）

| 指标 | 值 |
|------|-----|
| U_ht | **1011.90 W/(m²·K)** |
| X_EO | 0.900000 (误差 < 1e-12) ✓ |
| T_out | 354.06 K |
| T_max | 367.86 K |
| Q_phys (物理积分) | -1.286 MJ |
| Q_idaes (节点求和) | -2.573 MJ |
| IDAES 原始目标 | -25.443 MJ |
| 网格稳定性 nfe=20→40→80 | U 变化 < 0.001% ✓ |
| 测试 | 14/14 passed ✓ |

### 热负荷语义审计

- IDAES `heat_duty` 单位：**J/s (W)**，来源：Notebook cell 20/31
- IDAES 指标 `-25.443`：`sum(heat_duty[0,x])/1e6`，**节点离散求和**（非物理积分），依赖于 FD BACKWARD 20 FE 网格
- Pure-Pyomo `Q_phys`：`∫₀ᴸ q'(z)dz` 梯形规则，**网格无关物理积分**
- 两者定义不同，不可直接比较

### 可辨识性结论

单一 `U_ht` 可满足 `X_EO=0.90`（方问题，唯一解），但无法同时匹配 IDAES 的 `-25.443` 冷却指标。IDAES notebook 中 `heat_duty` 为自由优化变量（仅约束 ≤0），不服从 `U·P·(T-Tj)` 物理模型。要同时匹配 X 和 Q 需引入多段夹套温度或额外自由度，已超出当前标定范围。