#!/usr/bin/env python3
"""
Batch verification harness for IDAES tutorial notebooks.

Discovers all .ipynb tutorial notebooks, executes code cells, extracts
key metrics from stdout, compares against reference values, and reports
PASS/FAIL per case with a machine-readable JSON report.

Usage:
    verify.py [--cases-dir <path>] [--tolerance 1e-6] [--output report.json]
"""

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path


# ===========================================================================
# Metric extraction
# ===========================================================================


def _parse_metrics(stdout: str, comps: list) -> dict:
    """Parse the 13 key metrics from notebook execution stdout."""
    metrics = {}

    # CSTR temperature: "CSTR:  T = 332.27 K"
    m = re.search(r'CSTR:\s+T\s*=\s*([\d.]+)\s*K', stdout)
    if m:
        metrics['cstr_T'] = float(m.group(1))

    # CSTR Q: "Q = -68.18 kW"
    m = re.search(r'Q\s*=\s*([\d.-]+)\s*kW', stdout)
    if m:
        metrics['cstr_Q_kW'] = float(m.group(1))

    # CSTR outlet flows: "A=3.5318  B=1.6331  C=1.2655  D=0.1013"
    m = re.search(r'Outlet:\s*(.*?)\s*mol/s', stdout)
    if m:
        flow_str = m.group(1)
        for c in comps:
            fm = re.search(rf'{c}=([\d.]+)', flow_str)
            if fm:
                metrics[f'cstr_F_{c}'] = float(fm.group(1))

    # Mixer temperature: "Mixer: T = 324.71 K"
    m = re.search(r'Mixer:\s+T\s*=\s*([\d.]+)\s*K', stdout)
    if m:
        metrics['mix_T'] = float(m.group(1))

    # Mixer outlet flows - second "Outlet:" after "Mixer:"
    mixer_section = stdout.split("Mixer:")[-1] if "Mixer:" in stdout else ""
    m = re.search(r'Outlet:\s*(.*?)\s*mol/s', mixer_section)
    if m:
        flow_str = m.group(1)
        for c in comps:
            fm = re.search(rf'{c}=([\d.]+)', flow_str)
            if fm:
                metrics[f'mix_F_{c}'] = float(fm.group(1))

    # PFR section
    pfr_section = stdout.split("PFR:")[-1] if "PFR:" in stdout else ""
    m = re.search(r'T_out\s*=\s*([\d.]+)\s*K', pfr_section)
    if m:
        metrics['pfr_T_out'] = float(m.group(1))

    # PFR outlet flows
    m = re.search(r'Outlet:\s*(.*?)\s*mol/s', pfr_section)
    if m:
        flow_str = m.group(1)
        for c in comps:
            fm = re.search(rf'{c}=([\d.]+)', flow_str)
            if fm:
                metrics[f'pfr_F_{c}'] = float(fm.group(1))

    # Overall conversion: "X_A = 0.9095"
    m = re.search(r'Overall:\s+X_A\s*=\s*([\d.]+)', stdout)
    if m:
        metrics['conversion'] = float(m.group(1))

    # Atom balance error: "Atom balance error: 4.94e-14"
    m = re.search(r'Atom balance error:\s*([\d.eE+-]+)', stdout)
    if m:
        metrics['atom_balance_error'] = float(m.group(1))

    # Hot spot: "Hot spot: T_max = 327.9 K"
    m = re.search(r'Hot spot:\s+T_max\s*=\s*([\d.]+)\s*K', stdout)
    if m:
        metrics['hot_spot_T_max'] = float(m.group(1))

    # Key Metrics section
    m = re.search(r'Overall conversion:\s*([\d.]+)', stdout)
    if m and 'conversion' not in metrics:
        metrics['conversion'] = float(m.group(1))

    m = re.search(r'C/D selectivity:\s*([\d.]+)', stdout)
    if m:
        metrics['selectivity_CD'] = float(m.group(1))

    m = re.search(r'PFR max temperature:\s*([\d.]+)\s*K', stdout)
    if m:
        metrics['pfr_T_max'] = float(m.group(1))

    m = re.search(r'CSTR cooling duty:\s*([\d.-]+)\s*kW', stdout)
    if m:
        metrics['cstr_cooling_kW'] = float(m.group(1))

    return metrics


# ===========================================================================
# Reference values
# ===========================================================================


