"""One checked topology and runtime for a batch of independent destination frontiers."""

from .data import canonical, digest, natural, require
from .routing import route


def route_batch(topology, request, runtime, *, reducers=None, transforms=None):
    require(
        isinstance(request, dict) and request.get("schema") == "gnn-route-batch/v1",
        "expected gnn-route-batch/v1",
    )
    require(
        request.get("topology_digest") == topology.hash,
        "batch topology digest mismatch",
    )
    require(
        request.get("runtime") == runtime, "batch router or plugin identity changed"
    )
    frontiers = request.get("frontiers")
    require(isinstance(frontiers, list), "frontiers must be an array")
    result = []
    seen = set()
    identities = {}
    for item in frontiers:
        require(isinstance(item, dict), "invalid frontier")
        node, tick = item.get("participant"), item.get("tick")
        require(
            isinstance(node, str) and node in topology.nodes and natural(tick),
            "invalid frontier participant or tick",
        )
        require((node, tick) not in seen, "duplicate frontier")
        seen.add((node, tick))
        deliveries = route(
            topology,
            item.get("messages"),
            reducers=reducers,
            transforms=transforms,
            participant=node,
            tick=tick,
        )
        for envelope in item["messages"]:
            key = (envelope["run_id"], envelope["id"])
            identity = digest(canonical(envelope))
            require(
                identities.setdefault(key, identity) == identity,
                "inconsistent envelope identity across frontiers",
            )
        result.append({"participant": node, "tick": tick, "deliveries": deliveries})
    return {
        "schema": "gnn-route-batch-result/v1",
        "runtime": runtime,
        "topology_digest": topology.hash,
        "frontiers": result,
    }
