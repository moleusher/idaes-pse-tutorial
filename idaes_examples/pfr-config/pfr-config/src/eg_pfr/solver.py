"""IPOPT availability checks and solve orchestration."""

from __future__ import annotations

from pyomo.environ import SolverFactory
from pyomo.opt import SolverStatus, TerminationCondition

from .config import SolverConfig


class SolverUnavailableError(RuntimeError):
    """Raised when the configured nonlinear solver is not installed."""


def solve_model(model, config: SolverConfig):
    solver = SolverFactory(config.name)
    if not solver.available(exception_flag=False):
        raise SolverUnavailableError(
            f"Solver '{config.name}' is unavailable. Install IPOPT and ensure it is on PATH."
        )

    for key, value in config.options.items():
        solver.options[key] = value

    results = solver.solve(model, tee=config.tee)
    if results.solver.status != SolverStatus.ok or results.solver.termination_condition not in {
        TerminationCondition.optimal,
        TerminationCondition.locallyOptimal,
        TerminationCondition.feasible,
    }:
        raise RuntimeError(
            "Solve failed: "
            f"{results.solver.status} / {results.solver.termination_condition}"
        )
    return results
