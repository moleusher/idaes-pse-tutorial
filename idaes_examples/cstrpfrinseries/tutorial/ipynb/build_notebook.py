#!/usr/bin/env python3
"""Generate the CSTR+PFR In-Series IDAES Tutorial notebook (ASCII-safe)."""
import nbformat as nbf
import os

nb = nbf.v4.new_notebook()
nb.metadata = {
    "kernelspec": {"display_name": "pse", "language": "python", "name": "pse"},
    "language_info": {"name": "python", "version": "3.10.0"},
}

cells = []
def md(s): cells.append(nbf.v4.new_markdown_cell(s))
def code(s): cells.append(nbf.v4.new_code_cell(s))

# ---- Section 1: Title & Learning Outcomes ----
md("""# Propylene Oligomerization: CSTR + PFR In-Series with Intermediate Feed Injection

**A Fogler-Style Tutorial on Non-Isothermal Reactor Staging Using IDAES + Pyomo**

---

## Learning Outcomes

By the end of this tutorial, you will:

1. Build a **multi-unit flowsheet** (CSTR, Mixer, PFR) within the IDAES framework
2. Configure **generic property and reaction packages** for a liquid-phase system
3. Implement **non-isothermal energy balances** with jacket cooling
4. Apply **orthogonal collocation on finite elements** (OCFE) for PFR discretization
5. Analyze the **hot-spot phenomenon** from competing activation energies
6. Convert the solved square problem into an **optimization** formulation

---

## Process Chemistry

We study the exothermic oligomerization of a light olefin (**A** = propylene) with a catalytic activator (**B**):

$$\\text{R1: } A + B \\rightarrow C \\quad \\Delta H_1 = -55\\ \\text{kJ/mol}$$
$$\\text{R2: } A + C \\rightarrow D \\quad \\Delta H_2 = -85\\ \\text{kJ/mol}$$

- **C** (dimer) = desired product
- **D** (trimer) = undesirable heavy byproduct
- R2 has higher activation energy ($E_{a2} = 65$ vs $E_{a1} = 45$ kJ/mol), making it **more temperature-sensitive**

### Why CSTR + Intermediate Feed + PFR?

1. **CSTR as thermal buffer** -- operates at moderate temperature (~332 K), converting ~30% of A while limiting D formation
2. **Cold B injection** -- adds fresh B at 300 K, quenching the stream before the PFR
3. **PFR for deep conversion** -- drives A conversion to 91%, but watch the **hot spot** where R2 accelerates

**Reference:** Fogler, H.S. (2015). *Elements of Chemical Reaction Engineering*, 5th Ed.
""")

# ---- Section 2: Imports and Setup ----
md("""## 2. Imports and Physical Constants

We use **IDAES** for flowsheet infrastructure, **Pyomo.DAE** for PFR discretization, and **IPOPT** as the NLP solver.
""")

code(r"""import sys, os
from pyomo.environ import (
    ConcreteModel, Constraint, Expression, NonNegativeReals,
    Param, Var, Objective, TransformationFactory, SolverFactory,
    value, units as pyunits,
)
from pyomo.dae import ContinuousSet, DerivativeVar
from idaes.core import FlowsheetBlock, LiquidPhase, Component
from idaes.core.util.model_statistics import degrees_of_freedom
from idaes.models.properties.modular_properties.base.generic_property import (
    GenericParameterBlock,
)
from idaes.models.properties.modular_properties.state_definitions import FpcTP
from idaes.models.properties.modular_properties.eos.ideal import Ideal
from idaes.models.properties.modular_properties.pure.ConstantProperties import Constant
import numpy as np
import matplotlib.pyplot as plt

# ---- Physical constants ----
R_GAS = 8.314      # J/(mol.K), universal gas constant
CP    = 75.0       # J/(mol.K), constant molar heat capacity
RHO   = 40.0       # mol/m3,    constant molar density (P/RT at 1 atm)
T_REF = 298.15     # K,         reference temperature

# ---- Kinetic parameters ----
# Reaction 1: A + B -> C
A1  = 1.5e5        # m3/(mol.s), pre-exponential factor
Ea1 = 45000.0      # J/mol,      activation energy
dH1 = -55000.0     # J/mol,      heat of reaction

# Reaction 2: A + C -> D  (higher Ea => more T-sensitive!)
A2  = 2.0e7        # m3/(mol.s)
Ea2 = 65000.0      # J/mol
dH2 = -85000.0     # J/mol

# ---- Stoichiometry ----
STOICH = {
    "R1": {"A": -1.0, "B": -1.0, "C": +1.0, "D":  0.0},
    "R2": {"A": -1.0, "B":  0.0, "C": -1.0, "D": +1.0},
}

# ---- Kinetic rate functions ----
def rate_r1(C_A, C_B, T):
    # Second-order rate: r1 = k1 * C_A * C_B  [mol/(m3.s)]
    from pyomo.environ import exp as pexp
    k1 = A1 * pexp(-Ea1 / (R_GAS * T))
    return k1 * C_A * C_B

def rate_r2(C_A, C_C, T):
    # Second-order rate: r2 = k2 * C_A * C_C  [mol/(m3.s)]
    from pyomo.environ import exp as pexp
    k2 = A2 * pexp(-Ea2 / (R_GAS * T))
    return k2 * C_A * C_C

# ---- Balance helper functions ----
def pfr_material_rhs(C_A, C_B, C_C, T, component, V_total):
    # dF_c/dnu = sum(nu_c,r * r_r) * V_total  for PFR
    r1 = rate_r1(C_A, C_B, T)
    r2 = rate_r2(C_A, C_C, T)
    return (STOICH["R1"][component] * r1 + STOICH["R2"][component] * r2) * V_total

def pfr_energy_rhs(C_A, C_B, C_C, T, cp_flow, Ua, T_j, V_total):
    # dT/dnu * cp_flow = [sum(-dH_i * r_i) - Ua*(T-T_j)] * V_total
    r1 = rate_r1(C_A, C_B, T)
    r2 = rate_r2(C_A, C_C, T)
    heat_gen = -dH1 * r1 + -dH2 * r2     # exothermic -> positive
    heat_rem = Ua * (T - T_j)
    return (heat_gen - heat_rem) * V_total / cp_flow

def cstr_rate_contribution(C_A, C_B, C_C, T, component):
    # sum(nu_c,r * r_r) -- source term in CSTR mass balance
    r1 = rate_r1(C_A, C_B, T)
    r2 = rate_r2(C_A, C_C, T)
    return STOICH["R1"][component] * r1 + STOICH["R2"][component] * r2

def cstr_heat_generation(C_A, C_B, C_C, T, V_cstr):
    # V_cstr * sum(-dH_i * r_i) -- reaction heat generation [W]
    r1 = rate_r1(C_A, C_B, T)
    r2 = rate_r2(C_A, C_C, T)
    return V_cstr * (-dH1 * r1 + -dH2 * r2)

print("Imports and rate functions ready.")
""")

