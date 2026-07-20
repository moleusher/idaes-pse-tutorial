# TUT-005 — Implementation

## Files Created

1. **`ipynb/build_eg_notebook.py`** — Notebook generator script (~830 lines)
   - Generates self-contained 18-cell .ipynb with all 10 sections
   - Perrys/RPP4/NIST property correlations inline
   - Three model variants: jacket, isothermal, optimization

2. **`ipynb/ethylene_glycol_pfr.ipynb`** — Generated notebook (18 cells)
   - 10 sections with 5 inline exercises
   - Perrys/RPP4 real property package
   - OCFE Lagrange-Radau discretization

3. **`caseinstruction/instruction-01.md`** — Fogler-style case narrative

4. **`ipynb/plan/gap_analysis_and_implementation_plan.md`** — Structure plan

## Test Results
- Return code: 0 ✓
- Jacket: X_EO=0.9633, stoichiometric error=4.34e-14 ✓
- Isothermal: X_EO=1.000 (full conversion at L=5m) ✓
- Optimization: L_opt=3.895m, X_EO=0.9000 ✓
- Hot spot: T_max=375.9K at z=1.539m ✓
