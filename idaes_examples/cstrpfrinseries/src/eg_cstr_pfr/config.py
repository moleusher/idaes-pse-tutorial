"""Typed simulation settings and YAML loading for CSTR+PFR+Mixer system."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


@dataclass(frozen=True)
class FeedConfig:
    """Inlet feed conditions to the CSTR."""

    flow_mol_s: dict[str, float] = field(
        default_factory=lambda: {"A": 50.0, "B": 30.0, "C": 0.0, "D": 0.0}
    )
    temperature_K: float = 300.0
    pressure_Pa: float = 1.0e5


@dataclass(frozen=True)
class CstrConfig:
    """CSTR block configuration."""

    volume_m3: float | None = 2.0
    volume_initial_m3: float = 2.0
    UA_W_K: float = 5000.0
    coolant_temperature_K: float = 290.0


@dataclass(frozen=True)
class MixerConfig:
    """Intermediate B-injection mixer configuration."""

    B_injection_flow_mol_s: float = 20.0
    B_injection_temperature_K: float = 290.0


@dataclass(frozen=True)
class PfrGeometryConfig:
    """PFR geometry. volume_m3=None means design mode (free variable)."""

    volume_m3: float | None = 5.0
    volume_initial_m3: float = 5.0
    length_m: float = 5.0


@dataclass(frozen=True)
class ThermalConfig:
    """Thermal configuration for the PFR jacket (volumetric UA/V)."""

    mode: str = "jacket"
    jacket_temperature_K: float = 310.0
    heat_transfer_coefficient_W_m3_K: float = 8000.0
    calibrate_U: bool = False
    U_bounds_W_m3_K: tuple[float, float] = (100.0, 100000.0)


@dataclass(frozen=True)
class DiscretizationConfig:
    """Spatial discretization settings for the PFR."""

    method: str = "ocfe"
    nfe: int = 20
    ncp: int = 3
    scheme: str = "LAGRANGE-RADAU"


@dataclass(frozen=True)
class SolverConfig:
    """Nonlinear solver settings."""

    name: str = "ipopt"
    tee: bool = False
    options: dict[str, Any] = field(
        default_factory=lambda: {"tol": 1.0e-8, "max_iter": 2000}
    )


@dataclass(frozen=True)
class SimulationConfig:
    """Top-level configuration for the CSTR+PFR+Mixer simulation."""

    feed: FeedConfig = field(default_factory=FeedConfig)
    cstr: CstrConfig = field(default_factory=CstrConfig)
    mixer: MixerConfig = field(default_factory=MixerConfig)
    pfr_geometry: PfrGeometryConfig = field(default_factory=PfrGeometryConfig)
    thermal: ThermalConfig = field(default_factory=ThermalConfig)
    discretization: DiscretizationConfig = field(default_factory=DiscretizationConfig)
    solver: SolverConfig = field(default_factory=SolverConfig)
    target_conversion: float | None = 0.90
    constant_density: bool = True


def _section(data: dict[str, Any], key: str) -> dict[str, Any]:
    value = data.get(key, {})
    if not isinstance(value, dict):
        raise TypeError(f"Config section '{key}' must be a mapping")
    return value


def load_config(path: str | Path) -> SimulationConfig:
    """Load a compact runtime YAML config; scientific parameters stay in modules."""
    with Path(path).open("r", encoding="utf-8") as stream:
        data = yaml.safe_load(stream) or {}

    feed_data = _section(data, "feed")
    cstr_data = _section(data, "cstr")
    mixer_data = _section(data, "mixer")
    pfr_data = _section(data, "pfr_geometry")
    thermal_data = _section(data, "thermal")
    disc_data = _section(data, "discretization")
    solver_data = _section(data, "solver")

    defaults = SimulationConfig()
    return SimulationConfig(
        feed=FeedConfig(**feed_data) if feed_data else defaults.feed,
        cstr=CstrConfig(**cstr_data) if cstr_data else defaults.cstr,
        mixer=MixerConfig(**mixer_data) if mixer_data else defaults.mixer,
        pfr_geometry=(
            PfrGeometryConfig(**pfr_data) if pfr_data else defaults.pfr_geometry
        ),
        thermal=ThermalConfig(**thermal_data) if thermal_data else defaults.thermal,
        discretization=(
            DiscretizationConfig(**disc_data) if disc_data else defaults.discretization
        ),
        solver=SolverConfig(**solver_data) if solver_data else defaults.solver,
        target_conversion=data.get("target_conversion", defaults.target_conversion),
        constant_density=data.get("constant_density", defaults.constant_density),
    )
