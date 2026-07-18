"""Command-line entry point for the reference benchmark."""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict

from .config import load_config
from .runner import run_benchmark


def main() -> None:
    parser = argparse.ArgumentParser(description="Solve the pure-Pyomo EG PFR")
    parser.add_argument(
        "--config",
        default="configs/isothermal_reference.yaml",
        help="Runtime YAML file",
    )
    args = parser.parse_args()

    config = load_config(args.config)
    _, result = run_benchmark(config)
    print(json.dumps(asdict(result), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
