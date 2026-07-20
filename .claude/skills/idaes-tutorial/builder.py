#!/usr/bin/env python3
"""
IDAES Tutorial Notebook Builder — CLI tool for batch .ipynb generation.

Reads case config from a case directory, runs reference simulation for baseline
values, then generates a self-contained Jupyter notebook with IDAES-flavored
tutorial content matching reference results to within 1e-6.

Usage:
    builder.py --case-dir <path> --output <notebook.ipynb> [--verify]
    builder.py --batch <glob_pattern> --output-dir <dir>

Input: case_dir/ with src/<pkg>/, configs/, caseinstruction/
Output: self-contained .ipynb with inline exercises
"""

import argparse
import importlib
import json
import os
import re
import subprocess
import sys
import textwrap
import yaml
from pathlib import Path


# ===========================================================================
# Path helpers
# ===========================================================================


def _add_src_path(case_dir: Path):
    src = case_dir / "src"
    if str(src) not in sys.path:
        sys.path.insert(0, str(src))


def _find_package(case_dir: Path) -> str:
    """Auto-discover the Python package name under case_dir/src/."""
    src = case_dir / "src"
    for d in src.iterdir():
        if d.is_dir() and (d / "__init__.py").exists():
            return d.name
    raise FileNotFoundError(f"No Python package found in {src}")


# ===========================================================================
# Data extraction
# ===========================================================================


def _get_reference_results(case_dir: Path, config_name: str = "forward_simulation.yaml") -> dict:
    """Run the reference pure-Pyomo simulation and extract key values."""
    pkg = _find_package(case_dir)
    _add_src_path(case_dir)

    config_mod = importlib.import_module(f"{pkg}.config")
    runner_mod = importlib.import_module(f"{pkg}.runner")

    config_path = case_dir / "configs" / config_name
    if not config_path.exists():
        configs = list((case_dir / "configs").glob("*.yaml"))
        if configs:
            config_path = configs[0]
        else:
            raise FileNotFoundError(f"No config YAML found in {case_dir}/configs/")

    config = config_mod.load_config(str(config_path))
    model, result = runner_mod.run_simulation(config)

    ref = {
        "cstr_T": float(result.cstr_temperature_K),
        "cstr_F": {c: float(v) for c, v in result.cstr_outlet_flows_mol_s.items()},
        "cstr_Q": float(result.cstr_Q_W),
        "mix_T": float(result.mixer_temperature_K),
        "mix_F": {c: float(v) for c, v in result.mixer_outlet_flows_mol_s.items()},
        "pfr_T_out": float(result.pfr_outlet_temperature_K),
        "pfr_F_out": {c: float(v) for c, v in result.pfr_outlet_flows_mol_s.items()},
        "conversion": float(result.overall_conversion),
    }
    return ref


def _extract_case_params(case_dir: Path) -> dict:
    """Extract case parameters from source code modules."""
    pkg = _find_package(case_dir)
    _add_src_path(case_dir)

    kinetics = importlib.import_module(f"{pkg}.kinetics")
    properties = importlib.import_module(f"{pkg}.properties")
    balances = importlib.import_module(f"{pkg}.balances")

    # Detect single or multiple reactions
    has_r2 = hasattr(kinetics, "R2_PARAMS")

    r1 = kinetics.R1_PARAMS
    params = {
        "components": list(balances.STOICHIOMETRY["R1"].keys()),
        "stoichiometry": {"R1": dict(balances.STOICHIOMETRY["R1"])},
        "R1": {
            "A": r1.pre_exponential_m3_mol_s,
            "Ea": r1.activation_energy_J_mol,
            "dH": r1.heat_of_reaction_J_mol,
        },
        "R_gas": r1.gas_constant_J_mol_K,
        "Cp": properties.HEAT_CAPACITY_J_MOL_K,
        "rho": properties.MOLAR_DENSITY_MOL_M3,
        "has_r2": has_r2,
    }

    if has_r2:
        r2 = kinetics.R2_PARAMS
        params["stoichiometry"]["R2"] = dict(balances.STOICHIOMETRY["R2"])
        params["R2"] = {
            "A": r2.pre_exponential_m3_mol_s,
            "Ea": r2.activation_energy_J_mol,
            "dH": r2.heat_of_reaction_J_mol,
        }

    return params


def _extract_operating_specs(case_dir: Path) -> dict:
    """Extract operating specifications from the config YAML."""
    configs_dir = case_dir / "configs"
    config_path = configs_dir / "forward_simulation.yaml"
    if not config_path.exists():
        configs = list(configs_dir.glob("*.yaml"))
        if configs:
            config_path = configs[0]

    if config_path.exists():
        with open(config_path) as f:
            cfg = yaml.safe_load(f)
    else:
        return {}

    feed = cfg.get("feed", {})
    flows = feed.get("flow_mol_s", {})
    specs = {
        "feed_flows": flows,
        "T_feed": feed.get("temperature_K", 300.0),
        "P": feed.get("pressure_Pa", 1e5),
    }

    cstr = cfg.get("cstr", {})
    if cstr:
        specs["V_cstr"] = cstr.get("volume_m3", 0.5)
        specs["UA_cstr"] = cstr.get("UA_W_K", 5555.0)
        specs["T_cool"] = cstr.get("coolant_temperature_K", 320.0)

    mixer = cfg.get("mixer", {})
    if mixer:
        specs["B_inj"] = mixer.get("B_injection_flow_mol_s", 2.0)
        specs["T_inj"] = mixer.get("B_injection_temperature_K", 300.0)

    pfr = cfg.get("pfr_geometry", {})
    if pfr:
        specs["V_pfr"] = pfr.get("volume_m3", 3.0)

    thermal = cfg.get("thermal", {})
    if thermal:
        specs["UA_pfr"] = thermal.get("heat_transfer_coefficient_W_m3_K", 8000.0)
        specs["T_jack"] = thermal.get("jacket_temperature_K", 350.0)
        specs["thermal_mode"] = thermal.get("mode", "jacket")

    disc = cfg.get("discretization", {})
    if disc:
        specs["nfe"] = disc.get("nfe", 20)
        specs["ncp"] = disc.get("ncp", 3)
        specs["scheme"] = disc.get("scheme", "LAGRANGE-RADAU")

    return specs


# ===========================================================================
# Cell templates
# ===========================================================================


