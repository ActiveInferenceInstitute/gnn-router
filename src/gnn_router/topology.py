"""Compile declarative port bindings and reject ambiguous or unbounded wiring."""

from __future__ import annotations

import re
from collections import defaultdict, deque
from copy import deepcopy
from pathlib import Path

from .data import TYPES, canonical, digest, natural, normalized, numeric, read_model, require
from .ownership import bind_agent, bind_slot, index_projections

NAME = re.compile(r"[A-Za-z_][A-Za-z_0-9-]*\Z")
BUILTINS = {"single", "passthrough", "collect", "mixture", "bayes"}
SEMANTICS = ("shape", "axes", "labels", "unit", "clock")
MODEL_TYPES = {
    "float": "number",
    "float32": "number",
    "float64": "number",
    "double": "number",
    "real": "number",
    "number": "number",
    "integer": "integer",
    "int": "integer",
    "int32": "integer",
    "int64": "integer",
    "boolean": "boolean",
    "bool": "boolean",
    "string": "string",
    "str": "string",
    "object": "object",
    "dict": "object",
    "map": "object",
}


def name(value):
    return isinstance(value, str) and bool(NAME.fullmatch(value))


def reducer(port):
    value = port.get("reducer", "single")
    return {"kind": value} if isinstance(value, str) else deepcopy(value)


def string_list(value, unique=True):
    return (
        isinstance(value, list)
        and bool(value)
        and all(isinstance(x, str) and x for x in value)
        and (not unique or len(set(value)) == len(value))
    )


def _check_belief_rank(port, message="belief reducers require a rank-1 array"):
    require(
        ("shape" not in port or len(port["shape"]) == 1)
        and ("axes" not in port or len(port["axes"]) == 1),
        message,
    )


def _port(port):
    require(
        isinstance(port, dict) and port.get("direction") in ("in", "out"),
        "port needs direction in or out",
    )
    schema = port.get("schema")
    require(isinstance(schema, str) and schema in TYPES, "unknown payload schema")
    require(
        schema == "array" or not ({"shape", "axes"} & set(port)),
        "shape and axes describe array payloads only",
    )
    require(
        schema in ("array", "integer") or "labels" not in port,
        "labels describe array or categorical integer payloads only",
    )
    if "shape" in port:
        require(
            isinstance(port["shape"], list)
            and bool(port["shape"])
            and all(natural(n) and n > 0 for n in port["shape"]),
            "shape must be a nonempty list of positive dimensions",
        )
    for key in ("labels", "axes"):
        if key in port:
            require(string_list(port[key]), f"{key} must be unique nonempty strings")
    if "axes" in port and "shape" in port:
        require(
            len(port["axes"]) == len(port["shape"]),
            "axis count differs from shape rank",
        )
    if "labels" in port and port.get("shape"):
        require(
            len(port["labels"]) == port["shape"][0],
            "labels differ from first dimension",
        )
    for key in ("unit", "clock"):
        if key in port:
            require(
                isinstance(port[key], str) and port[key],
                f"{key} must be a nonempty string",
            )
    if "items" in port:
        require(
            schema == "array"
            and isinstance(port["items"], str)
            and port["items"] in TYPES,
            "invalid array item type",
        )
    if "item_port" in port:
        contract = port["item_port"]
        require(isinstance(contract, dict), "item_port must be an object")
        require(
            "schema" not in contract,
            "collect item_port supplies semantic metadata; use items for item type",
        )
        require(
            set(contract) <= {"labels", "axes", "shape"},
            "item_port supplies only labels, axes and shape",
        )
        if "shape" in contract:
            require(
                isinstance(contract["shape"], list)
                and bool(contract["shape"])
                and all(natural(n) and n > 0 for n in contract["shape"]),
                "item_port shape must be a nonempty list of positive dimensions",
            )
        for key in ("labels", "axes"):
            if key in contract:
                require(
                    string_list(contract[key]),
                    f"item_port {key} must be unique nonempty strings",
                )
        if "axes" in contract and "shape" in contract:
            require(
                len(contract["axes"]) == len(contract["shape"]),
                "item_port axis count differs from shape rank",
            )
        if "labels" in contract and contract.get("shape"):
            require(
                len(contract["labels"]) == contract["shape"][0],
                "item_port labels differ from first dimension",
            )
        item_type = port.get("items", "any")
        if "shape" in contract or "axes" in contract:
            require(
                item_type in ("array", "any"),
                "item_port shape and axes require array items",
            )
        if "labels" in contract:
            require(
                item_type in ("array", "integer", "any"),
                "item_port labels require array or integer items",
            )
    if "reducer" in port:
        require(port["direction"] == "in", "only input ports reduce messages")
    config = reducer(port)
    require(isinstance(config, dict) and name(config.get("kind")), "invalid reducer")
    if config["kind"] == "collect":
        require(schema == "array", "collect requires an array destination")
    if config["kind"] in ("mixture", "bayes"):
        require(
            schema == "array" and "labels" in port,
            "belief reducers need ordered labels",
        )
        _check_belief_rank(port)
    if config["kind"] == "bayes":
        prior = config.get("prior")
        require(
            config.get("independent") is True,
            "Bayes requires explicit conditional independence",
        )
        require(
            isinstance(prior, list)
            and len(prior) == len(port["labels"])
            and normalized(prior),
            "Bayes requires a normalized prior over the labels",
        )


