# TUT-003 — Implementation

## Changes Made

### File: `.claude/skills/idaes-tutorial/builder.py` (377 → ~1270 lines)

Complete rewrite replacing the skeleton with full implementation:

**Data extraction (3 functions):**
- `_extract_case_params()` — extracts kinetics, properties, stoichiometry from src/ package
- `_get_reference_results()` — runs reference sim, extracts 13+ metrics, fixed tuple unpack
- `_extract_operating_specs()` — NEW: reads config YAML for feed/CSTR/Mixer/PFR/thermal specs

**Cell templates (10 functions generating 18 cells):**
1. `_cell_title()` — parameterized with component names, dH, Ea
2. `_cell_imports_and_constants()` — parameterized with R_gas, Cp, rho, kinetics, stoichiometry, auto-detects single vs dual reaction
3. `_cell_property_package()` — parameterized with component list, rho, Cp
4. `_cell_flowsheet()` — parameterized with all operating specs from config YAML
5. `_cell_initialization()` — parameterized with T_feed, T_jack, T_inj, B_inj, feed values
6. `_cell_solve()` — generic solve + 13-metric extraction
7. `_cell_profiles()` — parameterized with V_pfr, T_jack, component names
8. `_cell_stream_table()` — parameterized with component names
9. `_cell_optimization()` — parameterized with component names
10. `_cell_summary()` — injected with actual reference values

**Notebook generation:**
- `generate_notebook()` — assembles all 18 cells from templates

**Verification:**
- `_parse_metrics()` — regex-based extraction of 13 key metrics from notebook stdout
- `verify_notebook()` — execute + parse + compare against reference with tolerance

## Test Results
- Generated notebook: 18 cells, executes with return code 0
- All 13 key metrics match reference to within 1e-6
- X_A=0.9095, Selectivity=8.50, atom balance=4.94e-14 ✓
