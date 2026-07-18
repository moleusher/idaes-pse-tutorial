"""Command-line entry point for the reference benchmark."""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict

from .calibration import run_calibration
from .config import load_config
from .runner import run_benchmark


def main() -> None:
    parser = argparse.ArgumentParser(description="Solve the pure-Pyomo EG PFR")
    parser.add_argument(
        "--config",
        default="configs/isothermal_reference.yaml",
        help="Runtime YAML file",
    )
    parser.add_argument(
        "--calibrate",
        action="store_true",
        help="Run jacket U calibration instead of forward simulation",
    )
    args = parser.parse_args()

    config = load_config(args.config)
    if args.calibrate:
        _, _, report = run_calibration(config)
        print(json.dumps(asdict(report), indent=2, sort_keys=True))
    else:
        _, result = run_benchmark(config)
        print(json.dumps(asdict(result), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