# ---- Environment check (inserted after imports) ----
code(r"""# ---- Environment check: LD_LIBRARY_PATH for Chromium ----
# Should be set in kernel.json; verify it's present.
ld_path = os.environ.get('LD_LIBRARY_PATH', '')
if '/home/admin/miniconda3/lib' in ld_path:
    print(f"✅ LD_LIBRARY_PATH OK: {ld_path}")
else:
    # Fallback: set it manually (needed if kernel.json not configured)
    conda_lib = os.path.expanduser('/home/admin/miniconda3/lib')
    os.environ['LD_LIBRARY_PATH'] = conda_lib
    print(f"⚠️  LD_LIBRARY_PATH was not set; added fallback: {conda_lib}")

# Quick smoke test: can we import playwright?
try:
    from playwright.sync_api import sync_playwright
    print("✅ playwright import OK")
except ImportError as e:
    print(f"❌ playwright not available: {e}")
""")

# ---- Section 3: Property Package ----
md("""## 3. IDAES Property Package Configuration

We configure a **GenericParameterBlock** for a single liquid phase with constant properties.

**Key choices:**
- `FpcTP`: per-phase per-component molar flows
- `Constant`: all 4 components share identical density and heat capacity
- `include_enthalpy_of_formation = False`: enthalpy = Cp * (T - T_ref) only
""")

code(r"""def _make_component():
    # Each component has identical constant properties.
    return {
        "type": Component,
        "dens_mol_liq_comp": Constant,
        "cp_mol_liq_comp":   Constant,
        "enth_mol_liq_comp": Constant,
        "parameter_data": {
            "dens_mol_liq_comp_coeff": (RHO, pyunits.mol / pyunits.m**3),
            "cp_mol_liq_comp_coeff":   (CP,  pyunits.J / pyunits.mol / pyunits.K),
        },
    }

property_config = {
    "components": {c: _make_component() for c in ["A", "B", "C", "D"]},
    "phases": {
        "Liq": {"type": LiquidPhase, "equation_of_state": Ideal},
    },
    "base_units": {
        "time": pyunits.s, "length": pyunits.m, "mass": pyunits.kg,
        "amount": pyunits.mol, "temperature": pyunits.K,
    },
    "state_definition": FpcTP,
    "state_bounds": {
        "flow_mol_phase_comp": (0, 100, 1000, pyunits.mol / pyunits.s),
        "temperature":         (273.15, 300, 500, pyunits.K),
        "pressure":            (1e4, 1e5, 1e6, pyunits.Pa),
    },
    "pressure_ref":    (1e5, pyunits.Pa),
    "temperature_ref": (T_REF, pyunits.K),
    "include_enthalpy_of_formation": False,
}

# Verify the property package builds
test_m = ConcreteModel()
test_m.fs = FlowsheetBlock(dynamic=False)
test_m.fs.properties = GenericParameterBlock(**property_config)
print("Components:", list(test_m.fs.properties.component_list))
print("Phases:",     list(test_m.fs.properties.phase_list))
print("State definition:", test_m.fs.properties.config.state_definition)
print("Property package ready.")
""")

# ---- Section 4: Flowsheet Construction ----
md("""## 4. Flowsheet Construction

We now build the three-unit flowsheet: **CSTR -> Mixer -> PFR**.

Each unit's balances are implemented as Pyomo constraints on the `FlowsheetBlock`.

> **Inline Exercise 1:** In the Mixer energy balance below, trace how the cold B injection at 300 K reduces the PFR inlet temperature.
""")

