"""Tests for constant property model."""

from eg_cstr_pfr.properties import (
    HEAT_CAPACITY_J_MOL_K,
    MOLAR_DENSITY_MOL_M3,
    mixture_heat_capacity,
    mixture_molar_density,
)


def test_constant_values_are_reasonable():
    """Molar density and Cp match the instruction-01.md values."""
    assert MOLAR_DENSITY_MOL_M3 == 40.0
    assert HEAT_CAPACITY_J_MOL_K == 75.0


def test_property_api_returns_expected_values():
    """API returns constant values regardless of arguments."""
    assert mixture_molar_density() == 40.0
    assert mixture_molar_density({"A": 5.0}, 350.0) == 40.0
    assert mixture_heat_capacity() == 75.0
    assert mixture_heat_capacity({"A": 50.0}, 350.0) == 75.0
