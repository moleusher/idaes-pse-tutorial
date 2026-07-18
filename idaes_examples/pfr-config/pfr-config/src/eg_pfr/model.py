"""Build the continuous pure-Pyomo PFR model without discretizing it."""

from __future__ import annotations

from math import pi

from pyomo.dae import ContinuousSet, DerivativeVar
from pyomo.environ import (
    ConcreteModel,
    Constraint,
    Expression,
    NonNegativeReals,
    Param,
    Set,
    Var,
)

from .balances import energy_balance_rhs, material_balance_rhs
from .config import BenchmarkConfig
from .kinetics import arrhenius_rate_constant
from .properties import ideal_mixture_molar_density


def build_model(config: BenchmarkConfig) -> ConcreteModel:
    """Build an undiscretized 1D PFR on the physical coordinate z [m]."""
    if not config.constant_density:
        raise NotImplementedError("This reference currently supports constant density only")
    if config.thermal.mode not in {"isothermal", "jacket"}:
        raise ValueError("thermal.mode must be 'isothermal' or 'jacket'")

    model = ConcreteModel(name="Ethylene glycol PFR")
    model.components = Set(initialize=("EO", "H2O", "EG", "H2SO4"), ordered=True)
    model.z = ContinuousSet(bounds=(0.0, config.geometry.length_m))

    inlet = config.feed.flow_mol_s
    model.inlet_flow = Param(model.components, initialize=inlet)
    model.molar_density = Param(
        initialize=ideal_mixture_molar_density(inlet, config.feed.temperature_K),
        mutable=False,
    )

    model.flow = Var(
        model.components,
        model.z,
        domain=NonNegativeReals,
        initialize=lambda m, c, z: inlet[c],
    )
    model.dflow_dz = DerivativeVar(model.flow, wrt=model.z)
    model.temperature = Var(
        model.z,
        bounds=(273.15, 500.0),
        initialize=config.feed.temperature_K,
    )

    if config.geometry.area_m2 is None:
        model.area = Var(
            domain=NonNegativeReals,
            bounds=(1.0e-6, 100.0),
            initialize=config.geometry.area_initial_m2,
        )
    else:
        model.area = Param(initialize=config.geometry.area_m2)

    # Equivalent circular perimeter is only used by jacket mode.
    model.perimeter = Expression(expr=2.0 * (pi * model.area) ** 0.5)

    _calibrate = config.thermal.mode != "isothermal" and config.thermal.calibrate_U
    if _calibrate:
        U_lo, U_hi = config.thermal.U_bounds_W_m2_K
        model.heat_transfer_coefficient = Var(
            domain=NonNegativeReals,
            bounds=(U_lo, U_hi),
            initialize=config.thermal.heat_transfer_coefficient_W_m2_K
            or (U_lo + U_hi) / 2,
        )
    else:
        model.heat_transfer_coefficient = Param(
            initialize=config.thermal.heat_transfer_coefficient_W_m2_K,
            mutable=True,
        )
    model.jacket_temperature = Param(
        initialize=config.thermal.jacket_temperature_K,
        mutable=True,
    )

    # Per-length cooling power at each z-point (negative → cooling).
    def _q_per_length(m, z):
        return (
            -m.heat_transfer_coefficient
            * m.perimeter
            * (m.temperature[z] - m.jacket_temperature)
        )

    model.q_per_length = Expression(model.z, rule=_q_per_length)

    model.total_flow = Expression(
        model.z,
        rule=lambda m, z: sum(m.flow[c, z] for c in m.components),
    )
    model.concentration_EO = Expression(
        model.z,
        rule=lambda m, z: m.flow["EO", z] * m.molar_density / m.total_flow[z],
    )
    model.rate_constant = Expression(
        model.z,
        rule=lambda m, z: arrhenius_rate_constant(m.temperature[z]),
    )
    model.rate = Expression(
        model.z,
        rule=lambda m, z: m.rate_constant[z] * m.concentration_EO[z],
    )

    @model.Constraint(model.components, model.z)
    def material_balance(m, component, z):
        if z == m.z.first():
            return Constraint.Skip
        return m.dflow_dz[component, z] == material_balance_rhs(m, z, component)

    @model.Constraint(model.components)
    def inlet_flow_boundary(m, component):
        return m.flow[component, m.z.first()] == m.inlet_flow[component]

    if config.thermal.mode == "isothermal":

        @model.Constraint(model.z)
        def isothermal_constraint(m, z):
            return m.temperature[z] == config.feed.temperature_K

    else:
        model.dtemperature_dz = DerivativeVar(model.temperature, wrt=model.z)

        @model.Constraint(model.z)
        def energy_balance(m, z):
            if z == m.z.first():
                return Constraint.Skip
            return m.dtemperature_dz[z] == energy_balance_rhs(m, z)

        @model.Constraint()
        def inlet_temperature_boundary(m):
            return m.temperature[m.z.first()] == config.feed.temperature_K

    model.conversion = Expression(
        expr=1.0
        - model.flow["EO", model.z.last()] / model.inlet_flow["EO"]
    )
    if config.target_conversion is not None:

        @model.Constraint()
        def target_conversion_constraint(m):
            return m.conversion == config.target_conversion

    # --- cooling-load reporting (populated after discretization) ---
    def _cooling_idaes_sum(m):
        """IDAES-style nodal sum of heat_duty (J/s → MJ after scaling).

        NOTE: This is a grid-dependent quantity that matches the IDAES
        ``sum(heat_duty[0,x] for x in length_domain)`` convention.
        ``q_per_length`` is in W/m, so multiply by segment length.
        """
        z_pts = sorted(m.z)
        dz = float(config.geometry.length_m) / (len(z_pts) - 1) if len(z_pts) > 1 else 1.0
        return sum(m.q_per_length[zz] for zz in m.z) * dz / 1e6  # MJ

    model.cooling_idaes_MJ = Expression(rule=_cooling_idaes_sum)

    def _cooling_physical_integral(m):
        """Trapezoidal-rule integral of q_per_length along z (W → MJ)."""
        z_pts = sorted(m.z)
        total = 0.0
        for i in range(len(z_pts) - 1):
            dz = z_pts[i + 1] - z_pts[i]
            q_avg = 0.5 * (m.q_per_length[z_pts[i]] + m.q_per_length[z_pts[i + 1]])
            total += q_avg * dz
        return total / 1e6  # MJ

    model.cooling_physical_MJ = Expression(rule=_cooling_physical_integral)

    def _U_ht_value(m):
        return m.heat_transfer_coefficient

    model.U_ht_W_m2_K = Expression(rule=_U_ht_value)

    return model
