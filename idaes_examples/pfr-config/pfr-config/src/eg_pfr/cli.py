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
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("solve", help="Run forward/design simulation")
    calib = sub.add_parser("calibrate", help="Calibrate U_ht to match X=0.90")
    calib.add_argument(
        "--config",
        default="configs/jacket_calibration.yaml",
        help="Calibration runtime YAML file",
    )

    parser.add_argument(
        "--config",
        default="configs/isothermal_reference.yaml",
        help="Runtime YAML file (solve mode)",
    )
    args = parser.parse_args()

    if args.command == "calibrate":
        config = load_config(args.config)
        _, _, report = run_calibration(config)
        print(json.dumps(asdict(report), indent=2, sort_keys=True))
    else:
        config = load_config(args.config)
        _, result = run_benchmark(config)
        print(json.dumps(asdict(result), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