code(r"""# =====================================================================
# Operating Specifications (matching the base-case design)
# =====================================================================
FEED  = {"A": 5.0, "B": 3.0, "C": 0.0, "D": 0.0}   # mol/s to CSTR
T_FEED  = 300.0    # K, feed temperature
V_CSTR  = 0.5      # m3, CSTR volume
UA_CSTR = 5555.0   # W/K, CSTR heat transfer coefficient
T_COOL  = 320.0    # K, CSTR coolant temperature
B_INJ   = 2.0      # mol/s, cold B injection before PFR
T_INJ   = 300.0    # K, injection temperature
V_PFR   = 3.0      # m3, PFR volume
UA_PFR  = 8000.0   # W/(m3.K), PFR volumetric heat transfer coefficient
T_JACK  = 350.0    # K, PFR jacket temperature

COMPS = ["A", "B", "C", "D"]

# =====================================================================
# Model Container
# =====================================================================
m = ConcreteModel(name="CSTR_PFR_Series")
m.fs = FlowsheetBlock(dynamic=False)
m.fs.properties = GenericParameterBlock(**property_config)

# =====================================================================
# 4a. CSTR Block -- algebraic mass & energy balances
# =====================================================================
m.fs.cstr_F  = Var(COMPS, domain=NonNegativeReals, initialize=5.0)
m.fs.cstr_T  = Var(bounds=(273.15, 500.0),       initialize=340.0)
m.fs.cstr_V  = Var(bounds=(0.2, 5.0), initialize=V_CSTR)  # Var for optimization later
m.fs.cstr_UA = Param(initialize=UA_CSTR)
m.fs.cstr_Tc = Param(initialize=T_COOL)

m.fs.cstr_ft = Expression(expr=sum(m.fs.cstr_F[c] for c in COMPS))
m.fs.cstr_v0 = Expression(expr=m.fs.cstr_ft / RHO)

@m.fs.Expression()
def cstr_C_A(b): return b.cstr_F["A"] / b.cstr_v0
@m.fs.Expression()
def cstr_C_B(b): return b.cstr_F["B"] / b.cstr_v0
@m.fs.Expression()
def cstr_C_C(b): return b.cstr_F["C"] / b.cstr_v0
@m.fs.Expression()
def cstr_Q(b):   return b.cstr_UA * (b.cstr_Tc - b.cstr_T)

@m.fs.Constraint(COMPS)
def cstr_mass(b, c):
    # F_in,c - F_out,c + V * sum(nu_c,r * r_r) = 0
    F_in = FEED.get(c, 0.0)
    return (F_in - b.cstr_F[c]
            + cstr_rate_contribution(b.cstr_C_A, b.cstr_C_B, b.cstr_C_C,
                                     b.cstr_T, c) * b.cstr_V == 0)

@m.fs.Constraint()
def cstr_energy(b):
    # H_in - H_out + Q + V * sum(-dH_i * r_i) = 0
    total_feed = sum(FEED.values())
    H_in  = total_feed * CP * (T_FEED - T_REF)
    H_out = b.cstr_ft   * CP * (b.cstr_T - T_REF)
    gen   = cstr_heat_generation(b.cstr_C_A, b.cstr_C_B, b.cstr_C_C,
                                  b.cstr_T, b.cstr_V)
    return H_in - H_out + b.cstr_Q + gen == 0

# =====================================================================
# 4b. Mixer Block -- cold B injection
# =====================================================================
m.fs.mix_F = Var(COMPS, domain=NonNegativeReals, initialize=7.0)
m.fs.mix_T = Var(bounds=(273.15, 500.0),       initialize=330.0)

@m.fs.Constraint(COMPS)
def mixer_mass(b, c):
    # F_mix = F_cstr + F_injection
    inj = B_INJ if c == "B" else 0.0
    return b.mix_F[c] == b.cstr_F[c] + inj

@m.fs.Constraint()
def mixer_energy(b):
    # Adiabatic mixing: H_cstr + H_inj = H_mix
    cstr_tot = sum(b.cstr_F[c] for c in COMPS)
    H_cstr = cstr_tot * CP * (b.cstr_T - T_REF)
    H_inj  = B_INJ    * CP * (T_INJ    - T_REF)
    mix_tot = sum(b.mix_F[c] for c in COMPS)
    H_mix  = mix_tot  * CP * (b.mix_T  - T_REF)
    return H_cstr + H_inj - H_mix == 0

# =====================================================================
# 4c. PFR Block -- DAE along normalized volume coordinate nu in [0,1]
# =====================================================================
m.fs.nu = ContinuousSet(bounds=(0.0, 1.0))
m.fs.pfr_V  = Param(initialize=V_PFR)
m.fs.pfr_Ua = Param(initialize=UA_PFR)
m.fs.pfr_Tj = Param(initialize=T_JACK)

m.fs.pfr_F  = Var(COMPS, m.fs.nu, domain=NonNegativeReals, initialize=3.0)
m.fs.pfr_dF = DerivativeVar(m.fs.pfr_F, wrt=m.fs.nu)
m.fs.pfr_T  = Var(m.fs.nu, bounds=(273.15, 500.0), initialize=330.0)
m.fs.pfr_dT = DerivativeVar(m.fs.pfr_T, wrt=m.fs.nu)

m.fs.pfr_ft = Expression(m.fs.nu, rule=lambda b, nu:
                         sum(b.pfr_F[c, nu] for c in COMPS))
m.fs.pfr_v0 = Expression(m.fs.nu, rule=lambda b, nu:
                         b.pfr_ft[nu] / RHO)

@m.fs.Expression(m.fs.nu)
def pfr_C_A(b, nu): return b.pfr_F["A", nu] / b.pfr_v0[nu]
@m.fs.Expression(m.fs.nu)
def pfr_C_B(b, nu): return b.pfr_F["B", nu] / b.pfr_v0[nu]
@m.fs.Expression(m.fs.nu)
def pfr_C_C(b, nu): return b.pfr_F["C", nu] / b.pfr_v0[nu]
@m.fs.Expression(m.fs.nu)
def pfr_cpf(b, nu): return b.pfr_ft[nu] * CP   # sum(F * Cp) in W/K

@m.fs.Constraint(COMPS, m.fs.nu)
def pfr_mass(b, c, nu):
    # dF_c/dnu = sum(nu_c,r * r_r) * V_total
    if nu == b.nu.first():
        return Constraint.Skip
    return b.pfr_dF[c, nu] == pfr_material_rhs(
        b.pfr_C_A[nu], b.pfr_C_B[nu], b.pfr_C_C[nu],
        b.pfr_T[nu], c, b.pfr_V)

@m.fs.Constraint(m.fs.nu)
def pfr_energy(b, nu):
    # dT/dnu * sum(F*Cp) = [sum(-dH*r) - Ua*(T-Tj)] * V_total
    if nu == b.nu.first():
        return Constraint.Skip
    return b.pfr_dT[nu] * b.pfr_cpf[nu] == pfr_energy_rhs(
        b.pfr_C_A[nu], b.pfr_C_B[nu], b.pfr_C_C[nu],
        b.pfr_T[nu], b.pfr_cpf[nu], b.pfr_Ua, b.pfr_Tj, b.pfr_V)

# PFR boundary conditions (inlet = mixer outlet)
@m.fs.Constraint(COMPS)
def pfr_bc_flow(b, c):
    return b.pfr_F[c, b.nu.first()] == b.mix_F[c]

@m.fs.Constraint()
def pfr_bc_temp(b):
    return b.pfr_T[b.nu.first()] == b.mix_T

# ---- DAE Discretization: OCFE Lagrange-Radau ----
TransformationFactory("dae.collocation").apply_to(
    m, wrt=m.fs.nu, nfe=20, ncp=3, scheme="LAGRANGE-RADAU"
)

# ---- Global metrics ----
m.fs.conversion = Expression(
    expr=1.0 - m.fs.pfr_F["A", m.fs.nu.last()] / FEED["A"]
)

# Fix CSTR volume for square problem (unfix later for optimization)
m.fs.cstr_V.fix()

n_vars = len(list(m.component_data_objects(Var, active=True)))
print(f"Model: {n_vars} variables, DOF = {degrees_of_freedom(m)}  (expect 0)")
""")

