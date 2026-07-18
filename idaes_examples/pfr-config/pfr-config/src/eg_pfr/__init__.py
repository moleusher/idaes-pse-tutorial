"""Modular pure-Pyomo ethylene-glycol PFR reference implementation."""

from .config import BenchmarkConfig, load_config
from .model import build_model

__all__ = ["BenchmarkConfig", "build_model", "load_config"]
