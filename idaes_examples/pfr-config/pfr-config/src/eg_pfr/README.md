# eg_pfr — Pure-Pyomo Ethylene Glycol PFR Simulation Package

EO + H₂O → EG (H₂SO₄ 催化) 一维理想管式反应器的模块化 Pyomo 实现。不含 IDAES 运行时依赖。

## 模块目录

| 模块 | 职责 |
|------|------|
| `config.py` | 类型化运行时配置（dataclass）和 YAML 加载 |
| `kinetics.py` | Arrhenius 动力学参数与速率表达式（源自 IDAES `egprod_reaction.py`） |
| `properties.py` | Perry 手册液体密度和热容关联式（源自 `egprod_ideal.py`） |
| `balances.py` | 物料/能量衡算 RHS 表达式 |
| `model.py` | 连续一维 Pyomo.DAE 模型构建（未离散化） |
| `discretization.py` | OCFE Lagrange–Radau 空间离散 |
| `initialization.py` | 沿管长线性初始猜测 |
| `solver.py` | IPOPT 适配器（自动发现可执行文件） |
| `validation.py` | 结果提取与基准验收检查 |
| `calibration.py` | 夹套传热系数 U 标定流程 |
| `postprocessing.py` | 轴向剖面提取与结果绘图 |
| `runner.py` | 正向/设计模拟编排 |
| `cli.py` | 命令行入口 |

## 物性与动力学

| 参数 | 值 | 来源 |
|------|----|------|
| 指前因子 A | 1.5638×10⁻⁹ s⁻¹ | IDAES `egprod_reaction.py` |
| 活化能 Ea | −40,961.36 J/mol | 同上 |
| 反应热 ΔHr | −48,199.68 J/mol | 同上 |
| 密度关联式 | Perry 液相干式 (type 1/2) | IDAES `egprod_ideal.py` |
| 热容关联式 | Perry 多项式 (4 次) | 同上 |

动力学形式：`r = k·C_EO`，其中 `k = A·exp(−Ea/RT)`（准一级，H₂O 大大过量）。

## 模型方程

### 物料衡算

```
dF_i/dz = ν_i · r(z) · A
```

化学计量系数：ν_EO = −1, ν_H₂O = −1, ν_EG = +1, ν_H₂SO₄ = 0。

### 能量衡算

**等温模式：** `T(z) ≡ T_feed`

**夹套模式：**
```
dT/dz = (−ΔHr · r · A + q_per_length) / Σ(F_i · cp_i)
q_per_length = −U · perimeter · (T − T_j)
```

其中 `perimeter = 2√(π·A)`（等效圆管）。

### 转化率

```
X = 1 − F_EO(L) / F_EO(0)
```

## 运行模式

三种运行模式，通过 `cli.py` 调用：

### 1. 等温设计模式

给定目标转化率 X=0.90，求解反应器截面积 A：

```bash
PYTHONPATH=src python -m eg_pfr.cli --config configs/isothermal_reference.yaml
```

输出 JSON：`area_m2`, `conversion`, `outlet_flows_mol_s`, `outlet_temperature_K`。

### 2. 夹套正向模拟

给定 U、T_j、A，计算转化率 X 和温度分布 T(z)：

```bash
PYTHONPATH=src python -m eg_pfr.cli --config configs/jacket_example.yaml
```

### 3. 夹套 U 标定

给定 X=0.90、T_j、A，求解传热系数 U：

```bash
PYTHONPATH=src python -m eg_pfr.cli --calibrate --config configs/jacket_calibration.yaml
```

标定结果：**U = 1011.90 W/(m²·K)**，网格无关（nfe=20/40/80 验证通过）。

## 绘图

`postprocessing.py` 模块生成三张轴向分布图。在任意运行模式中加入 `--plots` 标志即可启用：

```bash
# 输出到 ./output/
python -m eg_pfr.cli --config configs/isothermal_reference.yaml --plots

# 输出到指定目录
python -m eg_pfr.cli --config configs/jacket_example.yaml --plots results
```

### 生成文件

| 文件 | 内容 |
|------|------|
| `conversion_vs_length.png` | EO 转化率 X 沿管长 z（纵轴为百分比） |
| `temperature_vs_length.png` | 温度 T 沿管长分布 |
| `molar_flows_vs_length.png` | 四组分摩尔流量 F_i(z)（EO/H₂O/EG/H₂SO₄） |

