"""Axial profile extraction and publication-quality plots for the full system."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
from pyomo.environ import value


@dataclass(frozen=True)
class SystemProfiles:
    """Profiles extracted from a solved CSTR+PFR+Mixer model."""

    nu: list[float]
    pfr_temperature_K: list[float]
    pfr_flow_mol_s: dict[str, list[float]]
    pfr_conversion: list[float]
    cstr_temperature_K: float
    mixer_temperature_K: float


# ---- extraction ----------------------------------------------------------


def extract_profiles(model) -> SystemProfiles:
    """Walk the discretised normalized volume coordinate and collect fields."""
    nu_pts = sorted(model.nu)
    feed_A = 5.0  # total A feed to CSTR (mol/s)
    return SystemProfiles(
        nu=[float(n) for n in nu_pts],
        pfr_temperature_K=[value(model.pfr_T[n]) for n in nu_pts],
        pfr_flow_mol_s={
            c: [value(model.pfr_F[c, n]) for n in nu_pts]
            for c in model.components
        },
        pfr_conversion=[
            1.0 - value(model.pfr_F["A", n]) / feed_A for n in nu_pts
        ],
        cstr_temperature_K=value(model.cstr_T),
        mixer_temperature_K=value(model.mix_T),
    )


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

COMPONENT_COLORS = {
    "A": "#d62728",    # red
    "B": "#1f77b4",    # blue
    "C": "#2ca02c",    # green
    "D": "#9467bd",    # purple
}


def _apply_style() -> None:
    plt.rcParams.update(STYLE)


# ---- individual plots -----------------------------------------------------


def plot_temperature_vs_volume(
    profiles: SystemProfiles,
    output_dir: str | Path,
    fmt: str = "png",
    dpi: int = 150,
) -> Path:
    """Axial PFR temperature profile with CSTR and mixer reference lines."""
    _apply_style()
    fig, ax = plt.subplots(figsize=(6, 4))
    ax.plot(profiles.nu, profiles.pfr_temperature_K, color="#ff7f0e", label="PFR T(nu)")
    ax.axhline(
        profiles.cstr_temperature_K,
        color="#d62728",
        linestyle="--",
        alpha=0.7,
        label=f"CSTR outlet ({profiles.cstr_temperature_K:.1f} K)",
    )
    ax.axhline(
        profiles.mixer_temperature_K,
        color="#1f77b4",
        linestyle=":",
        alpha=0.7,
        label=f"Mixer outlet ({profiles.mixer_temperature_K:.1f} K)",
    )
    ax.set_xlabel("Normalized PFR volume, ν")
    ax.set_ylabel("Temperature / K")
    ax.legend(frameon=True, fancybox=False, edgecolor="#cccccc")
    fig.tight_layout()
    path = Path(output_dir) / f"temperature_vs_volume.{fmt}"
    fig.savefig(path, dpi=dpi, bbox_inches="tight")
    plt.close(fig)
    return path


def plot_flows_vs_volume(
    profiles: SystemProfiles,
    output_dir: str | Path,
    fmt: str = "png",
    dpi: int = 150,
) -> Path:
    """Molar flow of each component along the PFR."""
    _apply_style()
    fig, ax = plt.subplots(figsize=(6, 4))
    for component, flows in profiles.pfr_flow_mol_s.items():
        color = COMPONENT_COLORS.get(component, "#333333")
        ax.plot(profiles.nu, flows, label=component, color=color)
    ax.set_xlabel("Normalized PFR volume, ν")
    ax.set_ylabel("Molar flow / (mol·s⁻¹)")
    ax.legend(frameon=True, fancybox=False, edgecolor="#cccccc")
    fig.tight_layout()
    path = Path(output_dir) / f"molar_flows_vs_volume.{fmt}"
    fig.savefig(path, dpi=dpi, bbox_inches="tight")
    plt.close(fig)
    return path


def plot_conversion_vs_volume(
    profiles: SystemProfiles,
    output_dir: str | Path,
    fmt: str = "png",
    dpi: int = 150,
) -> Path:
    """Overall conversion of A along the PFR."""
    _apply_style()
    fig, ax = plt.subplots(figsize=(6, 4))
    ax.plot(profiles.nu, profiles.pfr_conversion, color="#d62728")
    ax.set_xlabel("Normalized PFR volume, ν")
    ax.set_ylabel("Conversion of A")
    ax.set_ylim(0, 1.05)
    ax.yaxis.set_major_formatter(mticker.PercentFormatter(xmax=1.0))
    fig.tight_layout()
    path = Path(output_dir) / f"conversion_vs_volume.{fmt}"
    fig.savefig(path, dpi=dpi, bbox_inches="tight")
    plt.close(fig)
    return path


# ---- convenience wrapper -------------------------------------------------


def generate_all_plots(
    model,
    output_dir: str | Path = "output",
    fmt: str = "png",
    dpi: int = 150,
) -> list[Path]:
    """Extract profiles and write all plots to *output_dir*."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    profiles = extract_profiles(model)
    paths: list[Path] = []
    paths.append(plot_temperature_vs_volume(profiles, output_dir, fmt, dpi))
    paths.append(plot_flows_vs_volume(profiles, output_dir, fmt, dpi))
    paths.append(plot_conversion_vs_volume(profiles, output_dir, fmt, dpi))
    return paths
