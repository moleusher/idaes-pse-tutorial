"""Tests for the two-reaction kinetic system."""

from eg_cstr_pfr.kinetics import (
    R1_PARAMS,
    R2_PARAMS,
    ReactionParameters,
    arrhenius_rate_constant,
    rate_r1,
    rate_r2,
)


def test_r1_parameters_match_instruction():
    """R1: A+B→C with values from instruction-01.md."""
    assert R1_PARAMS.pre_exponential_m3_mol_s == 1.5e5
    assert R1_PARAMS.activation_energy_J_mol == 45000.0
    assert R1_PARAMS.heat_of_reaction_J_mol == -55000.0
    assert R1_PARAMS.gas_constant_J_mol_K == 8.314


def test_r2_parameters_match_instruction():
    """R2: A+C→D with values from instruction-01.md."""
    assert R2_PARAMS.pre_exponential_m3_mol_s == 2.0e7
    assert R2_PARAMS.activation_energy_J_mol == 65000.0
    assert R2_PARAMS.heat_of_reaction_J_mol == -85000.0


def test_arrhenius_k1_increases_with_temperature():
    """Positive Ea means k increases with T."""
    k_low = arrhenius_rate_constant(300.0, R1_PARAMS)
    k_high = arrhenius_rate_constant(400.0, R1_PARAMS)
    assert k_high > k_low


def test_r2_more_temperature_sensitive_than_r1():
    """Ea₂=65 > Ea₁=45 kJ/mol, so k₂/k₁ ratio grows with T."""
    T_low, T_high = 300.0, 400.0
    ratio_low = arrhenius_rate_constant(T_low, R2_PARAMS) / arrhenius_rate_constant(T_low, R1_PARAMS)
    ratio_high = arrhenius_rate_constant(T_high, R2_PARAMS) / arrhenius_rate_constant(T_high, R1_PARAMS)
    assert ratio_high > ratio_low


def test_rate_r1_is_second_order():
    """r1 = k1 * C_A * C_B. Doubling C_A doubles r1."""
    r_base = rate_r1(100.0, 50.0, 350.0)
    r_double_A = rate_r1(200.0, 50.0, 350.0)
    r_double_B = rate_r1(100.0, 100.0, 350.0)
    assert abs(r_double_A / r_base - 2.0) < 1e-12
    assert abs(r_double_B / r_base - 2.0) < 1e-12
