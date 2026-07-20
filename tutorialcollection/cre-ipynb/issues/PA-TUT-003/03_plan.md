# TUT-003 — Plan

## Architecture

```
_extract_case_params(case_dir) → params dict
_get_reference_results(case_dir) → ref dict
    ↓
_cell_*() template functions — generate cell source from params/ref
    ↓
generate_notebook() — assemble all 10 sections
    ↓
verify_notebook() — execute + compare 13 metrics against ref
    ↓
main() — CLI: --case-dir, --output, --verify
```

## Sections to implement

| # | Section | Cell type | Parameterization |
|---|---------|-----------|-----------------|
| 1 | Title | md | comps[0], dH, Ea from params |
| 2 | Imports | code | R_GAS, CP, RHO, A1/Ea1/dH1, A2/Ea2/dH2, STOICH from params |
| 3 | Property Package | md + code | COMPS, Cp, rho, T_ref from params |
| 4 | Flowsheet Construction | md + code | FEED, V_CSTR, UA_CSTR, T_COOL, B_INJ, T_INJ, V_PFR, UA_PFR, T_JACK from params/config |
| 5 | Initialization | md + code | FEED, T_FEED, T_JACK from params |
| 6 | Solve & Results | md + code | Generic (same across cases) |
| 7 | PFR Profiles | md + code | V_PFR, T_JACK from params |
| 8 | Stream Table | md + code | Generic |
| 9 | Optimization | md + code | V_CSTR, ref values |
| 10 | Summary | md | ref values injected |

## Key design decisions
1. **Operating specs from case config** — read configs/forward_simulation.yaml, not hardcoded
2. **Case-type detection** — CSTR+PFR vs single-PFR vs isothermal vs jacket
3. **Reference injection** — ref dict provides exact baseline values for summary table
4. **verify_notebook** — parse 13 metrics from stdout via regex, compare against ref
