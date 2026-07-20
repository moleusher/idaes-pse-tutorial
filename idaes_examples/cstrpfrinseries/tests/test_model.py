"""Structural tests for the CSTR+PFR+Mixer model (no solver required)."""

from eg_cstr_pfr.config import SimulationConfig
from eg_cstr_pfr.discretization import discretize
from eg_cstr_pfr.model import build_model


def test_model_builds_and_discretizes():
    """Model builds and discretizes without errors."""
    config = SimulationConfig()
    model = build_model(config)
    discretize(model, config.discretization)
    # Check collocation points: nfe=20, ncp=3 → 20*3+1 = 61 points
    nu_pts = sorted(model.nu)
    assert len(nu_pts) == 61
    assert nu_pts[0] == 0.0
    assert nu_pts[-1] == 1.0


def test_cstr_variables_and_constraints_exist():
    """CSTR block has required variables and constraints."""
    config = SimulationConfig()
    model = build_model(config)
    assert hasattr(model, "cstr_F")
    assert hasattr(model, "cstr_T")
    assert hasattr(model, "cstr_V")
    assert hasattr(model, "cstr_Q")
    assert hasattr(model, "cstr_mass_balance")
    assert hasattr(model, "cstr_energy_balance")


def test_mixer_variables_and_constraints_exist():
    """Mixer block has required variables and constraints."""
    config = SimulationConfig()
    model = build_model(config)
    assert hasattr(model, "mix_F")
    assert hasattr(model, "mix_T")
    assert hasattr(model, "mixer_mass_balance")
    assert hasattr(model, "mixer_energy_balance")


def test_pfr_variables_exist():
    """PFR block has ContinuousSet, Vars, and DerivativeVars."""
    config = SimulationConfig()
    model = build_model(config)
    assert hasattr(model, "nu")
    assert hasattr(model, "pfr_F")
    assert hasattr(model, "pfr_dF_dnu")
    assert hasattr(model, "pfr_T")
    assert hasattr(model, "pfr_dT_dnu")  # jacket mode by default
    assert hasattr(model, "pfr_mass_balance")
    assert hasattr(model, "pfr_energy_balance")


def test_isothermal_mode_has_no_temperature_derivative():
    """Isothermal mode should not create a dT_dnu DerivativeVar."""
    config = SimulationConfig()
    config = SimulationConfig(
        thermal=config.thermal.__class__(
            mode="isothermal",
            jacket_temperature_K=310.0,
            heat_transfer_coefficient_W_m3_K=0.0,
        ),
        target_conversion=None,
    )
    model = build_model(config)
    assert hasattr(model, "pfr_isothermal")
    assert not hasattr(model, "pfr_dT_dnu")
    assert not hasattr(model, "pfr_energy_balance")
