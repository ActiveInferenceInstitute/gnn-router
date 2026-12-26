"""One deterministic, atomic routing batch. This module never executes participants."""

from __future__ import annotations

import math
from collections import defaultdict
from copy import deepcopy

from .data import (
    RoutingError,
    canonical,
    check_object_keys,
    check_payload,
    digest,
    natural,
    normalized,
    numeric,
    require,
)
from .topology import reducer


def _condition(payload, condition):
    if condition is None:
        return True
    for key in condition["path"]:
        if isinstance(payload, dict) and isinstance(key, str) and key in payload:
            payload = payload[key]
        elif (
            isinstance(payload, list)
            and natural(key)
            and key < len(payload)
        ):
            payload = payload[int(key)]
        else:
            return False
    return canonical(payload) == canonical(condition["equals"])


def _transform(payload, config, src, dst, plugins):
    kind = config.get("kind", "identity")
    if kind == "identity":
        return payload
    if kind == "scale":
        return payload * config["factor"] + config.get("offset", 0)
    if kind == "relabel":
        mapping = config.get("map", {})
        translated = [mapping.get(label, label) for label in src["labels"]]
        if src["schema"] == "integer":
            return dst["labels"].index(translated[payload])
        order = {label: index for index, label in enumerate(translated)}
        return [payload[order[label]] for label in dst["labels"]]
    require(kind in plugins, f"unknown or unavailable transform {kind}")
    try:
        result = plugins[kind](deepcopy(payload), deepcopy(config))
    except Exception as exc:
        raise RoutingError(f"{kind} plugin failed: {exc}") from exc
    check_object_keys(result)
    return result


def _evidence(messages):
    result = []
    for msg in messages:
        result.extend(msg["evidence_ids"])
    return result


def _belief(config, messages):
    kind = config["kind"]
    evidence = _evidence(messages)
    require(
        len(set(evidence)) == len(evidence), "duplicate evidence in belief reduction"
    )
    rows = [m["payload"] for m in messages]
    require(
        all(all(numeric(x) and x >= 0 for x in row) for row in rows),
        "belief components must be nonnegative finite numbers",
    )
    if kind == "mixture":
        require(
            all(normalized(row) for row in rows),
            "mixture expects normalized beliefs",
        )
        weights = [config.get("weights", {}).get(m["source"], 1) for m in messages]
        # Scale before summation so multiple finite weights near float max remain usable.
        scale = max(weights)
        require(scale > 0, "all selected mixture weights are zero")
        weights = [w / scale for w in weights]
        total = math.fsum(weights)
        return [
            math.fsum(w * x for w, x in zip(weights, col, strict=True)) / total
            for col in zip(*rows, strict=True)
        ]
    logs = []
    for prior, likelihoods in zip(
        config["prior"], zip(*rows, strict=True), strict=True
    ):
        terms = [prior, *likelihoods]
        logs.append(-math.inf if 0 in terms else math.fsum(math.log(x) for x in terms))
    largest = max(logs)
    require(largest > -math.inf, "zero Bayesian evidence normalizer")
    masses = [math.exp(x - largest) for x in logs]
    total = math.fsum(masses)
    return [x / total for x in masses]


def validate_envelopes(topology, outbound):
    """Check a complete batch at its source ports, including terminal or unwired ports."""
    canonical(outbound)
    require(isinstance(outbound, list), "expected an array of envelopes")
    seen = set()
    for msg in outbound:
        require(isinstance(msg, dict), "envelope must be an object")
        for key in ("id", "run_id", "source"):
            require(isinstance(msg.get(key), str) and msg[key], f"envelope needs {key}")
        run, source = msg["run_id"], msg["source"]
        require((run, msg["id"]) not in seen, "duplicate message ID in run")
        seen.add((run, msg["id"]))
        require(natural(msg.get("tick")), "envelope needs a nonnegative tick")
        require(
            source in topology.ports and topology.ports[source]["direction"] == "out",
            f"unknown outbound envelope source {source}",
        )
        require("payload" in msg, "envelope needs payload")
        src = topology.ports[source]
        check_payload(msg["payload"], src)
        evidence = msg.get("evidence_ids", [msg["id"]])
        require(
            isinstance(evidence, list)
            and evidence
            and all(isinstance(x, str) and x for x in evidence)
            and len(set(evidence)) == len(evidence),
            "invalid evidence IDs",
        )
    return {"valid": True, "count": len(outbound), "topology_digest": topology.hash}


