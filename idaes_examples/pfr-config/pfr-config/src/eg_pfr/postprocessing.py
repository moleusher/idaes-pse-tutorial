"""Axial profile extraction and publication-quality plots."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
from pyomo.environ import value


@dataclass(frozen=True)
class AxialProfiles:
    """Discretized axial profiles extracted from a solved PFR model."""

    z_m: list[float]
    conversion: list[float]
    temperature_K: list[float]
    flow_mol_s: dict[str, list[float]]


# ---- extraction -----------------------------------------------------------

def extract_profiles(model) -> AxialProfiles:
    """Walk the discretised axial coordinate and collect every field."""
    z_pts = sorted(model.z)
    inlet_eo = model.inlet_flow["EO"]
    return AxialProfiles(
        z_m=[float(zz) for zz in z_pts],
        conversion=[
            1.0 - value(model.flow["EO", zz]) / inlet_eo for zz in z_pts
        ],
        temperature_K=[value(model.temperature[zz]) for zz in z_pts],
        flow_mol_s={
            c: [value(model.flow[c, zz]) for zz in z_pts]
            for c in model.components
        },
    )


# ---- plot style -----------------------------------------------------------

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
    "EO": "#d62728",     # red
    "H2O": "#1f77b4",    # blue
    "EG": "#2ca02c",     # green
    "H2SO4": "#9467bd",  # purple
}


def _apply_style() -> None:
    plt.rcParams.update(STYLE)


# ---- individual plots -----------------------------------------------------

def plot_conversion_vs_length(
    profiles: AxialProfiles,
    output_dir: str | Path,
    fmt: str = "png",
    dpi: int = 150,
) -> Path:
    """Conversion X vs reactor length z."""
    _apply_style()
    fig, ax = plt.subplots(figsize=(6, 4))
    ax.plot(profiles.z_m, profiles.conversion, color="#d62728")
    ax.set_xlabel("Reactor length / m")
    ax.set_ylabel("EO conversion")
    ax.set_ylim(0, 1.05)
    ax.yaxis.set_major_formatter(mticker.PercentFormatter(xmax=1.0))
    fig.tight_layout()
    path = Path(output_dir) / f"conversion_vs_length.{fmt}"
    fig.savefig(path, dpi=dpi, bbox_inches="tight")
    plt.close(fig)
    return path


def plot_temperature_vs_length(
    profiles: AxialProfiles,
    output_dir: str | Path,
    fmt: str = "png",
    dpi: int = 150,
) -> Path:
    """Axial temperature profile T(z)."""
    _apply_style()
    fig, ax = plt.subplots(figsize=(6, 4))
    ax.plot(profiles.z_m, profiles.temperature_K, color="#ff7f0e")
    ax.set_xlabel("Reactor length / m")
    ax.set_ylabel("Temperature / K")
    fig.tight_layout()
    path = Path(output_dir) / f"temperature_vs_length.{fmt}"
    fig.savefig(path, dpi=dpi, bbox_inches="tight")
    plt.close(fig)
    return path


def plot_flows_vs_length(
    profiles: AxialProfiles,
    output_dir: str | Path,
    fmt: str = "png",
    dpi: int = 150,
) -> Path:
    """Molar flow of each component along the reactor."""
    _apply_style()
    fig, ax = plt.subplots(figsize=(6, 4))
    for component, flows in profiles.flow_mol_s.items():
        color = COMPONENT_COLORS.get(component, "#333333")
        ax.plot(profiles.z_m, flows, label=component, color=color)
    ax.set_xlabel("Reactor length / m")
    ax.set_ylabel("Molar flow / (mol·s⁻¹)")
    ax.legend(frameon=True, fancybox=False, edgecolor="#cccccc")
    fig.tight_layout()
    path = Path(output_dir) / f"molar_flows_vs_length.{fmt}"
    fig.savefig(path, dpi=dpi, bbox_inches="tight")
    plt.close(fig)
    return path


# ---- convenience wrapper --------------------------------------------------

def generate_all_plots(
    model,
    output_dir: str | Path = "output",
    fmt: str = "png",
    dpi: int = 150,
) -> list[Path]:
    """Extract profiles and write every plot to *output_dir*.

    Returns the list of files written.
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    profiles = extract_profiles(model)
    paths: list[Path] = []
    paths.append(plot_conversion_vs_length(profiles, output_dir, fmt, dpi))
    paths.append(plot_temperature_vs_length(profiles, output_dir, fmt, dpi))
    paths.append(plot_flows_vs_length(profiles, output_dir, fmt, dpi))
    return paths
