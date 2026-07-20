# Ethylene Glycol PFR — Case Instruction

## 1. Chemistry
- **Reaction**: C₂H₄O + H₂O → C₂H₆O₂ (H₂SO₄ catalyst)
- **Rate law**: r = k·C_EO (pseudo-first-order in EO, zero-order in H₂O and H₂SO₄)
- **Kinetics**: k₀ = 1.5638×10⁻⁹ s⁻¹, Ea = −40,961.36 J/mol (negative), ΔHr = −48,199.68 J/mol
- **Source**: Fogler 5e p.157-160, egprod_reaction.py

## 2. Reactor Configuration
- **Type**: 1D ideal PFR (no axial dispersion, no radial gradients)
- **Geometry**: L = 5.0 m, A_c = 2.7874 m², d = 1.883 m
- **Feed**: EO=58.0, H₂O=239.6, H₂SO₄=0.334, EG=1e-5 mol/s at 328.15 K
- **Thermal**: Jacket-cooled, U_ht = 1011.90 W/(m²·K), T_j = 298.15 K

## 3. Mathematical Blueprint
- Material balance: dF_i/dz = ν_i · r · A_c
- Energy balance: dT/dz = (−ΔHr · r · A_c + q') / Σ(F_i · cp_i)
- Jacket: q' = −U · perimeter · (T − T_j)

## 4. Notebook Sections
1. Title & Learning Outcomes
2. Imports & Perrys/RPP4 Property Data
3. IDAES Property Package Configuration
4. Flowsheet Construction (1D PFR with jacket)
5. Initialization
6. Solve — Jacket Mode
7. PFR Profiles & Hot-Spot Analysis
8. Isothermal Comparison
9. Optimization (minimize L for X ≥ 0.90)
10. Summary
