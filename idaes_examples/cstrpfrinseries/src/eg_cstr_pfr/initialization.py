"""Deterministic initial guesses for the CSTR + Mixer + PFR system."""

from __future__ import annotations

from .config import SimulationConfig


def initialize_profiles(model, config: SimulationConfig) -> None:
    """Set linear stoichiometric profiles and reasonable CSTR/Mixer guesses."""
    inlet = config.feed.flow_mol_s
    target = config.target_conversion or 0.5
    inlet_A = inlet.get("A", 50.0)
    inlet_B = inlet.get("B", 30.0)
    B_inj = config.mixer.B_injection_flow_mol_s

    # CSTR guesses: ~30% conversion of A via R1, moderate temperature rise
    extent_cstr = 0.30 * inlet_A
    model.cstr_F["A"].set_value(inlet_A - extent_cstr)
    model.cstr_F["B"].set_value(inlet_B - extent_cstr)
    model.cstr_F["C"].set_value(extent_cstr * 0.8)
    model.cstr_F["D"].set_value(extent_cstr * 0.2)
    model.cstr_T.set_value(config.feed.temperature_K + 30.0)

    # Mixer guesses: after cold B injection
    mix_A = inlet_A - extent_cstr
    mix_B = inlet_B - extent_cstr + B_inj
    mix_C = extent_cstr * 0.8
    mix_D = extent_cstr * 0.2
    model.mix_F["A"].set_value(mix_A)
    model.mix_F["B"].set_value(mix_B)
    model.mix_F["C"].set_value(mix_C)
    model.mix_F["D"].set_value(mix_D)
    # Mixing temperature: weighted average of CSTR outlet and cold injection
    cstr_total = sum(model.cstr_F[c].value for c in model.components)
    T_cstr_val = model.cstr_T.value or config.feed.temperature_K + 30.0
    T_inj = config.mixer.B_injection_temperature_K
    mix_total = cstr_total + B_inj
    T_mix_guess = (cstr_total * T_cstr_val + B_inj * T_inj) / mix_total
    model.mix_T.set_value(T_mix_guess)

    # PFR profiles: linear along nu toward target conversion
    total_A_feed = inlet_A  # all A enters via CSTR, none in injection
    for nu in model.nu:
        fraction = float(nu)
        extent_pfr = (target - extent_cstr / inlet_A) * total_A_feed * fraction
        extent_pfr = max(extent_pfr, 0.0)
        # Split extent between R1 (70%) and R2 (30%) for initial guess
        model.pfr_F["A", nu].set_value(mix_A - extent_pfr)
        model.pfr_F["B", nu].set_value(mix_B - extent_pfr * 0.7)
        model.pfr_F["C", nu].set_value(mix_C + extent_pfr * 0.7 - extent_pfr * 0.3)
        model.pfr_F["D", nu].set_value(mix_D + extent_pfr * 0.3)
        # Temperature: ramp from mixer T toward jacket T
        T_start = T_mix_guess
        T_end = config.thermal.jacket_temperature_K
        model.pfr_T[nu].set_value(T_start + (T_end - T_start) * fraction * 0.2)

    # CSTR volume initial guess (if variable)
    if hasattr(model, "cstr_V") and not hasattr(model.cstr_V, "is_parameter"):
        if model.cstr_V.value is None or model.cstr_V.value == 0:
            model.cstr_V.set_value(config.cstr.volume_initial_m3)

    # PFR volume initial guess (if variable)
    if hasattr(model, "pfr_V_total") and not hasattr(model.pfr_V_total, "is_parameter"):
        if model.pfr_V_total.value is None or model.pfr_V_total.value == 0:
            model.pfr_V_total.set_value(config.pfr_geometry.volume_initial_m3)