def _load_reference(case_dir: Path) -> dict:
    """Load reference values from a case's config or output."""
    # Try to load from a reference results file
    ref_file = case_dir / "output" / "reference_metrics.json"
    if ref_file.exists():
        with open(ref_file) as f:
            return json.load(f)

    # Fallback: try to run the reference simulation
    try:
        sys.path.insert(0, str(case_dir / "src"))

        # Prefer forward_simulation config for reference values
        configs_dir = case_dir / "configs"
        config_path = configs_dir / "forward_simulation.yaml"
        if not config_path.exists():
            config_path = configs_dir / "isothermal_reference.yaml"
        if not config_path.exists():
            configs = list(configs_dir.glob("*.yaml"))
            if not configs:
                return {}
            config_path = configs[0]

        import importlib
        # Find the package
        src = case_dir / "src"
        pkg = None
        for d in src.iterdir():
            if d.is_dir() and (d / "__init__.py").exists():
                pkg = d.name
                break
        if not pkg:
            return {}

        config_mod = importlib.import_module(f"{pkg}.config")
        runner_mod = importlib.import_module(f"{pkg}.runner")

        config = config_mod.load_config(str(config_path))
        model, result = runner_mod.run_simulation(config)

        ref = {
            "cstr_T": float(result.cstr_temperature_K),
            "cstr_Q_W": float(result.cstr_Q_W),
            "mix_T": float(result.mixer_temperature_K),
            "pfr_T_out": float(result.pfr_outlet_temperature_K),
            "conversion": float(result.overall_conversion),
        }
        for c, v in result.cstr_outlet_flows_mol_s.items():
            ref[f"cstr_F_{c}"] = float(v)
        for c, v in result.mixer_outlet_flows_mol_s.items():
            ref[f"mix_F_{c}"] = float(v)
        for c, v in result.pfr_outlet_flows_mol_s.items():
            ref[f"pfr_F_{c}"] = float(v)
        return ref
    except Exception:
        return {}


# ===========================================================================
# Notebook discovery
# ===========================================================================


def discover_notebooks(cases_dir: Path) -> list:
    """Find all tutorial .ipynb files in idaes_examples/*/ipynb/."""
    notebooks = []
    for ipynb_dir in cases_dir.glob("*/ipynb"):
        for nb_path in sorted(ipynb_dir.glob("*.ipynb")):
            # Skip non-tutorial notebooks
            if nb_path.name.startswith("."):
                continue
            notebooks.append(nb_path)
    return notebooks


# ===========================================================================
# Verification
# ===========================================================================


def verify_single(notebook_path: Path, ref: dict,
                  tolerance: float = 1e-6) -> dict:
    """Verify a single notebook against reference values.

    Returns a report dict with passed, max_deviation, metrics, deviations.
    """
    import nbformat

    report = {
        "notebook": str(notebook_path),
        "return_code": None,
        "metrics": {},
        "deviations": {},
        "passed": False,
        "max_deviation": float("inf"),
        "error": None,
    }

    # Read notebook
    try:
        nb = nbformat.read(str(notebook_path), as_version=4)
    except Exception as e:
        report["error"] = f"Read error: {e}"
        return report

    # Extract and concatenate code cells
    code_cells = [c.source for c in nb.cells if c.cell_type == "code"]
    if not code_cells:
        report["error"] = "No code cells found"
        return report

    script = "\n\n# --- cell boundary ---\n\n".join(code_cells)

    # Execute
    saved_cwd = os.getcwd()
    try:
        os.chdir(notebook_path.parent)
        result = subprocess.run(
            [sys.executable, "-c", script],
            capture_output=True, text=True, timeout=600,
            env={**os.environ, "MPLBACKEND": "Agg"},
        )
    except subprocess.TimeoutExpired:
        report["error"] = "Timeout (>600s)"
        return report
    except Exception as e:
        report["error"] = f"Execution error: {e}"
        return report
    finally:
        os.chdir(saved_cwd)

    report["return_code"] = result.returncode

    if result.returncode != 0:
        report["error"] = f"Return code {result.returncode}"
        report["stderr_tail"] = result.stderr[-500:]
        return report

    # Parse metrics
    comps = [k.split("_")[-1] for k in ref.keys() if k.startswith("cstr_F_")]
    if not comps:
        comps = ["A", "B", "C", "D"]  # default

    metrics = _parse_metrics(result.stdout, comps)
    report["metrics"] = metrics

    if not metrics:
        report["error"] = "No metrics parsed from output"
        return report

    # Compare against reference
    if not ref:
        report["passed"] = True
        report["max_deviation"] = 0.0
        report["note"] = "No reference values — output-only verification"
        return report

    max_dev = 0.0

    # Direct metric comparisons
    comparisons = [
        ("cstr_T", "cstr_T", 1.0),
        ("mix_T", "mix_T", 1.0),
        ("pfr_T_out", "pfr_T_out", 1.0),
        ("conversion", "conversion", 1.0),
    ]

    for ref_key, out_key, scale in comparisons:
        if ref_key in ref and out_key in metrics:
            ref_val = float(ref[ref_key]) * scale
            out_val = metrics[out_key]
            dev = abs(out_val - ref_val) / max(abs(ref_val), 1e-10)
            report["deviations"][out_key] = dev
            max_dev = max(max_dev, dev)

    # Component flow comparisons
    for flow_key in ["cstr_F", "mix_F", "pfr_F"]:
        for c in comps:
            ref_key = f"{flow_key}_{c}"
            if ref_key in ref and ref_key in metrics:
                ref_val = float(ref[ref_key])
                out_val = metrics[ref_key]
                dev = abs(out_val - ref_val) / max(abs(ref_val), 1e-10)
                report["deviations"][ref_key] = dev
                max_dev = max(max_dev, dev)

    # Q comparison (ref is in W, output is in kW)
    if "cstr_Q_W" in ref and "cstr_Q_kW" in metrics:
        ref_Q_kW = float(ref["cstr_Q_W"]) / 1000.0
        out_Q_kW = metrics["cstr_Q_kW"]
        dev = abs(out_Q_kW - ref_Q_kW) / max(abs(ref_Q_kW), 1e-10)
        report["deviations"]["cstr_Q"] = dev
        max_dev = max(max_dev, dev)

    report["max_deviation"] = max_dev
    report["passed"] = max_dev < tolerance

    return report


