# CRE-IPYNB: Batch Tutorial Generation Pipeline

## Status: Proposal · 2026-07-20

---

## 1. Pipeline Architecture

```
                    ┌────────────────────────────────────────────────┐
                    │            Batch Orchestrator                   │
                    │  .claude/workflows/idaes-tutorial-build.js      │
                    │  .claude/skills/idaes-tutorial/builder.py       │
                    └──────────┬─────────────────────────────────────┘
                               │
          ┌────────────────────┼────────────────────┐
          │                    │                    │
     ┌────▼─────┐       ┌──────▼──────┐      ┌─────▼─────┐
     │  Case 1  │       │   Case 2    │      │  Case N   │
     │ cstrpfr  │       │  pfr-config │      │  future   │
     │  ✓ DONE  │       │  → NEXT     │      │  cases    │
     └──────────┘       └─────────────┘      └───────────┘

  Per-case inputs:                     Per-case outputs:
  ┌──────────────────┐                 ┌──────────────────────┐
  │ src/<pkg>/        │                 │ ipynb/               │
  │   kinetics.py     │  ──builder──►   │   tutorial.ipynb     │
  │   balances.py     │                 │   (self-contained,   │
  │   properties.py   │                 │    <100K tokens,     │
  │   config.py       │                 │    1e-6 accuracy)    │
  │ configs/*.yaml    │                 └──────────────────────┘
  │ caseinstruction/  │
  │ ipynb/plan/       │
  │   gap_analysis.md │
  └──────────────────┘
```

## 2. Current Inventory

| # | Case Directory | Chemistry | Status | Gap Analysis | Notes |
|---|---------------|-----------|--------|--------------|-------|
| 1 | `cstrpfrinseries` | A+B→C, A+C→D (propylene oligomerization) | **DONE** ✓ | ✓ | 10-section notebook, 8.3K tokens, max err 6.26e-10 |
| 2 | `pfr-config` | EO+H₂O→EG (H₂SO₄ catalyst) | **NEXT** | ✗ needs creation | src/eg_pfr ready, configs ready, case_specification.md exists, existing IDAES notebook for reference |

## 3. Case 2: PFR Ethylene Glycol — Readiness Assessment

### What exists

| Asset | Status | Quality |
|-------|--------|---------|
| `src/eg_pfr/` (pure Pyomo) | ✓ Full | kinetics.py, balances.py, properties.py, model.py, runner.py, config.py — all working |
| `configs/` (4 YAMLs) | ✓ | isothermal_reference.yaml, jacket_example.yaml, jacket_calibration.yaml |
| `case_specification.md` | ✓ | Detailed: species table, stoichiometry, kinetics params, mole/energy balances |
| `reaction_config.yaml` | ✓ | schema v0.3.0 configuration |
| `idaes_plug_flow_reactor_doc/` | ✓ | Existing IDAES notebook (plug_flow_reactor_doc.ipynb) + property/reaction packages (egprod_ideal.py, egprod_reaction.py) — reference material |
| `tests/` | ✓ | test_calibration.py, test_kinetics.py, test_model.py, test_properties.py |
| Gap analysis | ✗ | Needs creation |
| Case instruction | ✗ | case_specification.md serves partial role, needs instruction-01.md |
| `ipynb/plan/` | ✗ | Needs directory |

### What's different from Case 1 (lessons to apply)

1. **Single PFR only** — no CSTR, no Mixer. Simpler flowsheet but same DAE pattern.
2. **Pseudo-first-order kinetics** — r = k·C_EO (not second-order). `k = 1.5638e-9 * exp(+40961.36/RT)`. **Negative Ea** — k decreases with T.
3. **Real chemical species** — EO, H₂O, EG, H₂SO₄ with real Perrys/RPP4 physical properties (not constant Cp/rho). Tutorial needs real property package.
4. **Isothermal and jacket modes** — two configs to demonstrate.
5. **Existing IDAES notebook** — `plug_flow_reactor_doc.ipynb` uses full IDAES unit models (PFR + GenericParameterBlock + GenericReactionParameterBlock). Can serve as code reference.
6. **Geometry-based** — L=5.0m, A=2.7874m² (not normalized volume). PFR uses physical length coordinate.
7. **No intermediate feed** — simpler material balance structure.

