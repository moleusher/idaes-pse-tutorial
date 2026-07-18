"""Command-line entry point for the reference benchmark."""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from pathlib import Path

from .calibration import run_calibration
from .config import load_config
from .postprocessing import generate_all_plots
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
    parser.add_argument(
        "--plots",
        nargs="?",
        const="output",
        default=None,
        help="Generate result plots in the given directory (default: ./output)",
    )
    args = parser.parse_args()

    config = load_config(args.config)
    if args.calibrate:
        model, _, report = run_calibration(config)
        print(json.dumps(asdict(report), indent=2, sort_keys=True))
        if args.plots is not None:
            written = generate_all_plots(model, args.plots)
            print(f"\nPlots written to {args.plots}/:")
            for p in written:
                print(f"  {p}")
    else:
        model, result = run_benchmark(config, output_dir=args.plots)
        print(json.dumps(asdict(result), indent=2, sort_keys=True))
        if args.plots is not None:
            print(f"\nPlots written to {args.plots}/:")
            for p in Path(args.plots).glob("*"):
                print(f"  {p}")


if __name__ == "__main__":
    main()
