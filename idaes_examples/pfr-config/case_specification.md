---
type: meta
status: developing
created: 2026-07-18
updated: 2026-07-18
tags: [pfr, ethylene-glycol, idaes, pyomo, benchmark, workspace]
related:
  - "[[管式反应器模型分类与选择]]"
  - "[[管式聚合反应器推导框架]]"
  - "[[正交配置法 (OC) 理论]]"
sources:
  - ".raw/notebooklm/idaes_eg_pfr/plug_flow_reactor_doc.ipynb"
  - ".raw/notebooklm/idaes_eg_pfr/plug_flow_reactor_testing.ipynb"
  - ".raw/notebooklm/idaes_eg_pfr/egprod_ideal.py"
  - ".raw/notebooklm/idaes_eg_pfr/egprod_reaction.py"
---

# Case Specification — Ethylene Glycol PFR (IDAES → Pure Pyomo)

## 1. Problem identity

| Item | Value |
|------|-------|
| Source | IDAES examples-pse PFR EG tutorial (Fogler 5e p.157–160 adapted) |
| Raw archive | `.raw/notebooklm/idaes_eg_pfr/` |
| Config | [[reaction_config.yaml]] (this folder) |
| Chemistry | EO + H₂O → EG (H₂SO₄ catalyst, stoich 0) |
| Target stack | **Pure Pyomo** (`pyomo.dae` + IPOPT); **no IDAES** unit models |
| Math structure | 1D **ideal-ivp** PFR · global NLP · ContinuousSet `z ∈ [0, 5.0]` · **OCFE** (Lagrange–Radau) |

## 2. Species

| Key | Name | Role | MW (g/mol) | Source |
|-----|------|------|------------|--------|
| `EO` | ethylene oxide | reactant (limiting) | 44.054 | `egprod_ideal.py` |
| `H2O` | water | reactant (excess) | 18.015 | idem |
| `EG` | ethylene glycol | product | 62.069 | idem |
| `H2SO4` | sulfuric acid | catalyst (stoich 0) | 98.078 | idem |

**State variable basis (user constraint):** molar flows `F_EO(z)`, `F_H2O(z)`, `F_EG(z)` (+ `T(z)` for energy). Catalyst flow `F_H2SO4` is constant (inert to stoichiometry) and may be carried as a parameter or algebraic state.

Liquid phase only. IDAES state definition was `FpcTP`; pure-Pyomo reformulation keeps molar-flow basis and drops vapor.

## 3. Stoichiometry and kinetics

**Reaction R1**

\[
\mathrm{C_2H_4O + H_2O \xrightarrow{H_2SO_4} C_2H_6O_2}
\]

**Rate law** (volumetric; power law on molarity of EO only):

\[
r = k\, C_{\mathrm{EO}}, \qquad
k = k_0 \exp\!\left(-\frac{E_a}{RT}\right)
\]

| Parameter | Exact value | Unit | Source |
|-----------|-------------|------|--------|
| \(k_0\) (`arrhenius_const`) | **1.5638×10⁻⁹** | s⁻¹ | `egprod_reaction.py` |
| \(E_a\) (`energy_activation`) | **−40961.36** | J/mol | idem (**negative Ea — keep exact**) |
| \(\Delta H_r\) (`dh_rxn_ref`) | **−48199.68** | J/mol | idem (PCCP 2018) |
| Order in EO | 1 | — | idem |
| Order in H₂O, H₂SO₄ | 0 (excess / catalyst) | — | idem |

> [!key-insight]
> IDAES stores \(E_a < 0\). With \(k = k_0 e^{-E_a/RT}\), this makes \(k\) **decrease** as \(T\) rises. Do **not** flip the sign when porting — flipping breaks the Fogler-derived \(k_0\) calibration.

Concentration from molar flows under **constant density**:

\[
C_i = \frac{F_i}{v}, \quad v = \frac{F_{\mathrm{tot}}}{\rho_{\mathrm{mol}}}
\quad\Rightarrow\quad
C_{\mathrm{EO}} = \frac{F_{\mathrm{EO}}\,\rho_{\mathrm{mol}}}{F_{\mathrm{tot}}}
\]

Mole balances (axial, ideal PFR, no dispersion):

\[
\frac{\mathrm{d}F_i}{\mathrm{d}z} = \nu_i\, r\, A_c
\]

with \(\nu_{\mathrm{EO}}=\nu_{\mathrm{H2O}}=-1\), \(\nu_{\mathrm{EG}}=+1\), \(\nu_{\mathrm{H2SO4}}=0\).

