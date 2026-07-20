"""Calibration orchestration: find CSTR UA that achieves target conversion."""

from __future__ import annotations

from dataclasses import dataclass, field

from pyomo.environ import value

from .config import SimulationConfig
from .discretization import discretize
from .initialization import initialize_profiles
from .model import build_model
from .solver import solve_model
from .validation import (
    CalibrationResult,
    assert_conversion,
    check_element_conservation,
    extract_calibration_result,
)


@dataclass(frozen=True)
class CalibrationReport:
    """Summary of a jacket U calibration run."""

    UA_W_K: float  # calibrated CSTR UA
    conversion: float
    cstr_temperature_K: float
    mixer_temperature_K: float
    pfr_outlet_temperature_K: float
    T_max_K: float
    cooling_PFR_MJ: float
    pfr_outlet_flows_mol_s: dict[str, float]
    solve_time_s: float | None = None
    notes: list[str] = field(default_factory=list)


def run_calibration(config: SimulationConfig) -> tuple:
    """Build, discretize, initialize, solve, and extract calibration results."""
    if config.thermal.mode != "jacket" or not config.thermal.calibrate_U:
        raise ValueError(
            "Calibration requires thermal.mode='jacket' and calibrate_U=True"
        )
    if config.cstr.volume_m3 is None:
        raise ValueError("Calibration requires fixed CSTR volume (volume_m3 must be set)")
    if config.pfr_geometry.volume_m3 is None:
        raise ValueError("Calibration requires fixed PFR volume (volume_m3 must be set)")

    model = build_model(config)
    discretize(model, config.discretization)
    initialize_profiles(model, config)
    solve_model(model, config.solver)

    result = extract_calibration_result(model)
    assert_conversion(result.to_simulation_result(), config.target_conversion)
    check_element_conservation(result.to_simulation_result())

    report = CalibrationReport(
        UA_W_K=value(model.cstr_UA),
        conversion=value(model.conversion),
        cstr_temperature_K=value(model.cstr_T),
        mixer_temperature_K=value(model.mix_T),
        pfr_outlet_temperature_K=value(model.pfr_T[model.nu.last()]),
        T_max_K=max(value(model.pfr_T[nu]) for nu in model.nu),
        cooling_PFR_MJ=value(model.cooling_PFR_MJ),
        pfr_outlet_flows_mol_s={
            c: value(model.pfr_F[c, model.nu.last()])
            for c in model.components
        },
    )
    return model, result, report