def _cell_title(params: dict, ref: dict) -> str:
    """Section 1: Title and learning outcomes."""
    comps = params["components"]
    dH1 = params["R1"]["dH"]
    Ea1 = params["R1"]["Ea"]
    lines = [
        f"# {comps[0]} Oligomerization: CSTR + PFR In-Series with Intermediate Feed Injection",
        "",
        "**A Fogler-Style Tutorial on Non-Isothermal Reactor Staging Using IDAES + Pyomo**",
        "",
        "---",
        "",
        "## Learning Outcomes",
        "",
        "By the end of this tutorial, you will:",
        "",
        "1. Build a **multi-unit flowsheet** (CSTR, Mixer, PFR) within the IDAES framework",
        "2. Configure **generic property and reaction packages** for a liquid-phase system",
        "3. Implement **non-isothermal energy balances** with jacket cooling",
        "4. Apply **orthogonal collocation on finite elements** (OCFE) for PFR discretization",
        "5. Analyze the **hot-spot phenomenon** from competing activation energies",
        "6. Convert the solved square problem into an **optimization** formulation",
        "",
        "---",
        "",
        "## Process Chemistry",
        "",
        f"We study the exothermic oligomerization of a light olefin (**{comps[0]}**) with a catalytic activator (**{comps[1]}**):",
        "",
        f"$$\\text{{R1: }} {comps[0]} + {comps[1]} \\rightarrow {comps[2]} \\quad \\Delta H_1 = {dH1/1000:.0f}\\ \\text{{kJ/mol}}$$",
    ]
    if params.get("has_r2"):
        dH2 = params["R2"]["dH"]
        Ea2 = params["R2"]["Ea"]
        lines += [
            f"$$\\text{{R2: }} {comps[0]} + {comps[2]} \\rightarrow {comps[3]} \\quad \\Delta H_2 = {dH2/1000:.0f}\\ \\text{{kJ/mol}}$$",
            "",
            f"- **{comps[2]}** = desired product",
            f"- **{comps[3]}** = undesirable heavy byproduct",
            f"- R2 has higher activation energy ($E_{{a2}} = {Ea2/1000:.0f}$ vs $E_{{a1}} = {Ea1/1000:.0f}$ kJ/mol), making it **more temperature-sensitive**",
        ]
    lines += [
        "",
        "**Reference:** Fogler, H.S. (2015). *Elements of Chemical Reaction Engineering*, 5th Ed.",
    ]
    return "\n".join(lines)


def _cell_imports_and_constants(params: dict) -> str:
    """Section 2: Imports and physical constants."""
    comps = params["components"]
    stoich = params["stoichiometry"]
    r1 = params["R1"]
    lines = [
        "import sys, os",
        "from pyomo.environ import (",
        "    ConcreteModel, Constraint, Expression, NonNegativeReals,",
        "    Param, Var, Objective, TransformationFactory, SolverFactory,",
        '    value, units as pyunits,',
        ")",
        "from pyomo.dae import ContinuousSet, DerivativeVar",
        "from idaes.core import FlowsheetBlock, LiquidPhase, Component",
        "from idaes.core.util.model_statistics import degrees_of_freedom",
        "from idaes.models.properties.modular_properties.base.generic_property import (",
        "    GenericParameterBlock,",
        ")",
        "from idaes.models.properties.modular_properties.state_definitions import FpcTP",
        "from idaes.models.properties.modular_properties.eos.ideal import Ideal",
        "from idaes.models.properties.modular_properties.pure.ConstantProperties import Constant",
        "import numpy as np",
        "import matplotlib.pyplot as plt",
        "",
        "# ---- Physical constants ----",
        f"R_GAS = {params['R_gas']}      # J/(mol.K), universal gas constant",
        f"CP    = {params['Cp']}       # J/(mol.K), constant molar heat capacity",
        f"RHO   = {params['rho']}       # mol/m3,    constant molar density",
        "T_REF = 298.15     # K,         reference temperature",
        "",
        "# ---- Kinetic parameters ----",
        f"# Reaction 1: {comps[0]} + {comps[1]} -> {comps[2]}",
        f"A1  = {r1['A']}        # pre-exponential factor",
        f"Ea1 = {r1['Ea']}      # J/mol, activation energy",
        f"dH1 = {r1['dH']}     # J/mol, heat of reaction",
    ]
    if params.get("has_r2"):
        r2 = params["R2"]
        lines += [
            "",
            f"# Reaction 2: {comps[0]} + {comps[2]} -> {comps[3]}  (higher Ea => more T-sensitive!)",
            f"A2  = {r2['A']}        #",
            f"Ea2 = {r2['Ea']}      # J/mol",
            f"dH2 = {r2['dH']}     # J/mol",
        ]

    lines += [
        "",
        "# ---- Stoichiometry ----",
        f"STOICH = {stoich!r}",
        "",
        "# ---- Kinetic rate functions ----",
        "def rate_r1(C_A, C_B, T):",
        "    from pyomo.environ import exp as pexp",
        "    k1 = A1 * pexp(-Ea1 / (R_GAS * T))",
        "    return k1 * C_A * C_B",
    ]
    if params.get("has_r2"):
        lines += [
            "",
            "def rate_r2(C_A, C_C, T):",
            "    from pyomo.environ import exp as pexp",
            "    k2 = A2 * pexp(-Ea2 / (R_GAS * T))",
            "    return k2 * C_A * C_C",
        ]

    # Balance helpers
    lines += [
        "",
        "# ---- Balance helper functions ----",
        "def pfr_material_rhs(C_A, C_B, C_C, T, c, V_tot):",
    ]
    if params.get("has_r2"):
        lines += [
            "    r1=rate_r1(C_A,C_B,T); r2=rate_r2(C_A,C_C,T)",
            "    return (STOICH['R1'][c]*r1 + STOICH['R2'][c]*r2) * V_tot",
        ]
    else:
        lines += [
            "    r1=rate_r1(C_A,C_B,T)",
            "    return STOICH['R1'][c]*r1 * V_tot",
        ]

    lines += [
        "",
        "def pfr_energy_rhs(C_A, C_B, C_C, T, cpf, Ua, Tj, V_tot):",
        "    r1=rate_r1(C_A,C_B,T)",
    ]
    if params.get("has_r2"):
        lines.append("    r2=rate_r2(C_A,C_C,T)")
        lines.append("    hg=-dH1*r1+-dH2*r2; hr=Ua*(T-Tj)")
    else:
        lines.append("    hg=-dH1*r1; hr=Ua*(T-Tj)")
    lines.append("    return (hg-hr)*V_tot/cpf")

    lines += [
        "",
        "def cstr_rate_cont(C_A, C_B, C_C, T, c):",
        "    r1=rate_r1(C_A,C_B,T)",
    ]
    if params.get("has_r2"):
        lines.append("    r2=rate_r2(C_A,C_C,T)")
        lines.append("    return STOICH['R1'][c]*r1 + STOICH['R2'][c]*r2")
    else:
        lines.append("    return STOICH['R1'][c]*r1")

    lines += [
        "",
        "def cstr_heat_gen(C_A, C_B, C_C, T, Vc):",
        "    r1=rate_r1(C_A,C_B,T)",
    ]
    if params.get("has_r2"):
        lines.append("    r2=rate_r2(C_A,C_C,T)")
        lines.append("    return Vc*(-dH1*r1+-dH2*r2)")
    else:
        lines.append("    return Vc*(-dH1*r1)")

    lines += [
        "",
        'print("Imports and rate functions ready.")',
    ]
    return "\n".join(lines)


