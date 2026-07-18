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
    model.heat_transfer_coefficient = Param(
        initialize=config.thermal.heat_transfer_coefficient_W_m2_K,
        mutable=True,
    )
    model.jacket_temperature = Param(
        initialize=config.thermal.jacket_temperature_K,
        mutable=True,
    )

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

    return model
