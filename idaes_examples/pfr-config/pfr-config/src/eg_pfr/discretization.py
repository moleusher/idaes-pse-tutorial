"""Spatial discretization strategies for continuous Pyomo.DAE models."""

from __future__ import annotations

from pyomo.environ import TransformationFactory

from .config import DiscretizationConfig


def discretize(model, config: DiscretizationConfig):
    """Apply a parameterized discretization and return the same model."""
    if config.method != "ocfe":
        raise NotImplementedError("Reference implementation currently supports OCFE only")

    TransformationFactory("dae.collocation").apply_to(
        model,
        wrt=model.z,
        nfe=config.nfe,
        ncp=config.ncp,
        scheme=config.scheme,
    )
    return model