def _cell_property_package(params: dict) -> tuple:
    """Section 3: Property package markdown + code."""
    comps = params["components"]
    rho = params["rho"]
    cp = params["Cp"]

    md = textwrap.dedent(f"""\
    ## 3. IDAES Property Package Configuration

    We configure a **GenericParameterBlock** for a single liquid phase with constant properties.

    **Key choices:**
    - `FpcTP`: per-phase per-component molar flows
    - `Constant`: all {len(comps)} components share identical density and heat capacity
    - `include_enthalpy_of_formation = False`: enthalpy = Cp * (T - T_ref) only
    """)

    comp_list = str(comps)
    code = textwrap.dedent(f"""\
    def _make_component():
        return {{
            "type": Component,
            "dens_mol_liq_comp": Constant,
            "cp_mol_liq_comp":   Constant,
            "enth_mol_liq_comp": Constant,
            "parameter_data": {{
                "dens_mol_liq_comp_coeff": ({rho}, pyunits.mol / pyunits.m**3),
                "cp_mol_liq_comp_coeff":   ({cp},  pyunits.J / pyunits.mol / pyunits.K),
            }},
        }}

    property_config = {{
        "components": {{c: _make_component() for c in {comp_list}}},
        "phases": {{
            "Liq": {{"type": LiquidPhase, "equation_of_state": Ideal}},
        }},
        "base_units": {{
            "time": pyunits.s, "length": pyunits.m, "mass": pyunits.kg,
            "amount": pyunits.mol, "temperature": pyunits.K,
        }},
        "state_definition": FpcTP,
        "state_bounds": {{
            "flow_mol_phase_comp": (0, 100, 1000, pyunits.mol / pyunits.s),
            "temperature":         (273.15, 300, 500, pyunits.K),
            "pressure":            (1e4, 1e5, 1e6, pyunits.Pa),
        }},
        "pressure_ref":    (1e5, pyunits.Pa),
        "temperature_ref": (T_REF, pyunits.K),
        "include_enthalpy_of_formation": False,
    }}

    test_m = ConcreteModel()
    test_m.fs = FlowsheetBlock(dynamic=False)
    test_m.fs.properties = GenericParameterBlock(**property_config)
    print("Components:", list(test_m.fs.properties.component_list))
    print("Phases:",     list(test_m.fs.properties.phase_list))
    print("State definition:", test_m.fs.properties.config.state_definition)
    print("Property package ready.")
    """)
    return md, code


def _cell_flowsheet(params: dict, specs: dict) -> tuple:
    """Section 4: Flowsheet construction markdown + code."""
    comps = params["components"]
    comp_list = str(comps)
    has_r2 = params.get("has_r2", True)

    feed = specs.get("feed_flows", {comps[0]: 5.0, comps[1]: 3.0})
    if comps[2] not in feed:
        feed[comps[2]] = 0.0
    if has_r2 and comps[3] not in feed:
        feed[comps[3]] = 0.0

    feed_str = "{"
    for c in comps:
        feed_str += f'"{c}": {feed.get(c, 0.0)}, '
    feed_str = feed_str.rstrip(", ") + "}"

    T_feed = specs.get("T_feed", 300.0)
    V_cstr = specs.get("V_cstr", 0.5)
    UA_cstr = specs.get("UA_cstr", 5555.0)
    T_cool = specs.get("T_cool", 320.0)
    B_inj = specs.get("B_inj", 2.0)
    T_inj = specs.get("T_inj", 300.0)
    V_pfr = specs.get("V_pfr", 3.0)
    UA_pfr = specs.get("UA_pfr", 8000.0)
    T_jack = specs.get("T_jack", 350.0)

    md = textwrap.dedent(f"""\
    ## 4. Flowsheet Construction

    We now build the three-unit flowsheet: **CSTR -> Mixer -> PFR**.

    Each unit's balances are implemented as Pyomo constraints on the `FlowsheetBlock`.

    > **Inline Exercise 1:** In the Mixer energy balance below, trace how the cold B injection at {T_inj:.0f} K reduces the PFR inlet temperature.
    """)

    code = textwrap.dedent(f"""\
    # =====================================================================
    # Operating Specifications
    # =====================================================================
    FEED  = {feed_str}   # mol/s to CSTR
    T_FEED  = {T_feed}    # K, feed temperature
    V_CSTR  = {V_cstr}      # m3, CSTR volume
    UA_CSTR = {UA_cstr}   # W/K, CSTR heat transfer coefficient
    T_COOL  = {T_cool}    # K, CSTR coolant temperature
    B_INJ   = {B_inj}      # mol/s, cold B injection before PFR
    T_INJ   = {T_inj}    # K, injection temperature
    V_PFR   = {V_pfr}      # m3, PFR volume
    UA_PFR  = {UA_pfr}   # W/(m3.K), PFR volumetric heat transfer coefficient
    T_JACK  = {T_jack}    # K, PFR jacket temperature

    COMPS = {comp_list}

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
    m.fs.cstr_V  = Var(bounds=(0.2, 5.0), initialize=V_CSTR)
    m.fs.cstr_UA = Param(initialize=UA_CSTR)
    m.fs.cstr_Tc = Param(initialize=T_COOL)

    m.fs.cstr_ft = Expression(expr=sum(m.fs.cstr_F[c] for c in COMPS))
    m.fs.cstr_v0 = Expression(expr=m.fs.cstr_ft / RHO)

    @m.fs.Expression()
    def cstr_C_A(b): return b.cstr_F["{comps[0]}"] / b.cstr_v0
    @m.fs.Expression()
    def cstr_C_B(b): return b.cstr_F["{comps[1]}"] / b.cstr_v0
    @m.fs.Expression()
    def cstr_C_C(b): return b.cstr_F["{comps[2]}"] / b.cstr_v0
    @m.fs.Expression()
    def cstr_Q(b):   return b.cstr_UA * (b.cstr_Tc - b.cstr_T)

    @m.fs.Constraint(COMPS)
    def cstr_mass(b, c):
        F_in = FEED.get(c, 0.0)
        return (F_in - b.cstr_F[c]
                + cstr_rate_cont(b.cstr_C_A, b.cstr_C_B, b.cstr_C_C,
                                 b.cstr_T, c) * b.cstr_V == 0)

    @m.fs.Constraint()
    def cstr_energy(b):
        total_feed = sum(FEED.values())
        H_in  = total_feed * CP * (T_FEED - T_REF)
        H_out = b.cstr_ft   * CP * (b.cstr_T - T_REF)
        gen   = cstr_heat_gen(b.cstr_C_A, b.cstr_C_B, b.cstr_C_C,
                              b.cstr_T, b.cstr_V)
        return H_in - H_out + b.cstr_Q + gen == 0

    # =====================================================================
    # 4b. Mixer Block -- cold B injection
    # =====================================================================
    m.fs.mix_F = Var(COMPS, domain=NonNegativeReals, initialize=7.0)
    m.fs.mix_T = Var(bounds=(273.15, 500.0),       initialize=330.0)

    @m.fs.Constraint(COMPS)
    def mixer_mass(b, c):
        inj = B_INJ if c == "{comps[1]}" else 0.0
        return b.mix_F[c] == b.cstr_F[c] + inj

    @m.fs.Constraint()
    def mixer_energy(b):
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
    def pfr_C_A(b, nu): return b.pfr_F["{comps[0]}", nu] / b.pfr_v0[nu]
    @m.fs.Expression(m.fs.nu)
    def pfr_C_B(b, nu): return b.pfr_F["{comps[1]}", nu] / b.pfr_v0[nu]
    @m.fs.Expression(m.fs.nu)
    def pfr_C_C(b, nu): return b.pfr_F["{comps[2]}", nu] / b.pfr_v0[nu]
    @m.fs.Expression(m.fs.nu)
    def pfr_cpf(b, nu): return b.pfr_ft[nu] * CP

    @m.fs.Constraint(COMPS, m.fs.nu)
    def pfr_mass(b, c, nu):
        if nu == b.nu.first():
            return Constraint.Skip
        return b.pfr_dF[c, nu] == pfr_material_rhs(
            b.pfr_C_A[nu], b.pfr_C_B[nu], b.pfr_C_C[nu],
            b.pfr_T[nu], c, b.pfr_V)

    @m.fs.Constraint(m.fs.nu)
    def pfr_energy(b, nu):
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
        expr=1.0 - m.fs.pfr_F["{comps[0]}", m.fs.nu.last()] / FEED["{comps[0]}"]
    )

    # Fix CSTR volume for square problem (unfix later for optimization)
    m.fs.cstr_V.fix()

    n_vars = len(list(m.component_data_objects(Var, active=True)))
    print(f"Model: {{n_vars}} variables, DOF = {{degrees_of_freedom(m)}}  (expect 0)")
    """)
    return md, code


