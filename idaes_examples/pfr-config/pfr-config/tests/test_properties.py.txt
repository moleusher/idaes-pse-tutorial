from eg_pfr.properties import (
    ideal_mixture_molar_density,
    pure_liquid_heat_capacity,
    pure_liquid_molar_density,
)


def test_water_properties_are_physical_at_reference_temperature():
    temperature = 328.15
    assert 50_000 < pure_liquid_molar_density("H2O", temperature) < 60_000
    assert 60 < pure_liquid_heat_capacity("H2O", temperature) < 100


def test_inlet_mixture_density_is_between_major_component_densities():
    flows = {"EO": 58.0, "H2O": 239.6, "EG": 1e-5, "H2SO4": 0.334}
    density = ideal_mixture_molar_density(flows, 328.15)
    assert 20_000 < density < 60_000
