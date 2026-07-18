"""Calibration orchestration: find U_ht that matches X=0.90 with fixed Tj."""

from __future__ import annotations

from dataclasses import dataclass, field

from pyomo.environ import value

from .config import BenchmarkConfig
from .discretization import discretize
from .initialization import initialize_profiles
from .model import build_model
from .solver import solve_model
from .validation import (
    CalibrationResult,
    assert_reference,
    check_stoichiometry,
    extract_calibration_result,
)


@dataclass(frozen=True)
class CalibrationReport:
    U_ht_W_m2_K: float
    conversion: float
    outlet_temperature_K: float
    T_max_K: float
    cooling_idaes_MJ: float
    cooling_physical_MJ: float
    outlet_flows_mol_s: dict[str, float]
    solve_time_s: float | None = None
    notes: list[str] = field(default_factory=list)


def run_calibration(config: BenchmarkConfig) -> tuple:
    """Build, discretize, initialize, solve, and extract calibration results."""
    if config.thermal.mode != "jacket" or not config.thermal.calibrate_U:
        raise ValueError(
            "Calibration requires thermal.mode='jacket' and calibrate_U=True"
        )
    if config.geometry.area_m2 is None:
        raise ValueError("Calibration requires fixed geometry (area_m2 must be set)")

    model = build_model(config)
    discretize(model, config.discretization)
    initialize_profiles(model, config)
    solve_model(model, config.solver)

    result = extract_calibration_result(model)
    assert_reference(result.to_benchmark_result(), config.target_conversion)
    check_stoichiometry(result.to_benchmark_result())

    report = CalibrationReport(
        U_ht_W_m2_K=value(model.heat_transfer_coefficient),
        conversion=value(model.conversion),
        outlet_temperature_K=value(model.temperature[model.z.last()]),
        T_max_K=max(
            value(model.temperature[zz]) for zz in model.z
        ),
        cooling_idaes_MJ=value(model.cooling_idaes_MJ),
        cooling_physical_MJ=value(model.cooling_physical_MJ),
        outlet_flows_mol_s={
            c: value(model.flow[c, model.z.last()]) for c in model.components
        },
    )
    return model, result, report
