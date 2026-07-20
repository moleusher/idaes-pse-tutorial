"""Constant property model for the A/B/C/D system (extensible to correlations).

Uses gas-phase molar density (~40 mol/m³ at 1 atm, 300 K) to give
physically reasonable concentration levels for the second-order kinetics.
"""

from __future__ import annotations

from typing import Any

# Gas-phase molar density at ~1 atm, 300 K: P/RT = 1e5/(8.314*300) ≈ 40 mol/m³
MOLAR_DENSITY_MOL_M3: float = 40.0
HEAT_CAPACITY_J_MOL_K: float = 75.0


def mixture_molar_density(
    _flows: Any = None,
    _temperature_K: Any = None,
) -> float:
    """Return constant molar density in mol/m³."""
    return MOLAR_DENSITY_MOL_M3


def mixture_heat_capacity(
    _flows: Any = None,
    _temperature_K: Any = None,
) -> float:
    """Return constant heat capacity in J/(mol·K)."""
    return HEAT_CAPACITY_J_MOL_K