def _zero_delay_ranks(nodes, edges):
    """Longest predecessor path per participant, or None for a cyclic graph."""
    outgoing = defaultdict(list)
    indegree = dict.fromkeys(nodes, 0)
    for a, b in edges:
        outgoing[a].append(b)
        indegree[b] += 1
    ready = deque(n for n in nodes if indegree[n] == 0)
    ranks = dict.fromkeys(nodes, 0)
    seen = 0
    while ready:
        current = ready.popleft()
        seen += 1
        for target in outgoing[current]:
            ranks[target] = max(ranks[target], ranks[current] + 1)
            indegree[target] -= 1
            if not indegree[target]:
                ready.append(target)
    return ranks if seen == len(nodes) else None


def _conversions(src, dst, transform, transforms, *, collect):
    require(isinstance(transform, dict), "transform must be an object")
    kind = transform.get("kind", "identity")
    require(
        isinstance(kind, str)
        and (kind in {"identity", "relabel", "scale"} or kind in transforms),
        f"unknown or unavailable transform {kind}",
    )
    if collect:
        item_contract = dst.get("item_port", {})
        require(
            isinstance(item_contract, dict) and "schema" not in item_contract,
            "collect item_port supplies semantic metadata; use items for item type",
        )
        dst = {
            "schema": dst.get("items", "any"),
            **item_contract,
            **{key: dst[key] for key in ("unit", "clock") if key in dst},
        }
    wanted = dst["schema"]
    if kind in transforms:
        # The explicitly selected trusted adapter owns this conversion. Validate the result at delivery.
        return
    require(
        wanted in ("any", src["schema"])
        or (src["schema"], wanted) == ("integer", "number"),
        "port type mismatch",
    )
    if kind == "scale":
        require(
            src["schema"] in ("number", "integer") and wanted in ("number", "any"),
            "scale expects numeric scalar to number",
        )
        require(
            src.get("unit") and dst.get("unit"),
            "scale requires declared source and target units",
        )
        require(
            numeric(transform.get("factor"))
            and transform["factor"] != 0
            and numeric(transform.get("offset", 0)),
            "invalid scale conversion",
        )
    if kind == "relabel":
        before, after = src.get("labels"), dst.get("labels")
        require(
            src["schema"] in ("array", "integer") and before and after,
            "relabel requires ordered source and destination alphabets",
        )
        mapping = transform.get("map", {label: label for label in before})
        require(
            isinstance(mapping, dict)
            and set(mapping) == set(before)
            and all(isinstance(v, str) for v in mapping.values())
            and set(mapping.values()) == set(after)
            and len(before) == len(after),
            "relabel requires a bijection between the complete alphabets",
        )
    for key in SEMANTICS:
        if (kind, key) in {("scale", "unit"), ("relabel", "labels")}:
            continue
        require(src.get(key) == dst.get(key), f"{key} mismatch; declare a conversion")


