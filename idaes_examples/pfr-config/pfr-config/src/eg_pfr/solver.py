"""IPOPT availability checks and solve orchestration."""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

from pyomo.environ import SolverFactory
from pyomo.opt import SolverStatus, TerminationCondition

from .config import SolverConfig


class SolverUnavailableError(RuntimeError):
    """Raised when the configured nonlinear solver is not installed."""


def _find_executable(name: str) -> str | None:
    """Return the full path to *name*, or None if not found.

    Searches PATH first, then looks alongside the current Python interpreter
    (covers conda/env installs where the bin dir is not on PATH).
    """
    found = shutil.which(name)
    if found is not None:
        return found
    # Try next to the running Python (conda / venv pattern).
    sibling = Path(sys.executable).with_name(name)
    if sibling.is_file():
        return str(sibling)
    return None


def solve_model(model, config: SolverConfig):
    executable = _find_executable(config.name)
    if executable is not None:
        os.environ.setdefault("PATH", "")
        bin_dir = str(Path(executable).parent)
        if bin_dir not in os.environ["PATH"]:
            os.environ["PATH"] = f"{bin_dir}{os.pathsep}{os.environ['PATH']}"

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