### 编程调用

```python
from eg_pfr.postprocessing import generate_all_plots, extract_profiles

# 一键生成全部三张图
paths = generate_all_plots(model, output_dir="output")

# 或分步：先提取剖面数据
profiles = extract_profiles(model)
# AxialProfiles(z_m=[...], conversion=[...], temperature_K=[...],
#               flow_mol_s={"EO": [...], "H2O": [...], "EG": [...], "H2SO4": [...]})

# 再按需生成单张图
from eg_pfr.postprocessing import (
    plot_conversion_vs_length,
    plot_temperature_vs_length,
    plot_flows_vs_length,
)
plot_conversion_vs_length(profiles, "output", fmt="pdf", dpi=300)
```

### 图样式

全局 matplotlib rcParams 设定：白底、无上右边框、浅灰网格、1.8pt 线宽。四组分配色：EO 红、H₂O 蓝、EG 绿、H₂SO₄ 紫。

## 配置结构

YAML 配置文件对应 `config.py` 中的 dataclass 层级：

```yaml
feed:
  flow_mol_s: {EO: 58.0, H2O: 239.6, EG: 1.0e-5, H2SO4: 0.334}  # mol/s
  temperature_K: 328.15
  pressure_Pa: 100000.0

geometry:
  length_m: 5.0
  area_m2: null          # null → 求解；数值 → 固定
  area_initial_m2: 0.75  # 求解时的初值

thermal:
  mode: isothermal       # isothermal | jacket
  jacket_temperature_K: 298.15
  heat_transfer_coefficient_W_m2_K: 0.0
  calibrate_U: false
  U_bounds_W_m2_K: [1.0, 1000000.0]

discretization:
  method: ocfe
  nfe: 20
  ncp: 3
  scheme: LAGRANGE-RADAU

solver:
  name: ipopt
  tee: false
  options: {tol: 1.0e-8, max_iter: 2000}

target_conversion: 0.90
constant_density: true
```

## 配置对照

| Config | 模式 | U (W/m²·K) | T_j (K) | A (m²) | X 目标 |
|--------|------|------------|---------|--------|--------|
| `isothermal_reference.yaml` | isothermal | — | — | 自由 | 0.90 |
| `jacket_example.yaml` | jacket | 100 (固定) | 298.15 | 2.7874 | 自由 |
| `jacket_calibration.yaml` | jacket+calibrate | **1011.9** (求解) | 298.15 | 2.7874 | 0.90 |
| `jacket_calibration_nfe40.yaml` | jacket+calibrate | **1011.9** (求解) | 298.15 | 2.7874 | 0.90 |

## 求解器

`SolverConfig` 中 `name` 为求解器可执行文件名。`solver.py` 按以下顺序查找：

1. 系统 PATH
2. Python 解释器同级目录（覆盖 conda/venv 场景，无需手动设 PATH）

若均未找到，抛出 `SolverUnavailableError`。

## 测试

```bash
PYTHONPATH=src python -m pytest -v   # 14 tests
```

| 文件 | 测试内容 |
|------|---------|
| `test_kinetics.py` | IDAES 参数保真、Arrhenius 参考值、活化能符号 |
| `test_properties.py` | 水物性物理合理性、入口气液密度范围 |
| `test_model.py` | 模型构建与离散化、等温模式无 dT/dz |
| `test_calibration.py` | U 为变量、缺面积报错、模式校验、化学计量守恒、U>0、冷却符号、网格无关性 |

## 来源追溯

IDAES 源文件归档于 `idaes_plug_flow_reactor_doc/`：

- `plug_flow_reactor_doc.ipynb` — IDAES 教学 Notebook
- `plug_flow_reactor_testing.ipynb` — IDAES 测试 Notebook
- `egprod_ideal.py` — 物性包（密度、热容）
- `egprod_reaction.py` — 动力学参数
- `egprod_flowsheet.png` — 流程图

## 约束与局限

- 恒密度假设（`constant_density=True`），不支持变密度
- OCFE 离散（`LAGRANGE-RADAU`），不支持有限差分
- 仅支持管式反应器几何（一维）
- 入口边界条件固定（无回流/循环）
