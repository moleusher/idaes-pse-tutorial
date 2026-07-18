"""Standalone liquid property correlations extracted from ``egprod_ideal.py``."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping


MOLECULAR_WEIGHT_KG_MOL = {
    "EO": 44.054e-3,
    "H2O": 18.015e-3,
    "EG": 62.069e-3,
    "H2SO4": 98.078e-3,
}

# Perry liquid-density forms used by IDAES. Coefficients return kmol/m³.
DENSITY_COEFFICIENTS = {
    "EO": (1, 1.1836, 0.26024, 469.15, 0.2696),
    "H2O": (2, -13.851, 0.64038, -0.00191, 1.8211e-6),
    "EG": (1, 1.315, 0.25125, 720.0, 0.21868),
    "H2SO4": (2, 23.669, -2.5307e-2, 3.3523e-4, -1.8538e-7),
}

# Numeric Perry cp coefficients. Polynomial result is numerically J/(mol·K).
CP_LIQUID_COEFFICIENTS = {
    "EO": (144.71, -0.75887, 0.0028261, -3.064e-6, 0.0),
    "H2O": (276.37, -2.0901, 0.008125, -1.4116e-5, 9.3701e-9),
    "EG": (35.540, 0.43678, -1.8486e-4, 0.0, 0.0),
    "H2SO4": (-202.695, 2.9994, -9.239e-3, 1.0113e-5, 0.0),
}


@dataclass(frozen=True)
class ConstantMixtureProperties:
    molar_density_mol_m3: float
    reference_temperature_K: float


def pure_liquid_molar_density(component: str, temperature_K: Any) -> Any:
    """Evaluate the Perry liquid molar-density form in mol/m³."""
    equation_type, c1, c2, c3, c4 = DENSITY_COEFFICIENTS[component]
    if equation_type == 1:
        density_kmol_m3 = c1 / c2 ** (1.0 + (1.0 - temperature_K / c3) ** c4)
    else:
        density_kmol_m3 = (
            c1 + c2 * temperature_K + c3 * temperature_K**2 + c4 * temperature_K**3
        )
    return density_kmol_m3 * 1000.0


def pure_liquid_heat_capacity(component: str, temperature_K: Any) -> Any:
    """Evaluate the Perry liquid cp polynomial in J/(mol·K)."""
    c1, c2, c3, c4, c5 = CP_LIQUID_COEFFICIENTS[component]
    return (
        c1
        + c2 * temperature_K
        + c3 * temperature_K**2
        + c4 * temperature_K**3
        + c5 * temperature_K**4
    )


def ideal_mixture_molar_density(
    flows_mol_s: Mapping[str, float],
    temperature_K: float,
) -> float:
    """Use additive liquid molar volumes to freeze the inlet density."""
    total_flow = sum(flows_mol_s.values())
    reciprocal_density = sum(
        (flow / total_flow) / pure_liquid_molar_density(name, temperature_K)
        for name, flow in flows_mol_s.items()
    )
    return 1.0 / reciprocal_density