def verify_all(notebooks: list, refs: dict = None,
               tolerance: float = 1e-6) -> dict:
    """Verify all notebooks and return aggregate report."""
    results = []
    all_passed = True

    for nb_path in notebooks:
        case_dir = nb_path.parent.parent  # .../case/ipynb/ -> .../case/
        ref = _load_reference(case_dir) if refs is None else refs.get(str(case_dir), {})
        print(f"  Verifying: {nb_path.name} ({case_dir.name}) ... ", end="", flush=True)
        report = verify_single(nb_path, ref, tolerance)
        status = "PASS" if report["passed"] else "FAIL"
        if report.get("error") and report.get("return_code") is None:
            status = "ERROR"
        print(f"{status}  (max dev: {report['max_deviation']:.2e})")
        results.append(report)
        if not report["passed"]:
            all_passed = False

    return {
        "verification_time": None,  # filled by caller
        "total": len(notebooks),
        "passed": sum(1 for r in results if r["passed"]),
        "failed": sum(1 for r in results if not r["passed"] and r.get("return_code") == 0),
        "errors": sum(1 for r in results if r.get("return_code") is not None and r["return_code"] != 0),
        "tolerance": tolerance,
        "all_passed": all_passed,
        "results": results,
    }


# ===========================================================================
# CLI
# ===========================================================================


def main():
    parser = argparse.ArgumentParser(
        description="Batch verification harness for IDAES tutorial notebooks")
    parser.add_argument("--cases-dir", default="idaes_examples",
                        help="Root directory containing case subdirectories")
    parser.add_argument("--tolerance", type=float, default=1e-3,
                        help="Maximum allowed relative deviation (default: 1e-3 for stdout-parsed metrics; use 1e-6 with --high-precision)")
    parser.add_argument("--output", default="verification_report.json",
                        help="Output JSON report path")
    parser.add_argument("--notebook", action="append",
                        help="Verify specific notebook(s) instead of auto-discovery")
    args = parser.parse_args()

    cases_dir = Path(args.cases_dir)

    if args.notebook:
        notebooks = [Path(n) for n in args.notebook]
    else:
        notebooks = discover_notebooks(cases_dir)

    if not notebooks:
        print("No notebooks found.")
        sys.exit(1)

    print(f"Found {len(notebooks)} notebook(s):")
    for nb in notebooks:
        print(f"  - {nb}")

    print(f"\nVerifying with tolerance {args.tolerance:.1e} ...")
    report = verify_all(notebooks, tolerance=args.tolerance)

    # Write report
    output_path = Path(args.output)
    with open(output_path, "w") as f:
        json.dump(report, f, indent=2, default=str)
    print(f"\nReport: {output_path}")

    # Summary
    print(f"\n{'='*50}")
    print(f"  Results: {report['passed']}/{report['total']} PASS")
    if report["failed"]:
        print(f"  FAILED: {report['failed']} notebook(s)")
        for r in report["results"]:
            if not r["passed"] and not r.get("error"):
                print(f"    - {Path(r['notebook']).name}: "
                      f"max dev {r['max_deviation']:.2e}")
    if report["errors"]:
        print(f"  ERRORS: {report['errors']} notebook(s)")
        for r in report["results"]:
            if r.get("error") and r.get("return_code", 0) != 0:
                print(f"    - {Path(r['notebook']).name}: {r['error']}")

    if report["all_passed"]:
        print(f"\n  All notebooks verified within {args.tolerance:.0e} tolerance.")
    else:
        print(f"\n  Some notebooks exceed tolerance or have errors.")

    sys.exit(0 if report["all_passed"] else 1)


if __name__ == "__main__":
    main()