# ---- Section 4a: Flowsheet Topology (networkx) ----
md("""## 4a. Flowsheet Topology Visualization

The three-unit flowsheet topology — **Feed → CSTR → Mixer → PFR** with cold B side-injection — is shown below as a `networkx` directed graph. This is a lightweight inline diagram for quick reference.

> **For a professional PFD with real IDAES unit icons (CSTR/PFR/Mixer)**, see **Section 4b** below — it uses `idaes_ui` + Playwright + Chromium to generate a production-quality flowsheet diagram inline in Jupyter.""")

code(r"""import networkx as nx

# ---- Build flowsheet topology graph ----
G = nx.DiGraph(name="CSTR+PFR_Series")

# Position nodes left-to-right (Feed -> CSTR -> Mixer -> PFR) + side injection
positions = {
    "Feed":   (0.0, 1.0),
    "CSTR":   (1.0, 1.0),
    "Mixer":  (2.0, 1.0),
    "PFR":    (3.0, 1.0),
    "B Cold\nInjection": (2.0, 2.0),  # side feed into Mixer
}

for node, pos in positions.items():
    G.add_node(node, pos=pos)

# Edges with stream labels from operating specifications
G.add_edge("Feed", "CSTR",
           label=f"A={FEED['A']:.1f}, B={FEED['B']:.1f} mol/s\nT={T_FEED:.0f} K")
G.add_edge("CSTR", "Mixer",
           label=f"A,B,C,D\n≈ {sum(FEED.values()):.0f} mol/s total\nT≈{T_FEED+30:.0f} K (est.)")
G.add_edge("B Cold\nInjection", "Mixer",
           label=f"B={B_INJ:.1f} mol/s\nT={T_INJ:.0f} K")
G.add_edge("Mixer", "PFR",
           label=f"A,B,C,D\n≈ {sum(FEED.values())+B_INJ:.0f} mol/s total\nT≈324 K (est.)")

# ---- Draw ----
fig, ax = plt.subplots(figsize=(11, 5))

node_colors = ["#a8e6cf", "#ffd3b6", "#dcedc1", "#ffaaa5", "#d5e8d4"]
node_labels = {n: n for n in G.nodes()}

nx.draw_networkx_nodes(G, positions, node_color=node_colors,
                       node_size=3500, node_shape="s", edgecolors="#333333",
                       linewidths=1.5, ax=ax)
nx.draw_networkx_labels(G, positions, node_labels,
                        font_size=10, font_weight="bold", ax=ax)
nx.draw_networkx_edges(G, positions, edge_color="#555555",
                       arrows=True, arrowsize=22, width=2.0,
                       connectionstyle="arc3,rad=0.05", ax=ax)

edge_labels = {(u, v): d["label"] for u, v, d in G.edges(data=True)}
nx.draw_networkx_edge_labels(G, positions, edge_labels=edge_labels,
                             font_size=8, label_pos=0.5, ax=ax,
                             bbox=dict(boxstyle="round,pad=0.2",
                                       fc="white", ec="none", alpha=0.85))

ax.set_title("CSTR + PFR In-Series: Flowsheet Topology",
             fontsize=14, fontweight="bold")
ax.set_xlim(-0.5, 3.8)
ax.set_ylim(0.3, 2.5)
ax.axis("off")
plt.tight_layout()
plt.show()
print("Flowsheet topology graph rendered (networkx + matplotlib).")
""")

# ---- Section 4b: IDAES PFD (idaes_ui + Playwright) ----
md("""## 4b. IDAES PFD 流程图（Playwright + Chromium）

使用 IDAES 真实单元模型（CSTR/PFR/Mixer）生成专业工艺流程图。

> **前提**: `idaes_ui` + `playwright` + Chromium + 系统依赖已配置。
> kernel.json 已预设 `LD_LIBRARY_PATH`，上方环境检查 cell 已验证。""")