## 4. Batch Generation Workflow (Step-by-Step)

### Phase 0: Case Preparation (manual, per case)

For each new case, create two prerequisite docs:

```
case_dir/
  caseinstruction/
    instruction-01.md       ← chemistry, reactor specs, Fogler narrative
  ipynb/
    plan/
      gap_analysis_and_implementation_plan.md  ← notebook structure, sections, exercises
```

Template for `instruction-01.md`:
```markdown
# [Case Title]

## 1. Chemistry
- Reaction stoichiometry
- Kinetic parameters (A, Ea, dH)
- Rate law form

## 2. Reactor Configuration
- Type (CSTR / PFR / series / etc.)
- Geometry (V, L, A)
- Feed conditions (flows, T, P)
- Thermal config (jacket T, UA)

## 3. Governing Equations
- Mole balances
- Energy balances
- Key assumptions

## 4. Expected Results
- Target conversion
- Expected T profile
- Key phenomena (hot-spot, selectivity, etc.)
```

Template for `gap_analysis_and_implementation_plan.md`:
```markdown
# [Case] → IDAES Tutorial: Gap Analysis & Implementation Plan

## 1. Architecture Gap: Pure Pyomo → IDAES

| Aspect | Current | IDAES Tutorial |
|--------|---------|----------------|
| ... | ... | ... |

## 2. Tutorial Structure
- Section 1: ...
- Section 2: ...
- ...
- 4-6 inline exercises

## 3. Property Package Strategy
- State definition
- Component config
- Phase config

## 4. Notebook Outline (8-10 sections)
```

### Phase 1: Gap Analysis Generation (AI-assisted)

```bash
# For each case needing gap analysis:
/workflow idaes-tutorial-build \
  args: {caseDir: "idaes_examples/pfr-config", mode: "gap-analysis-only"}

# This fan-out reads: src/, configs/, case_specification.md
# Produces: ipynb/plan/gap_analysis_and_implementation_plan.md
#           caseinstruction/instruction-01.md
```

### Phase 2: Notebook Build (automated)

```bash
# Single case
python .claude/skills/idaes-tutorial/builder.py \
  --case-dir idaes_examples/pfr-config \
  --output idaes_examples/pfr-config/ipynb/ethylene_glycol_pfr.ipynb \
  --ref-config jacket_example.yaml \
  --verify

# Or: batch all ready cases
for CASE in cstrpfrinseries pfr-config; do
  python .claude/skills/idaes-tutorial/builder.py \
    --case-dir "idaes_examples/$CASE" \
    --output "idaes_examples/$CASE/ipynb/tutorial.ipynb" \
    --verify
done
```

### Phase 3: Verification (automated)

Each build includes `--verify` which:
1. Executes all notebook code cells as a single Python script
2. Compares 13 key metrics against reference pure-Pyomo results
3. Checks atom/element conservation
4. Reports PASS/FAIL with max deviation

### Phase 4: CI Integration (future)

`.github/workflows/tutorial-verify.yml`:
```yaml
on: [push, pull_request]
jobs:
  verify-tutorials:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Verify all tutorials
        run: |
          for notebook in */ipynb/tutorial.ipynb; do
            python .claude/skills/idaes-tutorial/builder.py \
              --verify-existing "$notebook"
          done
```

## 5. Builder Enhancement Roadmap

### Current capability (builder.py v1)

- [x] Auto-discover package under `src/`
- [x] Extract kinetics, properties, balances via import
- [x] Run reference simulation for baseline values
- [x] Generate notebook skeleton from templates

### Needed for Case 2 (builder.py v2)

- [ ] Support **real physical properties** (Perrys/RPP4) — not just Constant
- [ ] Support **pseudo-first-order kinetics** (single-reactant power law)
- [ ] Support **geometry-based PFR** (L/A → V) vs normalized volume
- [ ] Support **isothermal mode** (no energy balance derivative)
- [ ] Support **both modes** in one notebook (toggleable parameter)
- [ ] Auto-generate **gap analysis** from case_specification.md + src/
- [ ] Template system: `templates/cstr_pfr.py`, `templates/pfr_only.py`, etc.

