"""Deterministic initial guesses for the nonlinear collocation model."""

from __future__ import annotations

from .config import BenchmarkConfig


def initialize_profiles(model, config: BenchmarkConfig) -> None:
    """Set stoichiometric linear profiles ending near the requested conversion."""
    target = config.target_conversion or 0.5
    inlet_EO = config.feed.flow_mol_s["EO"]

    for z in model.z:
        fraction = float(z) / config.geometry.length_m
        extent = target * inlet_EO * fraction
        model.flow["EO", z].set_value(config.feed.flow_mol_s["EO"] - extent)
        model.flow["H2O", z].set_value(config.feed.flow_mol_s["H2O"] - extent)
        model.flow["EG", z].set_value(config.feed.flow_mol_s["EG"] + extent)
        model.flow["H2SO4", z].set_value(config.feed.flow_mol_s["H2SO4"])
        model.temperature[z].set_value(config.feed.temperature_K)
