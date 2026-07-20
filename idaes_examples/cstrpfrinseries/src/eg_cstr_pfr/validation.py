"""Result extraction and acceptance checks for the CSTR+PFR+Mixer simulation."""

from __future__ import annotations

from dataclasses import dataclass

from pyomo.environ import value


@dataclass(frozen=True)
class SimulationResult:
    """Key results extracted from a solved CSTR+PFR+Mixer model."""

    cstr_temperature_K: float
    cstr_outlet_flows_mol_s: dict[str, float]
    cstr_Q_W: float
    mixer_temperature_K: float
    mixer_outlet_flows_mol_s: dict[str, float]
    pfr_outlet_temperature_K: float
    pfr_outlet_flows_mol_s: dict[str, float]
    overall_conversion: float
    cooling_PFR_MJ: float
    UA_W_K: float | None = None


@dataclass(frozen=True)
class CalibrationResult(SimulationResult):
    """Result from a calibration run — same fields plus guaranteed U value."""

    UA_W_K: float = 0.0

    def to_simulation_result(self) -> SimulationResult:
        return SimulationResult(
            cstr_temperature_K=self.cstr_temperature_K,
            cstr_outlet_flows_mol_s=self.cstr_outlet_flows_mol_s,
            cstr_Q_W=self.cstr_Q_W,
            mixer_temperature_K=self.mixer_temperature_K,
            mixer_outlet_flows_mol_s=self.mixer_outlet_flows_mol_s,
            pfr_outlet_temperature_K=self.pfr_outlet_temperature_K,
            pfr_outlet_flows_mol_s=self.pfr_outlet_flows_mol_s,
            overall_conversion=self.overall_conversion,
            cooling_PFR_MJ=self.cooling_PFR_MJ,
            UA_W_K=self.UA_W_K,
        )


def extract_result(model) -> SimulationResult:
    """Walk the solved model and extract key values."""
    outlet = model.nu.last()
    return SimulationResult(
        cstr_temperature_K=value(model.cstr_T),
        cstr_outlet_flows_mol_s={
            c: value(model.cstr_F[c]) for c in model.components
        },
        cstr_Q_W=value(model.cstr_Q),
        mixer_temperature_K=value(model.mix_T),
        mixer_outlet_flows_mol_s={
            c: value(model.mix_F[c]) for c in model.components
        },
        pfr_outlet_temperature_K=value(model.pfr_T[outlet]),
        pfr_outlet_flows_mol_s={
            c: value(model.pfr_F[c, outlet]) for c in model.components
        },
        overall_conversion=value(model.conversion),
        cooling_PFR_MJ=value(model.cooling_PFR_MJ),
        UA_W_K=value(model.cstr_UA) if hasattr(model, "cstr_UA") else None,
    )


def extract_calibration_result(model) -> CalibrationResult:
    """Extract results from a calibration run."""
    sim = extract_result(model)
    return CalibrationResult(
        cstr_temperature_K=sim.cstr_temperature_K,
        cstr_outlet_flows_mol_s=sim.cstr_outlet_flows_mol_s,
        cstr_Q_W=sim.cstr_Q_W,
        mixer_temperature_K=sim.mixer_temperature_K,
        mixer_outlet_flows_mol_s=sim.mixer_outlet_flows_mol_s,
        pfr_outlet_temperature_K=sim.pfr_outlet_temperature_K,
        pfr_outlet_flows_mol_s=sim.pfr_outlet_flows_mol_s,
        overall_conversion=sim.overall_conversion,
        cooling_PFR_MJ=sim.cooling_PFR_MJ,
        UA_W_K=value(model.cstr_UA),
    )


def assert_conversion(
    result: SimulationResult,
    target_conversion: float = 0.90,
    conversion_tolerance: float = 1.0e-3,
) -> None:
    """Check that the achieved conversion matches the target."""
    error = abs(result.overall_conversion - target_conversion)
    if error > conversion_tolerance:
        raise AssertionError(
            f"Conversion {result.overall_conversion:.8f} differs from target "
            f"{target_conversion:.8f} by {error:.3e}"
        )


def check_element_conservation(result: SimulationResult) -> None:
    """Verify atom balance: total A consumed via both reactions.

    A enters at 50 mol/s total. Outlet A + C + D should conserve carbon backbone.
    Specifically: A_in - A_out = C_out + D_out - C_in - D_in
    Since C_in=D_in=0: A_consumed should equal C_generated (counting A skeleton).
    C has one A-fragment, D has one A-fragment.
    """
    # A enters at 5.0 mol/s.
    # C has 1 A-fragment. D has 2 A-fragments (from A + C → D).
    A_consumed = 5.0 - result.pfr_outlet_flows_mol_s.get("A", 0.0)
    C_net = result.pfr_outlet_flows_mol_s.get("C", 0.0)
    D_net = result.pfr_outlet_flows_mol_s.get("D", 0.0)
    A_in_products = C_net + 2.0 * D_net
    if abs(A_consumed - A_in_products) > 1e-3:
        raise AssertionError(
            f"Element conservation failed: A consumed={A_consumed:.6f}, "
            f"A in products (C+D)={A_in_products:.6f}"
        )
