"""Compose independent model, discretization, initialization, and solver modules."""

from __future__ import annotations

from .config import BenchmarkConfig
from .discretization import discretize
from .initialization import initialize_profiles
from .model import build_model
from .solver import solve_model
from .validation import assert_reference, check_stoichiometry, extract_result


def run_benchmark(config: BenchmarkConfig):
    model = build_model(config)
    discretize(model, config.discretization)
    initialize_profiles(model, config)
    solve_model(model, config.solver)
    result = extract_result(model)
    if config.target_conversion is not None:
        assert_reference(result, config.target_conversion)
        check_stoichiometry(result)
    return model, result