## 4. Thermodynamics / property mapping (ΔHr, cp, ρ)

### 4.1 Heat of reaction (exact)

\[
\Delta H_r = -48199.68\ \mathrm{J/mol}
\]

Use this constant in the energy equation (IDAES `constant_dh_rxn`). Do not recompute from \(\Delta H_f\) unless validating consistency separately.

### 4.2 Density (constant-ρ simplification)

User physics: **constant density**, no volume contraction, no pressure drop.

- Full IDAES path: Perry liquid molar density correlations per component (`egprod_ideal.py`).
- Pure-Pyomo benchmark path: freeze a **mixture molar density** \(\rho_{\mathrm{mol}}\) at the PFR inlet reference \(T_{\mathrm{in}}=328.15\,\mathrm{K}\) (or document the Perry evaluation you freeze).

Recommended freeze for automation (water-dominated feed, \(T=328.15\,\mathrm{K}\)): evaluate Perry water eqn_type=2 → \(\rho_{\mathrm{mol}}\approx 55\,\mathrm{kmol/m^3}\) (~990 kg/m³). Config stores both:

1. `physics.density_model: constant` / `volume_contraction: false`
2. `parameters.physical_constants` entries for `rho_mol_ref`, `delta_H_r`, and Perry `cp` coefficients for optional T-dependent cp.

### 4.3 Heat capacity

IDAES uses Perry liquid \(c_p(T)\) polynomials per component. For two-way energy coupling:

\[
\sum_i F_i c_{p,i}(T)\,\frac{\mathrm{d}T}{\mathrm{d}z}
  = (-\Delta H_r)\,r\,A_c + q'(z)
\]

