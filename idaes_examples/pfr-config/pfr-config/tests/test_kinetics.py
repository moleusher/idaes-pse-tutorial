from math import isclose

from eg_pfr.kinetics import DEFAULT_KINETICS, arrhenius_rate_constant


def test_exact_idaes_parameters_are_preserved():
    assert DEFAULT_KINETICS.pre_exponential_s_inv == 1.5638e-9
    assert DEFAULT_KINETICS.activation_energy_J_mol == -40961.36
    assert DEFAULT_KINETICS.heat_of_reaction_J_mol == -48199.68


def test_arrhenius_value_near_fogler_reference():
    # The package comments state k≈0.331/min at the calibration condition.
    k_per_s = arrhenius_rate_constant(328.15)
    assert isclose(k_per_s * 60.0, 0.331, rel_tol=0.08)


def test_negative_activation_energy_decreases_k_with_temperature():
    assert arrhenius_rate_constant(400.0) < arrhenius_rate_constant(328.15)
