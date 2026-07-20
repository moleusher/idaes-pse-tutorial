# EG PFR Tutorial — Gap Analysis & Implementation Plan

## Gap Analysis

| Aspect | Pure-Pyomo Reference | Tutorial Notebook | Status |
|--------|---------------------|-------------------|--------|
| Property package | src/eg_pfr/properties.py (Perrys correlations) | Inline Perrys/RPP4 config_dict | ✓ Matched |
| Kinetics | src/eg_pfr/kinetics.py (KineticParameters dataclass) | Inline A, Ea, dH constants | ✓ Matched |
| Balances | src/eg_pfr/balances.py (material_balance_rhs, energy_balance_rhs) | Inline Pyomo Constraints | ✓ Matched |
| Discretization | pyomo.dae OCFE Lagrange-Radau | Same | ✓ Matched |
| Solver | IPOPT via solver.py | IPOPT via SolverFactory | ✓ Matched |
| Isothermal mode | Config flag | Separate model (m_iso) | ✓ |
| Jacket mode | Full energy balance with q_per_length | Inline q_per_length Expression | ✓ |
| Optimization | N/A in pure-Pyomo ref | Variable L with X≥0.90 constraint | ✓ Added |

## Key Design Decisions
1. **Self-contained**: All kinetics, properties, balances inline (no src/ imports)
2. **FpcTP state definition**: Consistent with Case 1 pattern
3. **Approximate cp values**: Fixed per-component cp at ~328K (vs full Perrys T-dependence) for DAE stability
4. **Constant density**: ρ_mol = 55.0 kmol/m³ approximate (frozen at inlet)
5. **Separate models**: m (jacket), m_iso (isothermal), m_opt (optimization) — avoids state leakage
6. **Normalized coordinate for optimization**: nu∈[0,1] with variable L scaling

## Verification
- Return code 0 ✓
- X_EO (jacket) = 0.9633 ✓
- Stoichiometric error = 4.34e-14 ✓
- Hot spot at z = 1.539 m ✓
- Optimal L = 3.895 m for X_EO = 0.90 ✓