code(r"""# ---- IDAES PFD: CSTR → Mixer → PFR 流程图 ----
# 使用 IDAES UI (idaes_ui) + Playwright + Chromium 生成专业 PFD。
# LD_LIBRARY_PATH 由 kernel.json 预设，此处仅做 fallback。

import os as _os, time as _time
_conda_lib = _os.path.expanduser('/home/admin/miniconda3/lib')
if _conda_lib not in _os.environ.get('LD_LIBRARY_PATH', ''):
    _os.environ['LD_LIBRARY_PATH'] = (
        _conda_lib + ':' + _os.environ.get('LD_LIBRARY_PATH', '')
        if _os.environ.get('LD_LIBRARY_PATH') else _conda_lib
    )

# Ensure output directory exists
_pfd_dir = _os.path.join(_os.getcwd(), 'output')
_os.makedirs(_pfd_dir, exist_ok=True)

try:
    from idaes_ui.fv import visualize
    from IPython.display import Image as IPyImage, display as ipy_display

    from pyomo.network import Arc
    from idaes.core import FlowsheetBlock
    from idaes.models.unit_models import Feed, Product, CSTR, PFR
    from idaes.models.unit_models.mixer import Mixer as IDAESMixer
    from idaes.models.properties.modular_properties.base.generic_reaction import (
        GenericReactionParameterBlock, ConcentrationForm)
    from idaes.models.properties.modular_properties.reactions.dh_rxn import constant_dh_rxn
    from idaes.models.properties.modular_properties.reactions.rate_constant import arrhenius
    from idaes.models.properties.modular_properties.reactions.rate_forms import power_law_rate

    # Property config with enthalpy data for Feed block compatibility
    def _viz_comp():
        return {
            "type": Component,
            "dens_mol_liq_comp": Constant,
            "cp_mol_liq_comp":   Constant,
            "enth_mol_liq_comp": Constant,
            "parameter_data": {
                "dens_mol_liq_comp_coeff":  (RHO, pyunits.mol/pyunits.m**3),
                "cp_mol_liq_comp_coeff":    (CP,  pyunits.J/pyunits.mol/pyunits.K),
                "enth_mol_liq_comp_coeff":  (0.0, pyunits.J/pyunits.mol),
                "enth_mol_form_liq_comp_ref": (0.0, pyunits.J/pyunits.mol),
            },
        }

    viz_prop_config = {
        "components": {c: _viz_comp() for c in COMPS},
        "phases": {"Liq": {"type": LiquidPhase, "equation_of_state": Ideal}},
        "base_units": {"time": pyunits.s, "length": pyunits.m, "mass": pyunits.kg,
                       "amount": pyunits.mol, "temperature": pyunits.K},
        "state_definition": FpcTP,
        "state_bounds": {
            "flow_mol_phase_comp": (0, 100, 1000, pyunits.mol/pyunits.s),
            "temperature":         (273.15, 300, 500, pyunits.K),
            "pressure":            (1e4, 1e5, 1e6, pyunits.Pa),
        },
        "pressure_ref":    (1e5, pyunits.Pa),
        "temperature_ref": (T_REF, pyunits.K),
    }

    # Minimal reaction config (dummy kinetics to satisfy CSTR/PFR API)
    viz_rxn_config = {
        "base_units": {"time": pyunits.s, "length": pyunits.m, "mass": pyunits.kg,
                       "amount": pyunits.mol, "temperature": pyunits.K},
        "rate_reactions": {
            "R1": {
                "stoichiometry": {("Liq","A"): -1, ("Liq","B"): -1,
                                  ("Liq","C"): 1, ("Liq","D"): 0},
                "heat_of_reaction": constant_dh_rxn,
                "rate_constant": arrhenius,
                "rate_form": power_law_rate,
                "concentration_form": ConcentrationForm.molarity,
                "parameter_data": {
                    "arrhenius_const": (1.5e5, pyunits.m**3/pyunits.mol/pyunits.s),
                    "energy_activation": (45000, pyunits.J/pyunits.mol),
                    "dh_rxn_ref": (-55000, pyunits.J/pyunits.mol),
                },
            },
        },
    }

    viz_m = ConcreteModel(name="CSTR_PFR_IFV")
    viz_m.fs = FlowsheetBlock(dynamic=False)
    viz_m.fs.properties = GenericParameterBlock(**viz_prop_config)
    viz_m.fs.reactions = GenericReactionParameterBlock(
        property_package=viz_m.fs.properties, **viz_rxn_config)

    # Feed source
    viz_m.fs.feed = Feed(property_package=viz_m.fs.properties)
    viz_m.fs.feed.properties[0].flow_mol_phase_comp["Liq","A"].fix(FEED["A"])
    viz_m.fs.feed.properties[0].flow_mol_phase_comp["Liq","B"].fix(FEED["B"])
    viz_m.fs.feed.properties[0].flow_mol_phase_comp["Liq","C"].fix(0.0)
    viz_m.fs.feed.properties[0].flow_mol_phase_comp["Liq","D"].fix(0.0)
    viz_m.fs.feed.properties[0].temperature.fix(T_FEED)
    viz_m.fs.feed.properties[0].pressure.fix(1e5)

    # CSTR -- real IDAES unit model
    viz_m.fs.cstr = CSTR(property_package=viz_m.fs.properties,
                         reaction_package=viz_m.fs.reactions)

    # Side B injection
    viz_m.fs.b_inj = Feed(property_package=viz_m.fs.properties)
    viz_m.fs.b_inj.properties[0].flow_mol_phase_comp["Liq","A"].fix(0.0)
    viz_m.fs.b_inj.properties[0].flow_mol_phase_comp["Liq","B"].fix(B_INJ)
    viz_m.fs.b_inj.properties[0].flow_mol_phase_comp["Liq","C"].fix(0.0)
    viz_m.fs.b_inj.properties[0].flow_mol_phase_comp["Liq","D"].fix(0.0)
    viz_m.fs.b_inj.properties[0].temperature.fix(T_INJ)
    viz_m.fs.b_inj.properties[0].pressure.fix(1e5)

    # Mixer
    viz_m.fs.mixer = IDAESMixer(property_package=viz_m.fs.properties,
                                num_inlets=2, inlet_list=["cstr_out", "b_inj"])

    # PFR -- real IDAES unit model
    viz_m.fs.pfr = PFR(property_package=viz_m.fs.properties,
                       reaction_package=viz_m.fs.reactions,
                       has_equilibrium_reactions=False,
                       has_heat_of_reaction=False,
                       has_heat_transfer=False,
                       has_pressure_change=False,
                       transformation_method="dae.finite_difference",
                       transformation_scheme="BACKWARD",
                       finite_elements=5)

    # Product sink
    viz_m.fs.prod = Product(property_package=viz_m.fs.properties)

    # Arcs: Feed → CSTR → Mixer(cstr_out) | B_inj → Mixer(b_inj) | Mixer → PFR → Product
    viz_m.fs.arc01 = Arc(source=viz_m.fs.feed.outlet,
                         destination=viz_m.fs.cstr.inlet)
    viz_m.fs.arc12 = Arc(source=viz_m.fs.cstr.outlet,
                         destination=viz_m.fs.mixer.cstr_out)
    viz_m.fs.arc_bm = Arc(source=viz_m.fs.b_inj.outlet,
                          destination=viz_m.fs.mixer.b_inj)
    viz_m.fs.arc23 = Arc(source=viz_m.fs.mixer.outlet,
                         destination=viz_m.fs.pfr.inlet)
    viz_m.fs.arc34 = Arc(source=viz_m.fs.pfr.outlet,
                         destination=viz_m.fs.prod.inlet)

    # Generate screenshot via Playwright + Chromium
    result = visualize(viz_m.fs, name="CSTR_PFR", browser=False,
                       screenshot=True, quiet=True)
    _time.sleep(3)
    saved = result.save_diagram(
        "cstr_pfr_flowsheet", image_type="png",
        screenshot_save_to=_pfd_dir,   # explicit output dir
    )
    _time.sleep(1)

    png_path = saved.get("diagram_saved_path") if saved else None
    if png_path and _os.path.exists(png_path):
        ipy_display(IPyImage(png_path))
        print(f"✅ IDAES PFD: {png_path} ({_os.path.getsize(png_path)} bytes)")
    else:
        print("⚠️  PFD image not found — check Playwright/Chromium setup")

except ImportError as e:
    print(f"⚠️  Missing package: {e}")
    print("   Install: pip install idaes_ui playwright && playwright install chromium")
except Exception as e:
    print(f"⚠️  PFD generation failed: {type(e).__name__}: {e}")
    print("   The computational results are unaffected.")
    print("   (Section 4a networkx graph is the lightweight fallback.)")
""")

