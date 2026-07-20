# CSTR+PFR In-Series → IDAES Tutorial: Gap Analysis & Implementation Plan

## Status: IDAES NOT installed in conda env `pse`

**Prerequisite zero:** `pip install idaes-pse`

---

## 1. Architecture Gap: Pure Pyomo → IDAES Framework

| Aspect | Current (Pure Pyomo) | IDAES Tutorial Requires |
|--------|---------------------|------------------------|
| Model container | `ConcreteModel()` | `m.fs = FlowsheetBlock(dynamic=False)` |
| Properties | `properties.py` returns `float` | `GenericParameterBlock` + `config_dict` + `StateBlock` |
| Kinetics | Manual rate functions in `kinetics.py` | `GenericReactionParameterBlock` + `config_dict` + `ReactionBlock` |
| CSTR | Manual `Var`/`Constraint` | `idaes.models.unit_models.CSTR` with built-in mass/energy/volume |
| PFR | Manual `ContinuousSet` + `DerivativeVar` | `idaes.models.unit_models.PFR` with built-in 1D DAE + FD/OCFE |
| Mixer | Manual `Var`/`Constraint` | `idaes.models.unit_models.Mixer` with `inlet_list` + momentum mixing |
| Connections | Manual variable coupling (`pfr_F[nu.first()] == mix_F`) | `Arc(source, destination)` + `TransformationFactory("network.expand_arcs")` |
| Initialization | `initialize_profiles()` sets guesses | `SequentialDecomposition` + `.initialize()` |
| DOF tracking | None | `degrees_of_freedom(m)` after each step |
| Reporting | Custom `print_report()` | `.report()` + `create_stream_table_dataframe()` |
| Units | None | `pyunits` throughout |

**Reality:** ~70% of the current 300-line `model.py` gets replaced by IDAES unit models. Most of `balances.py` (CSTR/PFR mass/energy balance RHS) is handled by IDAES `ControlVolume` infrastructure. What survives: `kinetics.py` (parameter values), `config.py` (dataclass pattern, adapted into `config_dict`), test structure, and reporting/postprocessing.

---

## 2. Tutorial Structure Gap

