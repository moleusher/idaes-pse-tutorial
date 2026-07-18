"""Reusable kinetic parameters and rate expressions."""

from __future__ import annotations

from dataclasses import dataclass
from math import exp
from typing import Any


@dataclass(frozen=True)
class KineticParameters:
    """Exact values from IDAES examples-pse ``egprod_reaction.py``."""

    pre_exponential_s_inv: float = 1.5638e-9
    activation_energy_J_mol: float = -40961.36
    gas_constant_J_mol_K: float = 8.314462618
    heat_of_reaction_J_mol: float = -48199.68


DEFAULT_KINETICS = KineticParameters()


def arrhenius_rate_constant(
    temperature_K: Any,
    parameters: KineticParameters = DEFAULT_KINETICS,
) -> Any:
    """Return ``k = A exp(-Ea / RT)``; works with floats or Pyomo objects."""
    exponent = (
        -parameters.activation_energy_J_mol
        / parameters.gas_constant_J_mol_K
        / temperature_K
    )
    if isinstance(temperature_K, (int, float)):
        return parameters.pre_exponential_s_inv * exp(exponent)

    from pyomo.environ import exp as pyomo_exp

    return parameters.pre_exponential_s_inv * pyomo_exp(exponent)


def volumetric_rate(
    concentration_EO_mol_m3: Any,
    temperature_K: Any,
    parameters: KineticParameters = DEFAULT_KINETICS,
) -> Any:
    """Return positive EO consumption rate in mol/(m³·s)."""
    return arrhenius_rate_constant(temperature_K, parameters) * concentration_EO_mol_m3
