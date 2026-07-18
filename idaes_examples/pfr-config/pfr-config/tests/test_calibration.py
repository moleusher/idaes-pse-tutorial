"""Tests for jacket U calibration mode — no IDAES runtime dependency."""

import pytest
from pyomo.environ import Var

from eg_pfr.calibration import run_calibration
from eg_pfr.config import BenchmarkConfig, DiscretizationConfig, GeometryConfig, ThermalConfig
from eg_pfr.model import build_model
from eg_pfr.validation import check_stoichiometry


def _calibration_config(nfe: int = 20) -> BenchmarkConfig:
    return BenchmarkConfig(
        geometry=GeometryConfig(length_m=5.0, area_m2=2.7874),
        thermal=ThermalConfig(
            mode="jacket",
            jacket_temperature_K=298.15,
            calibrate_U=True,
        ),
        discretization=DiscretizationConfig(nfe=nfe),
    )


def test_calibration_model_has_U_as_var():
    """In calibration mode, heat_transfer_coefficient is a Var, not Param."""
    config = _calibration_config()
    model = build_model(config)
    assert isinstance(model.heat_transfer_coefficient, Var)


def test_calibration_rejects_missing_area():
    """Calibration requires fixed geometry — area must be set."""
    config = BenchmarkConfig(
        thermal=ThermalConfig(mode="jacket", calibrate_U=True),
        geometry=GeometryConfig(area_m2=None),
    )
    with pytest.raises(ValueError, match="area_m2"):
        run_calibration(config)


def test_calibration_rejects_wrong_mode():
    """calibrate_U only works in jacket mode."""
    config = BenchmarkConfig(
        thermal=ThermalConfig(mode="isothermal", calibrate_U=True),
    )
    with pytest.raises(ValueError, match="jacket"):
        run_calibration(config)


def test_calibration_conserves_stoichiometry():
    """Mass balance must hold after calibration solve."""
    config = _calibration_config()
    _, result, _ = run_calibration(config)
    check_stoichiometry(result.to_benchmark_result())
    assert result.conversion == pytest.approx(0.90, abs=1e-3)


def test_calibration_U_is_positive():
    """U_ht must be physically positive for a heat transfer process."""
    config = _calibration_config()
    _, result, _ = run_calibration(config)
    assert result.U_ht_W_m2_K > 0


def test_cooling_has_correct_sign():
    """Cooling must be negative (heat removed from reactor)."""
    config = _calibration_config()
    _, result, _ = run_calibration(config)
    assert result.cooling_physical_MJ < 0
    assert result.cooling_idaes_MJ < 0


def test_grid_independence():
    """U_ht should be stable when refining nfe."""
    config20 = _calibration_config(20)
    config40 = _calibration_config(40)
    _, r20, _ = run_calibration(config20)
    _, r40, _ = run_calibration(config40)
    assert abs(r20.U_ht_W_m2_K - r40.U_ht_W_m2_K) / r20.U_ht_W_m2_K < 1e-3
    assert abs(r20.cooling_physical_MJ - r40.cooling_physical_MJ) < 1e-4
