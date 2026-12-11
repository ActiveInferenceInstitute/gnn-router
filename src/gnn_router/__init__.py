"""Versioned, deterministic GNN message routing."""

from .data import RoutingError, read_model
from .routing import route
from .topology import Topology

__version__ = "0.1.0"
__all__ = ["RoutingError", "Topology", "read_model", "route"]
