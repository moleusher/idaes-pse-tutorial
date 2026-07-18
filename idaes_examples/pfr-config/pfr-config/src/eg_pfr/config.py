"""Typed benchmark settings and YAML loading."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


@dataclass(frozen=True)
class FeedConfig:
    flow_mol_s: dict[str, float] = field(
        default_factory=lambda: {
            "EO": 58.0,
            "H2O": 239.6,
            "EG": 1.0e-5,
            "H2SO4": 0.334,
        }
    )
    temperature_K: float = 328.15
    pressure_Pa: float = 1.0e5


@dataclass(frozen=True)
class GeometryConfig:
    length_m: float = 5.0
    area_m2: float | None = None
    area_initial_m2: float = 0.75


@dataclass(frozen=True)
class ThermalConfig:
    mode: str = "isothermal"
    jacket_temperature_K: float = 298.15
    heat_transfer_coefficient_W_m2_K: float = 0.0
    calibrate_U: bool = False
    U_bounds_W_m2_K: tuple[float, float] = (1.0, 1e6)


@dataclass(frozen=True)
class DiscretizationConfig:
    method: str = "ocfe"
    nfe: int = 20
    ncp: int = 3
    scheme: str = "LAGRANGE-RADAU"


@dataclass(frozen=True)
class SolverConfig:
    name: str = "ipopt"
    tee: bool = False
    options: dict[str, Any] = field(
        default_factory=lambda: {
            "tol": 1.0e-8,
            "max_iter": 2000,
        }
    )


@dataclass(frozen=True)
class BenchmarkConfig:
    feed: FeedConfig = field(default_factory=FeedConfig)
    geometry: GeometryConfig = field(default_factory=GeometryConfig)
    thermal: ThermalConfig = field(default_factory=ThermalConfig)
    discretization: DiscretizationConfig = field(
        default_factory=DiscretizationConfig
    )
    solver: SolverConfig = field(default_factory=SolverConfig)
    target_conversion: float | None = 0.90
    target_cooling_MJ: float | None = None
    constant_density: bool = True


def _section(data: dict[str, Any], key: str) -> dict[str, Any]:
    value = data.get(key, {})
    if not isinstance(value, dict):
        raise TypeError(f"Config section '{key}' must be a mapping")
    return value


def load_config(path: str | Path) -> BenchmarkConfig:
    """Load a compact runtime config; scientific parameters stay in modules."""
    with Path(path).open("r", encoding="utf-8") as stream:
        data = yaml.safe_load(stream) or {}

    feed_data = _section(data, "feed")
    geometry_data = _section(data, "geometry")
    thermal_data = _section(data, "thermal")
    disc_data = _section(data, "discretization")
    solver_data = _section(data, "solver")

    defaults = BenchmarkConfig()
    return BenchmarkConfig(
        feed=FeedConfig(**feed_data) if feed_data else defaults.feed,
        geometry=(
            GeometryConfig(**geometry_data) if geometry_data else defaults.geometry
        ),
        thermal=ThermalConfig(**thermal_data) if thermal_data else defaults.thermal,
        discretization=(
            DiscretizationConfig(**disc_data)
            if disc_data
            else defaults.discretization
        ),
        solver=SolverConfig(**solver_data) if solver_data else defaults.solver,
        target_conversion=data.get("target_conversion", defaults.target_conversion),
        target_cooling_MJ=data.get("target_cooling_MJ", defaults.target_cooling_MJ),
        constant_density=data.get("constant_density", defaults.constant_density),
    )
