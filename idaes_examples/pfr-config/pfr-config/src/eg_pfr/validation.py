"""Benchmark result extraction and acceptance checks."""

from __future__ import annotations

from dataclasses import dataclass

from pyomo.environ import value


@dataclass(frozen=True)
class BenchmarkResult:
    conversion: float
    area_m2: float
    outlet_temperature_K: float
    outlet_flows_mol_s: dict[str, float]


@dataclass(frozen=True)
class CalibrationResult:
    conversion: float
    area_m2: float
    outlet_temperature_K: float
    outlet_flows_mol_s: dict[str, float]
    cooling_idaes_MJ: float
    cooling_physical_MJ: float
    U_ht_W_m2_K: float

    def to_benchmark_result(self) -> BenchmarkResult:
        return BenchmarkResult(
            conversion=self.conversion,
            area_m2=self.area_m2,
            outlet_temperature_K=self.outlet_temperature_K,
            outlet_flows_mol_s=self.outlet_flows_mol_s,
        )


def extract_result(model) -> BenchmarkResult:
    outlet = model.z.last()
    return BenchmarkResult(
        conversion=value(model.conversion),
        area_m2=value(model.area),
        outlet_temperature_K=value(model.temperature[outlet]),
        outlet_flows_mol_s={
            component: value(model.flow[component, outlet])
            for component in model.components
        },
    )


def extract_calibration_result(model) -> CalibrationResult:
    outlet = model.z.last()
    return CalibrationResult(
        conversion=value(model.conversion),
        area_m2=value(model.area),
        outlet_temperature_K=value(model.temperature[outlet]),
        outlet_flows_mol_s={
            component: value(model.flow[component, outlet])
            for component in model.components
        },
        cooling_idaes_MJ=value(model.cooling_idaes_MJ),
        cooling_physical_MJ=value(model.cooling_physical_MJ),
        U_ht_W_m2_K=value(model.U_ht_W_m2_K),
    )


def assert_reference(
    result: BenchmarkResult,
    target_conversion: float = 0.90,
    conversion_tolerance: float = 1.0e-3,
) -> None:
    error = abs(result.conversion - target_conversion)
    if error > conversion_tolerance:
        raise AssertionError(
            f"Conversion {result.conversion:.8f} differs from target "
            f"{target_conversion:.8f} by {error:.3e}"
        )


def check_stoichiometry(result: BenchmarkResult) -> None:
    eo_consumed = 58.0 - result.outlet_flows_mol_s["EO"]
    h2o_consumed = 239.6 - result.outlet_flows_mol_s["H2O"]
    eg_generated = result.outlet_flows_mol_s["EG"] - 1.0e-5
    if max(abs(eo_consumed - h2o_consumed), abs(eo_consumed - eg_generated)) > 1e-4:
        raise AssertionError("Stoichiometric molar-flow conservation failed")
