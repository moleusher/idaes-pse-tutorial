"""Build the integrated CSTR + Mixer + PFR model without discretizing it.

Uses a normalized volume coordinate nu ∈ [0,1] for the PFR so that the total
PFR volume can be a free variable (ContinuousSet bounds must be fixed).
"""

from __future__ import annotations

from pyomo.dae import ContinuousSet, DerivativeVar
from pyomo.environ import (
    ConcreteModel,
    Constraint,
    Expression,
    NonNegativeReals,
    Param,
    Set,
    Var,
    value,
)

from .balances import (
    cstr_heat_generation,
    cstr_rate_contribution,
    pfr_energy_rhs,
    pfr_material_rhs,
)
from .config import SimulationConfig
from .kinetics import rate_r1, rate_r2
from .properties import HEAT_CAPACITY_J_MOL_K, MOLAR_DENSITY_MOL_M3


def build_model(config: SimulationConfig) -> ConcreteModel:
    """Build an undiscretized CSTR + Mixer + PFR model."""
    if not config.constant_density:
        raise NotImplementedError("This implementation supports constant density only")
    if config.thermal.mode not in {"isothermal", "jacket"}:
        raise ValueError("thermal.mode must be 'isothermal' or 'jacket'")

    m = ConcreteModel(name="CSTR_PFR_Mixer")
    m.components = Set(initialize=("A", "B", "C", "D"), ordered=True)

    Cp = HEAT_CAPACITY_J_MOL_K
    rho_mol = MOLAR_DENSITY_MOL_M3

    # =====================================================================
    # CSTR block
    # =====================================================================
    feed = config.feed.flow_mol_s
    T_feed = config.feed.temperature_K
    T_ref = 298.15

    m.cstr_F = Var(
        m.components,
        domain=NonNegativeReals,
        initialize=lambda m, c: feed.get(c, 10.0),
    )
    m.cstr_T = Var(
        bounds=(273.15, 500.0),
        initialize=340.0,
    )

    # CSTR volume: Param (fixed) or Var (design mode).
    if config.cstr.volume_m3 is None:
        m.cstr_V = Var(
            domain=NonNegativeReals,
            bounds=(1.0e-3, 100.0),
            initialize=config.cstr.volume_initial_m3,
        )
    else:
        m.cstr_V = Param(initialize=config.cstr.volume_m3)

    m.cstr_T_coolant = Param(initialize=config.cstr.coolant_temperature_K)

    # CSTR UA: Param (fixed) or Var (calibration mode).
    _calibrate_cstr = config.thermal.mode != "isothermal" and config.thermal.calibrate_U
    if _calibrate_cstr:
        U_lo, U_hi = config.thermal.U_bounds_W_m3_K
        m.cstr_UA = Var(
            domain=NonNegativeReals,
            bounds=(U_lo, U_hi),
            initialize=config.cstr.UA_W_K or (U_lo + U_hi) / 2,
        )
    else:
        m.cstr_UA = Param(initialize=config.cstr.UA_W_K, mutable=True)

    # CSTR derived quantities
    m.cstr_total_flow = Expression(
        expr=sum(m.cstr_F[c] for c in m.components)
    )
    m.cstr_v0 = Expression(expr=m.cstr_total_flow / rho_mol)

    @m.Expression()
    def cstr_C_A(b):
        return b.cstr_F["A"] / b.cstr_v0

    @m.Expression()
    def cstr_C_B(b):
        return b.cstr_F["B"] / b.cstr_v0

    @m.Expression()
    def cstr_C_C(b):
        return b.cstr_F["C"] / b.cstr_v0

    @m.Expression()
    def cstr_Q(b):
        """CSTR jacket heat duty (negative = cooling)."""
        return b.cstr_UA * (b.cstr_T_coolant - b.cstr_T)

    @m.Expression()
    def cstr_r1(b):
        """R1 rate in CSTR: A+B→C, mol/(m³·s)."""
        return rate_r1(b.cstr_C_A, b.cstr_C_B, b.cstr_T)

    @m.Expression()
    def cstr_r2(b):
        """R2 rate in CSTR: A+C→D, mol/(m³·s)."""
        return rate_r2(b.cstr_C_A, b.cstr_C_C, b.cstr_T)

    @m.Expression()
    def cstr_conversion(b):
        """Conversion of A across CSTR alone."""
        return 1.0 - b.cstr_F["A"] / feed.get("A", 1.0)

    # CSTR mass balances:  F_in,c - F_out,c + (nu_c,R1*r1 + nu_c,R2*r2) * V = 0
    @m.Constraint(m.components)
    def cstr_mass_balance(b, component):
        F_in = feed.get(component, 0.0)
        return (
            F_in
            - b.cstr_F[component]
            + cstr_rate_contribution(
                b.cstr_C_A, b.cstr_C_B, b.cstr_C_C, b.cstr_T, component
            )
            * b.cstr_V
            == 0
        )

    # CSTR energy balance: H_in - H_out + Q + V*sum(-dH*r) = 0
    @m.Constraint()
    def cstr_energy_balance(b):
        total_feed = sum(feed.values())
        H_in = total_feed * Cp * (T_feed - T_ref)
        H_out = b.cstr_total_flow * Cp * (b.cstr_T - T_ref)
        gen = cstr_heat_generation(b.cstr_C_A, b.cstr_C_B, b.cstr_C_C, b.cstr_T, b.cstr_V)
        return H_in - H_out + b.cstr_Q + gen == 0

    # =====================================================================
    # Mixer block (intermediate B injection)
    # =====================================================================
    B_inj = config.mixer.B_injection_flow_mol_s
    T_inj = config.mixer.B_injection_temperature_K

    m.mix_F = Var(
        m.components,
        domain=NonNegativeReals,
        initialize=lambda m, c: feed.get(c, 10.0) + (B_inj if c == "B" else 0.0),
    )
    m.mix_T = Var(bounds=(273.15, 500.0), initialize=330.0)

    @m.Constraint(m.components)
    def mixer_mass_balance(b, component):
        inj = B_inj if component == "B" else 0.0
        return b.mix_F[component] == b.cstr_F[component] + inj

    @m.Constraint()
    def mixer_energy_balance(b):
        cstr_total = sum(b.cstr_F[c] for c in b.components)
        H_cstr = cstr_total * Cp * (b.cstr_T - T_ref)
        H_inj = B_inj * Cp * (T_inj - T_ref)
        mix_total = sum(b.mix_F[c] for c in b.components)
        H_out = mix_total * Cp * (b.mix_T - T_ref)
        return H_cstr + H_inj - H_out == 0

    # =====================================================================
    # PFR block (normalized volume coordinate nu ∈ [0, 1])
    # =====================================================================
    m.nu = ContinuousSet(bounds=(0.0, 1.0))

    # PFR total volume: Param (fixed) or Var (design mode).
    if config.pfr_geometry.volume_m3 is None:
        m.pfr_V_total = Var(
            domain=NonNegativeReals,
            bounds=(1.0e-3, 100.0),
            initialize=config.pfr_geometry.volume_initial_m3,
        )
    else:
        m.pfr_V_total = Param(initialize=config.pfr_geometry.volume_m3)

    m.pfr_F = Var(
        m.components,
        m.nu,
        domain=NonNegativeReals,
        initialize=lambda m, c, nu: feed.get(c, 1.0) * 2,
    )
    m.pfr_dF_dnu = DerivativeVar(m.pfr_F, wrt=m.nu)

    m.pfr_T = Var(
        m.nu,
        bounds=(273.15, 500.0),
        initialize=330.0,
    )

    # PFR thermal: Ua is volumetric (W/m³/K), always a Param.
    m.pfr_Ua = Param(
        initialize=config.thermal.heat_transfer_coefficient_W_m3_K,
        mutable=True,
    )
    m.pfr_T_jacket = Param(
        initialize=config.thermal.jacket_temperature_K,
        mutable=True,
    )

    # PFR derived quantities (indexed by nu)
    m.pfr_total_flow = Expression(
        m.nu,
        rule=lambda m, nu: sum(m.pfr_F[c, nu] for c in m.components),
    )
    m.pfr_v0 = Expression(
        m.nu,
        rule=lambda m, nu: m.pfr_total_flow[nu] / rho_mol,
    )

    @m.Expression(m.nu)
    def pfr_C_A(b, nu):
        return b.pfr_F["A", nu] / b.pfr_v0[nu]

    @m.Expression(m.nu)
    def pfr_C_B(b, nu):
        return b.pfr_F["B", nu] / b.pfr_v0[nu]

    @m.Expression(m.nu)
    def pfr_C_C(b, nu):
        return b.pfr_F["C", nu] / b.pfr_v0[nu]

    @m.Expression(m.nu)
    def pfr_cp_flow(b, nu):
        """Cp * total_flow in W/K."""
        return b.pfr_total_flow[nu] * Cp

    @m.Expression(m.nu)
    def pfr_q_per_volume(b, nu):
        """Volumetric cooling power, W/m³ (negative = cooling)."""
        return -b.pfr_Ua * (b.pfr_T[nu] - b.pfr_T_jacket)

    @m.Expression(m.nu)
    def pfr_r1(b, nu):
        """R1 rate in PFR: A+B→C, mol/(m³·s)."""
        return rate_r1(b.pfr_C_A[nu], b.pfr_C_B[nu], b.pfr_T[nu])

    @m.Expression(m.nu)
    def pfr_r2(b, nu):
        """R2 rate in PFR: A+C→D, mol/(m³·s)."""
        return rate_r2(b.pfr_C_A[nu], b.pfr_C_C[nu], b.pfr_T[nu])

    @m.Expression(m.nu)
    def pfr_conversion(b, nu):
        """Conversion of A along PFR (relative to total A feed)."""
        return 1.0 - b.pfr_F["A", nu] / feed.get("A", 1.0)

    # PFR mass balances (skip nu=0 — handled by boundary conditions)
    @m.Constraint(m.components, m.nu)
    def pfr_mass_balance(b, component, nu):
        if nu == b.nu.first():
            return Constraint.Skip
        return b.pfr_dF_dnu[component, nu] == pfr_material_rhs(
            b.pfr_C_A[nu], b.pfr_C_B[nu], b.pfr_C_C[nu],
            b.pfr_T[nu], component, b.pfr_V_total,
        )

    # PFR boundary conditions (inlet = mixer outlet)
    @m.Constraint(m.components)
    def pfr_inlet_flow(b, component):
        return b.pfr_F[component, b.nu.first()] == b.mix_F[component]

    # PFR energy balance
    if config.thermal.mode == "isothermal":
        @m.Constraint(m.nu)
        def pfr_isothermal(b, nu):
            return b.pfr_T[nu] == b.mix_T

    else:
        m.pfr_dT_dnu = DerivativeVar(m.pfr_T, wrt=m.nu)

        @m.Constraint(m.nu)
        def pfr_energy_balance(b, nu):
            if nu == b.nu.first():
                return Constraint.Skip
            return b.pfr_dT_dnu[nu] * b.pfr_cp_flow[nu] == pfr_energy_rhs(
                b.pfr_C_A[nu], b.pfr_C_B[nu], b.pfr_C_C[nu],
                b.pfr_T[nu], b.pfr_cp_flow[nu], b.pfr_Ua, b.pfr_T_jacket, b.pfr_V_total,
            )

        @m.Constraint()
        def pfr_inlet_temperature(b):
            return b.pfr_T[b.nu.first()] == b.mix_T

    # =====================================================================
    # Global quantities
    # =====================================================================
    total_feed_A = sum(feed.get(c, 0.0) for c in m.components if c == "A") + (
        B_inj if "A" == "B" else 0.0
    )
    # Actually feed A goes only into CSTR: 50 mol/s.
    _feed_A_total = feed.get("A", 0.0)

    m.conversion = Expression(
        expr=1.0 - m.pfr_F["A", m.nu.last()] / _feed_A_total
    )

    if config.target_conversion is not None:

        @m.Constraint()
        def target_conversion_constraint(b):
            return b.conversion == config.target_conversion

    # PFR cooling load (trapezoidal integral over normalized volume)
    def _cooling_MJ(b):
        nu_pts = sorted(b.nu)
        total = 0.0
        for i in range(len(nu_pts) - 1):
            dnu = nu_pts[i + 1] - nu_pts[i]
            q_avg = 0.5 * (b.pfr_q_per_volume[nu_pts[i]] + b.pfr_q_per_volume[nu_pts[i + 1]])
            total += q_avg * dnu
        return total * value(b.pfr_V_total) / 1e6  # W·m³ → MJ

    m.cooling_PFR_MJ = Expression(rule=_cooling_MJ)

    def _Ua_value(b):
        return b.cstr_UA

    m.U_ht_W_m3_K = Expression(rule=_Ua_value)

    return m
