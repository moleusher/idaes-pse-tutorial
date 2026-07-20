"""Calibration tests for the CSTR+PFR+Mixer system (requires IPOPT)."""

import pytest

from eg_cstr_pfr.calibration import run_calibration
from eg_cstr_pfr.config import SimulationConfig


def _calibration_config(nfe=20, calibrate=True):
    """Build a base calibration config."""
    return SimulationConfig(
        target_conversion=0.90,
        feed=SimulationConfig().feed.__class__(
            flow_mol_s={"A": 5.0, "B": 3.0, "C": 0.0, "D": 0.0},
            temperature_K=300.0,
        ),
        cstr=SimulationConfig().cstr.__class__(
            volume_m3=0.5,
            volume_initial_m3=0.5,
            UA_W_K=2000.0,
            coolant_temperature_K=320.0,
        ),
        mixer=SimulationConfig().mixer.__class__(
            B_injection_flow_mol_s=2.0,
            B_injection_temperature_K=300.0,
        ),
        pfr_geometry=SimulationConfig().pfr_geometry.__class__(
            volume_m3=3.0,
            volume_initial_m3=3.0,
            length_m=3.0,
        ),
        thermal=SimulationConfig().thermal.__class__(
            mode="jacket",
            jacket_temperature_K=350.0,
            heat_transfer_coefficient_W_m3_K=1000.0 if calibrate else 8000.0,
            calibrate_U=calibrate,
            U_bounds_W_m3_K=(100.0, 100000.0),
        ),
        discretization=SimulationConfig().discretization.__class__(
            nfe=nfe,
            ncp=3,
            scheme="LAGRANGE-RADAU",
        ),
    )


def test_calibration_U_is_var():
    """In calibration mode, cstr_UA is a Var not a Param."""
    config = _calibration_config()
    from eg_cstr_pfr.model import build_model

    model = build_model(config)
    from pyomo.environ import Var as PyomoVar

    assert isinstance(model.cstr_UA, PyomoVar)


def test_calibration_rejects_missing_cstr_volume():
    """Calibration requires a fixed CSTR volume."""
    config = _calibration_config()
    config = SimulationConfig(
        target_conversion=0.90,
        cstr=config.cstr.__class__(volume_m3=None),
        thermal=config.thermal,
        pfr_geometry=config.pfr_geometry,
    )
    with pytest.raises(ValueError, match="CSTR volume"):
        run_calibration(config)


def test_calibration_rejects_missing_pfr_volume():
    """Calibration requires a fixed PFR volume."""
    config = _calibration_config()
    config = SimulationConfig(
        target_conversion=0.90,
        cstr=config.cstr,
        thermal=config.thermal,
        pfr_geometry=config.pfr_geometry.__class__(volume_m3=None),
    )
    with pytest.raises(ValueError, match="PFR volume"):
        run_calibration(config)


def test_calibration_rejects_wrong_mode():
    """Calibration requires jacket mode."""
    config = _calibration_config()
    config = SimulationConfig(
        target_conversion=0.90,
        cstr=config.cstr,
        thermal=config.thermal.__class__(
            mode="isothermal",
            calibrate_U=True,
        ),
        pfr_geometry=config.pfr_geometry,
    )
    with pytest.raises(ValueError, match="jacket"):
        run_calibration(config)


def test_calibration_conserves_mass():
    """After solve, A atom balance holds and X≈0.90."""
    config = _calibration_config(nfe=20)
    model, result, report = run_calibration(config)
    assert abs(result.overall_conversion - 0.90) < 5e-3
    # A consumed = C + 2*D (D has 2 A-fragments from A+C→D)
    A_consumed = 5.0 - result.pfr_outlet_flows_mol_s["A"]
    C_2D = result.pfr_outlet_flows_mol_s["C"] + 2.0 * result.pfr_outlet_flows_mol_s["D"]
    assert abs(A_consumed - C_2D) < 1e-3


def test_calibration_U_is_positive():
    """Calibrated U should be positive."""
    config = _calibration_config(nfe=20)
    model, result, report = run_calibration(config)
    assert report.UA_W_K > 0


def test_grid_independence():
    """U_ht should be consistent between nfe=20 and nfe=40."""
    config_20 = _calibration_config(nfe=20)
    _, _, report_20 = run_calibration(config_20)

    config_40 = _calibration_config(nfe=40)
    _, _, report_40 = run_calibration(config_40)

    rel_diff = abs(report_20.UA_W_K - report_40.UA_W_K) / report_20.UA_W_K
    assert rel_diff < 0.01, f"Grid dependence: U_ht varies by {rel_diff:.4%}"
