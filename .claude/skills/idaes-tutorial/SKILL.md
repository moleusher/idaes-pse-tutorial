---
name: idaes-tutorial
description: |
  Build self-contained IDAES tutorial Jupyter notebooks for reactor engineering cases.
  Takes a case directory with pure-Pyomo source code and reference results, produces
  a self-contained .ipynb with inline exercises matching the reference to within 1e-6.
  Supports batch generation across multiple cases using the builder CLI.
  Triggers: 'build tutorial', 'generate notebook', 'create IDAES tutorial',
  'idaes tutorial', 'batch tutorial', 'propagation notebook'.
allowed-tools: ["Bash", "Read", "Write", "Edit", "Glob", "Grep", "Agent", "Workflow", "TaskCreate"]
---

# IDAES Tutorial Builder

Generate self-contained Jupyter notebooks that teach IDAES concepts through
reactor engineering case studies — Fogler-style with inline exercises.

## Quick Start

```bash
# Single case
/home/admin/miniconda3/envs/pse/bin/python .claude/skills/idaes-tutorial/builder.py \
  --case-dir idaes_examples/cstrpfrinseries \
  --output ipynb/tutorial.ipynb

# Batch: all cases with case_dir/ipynb/plan/gap_analysis*.md
for CASE in idaes_examples/*/; do
  if [ -f "$CASE/ipynb/plan/gap_analysis_and_implementation_plan.md" ]; then
    /home/admin/miniconda3/envs/pse/bin/python .claude/skills/idaes-tutorial/builder.py \
      --case-dir "$CASE" --output "$CASE/ipynb/tutorial.ipynb"
  fi
done
```

## Files

| Path | Purpose |
|------|---------|
| `SKILL.md` | This file — skill definition and usage guide |
| `builder.py` | CLI tool: case config → notebook builder → .ipynb |
| `templates/cells.py` | Reusable notebook cell templates (markdown + code) |

## Builder Contract

The builder reads a case directory with this structure:

```
case_dir/
  src/<pkg>/           # pure-Pyomo reference implementation
    kinetics.py         # rate_r1, rate_r2, params
    balances.py         # pfr_material_rhs, pfr_energy_rhs, STOICHIOMETRY
    properties.py       # Cp, Rho, T_ref
    config.py           # SimulationConfig dataclass
    model.py            # build_model (reference implementation)
    runner.py           # run_simulation pipeline
  configs/
    forward_simulation.yaml   # reference config
  caseinstruction/
    instruction-*.md    # case description (chemistry, specs, math)
  ipynb/
    plan/
      gap_analysis*.md  # gap analysis with notebook structure
```

Produces:

```
ipynb/
  tutorial.ipynb        # self-contained, <100K tokens, 1e-6 accuracy
```

## Key Design Rules

1. **Self-contained** — zero imports from `src/<pkg>/`. All kinetics, balances,
   constants embedded inline.
2. **FpcTP state definition** — per-phase per-component molar flows.
3. **Manual reactor equations inside FlowsheetBlock** — IDAES unit models
   (CSTR, PFR, Mixer) don't expose `heat_transfer_coefficient` directly;
   manual equations guarantee 1e-6 agreement.
4. **PFR energy RHS MUST use `/cp_flow`** — prevents DAE stiffness.
5. **CSTR volume as `Var(bounds=...)`** — `fix()` for square, `unfix()` for optimization.
6. **8–10 sections**, 4–6 inline exercises, Fogler-style narrative.
7. **Use `# comments`** instead of `"""docstrings"""` inside generated code cells
   (avoids triple-quote conflicts with nbformat raw strings).

## Batch Generation Workflow

For mass-producing tutorials across a case library:

```bash
# 1. Discover all cases with gap analyses
find . -name "gap_analysis_and_implementation_plan.md" -path "*/ipynb/plan/*"

# 2. Generate all (verification built into builder.py --verify flag)
for plan in $(find . -name "gap_analysis*.md" -path "*/ipynb/plan/*"); do
  case_dir=$(dirname $(dirname $(dirname "$plan")))
  /home/admin/miniconda3/envs/pse/bin/python .claude/skills/idaes-tutorial/builder.py \
    --case-dir "$case_dir" --output "$case_dir/ipynb/tutorial.ipynb" --verify
done

# 3. Summary report
grep -r "Max deviation\|PASS\|FAIL" */ipynb/ 2>/dev/null
```

## Lessons Learned (preserve these)

1. **IDAES CSTR/PFR heat transfer**: `has_heat_transfer=True` creates bare `heat` Var on
   `control_volume`. No `heat_transfer_coefficient` or `coolant_temperature` attribute exists.
   Must add custom `Q = UA*(Tc - T)` constraint. For 1e-6 matching, prefer manual equations.
2. **Inside code(r'''...''')**: never use `"""` in generated code — use `#` comments.
3. **PFR initialization fragility**: linear profile with small temperature delta (0.2× band)
   is needed; aggressive profiles cause IPOPT infeasibility.
4. **`pyomo.environ.exp`** must be used inside Expression rules; `math.exp` silently fails.
5. **DOF ≠ 0 is normal** — OCFE discretization adds collocation constraints that create a
   net DOF of N_differential_eqs (5 for 4 flows + 1 temperature). The DAE is well-posed.
