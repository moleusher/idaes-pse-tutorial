"""Two-reaction kinetic system: A+B→C (R1) and A+C→D (R2)."""

from __future__ import annotations

from dataclasses import dataclass
from math import exp
from typing import Any


@dataclass(frozen=True)
class ReactionParameters:
    """Kinetic and thermodynamic parameters for one elementary reaction."""

    pre_exponential_m3_mol_s: float
    activation_energy_J_mol: float
    heat_of_reaction_J_mol: float
    gas_constant_J_mol_K: float = 8.314


R1_PARAMS = ReactionParameters(
    pre_exponential_m3_mol_s=1.5e5,
    activation_energy_J_mol=45000.0,
    heat_of_reaction_J_mol=-55000.0,
)

R2_PARAMS = ReactionParameters(
    pre_exponential_m3_mol_s=2.0e7,
    activation_energy_J_mol=65000.0,
    heat_of_reaction_J_mol=-85000.0,
)


def arrhenius_rate_constant(
    temperature_K: Any,
    params: ReactionParameters,
) -> Any:
    """Return ``k = A * exp(-Ea / (R*T))``; dispatches float vs Pyomo objects."""
    exponent = (
        -params.activation_energy_J_mol
        / params.gas_constant_J_mol_K
        / temperature_K
    )
    if isinstance(temperature_K, (int, float)):
        return params.pre_exponential_m3_mol_s * exp(exponent)

    from pyomo.environ import exp as pyomo_exp

    return params.pre_exponential_m3_mol_s * pyomo_exp(exponent)


def rate_r1(conc_A: Any, conc_B: Any, temperature_K: Any) -> Any:
    """Second-order rate for A + B → C: r₁ = k₁ · C_A · C_B."""
    return arrhenius_rate_constant(temperature_K, R1_PARAMS) * conc_A * conc_B


def rate_r2(conc_A: Any, conc_C: Any, temperature_K: Any) -> Any:
    """Second-order rate for A + C → D: r₂ = k₂ · C_A · C_C."""
    return arrhenius_rate_constant(temperature_K, R2_PARAMS) * conc_A * conc_C