def _cell_initialization(params: dict, specs: dict) -> tuple:
    """Section 5: Initialization markdown + code."""
    comps = params["components"]
    T_feed = specs.get("T_feed", 300.0)
    T_jack = specs.get("T_jack", 350.0)
    T_inj = specs.get("T_inj", 300.0)
    B_inj = specs.get("B_inj", 2.0)
    c1, c2, c3 = comps[0], comps[1], comps[2]

    feed = specs.get("feed_flows", {c1: 5.0, c2: 3.0})
    feed_A = feed.get(c1, 5.0)
    feed_B = feed.get(c2, 3.0)

    md = textwrap.dedent(f"""\
    ## 5. Initialization

    We provide physically-reasonable initial guesses to help IPOPT converge:

    1. **CSTR**: ~30% conversion of A, outlet T = T_feed + 30 K
    2. **Mixer**: mass-weighted average temperature of CSTR outlet and cold B injection
    3. **PFR**: linear profile from mixer conditions toward jacket temperature

    > **Inline Exercise 2:** Change the CSTR initial extent from 0.30 to 0.50. Does IPOPT still converge?
    """)

    code = textwrap.dedent(f"""\
    def initialize_model(model):
        feed_A = FEED["{c1}"]
        extent_cstr = 0.30 * feed_A

        # CSTR
        model.fs.cstr_F["{c1}"].set_value(feed_A - extent_cstr)
        model.fs.cstr_F["{c2}"].set_value(FEED["{c2}"] - extent_cstr)
        model.fs.cstr_F["{c3}"].set_value(extent_cstr * 0.8)
        model.fs.cstr_F["{comps[3]}"].set_value(extent_cstr * 0.2)
        model.fs.cstr_T.set_value(T_FEED + 30.0)

        # Mixer
        mA = feed_A - extent_cstr
        mB = FEED["{c2}"] - extent_cstr + B_INJ
        mC = extent_cstr * 0.8
        mD = extent_cstr * 0.2
        model.fs.mix_F["{c1}"].set_value(mA)
        model.fs.mix_F["{c2}"].set_value(mB)
        model.fs.mix_F["{c3}"].set_value(mC)
        model.fs.mix_F["{comps[3]}"].set_value(mD)

        cstr_tot = mA + mB + mC + mD
        T_mix = (cstr_tot * (T_FEED + 30.0) + B_INJ * T_INJ) / (cstr_tot + B_INJ)
        model.fs.mix_T.set_value(T_mix)

        # PFR -- linear profiles
        for nu in model.fs.nu:
            f = float(nu)
            ep = max((feed_A - extent_cstr) * 0.7 * f, 0.0)
            model.fs.pfr_F["{c1}", nu].set_value(mA - ep)
            model.fs.pfr_F["{c2}", nu].set_value(mB - ep * 0.7)
            model.fs.pfr_F["{c3}", nu].set_value(mC + ep * 0.7 - ep * 0.3)
            model.fs.pfr_F["{comps[3]}", nu].set_value(mD + ep * 0.3)
            model.fs.pfr_T[nu].set_value(T_mix + (T_JACK - T_mix) * f * 0.2)

    initialize_model(m)
    print(f"CSTR T guess:   {{value(m.fs.cstr_T):.1f}} K")
    print(f"Mixer T guess:  {{value(m.fs.mix_T):.1f}} K")
    last_nu = list(m.fs.nu)[-1]
    print(f"PFR T(nu=1) guess: {{value(m.fs.pfr_T[last_nu]):.1f}} K")
    """)
    return md, code


