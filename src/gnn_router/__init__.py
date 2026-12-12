"""Versioned, deterministic GNN message routing."""

from .data import RoutingError, read_model
from .routing import route, validate_envelopes
from .topology import Topology

__version__ = "2026.12.12"
__all__ = ["RoutingError", "Topology", "read_model", "route", "validate_envelopes"]
