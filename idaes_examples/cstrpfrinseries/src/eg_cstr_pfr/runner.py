"""Compose the full CSTR+PFR+Mixer simulation pipeline."""

from __future__ import annotations

from pathlib import Path

from .config import SimulationConfig
from .discretization import discretize
from .initialization import initialize_profiles
from .model import build_model
from .solver import solve_model
from .validation import assert_conversion, check_element_conservation, extract_result


def run_simulation(
    config: SimulationConfig,
    output_dir: str | Path | None = None,
):
    """Build, discretize, initialize, solve, validate, and optionally plot."""
    model = build_model(config)
    discretize(model, config.discretization)
    initialize_profiles(model, config)
    solve_model(model, config.solver)
    result = extract_result(model)
    if config.target_conversion is not None:
        assert_conversion(result, config.target_conversion)
        check_element_conservation(result)

    if output_dir is not None:
        from .postprocessing import generate_all_plots

        generate_all_plots(model, output_dir)

    return model, result