class Topology:
    def __init__(self, spec, directory=".", *, reducers=(), transforms=()):
        require(
            isinstance(spec, dict) and spec.get("schema") == "gnn-topology/v1",
            "unsupported topology schema",
        )
        require(
            not (set(reducers) & BUILTINS), "a plugin may not shadow a built-in reducer"
        )
        require(
            not (set(transforms) & {"identity", "relabel", "scale"}),
            "a plugin may not shadow a built-in transform",
        )
        spec = deepcopy(spec)
        self.spec = spec
        self.ports = {}
        self.models = {}
        self.records = {}
        self.ownership = {}
        graphs = index_projections(spec.get("cir_ownership", {}))
        self.nodes = set()
        parts = spec.get("participants")
        require(isinstance(parts, list) and parts, "topology needs participants")
        for part in parts:
            require(isinstance(part, dict), "participant must be an object")
            ident = part.get("id")
            require(
                name(ident) and ident not in self.nodes,
                f"invalid or duplicate participant {ident}",
            )
            self.nodes.add(ident)
            ports = part.get("ports")
            require(isinstance(ports, dict), f"{ident} needs a ports object")
            owner = None
            if "cir_agent" in part:
                owner, self.ownership[ident] = bind_agent(graphs, part["cir_agent"])
            model_ref = part.get("model")
            variables = {}
            if model_ref is not None:
                require(isinstance(model_ref, dict), f"invalid model for {ident}")
                paths = {}
                for key in ("source", "record"):
                    if key in model_ref:
                        require(
                            isinstance(model_ref[key], str) and model_ref[key],
                            f"invalid model {key}",
                        )
                        root = Path(directory)
                        candidate = root / model_ref[key]
                        require(
                            candidate.resolve().is_relative_to(root.resolve()),
                            f"model {key} must stay inside {directory}",
                        )
                        paths[key] = candidate
                record = read_model(
                    paths.get("source"), paths.get("record"), model_ref.get("sha256")
                )
                self.models[ident] = record["source"]["sha256"]
                record_hash = digest(canonical(record))
                if "record_sha256" in model_ref:
                    require(
                        model_ref["record_sha256"] == record_hash,
                        "retained model record digest mismatch",
                    )
                self.records[ident] = {"sha256": record_hash, "gnn": record["gnn"]}
                model = record["model"]
                ontology = model.get("ontology")
                for var in model["variables"]:
                    require(
                        isinstance(var, dict)
                        and isinstance(var.get("name"), str)
                        and var["name"] not in variables,
                        f"invalid or duplicate variable in {ident}",
                    )
                    variables[var["name"]] = var
            for key, port in ports.items():
                require(name(key), f"invalid port name {key}")
                _port(port)
                if "cir_slot" in port:
                    slot = bind_slot(owner, port["cir_slot"])
                    self.ownership[ident]["ports"][key] = slot
                kind = reducer(port)["kind"]
                require(
                    kind in BUILTINS or kind in reducers,
                    f"unknown or unavailable reducer {kind}",
                )
                if model_ref is not None:
                    symbol = port.get("variable")
                    require(
                        isinstance(symbol, str) and symbol in variables,
                        f"{ident}.{key} needs a declared model variable",
                    )
                    dims = variables[symbol].get("dimensions")
                    concrete = (
                        isinstance(dims, list)
                        and bool(dims)
                        and all(type(d) is int and d > 0 for d in dims)
                    )
                    if concrete:
                        if "shape" in port:
                            require(
                                port["shape"] == dims,
                                f"{ident}.{key} differs from model variable shape {dims}",
                            )
                        if "axes" in port:
                            require(
                                len(port["axes"]) == len(dims),
                                f"{ident}.{key} axis count differs from model",
                            )
                        if "labels" in port:
                            require(
                                len(port["labels"]) == dims[0],
                                f"{ident}.{key} alphabet differs from model",
                            )
                    data_type = variables[symbol].get("data_type")
                    expected = None
                    if data_type is not None:
                        require(
                            isinstance(data_type, str),
                            f"{ident}.{key} has an invalid model variable data type",
                        )
                        expected = MODEL_TYPES.get(data_type.lower())
                        require(
                            expected is not None,
                            f"{ident}.{key} has unsupported model variable data type {data_type}",
                        )
                    schema = port["schema"]
                    if schema == "any" and expected is not None:
                        pass
                    elif schema == "array":
                        if expected is not None:
                            if "items" in port:
                                if concrete and len(dims) > 1:
                                    allowed_items = ("array",)
                                elif concrete:
                                    allowed_items = (expected,)
                                else:
                                    allowed_items = (expected, "array")
                                require(
                                    port["items"] in allowed_items,
                                    f"{ident}.{key} item type differs from model variable {expected}",
                                )
                            else:
                                require(
                                    concrete,
                                    f"{ident}.{key} needs items because model rank is unresolved",
                                )
                                port = {
                                    **port,
                                    "items": expected if len(dims) == 1 else "array",
                                }
                            if port["items"] == "array":
                                port = {**port, "leaf_items": expected}
                        else:
                            require(
                                "items" in port,
                                f"{ident}.{key} model-bound array needs items",
                            )
                            require(
                                port["items"] != "any",
                                f"{ident}.{key} model-bound array needs a concrete item type",
                            )
                    elif expected is not None:
                        if schema == "integer":
                            require(
                                expected == "integer",
                                f"{ident}.{key} schema integer differs from model variable {expected}",
                            )
                        else:
                            require(
                                schema == expected,
                                f"{ident}.{key} schema {schema} differs from model variable {expected}",
                            )
                    if concrete:
                        if schema == "array":
                            # Keep external source files unchanged while checking incoming data against the actual model.
                            port = {**port, "shape": dims}
                        elif schema == "any":
                            require(
                                len(dims) == 1,
                                f"{ident}.{key} rank-{len(dims)} model variable requires an array schema",
                            )
                            port = {**port, "shape": dims}
                        elif schema == "integer":
                            require(
                                len(dims) == 1,
                                f"{ident}.{key} rank-{len(dims)} model variable requires an array schema",
                            )
                            scalar_time = (
                                dims[0] == 1
                                and isinstance(ontology, dict)
                                and ontology.get(symbol) == "Time"
                            )
                            if not scalar_time:
                                port = {**port, "categorical_size": dims[0]}
                        else:
                            require(
                                len(dims) == 1,
                                f"{ident}.{key} rank-{len(dims)} model variable requires an array schema",
                            )
                            require(
                                dims[0] == 1,
                                f"{ident}.{key} scalar port differs from model dimensions {dims}",
                            )
                else:
                    require(
                        "variable" not in port,
                        f"{ident}.{key} cannot bind a model variable without a model",
                    )
                if kind in ("mixture", "bayes"):
                    _check_belief_rank(
                        port,
                        f"{ident}.{key} belief reducer requires a rank-1 array",
                    )
                self.ports[f"{ident}.{key}"] = port

        self.routes = spec.get("routes")
        require(isinstance(self.routes, list), "routes must be a list")
        incoming = defaultdict(list)
        all_edges, instant = [], []
        self.outgoing = defaultdict(list)
        self.destination_routes = defaultdict(list)
        for index, route in enumerate(self.routes):
            require(isinstance(route, dict), "route must be an object")
            a, b = route.get("from"), route.get("to")
            require(
                isinstance(a, str)
                and a in self.ports
                and self.ports[a]["direction"] == "out",
                f"unknown outbound port {a}",
            )
            require(
                isinstance(b, str)
                and b in self.ports
                and self.ports[b]["direction"] == "in",
                f"unknown inbound port {b}",
            )
            delay = route.get("delay", 0)
            require(natural(delay), "delay must be a nonnegative integer")
            if "when" in route:
                when = route["when"]
                require(
                    isinstance(when, dict)
                    and set(when) == {"path", "equals"}
                    and isinstance(when["path"], list)
                    and all(isinstance(k, str) or natural(k) for k in when["path"]),
                    "condition must contain path and equals",
                )
            kind = reducer(self.ports[b])["kind"]
            _conversions(
                self.ports[a],
                self.ports[b],
                route.get("transform", {}),
                transforms,
                collect=kind == "collect",
            )
            incoming[b].append(a)
            self.outgoing[a].append((index, route))
            edge = (a.split(".")[0], b.split(".")[0])
            self.destination_routes[a, edge[1]].append((index, route))
            all_edges.append(edge)
            if delay == 0:
                instant.append(edge)
        self.max_ticks = spec.get("max_ticks")
        if "max_ticks" in spec:
            require(natural(self.max_ticks), "max_ticks must be a nonnegative integer")
        self.ranks = _zero_delay_ranks(self.nodes, instant)
        require(self.ranks is not None, "every cycle needs a positive tick delay")
        require(
            self.max_ticks is not None
            or len(instant) == len(all_edges)
            or _zero_delay_ranks(self.nodes, all_edges) is not None,
            "feedback requires a finite max_ticks",
        )
        for target, sources in incoming.items():
            config = reducer(self.ports[target])
            if config["kind"] == "mixture" and "weights" in config:
                weights = config["weights"]
                require(
                    isinstance(weights, dict)
                    and set(weights) == set(sources)
                    and all(numeric(x) and x >= 0 for x in weights.values())
                    and sum(weights.values()) > 0,
                    f"mixture weights must cover the sources of {target}",
                )
        self.hash = digest(
            canonical(
                {
                    "topology": spec,
                    "model_sources": self.models,
                    "model_records": self.records,
                }
            )
        )

    def schedule(self):
        """A stable participant-to-rank map for same-tick execution."""
        return {
            "schema": "gnn-route-schedule/v1",
            "topology_digest": self.hash,
            "ranks": dict(sorted(self.ranks.items())),
        }

    def explain(self):
        return deepcopy(
            {
                "schema": "gnn-route-explanation/v1",
                "topology_digest": self.hash,
                "models": self.models,
                "model_records": self.records,
                "cir_ownership": self.ownership,
                "max_ticks": self.max_ticks,
                "routes": [
                    {**route, "reducer": reducer(self.ports[route["to"]])}
                    for route in self.routes
                ],
            }
        )
