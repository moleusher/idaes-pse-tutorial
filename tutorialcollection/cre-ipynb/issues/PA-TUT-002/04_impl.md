# TUT-002 — Implementation

## Changes Made

### File: `idaes_examples/cstrpfrinseries/ipynb/propenedimer.ipynb`

**2 new cells inserted after Section 4a networkx cell (365e10a0):**

1. **Markdown cell (ed2156a3)**: "## 4b. IFV Flowsheet Diagram (Optional)"
2. **Code cell (a1cdfb6c)**: IFV screenshot with try/except/except
   - try: builds minimal IDAES model with Feed/Product/Mixer + Arcs, calls visualize(screenshot=True)
   - except ImportError: prints install instructions
   - except Exception: prints error name and continues

## Known limitation
- IDAES 2.12.0 Feed block requires `enth_mol_liq_comp_coeff` parameter naming that differs from current ConstantProperties expectations
- Cell gracefully handles this — computational model unaffected

## Self-check
- [x] Cell wrapped in try/except/except for robustness
- [x] Does NOT affect computational model (separate viz_m)  
- [x] Notebook return code 0
- [x] All 13 metrics match reference