def route(
    topology,
    outbound,
    *,
    reducers=None,
    transforms=None,
    decisions=None,
    participant=None,
    tick=None,
):
    """Route one frontier. A failed batch has no externally visible deliveries."""
    validate_envelopes(topology, outbound)
    reducers = reducers or {}
    transforms = transforms or {}
    if participant is not None:
        require(
            participant in topology.nodes,
            f"unknown destination participant {participant}",
        )
    if tick is not None:
        require(natural(tick), "destination tick must be a nonnegative integer")
    requested_tick = tick
    groups = defaultdict(list)
    for msg in outbound:
        run, source = msg["run_id"], msg["source"]
        src = topology.ports[source]
        evidence = msg.get("evidence_ids", [msg["id"]])
        links = (
            topology.outgoing[source]
            if participant is None
            else topology.destination_routes.get((source, participant), ())
        )
        for index, link in links:
            target = link["to"]
            tick = msg["tick"] + link.get("delay", 0)
            if requested_tick is not None and requested_tick != tick:
                continue
            decision = "deliver"
            if not _condition(msg["payload"], link.get("when")):
                decision = "condition_false"
            elif topology.max_ticks is not None and tick > topology.max_ticks:
                decision = "tick_limit"
            if decisions is not None:
                decisions.append(
                    {
                        "message": msg["id"],
                        "route": index,
                        "to": target,
                        "tick": tick,
                        "decision": decision,
                    }
                )
            if decision != "deliver":
                continue
            dst = topology.ports[target]
            if reducer(dst)["kind"] == "collect":
                item = {"schema": dst.get("items", "any"), **dst.get("item_port", {})}
                payload = _transform(
                    msg["payload"], link.get("transform", {}), src, item, transforms
                )
                check_payload(payload, item)
            else:
                payload = _transform(
                    msg["payload"], link.get("transform", {}), src, dst, transforms
                )
                check_payload(payload, dst)
            groups[(run, tick, target)].append(
                (
                    index,
                    {
                        **msg,
                        "payload": payload,
                        "evidence_ids": evidence,
                        "input_digest": digest(canonical(msg)),
                    },
                )
            )

    delivered = []
    for (run, tick, target), incoming in sorted(groups.items()):
        incoming.sort(key=lambda pair: (pair[0], pair[1]["id"]))
        dst = topology.ports[target]
        config = reducer(dst)
        kind = config["kind"]
        if kind == "single":
            require(
                len(incoming) == 1, f"multiple messages reached single input {target}"
            )
        chunks = (
            [[entry] for entry in incoming] if kind == "passthrough" else [incoming]
        )
        for chunk in chunks:
            messages = [msg for _, msg in chunk]
            if kind in ("single", "passthrough"):
                payload = messages[0]["payload"]
            elif kind == "collect":
                payload = [msg["payload"] for msg in messages]
            elif kind in ("mixture", "bayes"):
                payload = _belief(config, messages)
            else:
                require(kind in reducers, f"reducer {kind} is unavailable")
                try:
                    payload = reducers[kind](deepcopy(messages), deepcopy(config))
                except Exception as exc:
                    raise RoutingError(f"{kind} plugin failed: {exc}") from exc
            check_payload(payload, dst)
            parents = [msg["id"] for msg in messages]
            sources = [msg["source"] for msg in messages]
            route_indices = [idx for idx, _ in chunk]
            fields = {
                "run_id": run,
                "tick": tick,
                "source": sources[0],
                "target": target,
                "payload": deepcopy(payload),
                "parents": parents,
                "evidence_ids": list(dict.fromkeys(_evidence(messages))),
                "schema": "gnn-delivery/v1",
                "provenance": {
                    "sources": sources,
                    "routes": route_indices,
                    "input_digests": [m["input_digest"] for m in messages],
                    "topology_digest": topology.hash,
                    "reducer": kind,
                },
            }
            fields["id"] = digest(canonical(fields))
            delivered.append(fields)
    return delivered
