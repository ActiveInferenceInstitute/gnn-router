"""Command-line and JSON process interface for the router."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from importlib.metadata import entry_points
from pathlib import Path

from . import __version__
from .data import canonical, load_json, read_json, read_model, require
from .routing import route, validate_envelopes
from .topology import Topology


def _plugins(category):
    variable = f"GNN_ROUTER_{category.upper()}"
    allowed = {n.strip() for n in os.environ.get(variable, "").split(",") if n.strip()}
    if not allowed:
        return {}
    result = {}
    for plugin in entry_points(group=f"gnn_router.{category}"):
        if plugin.name in allowed:
            require(
                plugin.name not in result,
                f"duplicate installed {category} named {plugin.name}",
            )
            result[plugin.name] = plugin.load()
    require(set(result) == allowed, f"{variable} lists unavailable plugins")
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(prog="gnn-router")
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {__version__}"
    )
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("validate", "validate-envelopes", "explain", "route"):
        sub = commands.add_parser(name)
        sub.add_argument("topology", type=Path)
        if name == "route":
            sub.add_argument(
                "--participant", help="restrict deliveries to one recipient"
            )
            sub.add_argument(
                "--tick", type=int, help="restrict deliveries to one logical tick"
            )
        if name == "explain":
            output = sub.add_mutually_exclusive_group()
            output.add_argument(
                "--schedule", action="store_true", help="emit same-tick execution ranks"
            )
            output.add_argument(
                "--messages",
                action="store_true",
                help="trace a batch read from standard input",
            )
    model = commands.add_parser("describe-model")
    model.add_argument("source", type=Path)
    options = parser.parse_args(argv)
    try:
        if options.command == "describe-model":
            result = (
                read_model(None, options.source)
                if options.source.suffix == ".json"
                else read_model(options.source)
            )
        else:
            reducers, transforms = _plugins("reducers"), _plugins("transforms")
            topology = Topology(
                read_json(options.topology),
                options.topology.parent,
                reducers=reducers,
                transforms=transforms,
            )
            if options.command == "validate":
                result = {
                    "valid": True,
                    "schedule": topology.schedule(),
                    "topology_digest": topology.hash,
                    "models": topology.models,
                    "model_records": topology.records,
                    "cir_ownership": topology.ownership,
                }
            elif options.command == "validate-envelopes":
                result = validate_envelopes(
                    topology, load_json(sys.stdin.buffer.read())
                )
            elif options.command == "explain" and options.schedule:
                result = topology.schedule()
            elif options.command == "explain" and not options.messages:
                result = topology.explain()
            else:
                trace = []
                deliveries = route(
                    topology,
                    load_json(sys.stdin.buffer.read()),
                    reducers=reducers,
                    transforms=transforms,
                    decisions=trace if options.command == "explain" else None,
                    participant=getattr(options, "participant", None),
                    tick=getattr(options, "tick", None),
                )
                result = (
                    deliveries
                    if options.command == "route"
                    else {
                        **topology.explain(),
                        "decisions": trace,
                        "deliveries": deliveries,
                    }
                )
        print(canonical(result).decode())
    except (
        ValueError,
        OSError,
        TypeError,
        OverflowError,
        ImportError,
        subprocess.SubprocessError,
    ) as exc:
        print(canonical({"error": str(exc)}).decode(), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