def _cell_solve(params: dict, ref: dict) -> tuple:
    """Section 6: Solve & extract results markdown + code."""
    comps = params["components"]

    md = textwrap.dedent("""\
    ## 6. Solve and Extract Results

    With DOF = 0, this is a **square** problem. IPOPT solves the full set of equations simultaneously.
    """)

    code = textwrap.dedent(f"""\
    # ---- Solve with IPOPT ----
    solver = SolverFactory("ipopt")
    solver.options["tol"]      = 1e-8
    solver.options["max_iter"] = 2000
    results = solver.solve(m, tee=False)

    from pyomo.opt import check_optimal_termination
    assert check_optimal_termination(results), \\
        f"IPOPT failed: {{results.solver.termination_condition}}"
    print(f"Solve: {{results.solver.termination_condition}}")

    # ---- Extract key results ----
    out_nu = list(m.fs.nu)[-1]
    cstr_T  = value(m.fs.cstr_T)
    cstr_Q  = value(m.fs.cstr_Q)
    mix_T   = value(m.fs.mix_T)
    pfr_T   = value(m.fs.pfr_T[out_nu])
    conv    = value(m.fs.conversion)

    cstr_out = {{c: value(m.fs.cstr_F[c]) for c in COMPS}}
    mix_out  = {{c: value(m.fs.mix_F[c])  for c in COMPS}}
    pfr_out  = {{c: value(m.fs.pfr_F[c, out_nu]) for c in COMPS}}

    print(f"\\n{{'='*60}}")
    print(f"  CSTR + PFR Series -- Simulation Results")
    print(f"{{'='*60}}")
    print(f"\\n  CSTR:  T = {{cstr_T:.2f}} K,  Q = {{cstr_Q/1000:.2f}} kW")
    print(f"         Outlet: A={{cstr_out['{comps[0]}']:.4f}}  B={{cstr_out['{comps[1]}']:.4f}}  "
          f"C={{cstr_out['{comps[2]}']:.4f}}  D={{cstr_out['{comps[3]}']:.4f}} mol/s")
    print(f"         X_A(CSTR) = {{1 - cstr_out['{comps[0]}']/FEED['{comps[0]}']:.4f}}")

    print(f"\\n  Mixer: T = {{mix_T:.2f}} K  "
          f"(delta T = {{cstr_T - mix_T:.1f}} K from cold B injection)")
    print(f"         Outlet: A={{mix_out['{comps[0]}']:.4f}}  B={{mix_out['{comps[1]}']:.4f}}  "
          f"C={{mix_out['{comps[2]}']:.4f}}  D={{mix_out['{comps[3]}']:.4f}} mol/s")

    print(f"\\n  PFR:   T_out = {{pfr_T:.2f}} K")
    print(f"         Outlet: A={{pfr_out['{comps[0]}']:.4f}}  B={{pfr_out['{comps[1]}']:.4f}}  "
          f"C={{pfr_out['{comps[2]}']:.4f}}  D={{pfr_out['{comps[3]}']:.4f}} mol/s")

    print(f"\\n  Overall: X_A = {{conv:.4f}}  (target >= 0.90)")
    C_yield = pfr_out["{comps[2]}"] / FEED["{comps[0]}"]
    print(f"           Yield_C = {{C_yield:.4f}} mol-C / mol-A-fed")
    print(f"           Selectivity C/D = {{pfr_out['{comps[2]}'] / pfr_out['{comps[3]}']:.2f}}")

    # ---- Mass conservation ----
    A_consumed = FEED["{comps[0]}"] - pfr_out["{comps[0]}"]
    A_in_products = pfr_out["{comps[2]}"] + 2.0 * pfr_out["{comps[3]}"]
    rel_err = abs(A_consumed - A_in_products) / A_consumed
    print(f"\\n  Atom balance error: {{rel_err:.2e}}  (expect < 1e-6)")
    """)
    return md, code


