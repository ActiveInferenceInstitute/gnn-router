"""Versioned, deterministic GNN message routing."""

from .data import RoutingError, read_model
from .routing import route, validate_envelopes
from .topology import Topology

__version__ = "0.2.0"
__all__ = ["RoutingError", "Topology", "read_model", "route", "validate_envelopes"]