### Future (builder.py v3)

- [ ] Multi-objective optimization section (Pareto front)
- [ ] Dynamic simulation section (startup profiles)
- [ ] Parameter estimation section (calibration against data)
- [ ] Recycle loop with SequentialDecomposition
- [ ] Stream table with IDAES `create_stream_table_dataframe()`

## 6. Case Pipeline Schedule

| Phase | Case | Action | Effort | Depends On |
|-------|------|--------|--------|------------|
| 1 | pfr-config | Create gap_analysis.md + instruction-01.md | Small | — |
| 2 | pfr-config | Extend builder.py for real props + 1st-order kinetics | Medium | Phase 1 |
| 3 | pfr-config | Build + verify notebook | Medium | Phase 2 |
| 4 | pfr-config | Test both isothermal + jacket modes | Small | Phase 3 |
| 5 | both | CI integration (.github/workflows) | Small | Phase 3 |
| 6 | future | Template system for rapid new-case onboarding | Large | Phase 5 |

## 7. Directory Convention (Standardized)

Every case in the batch pipeline follows this layout:

```
idaes_examples/<case-slug>/
  src/<pkg>/                          # Pure-Pyomo reference (already exists)
    __init__.py
    kinetics.py                       # ReactionParameters, rate_r1, rate_r2
    balances.py                       # STOICHIOMETRY, pfr_material_rhs, ...
    properties.py                     # Cp, Rho, T_ref, mixture functions
    config.py                         # SimulationConfig dataclass + load_config
    model.py                          # build_model(config) -> ConcreteModel
    runner.py                         # run_simulation(config) -> (model, result)
    discretization.py                 # discretize(model, config)
    initialization.py                 # initialize_profiles(model, config)
    solver.py                         # solve_model(model, config)
    validation.py                     # extract_result, assert_conversion, ...
    calibration.py                    # (optional) run_calibration
    postprocessing.py                 # (optional) plot functions
    cli.py                            # (optional) CLI entry point
    report.py                         # (optional) print_report
  configs/
    forward_simulation.yaml           # Reference simulation config
    isothermal_reference.yaml         # (optional) alternative mode
    jacket_calibration.yaml           # (optional) calibration config
  caseinstruction/
    instruction-01.md                 # Chemistry, specs, math (Fogler-style)
  tests/                              # pytest test suite (already exists)
  ipynb/
    plan/
      gap_analysis_and_implementation_plan.md   # Notebook structure plan
    tutorial.ipynb                    # Generated self-contained notebook
```

## 8. Token Budget Analysis

| Component | Tokens (est.) |
|-----------|---------------|
| Title + learning outcomes | 400 |
| Chemistry + Mermaid diagram | 600 |
| Imports + kinetics + balances | 1,500 |
| Property package config | 800 |
| Flowsheet construction (CSTR/Mixer/PFR) | 2,500 |
| Initialization | 500 |
| Solve + results extraction | 1,200 |
| PFR profiles + plots | 1,200 |
| Stream summary table | 400 |
| Optimization section | 1,200 |
| Summary + extensions | 500 |
| **Total** (target) | **~11,000** |
| **Upper limit** | **100,000** |
| **Headroom** | **9×** |

Case 1 (cstrpfrinseries) actual: **11,566 tokens** — well within budget.

## 9. Immediate Next Action

**Build Case 2: pfr-config / Ethylene Glycol PFR**

The fastest path (parallelize with Workflow):

```
/workflow idaes-tutorial-build
  args: {
    caseDir: "idaes_examples/pfr-config",
    mode: "full",
    createGapAnalysis: true,
    notebookPath: "idaes_examples/pfr-config/ipynb/ethylene_glycol_pfr.ipynb",
    refConfigName: "jacket_example.yaml"
  }
```

This fan-out:
1. Reads case_specification.md + src/eg_pfr/* + configs/
2. Generates gap_analysis_and_implementation_plan.md
3. Extends builder.py for real properties
4. Builds the notebook
5. Verifies against reference results at 1e-6
