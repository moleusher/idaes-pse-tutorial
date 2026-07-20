"""Reusable Pyomo expressions for CSTR, Mixer, and PFR balances.

Two-reaction stoichiometry:
  R1: A + B → C   (nu_A=-1, nu_B=-1, nu_C=+1, nu_D= 0)
  R2: A + C → D   (nu_A=-1, nu_B= 0, nu_C=-1, nu_D=+1)
"""

from __future__ import annotations

from typing import Any

from .kinetics import R1_PARAMS, R2_PARAMS, rate_r1, rate_r2

# Per-component stoichiometric coefficients for each reaction.
STOICHIOMETRY = {
    "R1": {"A": -1.0, "B": -1.0, "C": 1.0, "D": 0.0},
    "R2": {"A": -1.0, "B": 0.0, "C": -1.0, "D": 1.0},
}


# ---------------------------------------------------------------------------
# PFR balance RHS functions
# ---------------------------------------------------------------------------


def pfr_material_rhs(
    conc_A: Any,
    conc_B: Any,
    conc_C: Any,
    temperature: Any,
    component: str,
    V_total: Any,
) -> Any:
    """Return dF_c/dnu for the PFR (normalized volume coordinate nu ∈ [0,1]).

    dF_c/dnu = (nu_c,R1 * r1 + nu_c,R2 * r2) * V_total
    """
    r1 = rate_r1(conc_A, conc_B, temperature)
    r2 = rate_r2(conc_A, conc_C, temperature)
    return (STOICHIOMETRY["R1"][component] * r1 + STOICHIOMETRY["R2"][component] * r2) * V_total


def pfr_energy_rhs(
    conc_A: Any,
    conc_B: Any,
    conc_C: Any,
    temperature: Any,
    cp_flow: Any,
    Ua: Any,
    T_jacket: Any,
    V_total: Any,
) -> Any:
    """Return dT/dnu for the PFR energy balance.

    dT/dnu * sum(F*Cp) = [sum(-dH_r * r_r) - Ua * (T - Tj)] * V_total
    """
    r1 = rate_r1(conc_A, conc_B, temperature)
    r2 = rate_r2(conc_A, conc_C, temperature)
    heat_gen = (
        -R1_PARAMS.heat_of_reaction_J_mol * r1
        + -R2_PARAMS.heat_of_reaction_J_mol * r2
    )
    heat_rem = Ua * (temperature - T_jacket)
    return (heat_gen - heat_rem) * V_total / cp_flow


# ---------------------------------------------------------------------------
# CSTR balance RHS functions
# ---------------------------------------------------------------------------


def cstr_rate_contribution(
    conc_A: Any,
    conc_B: Any,
    conc_C: Any,
    temperature: Any,
    component: str,
) -> Any:
    """Return sum(nu_c,r * r_r) for the CSTR — the source term in the mass balance.

    F_in,c - F_out,c + contribution * V_cstr = 0
    """
    r1 = rate_r1(conc_A, conc_B, temperature)
    r2 = rate_r2(conc_A, conc_C, temperature)
    return STOICHIOMETRY["R1"][component] * r1 + STOICHIOMETRY["R2"][component] * r2


def cstr_heat_generation(
    conc_A: Any,
    conc_B: Any,
    conc_C: Any,
    temperature: Any,
    V_cstr: Any,
) -> Any:
    """Return V_cstr * sum(-dH_r * r_r) — the reaction heat generation term (W)."""
    r1 = rate_r1(conc_A, conc_B, temperature)
    r2 = rate_r2(conc_A, conc_C, temperature)
    return V_cstr * (
        -R1_PARAMS.heat_of_reaction_J_mol * r1
        + -R2_PARAMS.heat_of_reaction_J_mol * r2
    )
