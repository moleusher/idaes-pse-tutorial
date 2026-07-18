from pyomo.environ import value

from eg_pfr.config import BenchmarkConfig
from eg_pfr.discretization import discretize
from eg_pfr.model import build_model


def test_model_builds_and_discretizes_without_idaes():
    config = BenchmarkConfig()
    model = build_model(config)
    discretize(model, config.discretization)

    assert len(model.z) == config.discretization.nfe * config.discretization.ncp + 1
    assert value(model.molar_density) > 0
    assert model.find_component("material_balance") is not None
    assert model.find_component("target_conversion_constraint") is not None


def test_isothermal_model_has_no_temperature_derivative():
    model = build_model(BenchmarkConfig())
    assert model.find_component("dtemperature_dz") is None