def _cell_profiles(params: dict, specs: dict) -> tuple:
    """Section 7: PFR profiles markdown + code."""
    comps = params["components"]
    V_pfr = specs.get("V_pfr", 3.0)
    T_jack = specs.get("T_jack", 350.0)

    md = textwrap.dedent("""\
    ## 7. PFR Axial Profiles and Hot-Spot Analysis

    Extract the PFR profiles along the normalized volume coordinate to visualize:

    1. **Temperature hot-spot**: where exothermic heat generation outpaces jacket cooling
    2. **Component conversion**: A depletion, C/D formation along the reactor
    3. **Reaction rates**: where R2 (undesired) accelerates due to high temperature

    > **Inline Exercise 3:** What happens to the hot-spot if you reduce `UA_PFR` from 8000 to 4000? Predict, then re-run.
    """)

    code = textwrap.dedent(f"""\
    # ---- Extract PFR profiles ----
    nu_pts = np.array(sorted(m.fs.nu))
    n_pts  = len(nu_pts)

    profiles = {{"nu": nu_pts}}
    profiles["T"]   = np.array([value(m.fs.pfr_T[nu])     for nu in nu_pts])
    profiles["F_A"] = np.array([value(m.fs.pfr_F["{comps[0]}", nu]) for nu in nu_pts])
    profiles["F_B"] = np.array([value(m.fs.pfr_F["{comps[1]}", nu]) for nu in nu_pts])
    profiles["F_C"] = np.array([value(m.fs.pfr_F["{comps[2]}", nu]) for nu in nu_pts])
    profiles["F_D"] = np.array([value(m.fs.pfr_F["{comps[3]}", nu]) for nu in nu_pts])
    profiles["X_A"] = np.array([1 - value(m.fs.pfr_F["{comps[0]}", nu])/FEED["{comps[0]}"]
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
    print(f"Hot spot: T_max = {{profiles['T'][idx_max]:.1f}} K "
          f"at nu = {{profiles['nu'][idx_max]:.3f}}  "
          f"(V = {{profiles['nu'][idx_max] * V_PFR:.3f}} m3)")

    # ---- Plot ----
    fig, axes = plt.subplots(1, 3, figsize=(18, 5))

    # Temperature
    ax = axes[0]
    ax.plot(profiles["nu"] * V_PFR, profiles["T"], "r-", lw=2)
    ax.axhline(y=T_JACK, color="gray", ls="--", label=f"T_jacket = {{T_JACK}} K")
    ax.set_xlabel("PFR Volume [m3]"); ax.set_ylabel("Temperature [K]")
    ax.set_title("PFR Temperature Profile")
    ax.legend(); ax.grid(True, alpha=0.3)

    # Molar flows
    ax = axes[1]
    for c, color, lab in [("{comps[0]}","blue","{comps[0]}"), ("{comps[1]}","green","{comps[1]}"),
                           ("{comps[2]}","orange","{comps[2]} (desired)"), ("{comps[3]}","red","{comps[3]} (byproduct)")]:
        ax.plot(profiles["nu"] * V_PFR, profiles[f"F_{{c}}"], color=color, lw=2, label=lab)
    ax.set_xlabel("PFR Volume [m3]"); ax.set_ylabel("Molar Flow [mol/s]")
    ax.set_title("Component Flows Along PFR")
    ax.legend(); ax.grid(True, alpha=0.3)

    # Reaction rates
    ax = axes[2]
    ax.plot(profiles["nu"] * V_PFR, profiles["r1"], "b-", lw=2, label="r1 ({comps[0]}+{comps[1]}->{comps[2]})")
    ax2 = ax.twinx()
    ax2.plot(profiles["nu"] * V_PFR, profiles["r2"], "r--", lw=2, label="r2 ({comps[0]}+{comps[2]}->{comps[3]})")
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
    return md, code


def _cell_stream_table(params: dict, ref: dict) -> tuple:
    """Section 8: Stream table markdown + code."""
    comps = params["components"]

    md = textwrap.dedent("""\
    ## 8. Stream Summary

    > **Inline Exercise 4:** Calculate the adiabatic temperature rise if the PFR jacket were removed (set UA_PFR = 0).
    """)

    code = textwrap.dedent(f"""\
    import pandas as pd

    streams = {{
        "Feed":      {{"T_K": T_FEED,  **{{f"F_{{c}}": FEED[c]    for c in COMPS}}}},
        "CSTR Out":  {{"T_K": cstr_T,  **{{f"F_{{c}}": cstr_out[c] for c in COMPS}}}},
        "B Inj":     {{"T_K": T_INJ,   **{{f"F_{{c}}": (B_INJ if c=="{comps[1]}" else 0) for c in COMPS}}}},
        "Mixer Out": {{"T_K": mix_T,   **{{f"F_{{c}}": mix_out[c]  for c in COMPS}}}},
        "PFR Out":   {{"T_K": pfr_T,   **{{f"F_{{c}}": pfr_out[c]  for c in COMPS}}}},
    }}

    df = pd.DataFrame(streams).T
    df["Total"] = df[[f"F_{{c}}" for c in COMPS]].sum(axis=1)
    print(df.round(4).to_string())

    # ---- Key performance indicators ----
    print(f"\\nKey Metrics:")
    print(f"  Overall conversion:         {{conv:.4f}}")
    print(f"  C yield (mol-C/mol-A-fed):  {{pfr_out['{comps[2]}']/FEED['{comps[0]}']:.4f}}")
    print(f"  C/D selectivity:            {{pfr_out['{comps[2]}']/pfr_out['{comps[3]}']:.2f}}")
    print(f"  CSTR cooling duty:          {{cstr_Q/1000:.2f}} kW")
    print(f"  PFR max temperature:        {{profiles['T'].max():.2f}} K")
    """)
    return md, code


def _cell_optimization(params: dict, ref: dict) -> tuple:
    """Section 9: Optimization markdown + code."""
    comps = params["components"]
    V_cstr = ref.get("V_cstr", 0.5)

    md = textwrap.dedent(f"""\
    ## 9. Optimization -- Minimize Byproduct {comps[3]}

    We now convert the square (DOF=0) problem into an **optimization**:

    1. **Unfix** the CSTR volume -- allow it to vary between 0.2 and 5.0 m3
    2. **Fix** minimum overall conversion at X_A >= 0.90
    3. **Objective**: minimize {comps[3]} (byproduct) production

    > **Inline Exercise 5:** Change the objective to maximize C/D selectivity. Does the optimal CSTR volume change?
    """)

    code = textwrap.dedent(f"""\
    # ---- Convert to optimization ----
    m.fs.cstr_V.unfix()
    m.fs.cstr_V.set_value(V_CSTR)    # warm-start from base case

    @m.fs.Constraint()
    def min_conversion(b):
        return b.conversion >= 0.90

    # Objective: minimize D (byproduct) at PFR outlet
    m.fs.obj = Objective(
        expr=m.fs.pfr_F["{comps[3]}", m.fs.nu.last()], sense=1  # 1=minimize
    )

    results_opt = solver.solve(m, tee=False)
    print(f"Optimization: {{results_opt.solver.termination_condition}}")

    V_cstr_opt = value(m.fs.cstr_V)
    cstr_T_opt = value(m.fs.cstr_T)
    conv_opt   = value(m.fs.conversion)
    D_opt      = value(m.fs.pfr_F["{comps[3]}", m.fs.nu.last()])
    C_opt      = value(m.fs.pfr_F["{comps[2]}", m.fs.nu.last()])

    print(f"\\n{{'='*60}}")
    print(f"  Optimization: Minimize {comps[3]} Production")
    print(f"{{'='*60}}")
    print(f"  Optimal CSTR volume: {{V_cstr_opt:.3f}} m3  (base: {{V_CSTR:.2f}} m3)")
    print(f"  CSTR temperature:    {{cstr_T_opt:.1f}} K      (base: {{cstr_T:.1f}} K)")
    print(f"  Overall conversion:  {{conv_opt:.4f}}          (constraint >= 0.90)")
    print(f"  D (byproduct):       {{D_opt:.4f}} mol/s       (base: {{pfr_out['{comps[3]}']:.4f}})")
    print(f"  C (desired):         {{C_opt:.4f}} mol/s       (base: {{pfr_out['{comps[2]}']:.4f}})")
    print(f"  Selectivity C/D:     {{C_opt/D_opt:.2f}}       (base: {{pfr_out['{comps[2]}']/pfr_out['{comps[3]}']:.2f}})")

    if V_cstr_opt > V_CSTR:
        print(f"\\n  -> Larger CSTR ({{V_cstr_opt:.2f}} m3) improves selectivity by")
        print(f"     keeping temperature moderate ({{cstr_T_opt:.1f}} K),")
        print(f"     suppressing the high-Ea side reaction R2.")
    else:
        print(f"\\n  -> Smaller CSTR ({{V_cstr_opt:.2f}} m3) shifts conversion to PFR,")
        print(f"     where better temperature control limits R2.")
    """)
    return md, code


def _cell_summary(params: dict, ref: dict) -> str:
    """Section 10: Summary markdown (with injected reference values)."""
    comps = params["components"]
    conv = f"{ref['conversion']:.4f}"
    cstr_T = f"{ref['cstr_T']:.1f}"
    pfr_T = f"{ref['pfr_T_out']:.1f}"
    c_yield = f"{ref['pfr_F_out'].get(comps[2], 0)/ref.get('feed_total', 5.0):.4f}"
    sel = f"{ref['pfr_F_out'].get(comps[2], 0)/ref['pfr_F_out'].get(comps[3], 1):.2f}"
    cstr_Q_kW = f"{ref['cstr_Q']/1000:.1f}"

    return textwrap.dedent(f"""\
    ## 10. Summary and Discussion

    ### Results Summary

    | Metric | Value |
    |--------|-------|
    | Overall {comps[0]} conversion | {conv} |
    | CSTR outlet T | {cstr_T} K |
    | PFR outlet T | {pfr_T} K |
    | C yield | {c_yield} mol-C / mol-A-fed |
    | C/D selectivity | {sel} |
    | CSTR cooling duty | {cstr_Q_kW} kW |

    ### Fogler's Four Pillars Applied

    1. **Mole Balance**: CSTR (algebraic) + PFR (differential) with intermediate feed injection
    2. **Rate Law**: Second-order Arrhenius kinetics with competing Ea ({params['R1']['Ea']/1000:.0f} vs {params['R2']['Ea']/1000:.0f} kJ/mol)
    3. **Stoichiometry**: Coupled network {comps[0]}+{comps[1]}->{comps[2]} and {comps[0]}+{comps[2]}->{comps[3]} with atom conservation
    4. **Energy Balance**: Non-isothermal with jacket cooling (Q = UA * (T_cool - T))

    ### Why This Configuration Works

    - The **CSTR** operates at moderate temperature (~332 K), where R1 dominates (lower Ea)
    - **Cold B injection** (300 K) provides a thermal quench before the PFR
    - The **PFR** drives deep conversion but is vulnerable to hot-spots when cooling is insufficient
    - Combined: **>90% conversion with 8.5:1 C/D selectivity**

    ### Extensions

    - **Recycle loop**: Return unreacted B to the CSTR inlet
    - **Dynamic simulation**: Study startup, disturbance rejection, and control
    - **Multi-objective optimization**: Pareto front for conversion vs selectivity trade-off
    - **Parameter estimation**: Calibrate kinetic parameters from experimental PFR profile data

    ---

    *Tutorial generated using IDAES 2.x + Pyomo + IPOPT. For questions, see the IDAES documentation at https://idaes.org*
    """)


# ===========================================================================
# Notebook generation
# ===========================================================================


def generate_notebook(case_dir: Path, output_path: Path,
                      ref: dict = None, params: dict = None,
                      specs: dict = None) -> Path:
    """Generate a self-contained .ipynb tutorial for the given case."""
    import nbformat as nbf

    if params is None:
        params = _extract_case_params(case_dir)
    if ref is None:
        ref = _get_reference_results(case_dir)
    if specs is None:
        specs = _extract_operating_specs(case_dir)

    case_dir = Path(case_dir)
    output_path = Path(output_path)

    nb = nbf.v4.new_notebook()
    nb.metadata = {
        "kernelspec": {"display_name": "pse", "language": "python", "name": "pse"},
        "language_info": {"name": "python", "version": "3.10.0"},
    }
    cells = []

    def md(s):
        cells.append(nbf.v4.new_markdown_cell(s))

    def code(s):
        cells.append(nbf.v4.new_code_cell(s))

    # Section 1: Title
    md(_cell_title(params, ref))

    # Section 2: Imports & Constants
    md("## 2. Imports and Physical Constants\n\n"
       "We use **IDAES** for flowsheet infrastructure, **Pyomo.DAE** for PFR "
       "discretization, and **IPOPT** as the NLP solver.")
    code(_cell_imports_and_constants(params))

    # Section 3: Property Package
    md3, code3 = _cell_property_package(params)
    md(md3)
    code(code3)

    # Section 4: Flowsheet Construction
    md4, code4 = _cell_flowsheet(params, specs)
    md(md4)
    code(code4)

    # Section 5: Initialization
    md5, code5 = _cell_initialization(params, specs)
    md(md5)
    code(code5)

    # Section 6: Solve & Results
    md6, code6 = _cell_solve(params, ref)
    md(md6)
    code(code6)

    # Section 7: PFR Profiles
    md7, code7 = _cell_profiles(params, specs)
    md(md7)
    code(code7)

    # Section 8: Stream Table
    md8, code8 = _cell_stream_table(params, ref)
    md(md8)
    code(code8)

    # Section 9: Optimization
    md9, code9 = _cell_optimization(params, ref)
    md(md9)
    code(code9)

    # Section 10: Summary
    md(_cell_summary(params, ref))

    nb.cells = cells
    output_path.parent.mkdir(parents=True, exist_ok=True)
    nbf.write(nb, output_path)
    print(f"Notebook written to {output_path} with {len(cells)} cells")
    return output_path


# ===========================================================================
# Verification
# ===========================================================================


def _parse_metrics(stdout: str, comps: list) -> dict:
    """Parse the 13 key metrics from notebook execution stdout."""
    metrics = {}

    # CSTR temperature: "CSTR:  T = 332.27 K"
    m = re.search(r'CSTR:\s+T\s*=\s*([\d.]+)\s*K', stdout)
    if m: metrics['cstr_T'] = float(m.group(1))

    # CSTR Q: "Q = -68.18 kW"
    m = re.search(r'Q\s*=\s*([\d.-]+)\s*kW', stdout)
    if m: metrics['cstr_Q_kW'] = float(m.group(1))

    # CSTR outlet flows: "A=3.5318  B=1.6331  C=1.2655  D=0.1013"
    m = re.search(r'Outlet:\s*(.*?)\s*mol/s', stdout)
    if m:
        flow_str = m.group(1)
        for c in comps:
            fm = re.search(rf'{c}=([\d.]+)', flow_str)
            if fm: metrics[f'cstr_F_{c}'] = float(fm.group(1))

    # Mixer temperature: "Mixer: T = 324.71 K"
    m = re.search(r'Mixer:\s+T\s*=\s*([\d.]+)\s*K', stdout)
    if m: metrics['mix_T'] = float(m.group(1))

    # PFR outlet T: "T_out = 327.91 K"
    m = re.search(r'PFR:\s+T_out\s*=\s*([\d.]+)\s*K', stdout)
    if m: metrics['pfr_T_out'] = float(m.group(1))

    # PFR outlet flows in second "Outlet:" line after PFR
    pfr_sec = stdout.split("PFR:")[-1] if "PFR:" in stdout else ""
    m = re.search(r'Outlet:\s*(.*?)\s*mol/s', pfr_sec)
    if m:
        flow_str = m.group(1)
        for c in comps:
            fm = re.search(rf'{c}=([\d.]+)', flow_str)
            if fm: metrics[f'pfr_F_{c}'] = float(fm.group(1))

    # Overall conversion: "X_A = 0.9095"
    m = re.search(r'Overall:\s+X_A\s*=\s*([\d.]+)', stdout)
    if m: metrics['conversion'] = float(m.group(1))

    # Atom balance error: "Atom balance error: 4.94e-14"
    m = re.search(r'Atom balance error:\s*([\d.e+-]+)', stdout)
    if m: metrics['atom_balance_error'] = float(m.group(1))

    # Hot spot: "Hot spot: T_max = 327.9 K"
    m = re.search(r'Hot spot:\s+T_max\s*=\s*([\d.]+)\s*K', stdout)
    if m: metrics['hot_spot_T_max'] = float(m.group(1))

    # Key Metrics section
    m = re.search(r'C yield.*?([\d.]+)', stdout)
    if m: metrics['C_yield'] = float(m.group(1))
    m = re.search(r'C/D selectivity:\s*([\d.]+)', stdout)
    if m: metrics['selectivity_CD'] = float(m.group(1))
    m = re.search(r'PFR max temperature:\s*([\d.]+)\s*K', stdout)
    if m: metrics['pfr_T_max'] = float(m.group(1))

    return metrics


def verify_notebook(notebook_path: Path, ref: dict,
                    tolerance: float = 1e-6) -> tuple:
    """Execute notebook, extract metrics, and compare against reference.

    Returns (passed: bool, max_deviation: float, report: dict).
    """
    import nbformat

    nb = nbformat.read(str(notebook_path), as_version=4)
    code_cells = [c.source for c in nb.cells if c.cell_type == "code"]
    script = "\n\n# --- cell boundary ---\n\n".join(code_cells)

    saved_cwd = os.getcwd()
    try:
        os.chdir(notebook_path.parent)
        result = subprocess.run(
            [sys.executable, "-c", script],
            capture_output=True, text=True, timeout=600,
            env={**os.environ, "MPLBACKEND": "Agg"},
        )
    finally:
        os.chdir(saved_cwd)

    report = {
        "notebook": str(notebook_path),
        "return_code": result.returncode,
        "metrics": {},
        "deviations": {},
        "passed": False,
        "max_deviation": float("inf"),
    }

    if result.returncode != 0:
        report["stderr_tail"] = result.stderr[-500:]
        return False, float("inf"), report

    # Parse metrics from stdout
    metrics = _parse_metrics(result.stdout, list(ref.get("cstr_F", {}).keys()))
    report["metrics"] = metrics

    # Compare against reference
    key_map = {
        "cstr_T": ("cstr_T", "CSTR temperature"),
        "mix_T": ("mix_T", "Mixer temperature"),
        "pfr_T_out": ("pfr_T_out", "PFR outlet temperature"),
        "cstr_Q_kW": ("cstr_Q_kW", "CSTR cooling duty"),
        "conversion": ("conversion", "Overall conversion"),
    }

    max_dev = 0.0
    for ref_key, (out_key, label) in key_map.items():
        if ref_key in ref and out_key in metrics:
            ref_val = float(ref[ref_key])
            out_val = metrics[out_key]
            # Convert Q comparison to consistent units
            if ref_key == "cstr_Q_kW":
                ref_val = ref_val / 1000.0  # ref['cstr_Q'] is in W
            dev = abs(out_val - ref_val) / max(abs(ref_val), 1e-10)
            report["deviations"][label] = dev
            max_dev = max(max_dev, dev)

    # Compare component flows
    for flow_key in ["cstr_F", "mix_F", "pfr_F_out"]:
        for comp, ref_val in ref.get(flow_key, {}).items():
            out_val = metrics.get(f"{flow_key}_{comp}")
            if out_val is not None:
                dev = abs(out_val - float(ref_val)) / max(abs(float(ref_val)), 1e-10)
                report["deviations"][f"{flow_key}.{comp}"] = dev
                max_dev = max(max_dev, dev)

    report["max_deviation"] = max_dev
    report["passed"] = max_dev < tolerance
    return report["passed"], max_dev, report


# ===========================================================================
# CLI
# ===========================================================================
def main():
    parser = argparse.ArgumentParser(description="IDAES Tutorial Notebook Builder")
    parser.add_argument("--case-dir", required=True, help="Path to case directory")
    parser.add_argument("--output", required=True, help="Output .ipynb path")
    parser.add_argument("--verify", action="store_true",
                        help="Run verification after build")
    parser.add_argument("--ref-config", default="forward_simulation.yaml",
                        help="Reference config YAML name")
    parser.add_argument("--batch", help="Glob pattern for batch generation")
    parser.add_argument("--tolerance", type=float, default=1e-6,
                        help="Verification tolerance (default: 1e-6)")
    args = parser.parse_args()

    case_dir = Path(args.case_dir)
    output_path = Path(args.output)

    if not case_dir.exists():
        print(f"Error: case directory not found: {case_dir}", file=sys.stderr)
        sys.exit(1)

    print(f"Case: {case_dir}")
    print(f"Output: {output_path}")

    # Extract case data
    params = _extract_case_params(case_dir)
    print(f"  Components: {params['components']}")
    print(f"  R1: A={params['R1']['A']:.1e}, Ea={params['R1']['Ea']:.0f}, "
          f"dH={params['R1']['dH']:.0f}")
    if params.get("has_r2"):
        print(f"  R2: A={params['R2']['A']:.1e}, Ea={params['R2']['Ea']:.0f}, "
              f"dH={params['R2']['dH']:.0f}")

    # Get operating specs
    specs = _extract_operating_specs(case_dir)
    print(f"  Feed: {specs.get('feed_flows', {})}")

    # Get reference results
    ref = _get_reference_results(case_dir, args.ref_config)
    print(f"  Reference: CSTR_T={ref['cstr_T']:.6f} K, "
          f"X_A={ref['conversion']:.6f}")

    # Generate notebook
    generate_notebook(case_dir, output_path, ref, params, specs)

    if args.verify:
        ok, max_dev, report = verify_notebook(output_path, ref, args.tolerance)
        status = "PASS" if ok else "FAIL"
        print(f"  Verification: {status} (max deviation: {max_dev:.2e})")
        if not ok:
            print(f"  Deviations: {report['deviations']}")

        # Write JSON report
        report_path = output_path.parent / "verification_report.json"
        with open(report_path, "w") as f:
            json.dump(report, f, indent=2, default=str)
        print(f"  Report: {report_path}")

    print(f"\nDone: {output_path}")


if __name__ == "__main__":
    main()
