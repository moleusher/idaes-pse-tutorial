"""Reusable Pyomo expressions for PFR material and energy balances."""

from __future__ import annotations

from typing import Any

from .kinetics import DEFAULT_KINETICS
from .properties import pure_liquid_heat_capacity


STOICHIOMETRY = {
    "EO": -1.0,
    "H2O": -1.0,
    "EG": 1.0,
    "H2SO4": 0.0,
}


def material_balance_rhs(model: Any, z: Any, component: str) -> Any:
    """Return dF_i/dz in mol/(s·m)."""
    return STOICHIOMETRY[component] * model.rate[z] * model.area


def heat_capacity_flow(model: Any, z: Any) -> Any:
    """Return Σ F_i cp_i in W/K."""
    return sum(
        model.flow[component, z]
        * pure_liquid_heat_capacity(component, model.temperature[z])
        for component in model.components
    )


def jacket_heat_per_length(model: Any, z: Any) -> Any:
    """Return jacket heat added to process, W/m (negative for cooling).

    Uses the per-length cooling Expression already stored on the model so that
    reporting and energy-balance contributions are computed from the same source.
    """
    return model.q_per_length[z]


def energy_balance_rhs(model: Any, z: Any) -> Any:
    """Return dT/dz for the explicit jacket model."""
    reaction_heat_W_m = (
        -DEFAULT_KINETICS.heat_of_reaction_J_mol * model.rate[z] * model.area
    )
    return (reaction_heat_W_m + jacket_heat_per_length(model, z)) / heat_capacity_flow(
        model, z
    )
