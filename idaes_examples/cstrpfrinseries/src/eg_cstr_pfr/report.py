"""Comprehensive simulation report: per-reactor results and publication-quality plots."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
from pyomo.environ import value

from .config import SimulationConfig
from .discretization import discretize
from .initialization import initialize_profiles
from .model import build_model
from .solver import solve_model


# ---- plot style ----------------------------------------------------------

STYLE = {
    "figure.facecolor": "white",
    "axes.facecolor": "white",
    "axes.edgecolor": "#333333",
    "axes.grid": True,
    "grid.alpha": 0.3,
    "grid.color": "#999999",
    "axes.spines.top": False,
    "axes.spines.right": False,
    "font.family": "sans-serif",
    "font.size": 10,
    "axes.titlesize": 12,
    "axes.labelsize": 11,
    "legend.fontsize": 9,
    "lines.linewidth": 1.8,
}

COMPONENT_COLORS = {"A": "#d62728", "B": "#1f77b4", "C": "#2ca02c", "D": "#9467bd"}


def _apply_style():
    plt.rcParams.update(STYLE)


# =========================================================================
# Report generation
# =========================================================================


def print_report(model, config: SimulationConfig) -> None:
    """Print a detailed simulation report to stdout."""
    feed = config.feed.flow_mol_s
    feed_A = feed.get("A", 0.0)
    feed_total = sum(feed.values())
    rho = 40.0  # molar density
    Cp = 75.0

    sep = "=" * 72

    # --- Feed ---
    print(sep)
    print("  FEED CONDITIONS")
    print(sep)
    print(f"  A: {feed_A:.1f} mol/s   B: {feed.get('B',0):.1f} mol/s")
    print(f"  Temperature: {config.feed.temperature_K:.1f} K")
    print(f"  Total molar flow: {feed_total:.1f} mol/s")
    print(f"  Volumetric flow (ρ={rho:.0f} mol/m³): {feed_total/rho:.4f} m³/s")
    print()

    # --- CSTR ---
    cstr_F = {c: value(model.cstr_F[c]) for c in model.components}
    cstr_T = value(model.cstr_T)
    cstr_V = value(model.cstr_V)
    cstr_Q = value(model.cstr_Q)
    cstr_r1 = value(model.cstr_r1)
    cstr_r2 = value(model.cstr_r2)
    cstr_X = value(model.cstr_conversion)
    cstr_total = sum(cstr_F.values())
    cstr_v0 = cstr_total / rho
    cstr_C_A = cstr_F["A"] / cstr_v0
    cstr_C_B = cstr_F["B"] / cstr_v0
    cstr_C_C = cstr_F["C"] / cstr_v0

    print(sep)
    print("  CSTR REACTOR RESULTS")
    print(sep)
    print(f"  Volume:               {cstr_V:.4f} m³")
    print(f"  Residence time:       {cstr_V / cstr_v0:.3f} s")
    print(f"  Temperature:          {cstr_T:.2f} K  (ΔT = {cstr_T - config.feed.temperature_K:.1f} K)")
    print(f"  Heat duty (Q):        {cstr_Q:.1f} W  (cooling)" if cstr_Q < 0 else f"  Heat duty (Q):        {cstr_Q:.1f} W")
    print(f"  UA value:             {value(model.cstr_UA):.1f} W/K")
    print(f"  ---")
    print(f"  Outlet molar flows (mol/s):")
    for c in model.components:
        print(f"    {c}: {cstr_F[c]:.4f}")
    print(f"  Total outlet:         {cstr_total:.4f} mol/s")
    print(f"  ---")
    print(f"  Concentrations (mol/m³):")
    print(f"    C_A: {cstr_C_A:.2f}    C_B: {cstr_C_B:.2f}    C_C: {cstr_C_C:.2f}")
    print(f"  ---")
    print(f"  Reaction rates (mol/(m³·s)):")
    print(f"    r₁ (A+B→C): {cstr_r1:.4f}")
    print(f"    r₂ (A+C→D): {cstr_r2:.4f}")
    print(f"    Selectivity r₁/r₂: {cstr_r1/cstr_r2:.2f}" if cstr_r2 > 1e-10 else f"    Selectivity r₁/r₂: ∞ (r₂≈0)")
    print(f"  ---")
    print(f"  A consumed in CSTR:   {feed_A - cstr_F['A']:.4f} mol/s")
    print(f"  CSTR A-conversion:    {cstr_X:.4%}")
    print()

    # --- Mixer ---
    mix_F = {c: value(model.mix_F[c]) for c in model.components}
    mix_T = value(model.mix_T)
    B_inj = config.mixer.B_injection_flow_mol_s
    T_inj = config.mixer.B_injection_temperature_K

    print(sep)
    print("  MIXER (Intermediate B Injection)")
    print(sep)
    print(f"  Cold B injected:      {B_inj:.1f} mol/s @ {T_inj:.1f} K")
    print(f"  CSTR outlet T:        {cstr_T:.2f} K")
    print(f"  Mixer outlet T:       {mix_T:.2f} K  (ΔT = {mix_T - cstr_T:.1f} K)")
    print(f"  ---")
    print(f"  Outlet molar flows (mol/s):")
    for c in model.components:
        delta = mix_F[c] - cstr_F[c]
        print(f"    {c}: {mix_F[c]:.4f}  (Δ = {delta:+.4f})")
    print()

    # --- PFR ---
    nu_pts = sorted(model.nu)
    n_pts = len(nu_pts)
    pfr_V_total = value(model.pfr_V_total)
    pfr_outlet = nu_pts[-1]
    pfr_T_out = value(model.pfr_T[pfr_outlet])
    pfr_T_max = max(value(model.pfr_T[nu]) for nu in nu_pts)
    pfr_T_in = value(model.pfr_T[nu_pts[0]])
    pfr_X = value(model.conversion)

    pfr_r1_out = value(model.pfr_r1[pfr_outlet])
    pfr_r2_out = value(model.pfr_r2[pfr_outlet])
    pfr_r1_in = value(model.pfr_r1[nu_pts[0]])
    pfr_r2_in = value(model.pfr_r2[nu_pts[0]])
    pfr_r1_max = max(value(model.pfr_r1[nu]) for nu in nu_pts)
    pfr_r2_max = max(value(model.pfr_r2[nu]) for nu in nu_pts)

    print(sep)
    print("  PFR REACTOR RESULTS")
    print(sep)
    print(f"  Total volume:         {pfr_V_total:.4f} m³")
    print(f"  Length:               {config.pfr_geometry.length_m:.1f} m")
    print(f"  Collocation points:   {n_pts}")
    print(f"  ---")
    print(f"  Temperature profile:")
    print(f"    Inlet:  {pfr_T_in:.2f} K")
    print(f"    Outlet: {pfr_T_out:.2f} K")
    print(f"    Maximum: {pfr_T_max:.2f} K  (hot-spot ΔT = {pfr_T_max - pfr_T_in:.1f} K)")
    print(f"  ---")
    print(f"  Reaction rates (mol/(m³·s)):")
    print(f"    r₁ inlet:  {pfr_r1_in:.4f}    r₁ outlet: {pfr_r1_out:.4f}    r₁ max: {pfr_r1_max:.4f}")
    print(f"    r₂ inlet:  {pfr_r2_in:.4f}    r₂ outlet: {pfr_r2_out:.4f}    r₂ max: {pfr_r2_max:.4f}")
    print(f"  ---")
    print(f"  Jacket temperature:   {config.thermal.jacket_temperature_K:.1f} K")
    print(f"  PFR Ua (volumetric):  {value(model.pfr_Ua):.1f} W/(m³·K)")
    cooling = value(model.cooling_PFR_MJ)
    print(f"  PFR cooling load:     {cooling:.4f} MJ")
    print()

    # --- Overall ---
    pfr_F_out = {c: value(model.pfr_F[c, pfr_outlet]) for c in model.components}
    print(sep)
    print("  OVERALL SYSTEM SUMMARY")
    print(sep)
    print(f"  Overall A-conversion: {pfr_X:.4%}")
    print(f"  A fed: {feed_A:.1f} mol/s  →  A out: {pfr_F_out['A']:.4f} mol/s")
    print(f"  C produced: {pfr_F_out['C']:.4f} mol/s  (valuable product)")
    print(f"  D produced: {pfr_F_out['D']:.4f} mol/s  (undesired byproduct)")
    print(f"  Selectivity C/D: {pfr_F_out['C'] / pfr_F_out['D']:.2f}" if pfr_F_out['D'] > 1e-10 else f"  Selectivity C/D: ∞")
    yield_C = pfr_F_out['C'] / feed_A
    print(f"  C yield (mol C / mol A fed): {yield_C:.4f}")
    print(f"  CSTR contribution:    {cstr_X:.1%} of total conversion")
    print(f"  PFR contribution:     {pfr_X - cstr_X:.1%} of total conversion")
    print(sep)


# =========================================================================
# Per-reactor plots
# =========================================================================


def plot_cstr_summary(model, output_dir: str | Path, fmt="png", dpi=150) -> Path:
    """CSTR summary: bar chart of inlet vs outlet flows and key metrics."""
    _apply_style()
    feed = {"A": 5.0, "B": 3.0, "C": 0.0, "D": 0.0}
    cstr_F = {c: value(model.cstr_F[c]) for c in ["A", "B", "C", "D"]}
    cstr_T = value(model.cstr_T)
    cstr_r1 = value(model.cstr_r1)
    cstr_r2 = value(model.cstr_r2)

    fig, axes = plt.subplots(1, 3, figsize=(14, 4.5))

    # Panel 1: inlet vs outlet flows
    ax = axes[0]
    x = range(4)
    width = 0.35
    bars_in = ax.bar([i - width/2 for i in x], [feed[c] for c in ["A","B","C","D"]],
                      width, label="Inlet", color="#1f77b4", alpha=0.8)
    bars_out = ax.bar([i + width/2 for i in x], [cstr_F[c] for c in ["A","B","C","D"]],
                       width, label="Outlet", color="#d62728", alpha=0.8)
    ax.set_xticks(x)
    ax.set_xticklabels(["A", "B", "C", "D"])
    ax.set_ylabel("Molar flow / (mol·s⁻¹)")
    ax.set_title("CSTR: Inlet vs Outlet Flows")
    ax.legend(frameon=True, fancybox=False, edgecolor="#cccccc")

    # Panel 2: reaction rates
    ax = axes[1]
    rates = [cstr_r1, cstr_r2]
    bars = ax.bar(["r₁ (A+B→C)", "r₂ (A+C→D)"], rates, color=["#2ca02c", "#9467bd"], alpha=0.8)
    ax.set_ylabel("Rate / (mol·m⁻³·s⁻¹)")
    ax.set_title("CSTR: Reaction Rates")
    for bar, val in zip(bars, rates):
        ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + max(rates)*0.02,
                f"{val:.2f}", ha="center", fontsize=9)

    # Panel 3: key metrics
    ax = axes[2]
    ax.axis("off")
    cstr_X = value(model.cstr_conversion)
    cstr_Q = value(model.cstr_Q)
    text = (
        f"Temperature: {cstr_T:.1f} K\n"
        f"Conversion X_A: {cstr_X:.1%}\n"
        f"Heat duty Q: {cstr_Q:.0f} W\n"
        f"Volume: {value(model.cstr_V):.2f} m³\n"
        f"UA: {value(model.cstr_UA):.0f} W/K\n"
        f"r₁/r₂ selectivity: {cstr_r1/max(cstr_r2,1e-12):.1f}"
    )
    ax.text(0.1, 0.5, text, transform=ax.transAxes, fontsize=11,
            verticalalignment="center", fontfamily="monospace",
            bbox=dict(boxstyle="round", facecolor="#f5f5f5", edgecolor="#cccccc"))

    fig.tight_layout()
    path = Path(output_dir) / f"cstr_summary.{fmt}"
    fig.savefig(path, dpi=dpi, bbox_inches="tight")
    plt.close(fig)
    return path


def plot_pfr_temperature(model, output_dir: str | Path, fmt="png", dpi=150) -> Path:
    """PFR axial temperature profile with hot-spot annotation."""
    _apply_style()
    nu_pts = sorted(model.nu)
    T_vals = [value(model.pfr_T[nu]) for nu in nu_pts]
    T_jacket = value(model.pfr_T_jacket)
    T_max = max(T_vals)
    nu_max = nu_pts[T_vals.index(T_max)]

    fig, ax = plt.subplots(figsize=(7, 4.5))
    ax.plot(nu_pts, T_vals, color="#ff7f0e", linewidth=2, label="PFR T(ν)")
    ax.axhline(T_jacket, color="#1f77b4", linestyle="--", alpha=0.6, label=f"T_jacket = {T_jacket:.0f} K")
    ax.annotate(f"Hot-spot\n{nu_max:.2f}, {T_max:.1f} K",
                xy=(nu_max, T_max), xytext=(nu_max + 0.15, T_max - 5),
                arrowprops=dict(arrowstyle="->", color="#d62728"), color="#d62728", fontsize=9)
    ax.set_xlabel("Normalized PFR volume, ν")
    ax.set_ylabel("Temperature / K")
    ax.set_title("PFR: Axial Temperature Profile")
    ax.legend(frameon=True, fancybox=False, edgecolor="#cccccc")
    fig.tight_layout()
    path = Path(output_dir) / f"pfr_temperature.{fmt}"
    fig.savefig(path, dpi=dpi, bbox_inches="tight")
    plt.close(fig)
    return path


def plot_pfr_flows(model, output_dir: str | Path, fmt="png", dpi=150) -> Path:
    """PFR molar flow profiles for all 4 components."""
    _apply_style()
    nu_pts = sorted(model.nu)

    fig, ax = plt.subplots(figsize=(7, 4.5))
    for c in ["A", "B", "C", "D"]:
        flows = [value(model.pfr_F[c, nu]) for nu in nu_pts]
        ax.plot(nu_pts, flows, label=c, color=COMPONENT_COLORS[c], linewidth=2)
    ax.set_xlabel("Normalized PFR volume, ν")
    ax.set_ylabel("Molar flow / (mol·s⁻¹)")
    ax.set_title("PFR: Molar Flow Profiles")
    ax.legend(frameon=True, fancybox=False, edgecolor="#cccccc")
    fig.tight_layout()
    path = Path(output_dir) / f"pfr_flows.{fmt}"
    fig.savefig(path, dpi=dpi, bbox_inches="tight")
    plt.close(fig)
    return path


def plot_pfr_rates(model, output_dir: str | Path, fmt="png", dpi=150) -> Path:
    """PFR reaction rate profiles r₁(ν) and r₂(ν)."""
    _apply_style()
    nu_pts = sorted(model.nu)
    r1_vals = [value(model.pfr_r1[nu]) for nu in nu_pts]
    r2_vals = [value(model.pfr_r2[nu]) for nu in nu_pts]

    fig, ax1 = plt.subplots(figsize=(7, 4.5))
    ax1.plot(nu_pts, r1_vals, color="#2ca02c", linewidth=2, label="r₁ (A+B→C)")
    ax1.set_xlabel("Normalized PFR volume, ν")
    ax1.set_ylabel("r₁ / (mol·m⁻³·s⁻¹)", color="#2ca02c")
    ax1.tick_params(axis="y", labelcolor="#2ca02c")

    ax2 = ax1.twinx()
    ax2.plot(nu_pts, r2_vals, color="#9467bd", linewidth=2, linestyle="--", label="r₂ (A+C→D)")
    ax2.set_ylabel("r₂ / (mol·m⁻³·s⁻¹)", color="#9467bd")
    ax2.tick_params(axis="y", labelcolor="#9467bd")

    # Combined legend
    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, frameon=True, fancybox=False, edgecolor="#cccccc")

    ax1.set_title("PFR: Reaction Rate Profiles")
    fig.tight_layout()
    path = Path(output_dir) / f"pfr_rates.{fmt}"
    fig.savefig(path, dpi=dpi, bbox_inches="tight")
    plt.close(fig)
    return path


def plot_pfr_conversion(model, output_dir: str | Path, fmt="png", dpi=150) -> Path:
    """PFR cumulative A-conversion profile."""
    _apply_style()
    nu_pts = sorted(model.nu)
    feed_A = 5.0
    X_vals = [1.0 - value(model.pfr_F["A", nu]) / feed_A for nu in nu_pts]

    fig, ax = plt.subplots(figsize=(7, 4.5))
    ax.plot(nu_pts, X_vals, color="#d62728", linewidth=2)
    ax.fill_between(nu_pts, 0, X_vals, alpha=0.1, color="#d62728")
    ax.set_xlabel("Normalized PFR volume, ν")
    ax.set_ylabel("Cumulative A conversion")
    ax.set_ylim(0, 1.05)
    ax.yaxis.set_major_formatter(mticker.PercentFormatter(xmax=1.0))
    ax.set_title("PFR: Cumulative Conversion Profile")
    fig.tight_layout()
    path = Path(output_dir) / f"pfr_conversion.{fmt}"
    fig.savefig(path, dpi=dpi, bbox_inches="tight")
    plt.close(fig)
    return path


def plot_temperature_waterfall(model, output_dir: str | Path, fmt="png", dpi=150) -> Path:
    """Temperature waterfall: Feed → CSTR → Mixer → PFR profile."""
    _apply_style()
    T_feed = 300.0
    T_cstr = value(model.cstr_T)
    T_mix = value(model.mix_T)
    nu_pts = sorted(model.nu)
    T_pfr = [value(model.pfr_T[nu]) for nu in nu_pts]

    fig, ax = plt.subplots(figsize=(8, 4.5))

    # Discrete stages
    stages = ["Feed", "CSTR\nOutlet", "Mixer\nOutlet"]
    stage_T = [T_feed, T_cstr, T_mix]
    stage_colors = ["#1f77b4", "#d62728", "#2ca02c"]
    x_positions = [0, 1, 2]

    for i, (label, t, color) in enumerate(zip(stages, stage_T, stage_colors)):
        ax.bar(i, t, 0.5, color=color, alpha=0.7, edgecolor="white")
        ax.text(i, t + 2, f"{t:.1f} K", ha="center", fontsize=10, fontweight="bold")

    # PFR as continuous curve mapped to positions 3-8
    pfr_x = [3 + 5 * nu for nu in nu_pts]
    ax.plot(pfr_x, T_pfr, color="#ff7f0e", linewidth=2, label="PFR T(ν)")
    ax.fill_between(pfr_x, min(T_pfr)-5, T_pfr, alpha=0.08, color="#ff7f0e")

    ax.set_xticks([0, 1, 2, 3, 5.5, 8])
    ax.set_xticklabels(["Feed", "CSTR", "Mixer", "PFR ν=0", "PFR ν=0.5", "PFR ν=1"])
    ax.set_ylabel("Temperature / K")
    ax.set_title("Temperature Waterfall: Feed → CSTR → Mixer → PFR")
    ax.legend(frameon=True, fancybox=False, edgecolor="#cccccc")
    fig.tight_layout()
    path = Path(output_dir) / f"temperature_waterfall.{fmt}"
    fig.savefig(path, dpi=dpi, bbox_inches="tight")
    plt.close(fig)
    return path


# =========================================================================
# Master runner
# =========================================================================


def run_full_report(config: SimulationConfig, output_dir: str = "output_report"):
    """Run simulation and produce full report + per-reactor plots."""
    model = build_model(config)
    discretize(model, config.discretization)
    initialize_profiles(model, config)
    solve_model(model, config.solver)

    # Text report
    print_report(model, config)

    # Plots
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    written.append(plot_cstr_summary(model, out))
    written.append(plot_pfr_temperature(model, out))
    written.append(plot_pfr_flows(model, out))
    written.append(plot_pfr_rates(model, out))
    written.append(plot_pfr_conversion(model, out))
    written.append(plot_temperature_waterfall(model, out))

    print(f"\nPlots written to {out}/:")
    for p in written:
        print(f"  {p.name}")

    return model