Reference: [HDA Flowsheet Tutorial](https://idaes.github.io/examples-pse/latest/Tutorials/Basics/HDA_flowsheet_solution_doc.html)

Missing elements vs. HDA standard:

1. **Learning outcomes** at top — "you will learn how to: construct multi-unit flowsheets, connect units..."
2. **Inline exercises** — numbered steps marked "Inline Exercise:" with answers following immediately
3. **Flowsheet diagram** — HDA references `../../_images/HDA_flowsheet.png` at multiple steps; also a tear-stream diagram
4. **SequentialDecomposition** — absent since no recycle (could add recycle loop if desired)
5. **Optimization section** — HDA converts square solve to optimization: unfix variables → set bounds → add inequality constraints → define objective → re-solve
6. **Stream tables** — HDA uses `stream_table_dataframe_to_string()` for formatted composition tables
7. **Prerequisite links** — references to Pyomo docs, IDAES Module 1, etc.
8. **Breadcrumb navigation** — where this tutorial sits in the IDAES tutorial hierarchy

---

## 3. Physical Data Gap

Current: constant ρ=40 mol/m³, constant Cp=75 J/(mol·K), generic A/B/C/D.
R1: A₁=1.5×10⁵, Ea₁=45 kJ/mol, ΔH₁=−55 kJ/mol
R2: A₂=2.0×10⁷, Ea₂=65 kJ/mol, ΔH₂=−85 kJ/mol

IDAES tutorial standard requires **real physical properties**:
- Molecular weight per component (MW_A, MW_B, MW_C, MW_D)
- Liquid density correlations (Perrys equation form 1 or 2 with coefficients)
- Liquid Cp correlations (4th or 5th order polynomial)
- Ideal gas enthalpy correlations (RPP4 coefficients)
- Heat of formation per component (ΔH_f°) — IDAES energy balance uses these
- Vapor pressure correlations

**Reality:** A/B/C/D in the instruction are **generic placeholders** ("light alkene", "monomer/catalytic agent"). To be a credible tutorial, they need to be either: (a) specified as real chemicals with real physical property data, or (b) explicitly labeled as illustrative with a real system substituted (like the EG case).

---

## 4. Specific Files to Create

```
New: src/eg_cstr_pfr_idaes/oligomerization_ideal.py     (~200 lines)
  └── config_dict for GenericParameterBlock with A, B, C, D
      using Perrys/RPP4/ConstantProperties methods

New: src/eg_cstr_pfr_idaes/oligomerization_reaction.py  (~60 lines)
  └── config_dict for GenericReactionParameterBlock
      with R1 (A+B→C) and R2 (A+C→D), Arrhenius + power_law_rate

New: tutorial/ipynb/cstr_pfr_flowsheet_doc.ipynb         (~30 cells)
  └── Tutorial notebook following HDA structure

New: tutorial/ipynb/cstr_pfr_flowsheet_solution.ipynb    (~30 cells)
  └── Same notebook with all exercise solutions filled in

Rewrite: src/eg_cstr_pfr/model.py → builds IDAES unit models  (~100 lines vs 300)
  Keep: kinetics.py, properties.py, config.py as reference/data sources
```

---

## 5. Tutorial Notebook Outline (8 sections, ~30 cells)

```
Section 1: Problem Statement
  - Chemistry: A+B→C (desired), A+C→D (undesired side reaction)
  - Why CSTR + Mixer + PFR? (thermal management strategy)
  - Flowsheet diagram (SVG/PNG to create)
  - Key assumptions (constant density, ideal liquid, etc.)
  - Learning outcomes (4 bullets)

Section 2: Imports and IDAES Setup
  - Pyomo + IDAES imports
  - Property package configuration (GenericParameterBlock)
  - Reaction package configuration (GenericReactionParameterBlock)
  - [Inline Exercise 1: Complete the reaction stoichiometry dict]

Section 3: Flowsheet Construction
  - FlowsheetBlock creation
  - Attach property and reaction parameter blocks
  - Feed Source (fixed-state block for inlet)
  - CSTR instantiation with has_heat_transfer=True
  - Mixer instantiation (2 inlets: CSTR outlet + B injection)
  - PFR instantiation with has_heat_transfer=True
  - [Inline Exercise 2: Add the Mixer unit model]

Section 4: Connecting Units with Arcs
  - Feed → CSTR Arc
  - B injection feed → Mixer Arc
  - CSTR → Mixer Arc
  - Mixer → PFR Arc
  - expand_arcs transformation
  - DOF check: degrees_of_freedom(m)
  - [Inline Exercise 3: Connect Mixer outlet to PFR inlet]

Section 5: Setting Specifications
  - Fix feed conditions (flow, T, P, composition)
  - Fix CSTR volume + heat transfer area
  - Fix PFR volume/length/area + jacket temperature
  - Fix B injection flow and temperature
  - DOF → 0 confirmation
  - [Inline Exercise 4: Fix the PFR jacket temperature]

Section 6: Initialization and Square Solve
  - Manual initialization strategy (feed-forward: feed → CSTR → Mixer → PFR)
  - get_solver() + solver.solve(m, tee=True)
  - Check termination: assert_optimal_termination()
  - Report results: stream tables, conversion, selectivity
  - PFR axial profiles via value() extraction
  - [Inline Exercise 5: Calculate C yield and C/D selectivity]

Section 7: Results Analysis
  - CSTR: conversion, temperature, heat duty, reaction rates
  - Mixer: temperature drop from cold B injection
  - PFR: axial T profile, hot-spot location, rate profiles
  - Overall: conversion, selectivity, yield
  - Stream table: inlet vs CSTR outlet vs mixer outlet vs PFR outlet
  - [Inline Exercise 6: Identify the PFR hot-spot temperature and location]

Section 8: Optimization — Minimize Byproduct Formation
  - Unfix CSTR volume
  - Set bounds on CSTR volume
  - Add constraint: overall X_A ≥ 0.90
  - Define objective: minimize D production (or maximize C yield)
  - Re-solve and compare with base case
  - Discussion: trade-off between conversion and selectivity
  - [Inline Exercise 7: Change objective to maximize C/D selectivity]
```

---

## 6. Action Priority Matrix

| # | Action | Effort | Impact | Depends On |
|---|--------|--------|--------|------------|
| 1 | `pip install idaes-pse` | Tiny | Unblocks everything | Nothing |
| 2 | Write `oligomerization_ideal.py` (property config_dict) | Medium | Core | #1 |
| 3 | Write `oligomerization_reaction.py` (reaction config_dict) | Small | Core | #2 |
| 4 | Rewrite model construction using IDAES CSTR/PFR/Mixer + Arcs | Large | Core | #2, #3 |
| 5 | Create tutorial notebook with full run + results + report | Large | Deliverable | #4 |
| 6 | Specify real A/B/C/D physical data (MW, density, Cp, ΔH_f) | Medium | Credibility | #2 |
| 7 | Create flowsheet diagram (SVG/PNG) | Small | Pedagogy | Nothing |
| 8 | Write 4-6 inline exercises + solutions | Medium | Pedagogy | #5 |
| 9 | Add optimization section (min D, max C, or cost function) | Medium | Completeness | #5 |
| 10 | Add breadcrumb nav + prerequisite links + download options | Small | Polish | #5 |

**Total effort estimate:** ~60-80% rebuild of model construction layer, plus entirely new tutorial documentation. Property package and reaction package are net-new files. Tutorial notebook is net-new. ~40% of our existing code (kinetics.py, properties.py, config.py, test patterns, report/plots) survives as reference data and validation, but is not directly used by the tutorial runtime.

---

## 7. Key Design Decisions to Resolve

| Decision | Options | Recommendation |
|----------|---------|---------------|
| Phase choice | Liquid (Perrys) vs Gas (IdealGas) | Liquid — matches EG tutorial pattern |
| Real vs generic chemicals | Real (named) vs generic (A/B/C/D) | Real chemicals with published data preferred |
| Recycle loop | Add recycle stream vs no recycle | No recycle (simpler, matches instruction-01.md) |
| Optimization objective | Min D production vs Max C yield vs Min operating cost | Min D production (simplest, pedagogically clear) |
| Property method | Full Perrys correlations vs ConstantProperties | ConstantProperties (matches our current approach, simpler) |
| Discretization method | OCFE (Lagrange-Radau) vs Finite Difference (BACKWARD) | OCFE (matches our current approach) |

---

## 8. Comparison: Current Pure-Pyomo vs Target IDAES

### Current (pure Pyomo, working)

```python
# model.py: ~300 lines of manual Var/Constraint/Expression
m = ConcreteModel(name="CSTR_PFR_Mixer")
m.components = Set(initialize=("A","B","C","D"))
m.cstr_F = Var(m.components, domain=NonNegativeReals)
m.cstr_T = Var(bounds=(273.15, 500.0))
# ... 300 lines of manual model construction ...
m.cstr_mass_balance = Constraint(m.components, rule=...)
m.cstr_energy_balance = Constraint(rule=...)
m.pfr_mass_balance = Constraint(m.components, m.nu, rule=...)
```

### Target (IDAES framework)

```python
# ~100 lines using IDAES unit models
m.fs = FlowsheetBlock(dynamic=False)
m.fs.properties = GenericParameterBlock(default=property_config_dict)
m.fs.reactions = GenericReactionParameterBlock(
    property_package=m.fs.properties, **reaction_config_dict)

m.fs.CSTR = CSTR(property_package=m.fs.properties,
                  reaction_package=m.fs.reactions,
                  has_heat_transfer=True, has_heat_of_reaction=True)

m.fs.M01 = Mixer(property_package=m.fs.properties,
                  inlet_list=["cstr_out", "b_injection"])

m.fs.PFR = PFR(property_package=m.fs.properties,
                reaction_package=m.fs.reactions,
                has_heat_transfer=True, has_heat_of_reaction=True,
                transformation_method="dae.collocation",
                transformation_scheme="LAGRANGE-RADAU",
                finite_elements=20, collocation_points=3)

# Connections via Arcs
m.fs.s1 = Arc(source=m.fs.CSTR.outlet, destination=m.fs.M01.cstr_out)
m.fs.s2 = Arc(source=m.fs.M01.outlet, destination=m.fs.PFR.inlet)
TransformationFactory("network.expand_arcs").apply_to(m)

# Fix specifications
m.fs.CSTR.volume.fix(0.5)
m.fs.PFR.area.fix(1.0)  # area, not volume — IDAES PFR uses length × area
m.fs.PFR.length.fix(3.0)
degrees_of_freedom(m)  # → 0

# Solve
m.fs.CSTR.initialize()
m.fs.M01.initialize()
m.fs.PFR.initialize()
get_solver().solve(m, tee=True)

# Report
m.fs.CSTR.report()
m.fs.PFR.report()
```

---

## 9. References

- HDA Tutorial: https://idaes.github.io/examples-pse/latest/Tutorials/Basics/HDA_flowsheet_solution_doc.html
- IDAES PFR example: `/home/admin/pse/idaes_examples/pfr-config/pfr-config/idaes_plug_flow_reactor_doc/`
- Property package pattern: `egprod_ideal.py` (config_dict: components, phases, state_definition)
- Reaction package pattern: `egprod_reaction.py` (config_dict: rate_reactions, stoichiometry, Arrhenius)
- Reference pure-Pyomo implementation: `/home/admin/pse/idaes_examples/pfr-config/pfr-config/src/eg_pfr/`
- Current implementation: `/home/admin/pse/idaes_examples/cstrpfrinseries/src/eg_cstr_pfr/`