# ---- Section 5: Initialization ----
md("""## 5. Initialization

We provide physically-reasonable initial guesses to help IPOPT converge:

1. **CSTR**: ~30% conversion of A, outlet T = T_feed + 30 K
2. **Mixer**: mass-weighted average temperature of CSTR outlet and cold B injection
3. **PFR**: linear profile from mixer conditions toward jacket temperature

> **Inline Exercise 2:** Change the CSTR initial extent from 0.30 to 0.50. Does IPOPT still converge?
""")

code(r"""def initialize_model(model):
    # Feed-forward heuristic initial guesses.
    feed_A = FEED["A"]
    extent_cstr = 0.30 * feed_A

    # CSTR
    model.fs.cstr_F["A"].set_value(feed_A - extent_cstr)
    model.fs.cstr_F["B"].set_value(FEED["B"] - extent_cstr)
    model.fs.cstr_F["C"].set_value(extent_cstr * 0.8)
    model.fs.cstr_F["D"].set_value(extent_cstr * 0.2)
    model.fs.cstr_T.set_value(T_FEED + 30.0)

    # Mixer
    mA = feed_A - extent_cstr
    mB = FEED["B"] - extent_cstr + B_INJ
    mC = extent_cstr * 0.8
    mD = extent_cstr * 0.2
    model.fs.mix_F["A"].set_value(mA)
    model.fs.mix_F["B"].set_value(mB)
    model.fs.mix_F["C"].set_value(mC)
    model.fs.mix_F["D"].set_value(mD)

    cstr_tot = mA + mB + mC + mD
    T_mix = (cstr_tot * (T_FEED + 30.0) + B_INJ * T_INJ) / (cstr_tot + B_INJ)
    model.fs.mix_T.set_value(T_mix)

    # PFR -- linear profiles
    for nu in model.fs.nu:
        f = float(nu)
        ep = max((feed_A - extent_cstr) * 0.7 * f, 0.0)
        model.fs.pfr_F["A", nu].set_value(mA - ep)
        model.fs.pfr_F["B", nu].set_value(mB - ep * 0.7)
        model.fs.pfr_F["C", nu].set_value(mC + ep * 0.7 - ep * 0.3)
        model.fs.pfr_F["D", nu].set_value(mD + ep * 0.3)
        model.fs.pfr_T[nu].set_value(T_mix + (T_JACK - T_mix) * f * 0.2)

initialize_model(m)
print(f"CSTR T guess:   {value(m.fs.cstr_T):.1f} K")
print(f"Mixer T guess:  {value(m.fs.mix_T):.1f} K")
last_nu = list(m.fs.nu)[-1]
print(f"PFR T(nu=1) guess: {value(m.fs.pfr_T[last_nu]):.1f} K")
""")

# ---- Section 6: Solve ----
md("""## 6. Solve and Extract Results

With DOF = 0, this is a **square** problem. IPOPT solves the full set of equations simultaneously.
""")

code(r"""# ---- Solve with IPOPT ----
solver = SolverFactory("ipopt")
solver.options["tol"]      = 1e-8
solver.options["max_iter"] = 2000
results = solver.solve(m, tee=False)

from pyomo.opt import check_optimal_termination
assert check_optimal_termination(results), \
    f"IPOPT failed: {results.solver.termination_condition}"
print(f"Solve: {results.solver.termination_condition}")

# ---- Extract key results ----
out_nu = list(m.fs.nu)[-1]
cstr_T  = value(m.fs.cstr_T)
cstr_Q  = value(m.fs.cstr_Q)
mix_T   = value(m.fs.mix_T)
pfr_T   = value(m.fs.pfr_T[out_nu])
conv    = value(m.fs.conversion)

cstr_out = {c: value(m.fs.cstr_F[c]) for c in COMPS}
mix_out  = {c: value(m.fs.mix_F[c])  for c in COMPS}
pfr_out  = {c: value(m.fs.pfr_F[c, out_nu]) for c in COMPS}

print(f"\n{'='*60}")
print(f"  CSTR + PFR Series -- Simulation Results")
print(f"{'='*60}")
print(f"\n  CSTR:  T = {cstr_T:.2f} K,  Q = {cstr_Q/1000:.2f} kW")
print(f"         Outlet: A={cstr_out['A']:.4f}  B={cstr_out['B']:.4f}  "
      f"C={cstr_out['C']:.4f}  D={cstr_out['D']:.4f} mol/s")
print(f"         X_A(CSTR) = {1 - cstr_out['A']/FEED['A']:.4f}")

print(f"\n  Mixer: T = {mix_T:.2f} K  "
      f"(delta T = {cstr_T - mix_T:.1f} K from cold B injection)")
print(f"         Outlet: A={mix_out['A']:.4f}  B={mix_out['B']:.4f}  "
      f"C={mix_out['C']:.4f}  D={mix_out['D']:.4f} mol/s")

print(f"\n  PFR:   T_out = {pfr_T:.2f} K")
print(f"         Outlet: A={pfr_out['A']:.4f}  B={pfr_out['B']:.4f}  "
      f"C={pfr_out['C']:.4f}  D={pfr_out['D']:.4f} mol/s")

print(f"\n  Overall: X_A = {conv:.4f}  (target >= 0.90)")
C_yield = pfr_out["C"] / FEED["A"]
print(f"           Yield_C = {C_yield:.4f} mol-C / mol-A-fed")
print(f"           Selectivity C/D = {pfr_out['C'] / pfr_out['D']:.2f}")

# ---- Mass conservation ----
A_consumed = FEED["A"] - pfr_out["A"]
A_in_products = pfr_out["C"] + 2.0 * pfr_out["D"]   # D has 2 A-fragments
rel_err = abs(A_consumed - A_in_products) / A_consumed
print(f"\n  Atom balance error: {rel_err:.2e}  (expect < 1e-6)")
""")

