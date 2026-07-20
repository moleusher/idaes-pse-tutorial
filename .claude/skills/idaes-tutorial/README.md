# IDAES Tutorial Builder — Reusable Assets

## Directory Map

```
.claude/
  skills/idaes-tutorial/        # Skill: batch-generate IDAES tutorials
    SKILL.md                    # Skill definition (triggers, rules, usage)
    builder.py                  # CLI: case_dir -> .ipynb (parameterized)
    templates/
      build_notebook_reference.py  # Proven full implementation for cstrpfrinseries
    README.md                   # This file

  workflows/                    # Multi-agent orchestration scripts
    idaes-tutorial-build.js     # Fan-out: research -> build -> verify
    idaes-api-research.js       # Fan-out: IDAES API exploration only
```

## How These Assets Were Created

During the CSTR+PFR In-Series tutorial build:

1. **Research phase** (`idaes-api-research.js`): 3 parallel agents explored
   IDAES GenericParameterBlock, GenericReactionParameterBlock, and
   CSTR/Mixer/PFR unit model source code to find exact config_dict formats.

2. **Build phase** (`idaes-tutorial-build.js`): Combined research findings
   with case parameters to generate a notebook builder script.

3. **Verify phase**: Executed the notebook and compared all 13 key metrics
   against the pure-Pyomo reference. Achieved 6.26e-10 max deviation.

4. **Extraction**: The proven `build_notebook.py` was copied to
   `templates/build_notebook_reference.py`. The generalized `builder.py`
   was created to support arbitrary case directories.

## Reuse Patterns

### Pattern A: Single Case (CLI)

```bash
python .claude/skills/idaes-tutorial/builder.py \
  --case-dir idaes_examples/cstrpfrinseries \
  --output idaes_examples/cstrpfrinseries/ipynb/propenedimer.ipynb \
  --verify
```

### Pattern B: Batch Generation (Shell Loop)

```bash
for DIR in idaes_examples/*/; do
  if [ -f "$DIR/ipynb/plan/gap_analysis_and_implementation_plan.md" ]; then
    python .claude/skills/idaes-tutorial/builder.py \
      --case-dir "$DIR" \
      --output "$DIR/ipynb/tutorial.ipynb" \
      --verify
  fi
done
```

### Pattern C: Workflow-Driven (Multi-Agent)

```
/workflow idaes-tutorial-build
Workflow({name: "idaes-tutorial-build", args: {caseDir: "path/to/case"}})
```

### Pattern D: Skill Invocation

Mention any trigger phrase ("build tutorial", "generate notebook", etc.)
and the `idaes-tutorial` skill loads automatically.

## Migration Path

To add a new case to the batch pipeline:

1. Ensure the case has the standard layout:
   ```
   case_dir/
     src/<pkg>/         # pure-Pyomo implementation
       kinetics.py      # R1_PARAMS, R2_PARAMS, rate_r1, rate_r2
       balances.py      # STOICHIOMETRY, pfr_material_rhs, pfr_energy_rhs
       properties.py    # Cp, Rho, T_ref
       config.py        # SimulationConfig, load_config
     configs/
       *.yaml           # reference simulation config
     caseinstruction/
       *.md             # case description
     ipynb/plan/
       gap_analysis*.md # notebook structure plan
   ```

2. Run `builder.py --case-dir <path> --output <path>/tutorial.ipynb --verify`

3. The builder auto-discovers the package, extracts kinetics/properties/balances,
   runs the reference simulation, and generates a self-contained notebook.
