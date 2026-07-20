"""Spatial discretization for the PFR via orthogonal collocation on finite elements."""

from __future__ import annotations

from pyomo.environ import TransformationFactory

from .config import DiscretizationConfig


def discretize(model, config: DiscretizationConfig):
    """Apply OCFE collocation on the normalized PFR volume coordinate nu."""
    if config.method != "ocfe":
        raise NotImplementedError(
            "This implementation currently supports OCFE only"
        )

    TransformationFactory("dae.collocation").apply_to(
        model,
        wrt=model.nu,
        nfe=config.nfe,
        ncp=config.ncp,
        scheme=config.scheme,
    )
    return model