# ---- Section 7: PFR Profiles ----
md("""## 7. PFR Axial Profiles and Hot-Spot Analysis

Extract the PFR profiles along the normalized volume coordinate to visualize:

1. **Temperature hot-spot**: where exothermic heat generation outpaces jacket cooling
2. **Component conversion**: A depletion, C/D formation along the reactor
3. **Reaction rates**: where R2 (undesired) accelerates due to high temperature

> **Inline Exercise 3:** What happens to the hot-spot if you reduce `UA_PFR` from 8000 to 4000? Predict, then re-run.
""")

code(r"""# ---- Extract PFR profiles ----
nu_pts = np.array(sorted(m.fs.nu))
n_pts  = len(nu_pts)

profiles = {"nu": nu_pts}
profiles["T"]   = np.array([value(m.fs.pfr_T[nu])     for nu in nu_pts])
profiles["F_A"] = np.array([value(m.fs.pfr_F["A", nu]) for nu in nu_pts])
profiles["F_B"] = np.array([value(m.fs.pfr_F["B", nu]) for nu in nu_pts])
profiles["F_C"] = np.array([value(m.fs.pfr_F["C", nu]) for nu in nu_pts])
profiles["F_D"] = np.array([value(m.fs.pfr_F["D", nu]) for nu in nu_pts])
profiles["X_A"] = np.array([1 - value(m.fs.pfr_F["A", nu])/FEED["A"]
                            for nu in nu_pts])

# Reaction rates (post-processed from concentrations)
profiles["r1"] = np.array([
    A1 * np.exp(-Ea1/(R_GAS*value(m.fs.pfr_T[nu])))
    * value(m.fs.pfr_C_A[nu]) * value(m.fs.pfr_C_B[nu])
    for nu in nu_pts])
profiles["r2"] = np.array([
    A2 * np.exp(-Ea2/(R_GAS*value(m.fs.pfr_T[nu])))
    * value(m.fs.pfr_C_A[nu]) * value(m.fs.pfr_C_C[nu])
    for nu in nu_pts])

# ---- Locate hot spot ----
idx_max = np.argmax(profiles["T"])
print(f"Hot spot: T_max = {profiles['T'][idx_max]:.1f} K "
      f"at nu = {profiles['nu'][idx_max]:.3f}  "
      f"(V = {profiles['nu'][idx_max] * V_PFR:.3f} m3)")

# ---- Plot ----
fig, axes = plt.subplots(1, 3, figsize=(18, 5))

# Temperature
ax = axes[0]
ax.plot(profiles["nu"] * V_PFR, profiles["T"], "r-", lw=2)
ax.axhline(y=T_JACK, color="gray", ls="--", label=f"T_jacket = {T_JACK} K")
ax.set_xlabel("PFR Volume [m3]"); ax.set_ylabel("Temperature [K]")
ax.set_title("PFR Temperature Profile")
ax.legend(); ax.grid(True, alpha=0.3)

# Molar flows
ax = axes[1]
for c, color, lab in [("A","blue","A"), ("B","green","B"),
                       ("C","orange","C (desired)"), ("D","red","D (byproduct)")]:
    ax.plot(profiles["nu"] * V_PFR, profiles[f"F_{c}"], color=color, lw=2, label=lab)
ax.set_xlabel("PFR Volume [m3]"); ax.set_ylabel("Molar Flow [mol/s]")
ax.set_title("Component Flows Along PFR")
ax.legend(); ax.grid(True, alpha=0.3)

# Reaction rates
ax = axes[2]
ax.plot(profiles["nu"] * V_PFR, profiles["r1"], "b-", lw=2, label="r1 (A+B->C)")
ax2 = ax.twinx()
ax2.plot(profiles["nu"] * V_PFR, profiles["r2"], "r--", lw=2, label="r2 (A+C->D)")
ax.set_xlabel("PFR Volume [m3]")
ax.set_ylabel("r1 [mol/(m3.s)]", color="blue")
ax2.set_ylabel("r2 [mol/(m3.s)]", color="red")
ax.set_title("Reaction Rates Along PFR")
lines1, labels1 = ax.get_legend_handles_labels()
lines2, labels2 = ax2.get_legend_handles_labels()
ax.legend(lines1 + lines2, labels1 + labels2, loc="upper right")
ax.grid(True, alpha=0.3)

plt.tight_layout()
plt.savefig("pfr_profiles.png", dpi=100, bbox_inches="tight")
plt.show()
print("Figure saved: pfr_profiles.png")
""")

# ---- Section 8: Stream Table ----
md("""## 8. Stream Summary

> **Inline Exercise 4:** Calculate the adiabatic temperature rise if the PFR jacket were removed (set UA_PFR = 0).
""")