where \(q'(z)\) is heat removal per unit length.

Config maps:

| Key | Role |
|-----|------|
| `delta_H_r` | exact −48199.68 J/mol |
| `cp_liq_*_coeff` | Perry coeffs from `egprod_ideal.py` (EO, H2O, EG, H2SO4) |
| `rho_mol_ref` | frozen molar density for constant-ρ path |

## 5. Jacket / cooling mechanics

### 5.1 What IDAES actually does

PFR created with `has_heat_of_reaction=True`, `has_heat_transfer=True`. Cooling is enforced by:

```text
R101.heat_duty.setub(0)   # W; cooling only
```

`heat_duty[t,z]` is a **free profile** (not an explicit \(U_{ht}(T-T_j)\) correlation in the tutorial). Optimization finds the duty profile that meets \(X_{\mathrm{EO}}=0.90\) at minimum operating cost.

**Optimization asserts** (`plug_flow_reactor_testing.ipynb`):

| Quantity | Value |
|----------|-------|
| Conversion | **0.90** (fixed) |
| Length | **5.000 m** |
| Cross-section area | **2.7874 m²** |
| Volume | \(A L \approx 13.937\,\mathrm{m^3}\) |
| Σ heat_duty / 1e6 | **−25.443** (MJ units as printed in notebook) |

> [!gap]
> User recollection of “~91.7% outlet conversion” is **not** in IDAES pytest asserts. Official automated target is **90.0%**. Config validation uses **0.90**.

### 5.2 Pure-Pyomo jacket form (recommended)

Replace free `heat_duty` with an explicit wall model (matches user request for \(U_{ht}\), \(T_j\)):

\[
q'(z) = -\,U_{ht}\,\frac{4}{d}\,(T(z)-T_j)\,A_c
\quad\text{or}\quad
q'(z) = -\,K_{\mathrm{vol}}\,(T-T_j)\,A_c
\]

with \(K_{\mathrm{vol}}=U_{ht}\cdot a\), \(a=4/d\).

**Calibration rule for 100% reproduction:** choose \((U_{ht}, T_j)\) (or a piecewise \(T_j(z)\)) so that the integrated cooling duty matches the IDAES optimum Σ duty within tolerance, **while** \(X_{\mathrm{EO}}(z=L)=0.90\) and \(L=5\,\mathrm{m}\), \(A_c=2.7874\,\mathrm{m^2}\).

Config stores:

- `thermal_configuration.wall_heat_transfer_coefficient` — to be calibrated (null until fitted)
- `thermal_configuration.jacket_zones[0].T_j` — decision / calibrated
- `thermal_configuration.jacket_zones[0].K_vol` — optional alternate parameterization
- validation target: outlet conversion 0.90 ± tol

## 6. Geometry and feeds (optimization benchmark)

### 6.1 Geometry

| Symbol | Value | Unit |
|--------|-------|------|
| \(L\) | 5.0 | m |
| \(A_c\) | 2.7874 | m² |
| \(d = 2\sqrt{A_c/\pi}\) | ≈ 1.883 | m |
| \(V = A_c L\) | ≈ 13.937 | m³ |

### 6.2 Mixed feed → PFR inlet (after Mixer + Heater)

| Species | \(F_{i0}\) (mol/s) |
|---------|---------------------|
| EO | 58.0 |
| H2O | 239.6 |
| H2SO4 | 0.334 |
| EG | ≈ 0 |
| \(T_{\mathrm{in}}\) | 328.15 K (heater outlet LB; may rise in non-isothermal opt) |
| \(P\) | 1×10⁵ Pa (constant; no ΔP) |

## 7. Physics / model variant (framework alignment)

| Flag | Value | Maps to |
|------|-------|---------|
| radial_gradients | false | H1 discard → 1D |
| axial_dispersion | false | H2 discard → IVP |
| energy_balance | non_isothermal | H3/H4 keep; two-way mass⇄energy |
| algebraic_constraints | false | no QSSA |
| volume_contraction | false | constant density |
| pressure_drop | false | no momentum ODE |
| density_model | constant | — |
| **model_variant** | **ideal-ivp** | M4-like 1D non-isothermal PFR |
| state_variable_basis | mole_flow | user constraint |
| discretization | **ocfe** (Lagrange–Radau) | user constraint (IDAES used FD BACKWARD 20 FE — different numerics) |
| solver | IPOPT (global NLP on collocation) | user constraint |

Polymer-specific schema fields are **degraded** (see config): empty moments, gel/glass `none`, `initiator_efficiency.type: not_applicable`.

## 8. Validation targets (automated reproduction)

| Variable | Target | Metric | Tolerance |
|----------|--------|--------|-----------|
| \(X_{\mathrm{EO}}\) at \(z=L\) | **0.90** | abs error | ≤ 1e-3 (match IDAES assert style) |
| \(L\) | 5.000 m | — | fixed domain |
| \(A_c\) | 2.7874 m² | — | fixed for parity case |
| Optional: EG production | ≥ 200 MM lb/yr | inequality | IDAES `eg_prod_con` |

Square (isothermal init) asserts for reference only: \(A_c\approx 1.1490\), \(X=0.50\), Σduty/1e6≈−70.708 — **not** the primary pure-Pyomo parity target.

## 9. Implementation notes (Pure Pyomo)

Reference code: `E:\projects\pfr-config\` (external project; the vault stores specifications and links only).

1. `ContinuousSet(bounds=(0, 5.0))` named `z`.
2. `TransformationFactory('dae.collocation')` with Radau roots (OCFE); choose `nfe`/`ncp` to match accuracy (start e.g. nfe=20, ncp=3).
3. Differential variables: `F_EO`, `F_H2O`, `F_EG`, `T` (and optionally `F_H2SO4=const`).
4. Algebraic: `C_EO`, `k(T)`, `r`, `F_tot`, heat removal term.
5. BCs at \(z=0\): inlet flows and \(T_{\mathrm{in}}\).
6. Objective (optional parity with IDAES): minimize operating cost; or square problem: fix \(X=0.90\) and solve feasibility / match duty.
7. Solver: IPOPT.

Implemented modules:

| Module | Function |
|--------|----------|
| `config.py` | Typed runtime config + YAML loader |
| `kinetics.py` | Reusable Arrhenius parameterization |
| `properties.py` | Perry density/cp correlations |
| `balances.py` | Material and energy balance RHS |
| `model.py` | Undiscretized 1D Pyomo.DAE model |
| `discretization.py` | OCFE Lagrange–Radau |
| `initialization.py` | Initial profile construction |
| `solver.py` | IPOPT adapter and status checks |
| `validation.py` | Conversion and stoichiometric checks |
| `runner.py` / `cli.py` | Composition and command-line execution |

Verification on 2026-07-18: Pyomo 6.10.1, **7 tests passed**. IPOPT is not installed/on PATH on the current host, so the final NLP solve remains an environment prerequisite.

## 10. Out of scope

- IDAES `FlowsheetBlock`, `GenericParameterBlock`, unit model `PFR`
- Axial dispersion / Danckwerts BCs
- Pressure drop / viscosity
- Polymer moments, gel/glass effects
- Emulsion / multiphase