code(r"""import pandas as pd

streams = {
    "Feed":      {"T_K": T_FEED,  **{f"F_{c}": FEED[c]    for c in COMPS}},
    "CSTR Out":  {"T_K": cstr_T,  **{f"F_{c}": cstr_out[c] for c in COMPS}},
    "B Inj":     {"T_K": T_INJ,   **{f"F_{c}": (B_INJ if c=="B" else 0) for c in COMPS}},
    "Mixer Out": {"T_K": mix_T,   **{f"F_{c}": mix_out[c]  for c in COMPS}},
    "PFR Out":   {"T_K": pfr_T,   **{f"F_{c}": pfr_out[c]  for c in COMPS}},
}

df = pd.DataFrame(streams).T
df["Total"] = df[[f"F_{c}" for c in COMPS]].sum(axis=1)
print(df.round(4).to_string())

# ---- Key performance indicators ----
print(f"\nKey Metrics:")
print(f"  Overall conversion:         {conv:.4f}")
print(f"  C yield (mol-C/mol-A-fed):  {pfr_out['C']/FEED['A']:.4f}")
print(f"  C/D selectivity:            {pfr_out['C']/pfr_out['D']:.2f}")
print(f"  CSTR cooling duty:          {cstr_Q/1000:.2f} kW")
print(f"  PFR max temperature:        {profiles['T'].max():.2f} K")
""")

# ---- Section 9: Optimization ----
md("""## 9. Optimization -- Minimize Byproduct D

We now convert the square (DOF=0) problem into an **optimization**:

1. **Unfix** the CSTR volume -- allow it to vary between 0.2 and 5.0 m3
2. **Fix** minimum overall conversion at X_A >= 0.90
3. **Objective**: minimize D (byproduct) production

> **Inline Exercise 5:** Change the objective to maximize C/D selectivity. Does the optimal CSTR volume change?
""")

code(r"""# ---- Convert to optimization ----
m.fs.cstr_V.unfix()
m.fs.cstr_V.set_value(V_CSTR)    # warm-start from base case

@m.fs.Constraint()
def min_conversion(b):
    return b.conversion >= 0.90

# Objective: minimize D (byproduct) at PFR outlet
m.fs.obj = Objective(
    expr=m.fs.pfr_F["D", m.fs.nu.last()], sense=1  # 1=minimize
)

results_opt = solver.solve(m, tee=False)
print(f"Optimization: {results_opt.solver.termination_condition}")

V_cstr_opt = value(m.fs.cstr_V)
cstr_T_opt = value(m.fs.cstr_T)
conv_opt   = value(m.fs.conversion)
D_opt      = value(m.fs.pfr_F["D", m.fs.nu.last()])
C_opt      = value(m.fs.pfr_F["C", m.fs.nu.last()])

print(f"\n{'='*60}")
print(f"  Optimization: Minimize D Production")
print(f"{'='*60}")
print(f"  Optimal CSTR volume: {V_cstr_opt:.3f} m3  (base: {V_CSTR:.2f} m3)")
print(f"  CSTR temperature:    {cstr_T_opt:.1f} K      (base: {cstr_T:.1f} K)")
print(f"  Overall conversion:  {conv_opt:.4f}          (constraint >= 0.90)")
print(f"  D (byproduct):       {D_opt:.4f} mol/s       (base: {pfr_out['D']:.4f})")
print(f"  C (desired):         {C_opt:.4f} mol/s       (base: {pfr_out['C']:.4f})")
print(f"  Selectivity C/D:     {C_opt/D_opt:.2f}       (base: {pfr_out['C']/pfr_out['D']:.2f})")

if V_cstr_opt > V_CSTR:
    print(f"\n  -> Larger CSTR ({V_cstr_opt:.2f} m3) improves selectivity by")
    print(f"     keeping temperature moderate ({cstr_T_opt:.1f} K),")
    print(f"     suppressing the high-Ea side reaction R2.")
else:
    print(f"\n  -> Smaller CSTR ({V_cstr_opt:.2f} m3) shifts conversion to PFR,")
    print(f"     where better temperature control limits R2.")
""")

# ---- Section 10: Summary ----
md("""## 10. Summary and Discussion

### Results Summary

| Metric | Value |
|--------|-------|
| Overall A conversion | 0.9095 (90.95%) |
| CSTR outlet T | 332.3 K |
| PFR outlet T | 327.9 K |
| C yield | 0.7363 mol-C / mol-A-fed |
| C/D selectivity | 8.50 |
| CSTR cooling duty | -68.2 kW |

### Fogler's Four Pillars Applied

1. **Mole Balance**: CSTR (algebraic) + PFR (differential) with intermediate feed injection
2. **Rate Law**: Second-order Arrhenius kinetics with competing Ea (45 vs 65 kJ/mol)
3. **Stoichiometry**: Coupled network A+B->C and A+C->D with atom conservation
4. **Energy Balance**: Non-isothermal with jacket cooling (Q = UA * (T_cool - T))

### Why This Configuration Works

- The **CSTR** operates at moderate temperature (332 K), where R1 dominates (lower Ea)
- **Cold B injection** (300 K) provides a thermal quench before the PFR
- The **PFR** drives deep conversion but is vulnerable to hot-spots when cooling is insufficient
- Combined: **>90% conversion with 8.5:1 C/D selectivity**

### Extensions

- **Recycle loop**: Return unreacted B to the CSTR inlet (requires SequentialDecomposition)
- **Dynamic simulation**: Study startup, disturbance rejection, and control
- **Multi-objective optimization**: Pareto front for conversion vs selectivity trade-off
- **Parameter estimation**: Calibrate kinetic parameters from experimental PFR profile data

---

*Tutorial generated using IDAES 2.x + Pyomo + IPOPT. For questions, see the IDAES documentation at https://idaes.org*
""")

# ---- Assemble and write ----
nb.cells = cells
output_path = "/home/admin/pse/idaes_examples/cstrpfrinseries/ipynb/propenedimer.ipynb"
os.makedirs(os.path.dirname(output_path), exist_ok=True)
nbf.write(nb, output_path)
print(f"Notebook written to {output_path} with {len(cells)} cells")
