"""Shipped JSON Schemas, port conformance corpus and CLI output checks."""

import json
import re
import subprocess
import sys
import unittest
from copy import deepcopy
from importlib.resources import files
from pathlib import Path

from gnn_router import RoutingError, Topology, route, validate_envelopes

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_DIR = ROOT / "src/gnn_router/schemas"
EXAMPLES = ROOT / "examples"

CONFORMANCE = [
    ("number scalar", {"direction": "out", "schema": "number"}, True),
    (
        "number with unit and clock",
        {"direction": "out", "schema": "number", "unit": "cm", "clock": "step"},
        True,
    ),
    ("object scalar", {"direction": "out", "schema": "object"}, True),
    ("boolean scalar", {"direction": "out", "schema": "boolean"}, True),
    ("any", {"direction": "out", "schema": "any"}, True),
    (
        "array shape axes labels",
        {
            "direction": "out",
            "schema": "array",
            "shape": [2],
            "axes": ["state"],
            "labels": ["quiet", "ringing"],
        },
        True,
    ),
    (
        "array matrix shape",
        {"direction": "out", "schema": "array", "shape": [2, 2]},
        True,
    ),
    (
        "array integral float shape",
        {"direction": "out", "schema": "array", "shape": [2.0]},
        True,
    ),
    (
        "array fractional shape",
        {"direction": "out", "schema": "array", "shape": [2.5]},
        False,
    ),
    (
        "array boolean shape",
        {"direction": "out", "schema": "array", "shape": [True]},
        False,
    ),
    (
        "array labels only",
        {"direction": "out", "schema": "array", "labels": ["cold", "warm"]},
        True,
    ),
    (
        "array items only",
        {"direction": "out", "schema": "array", "items": "number"},
        True,
    ),
    (
        "integer labels",
        {"direction": "out", "schema": "integer", "labels": ["off", "on"]},
        True,
    ),
    ("integer unlabeled", {"direction": "out", "schema": "integer"}, True),
    (
        "collect array items",
        {"direction": "in", "schema": "array", "items": "number", "reducer": "collect"},
        True,
    ),
    (
        "collect array item metadata",
        {
            "direction": "in",
            "schema": "array",
            "items": "array",
            "reducer": "collect",
            "item_port": {"labels": ["a", "b"], "axes": ["row"], "shape": [2]},
        },
        True,
    ),
    (
        "collect any items item shape",
        {
            "direction": "in",
            "schema": "array",
            "reducer": "collect",
            "item_port": {"shape": [2]},
        },
        True,
    ),
    (
        "mixture labeled array",
        {
            "direction": "in",
            "schema": "array",
            "labels": ["a", "b"],
            "reducer": "mixture",
        },
        True,
    ),
    (
        "mixture object reducer",
        {
            "direction": "in",
            "schema": "array",
            "labels": ["a", "b"],
            "reducer": {"kind": "mixture"},
        },
        True,
    ),
    (
        "bayes labeled array",
        {
            "direction": "in",
            "schema": "array",
            "labels": ["a", "b"],
            "reducer": {
                "kind": "bayes",
                "prior": [0.5, 0.5],
                "independent": True,
            },
        },
        True,
    ),
    (
        "passthrough",
        {"direction": "in", "schema": "number", "reducer": "passthrough"},
        True,
    ),
    (
        "single object reducer",
        {"direction": "in", "schema": "number", "reducer": {"kind": "single"}},
        True,
    ),
    ("number shape", {"direction": "out", "schema": "number", "shape": [2]}, False),
    ("number axes", {"direction": "out", "schema": "number", "axes": ["row"]}, False),
    (
        "number labels",
        {"direction": "out", "schema": "number", "labels": ["a", "b"]},
        False,
    ),
    (
        "boolean labels",
        {"direction": "out", "schema": "boolean", "labels": ["a", "b"]},
        False,
    ),
    (
        "object labels",
        {"direction": "out", "schema": "object", "labels": ["a", "b"]},
        False,
    ),
    ("integer shape", {"direction": "out", "schema": "integer", "shape": [2]}, False),
    (
        "integer axes",
        {"direction": "out", "schema": "integer", "axes": ["row"]},
        False,
    ),
    ("string shape", {"direction": "out", "schema": "string", "shape": [2]}, False),
    ("array empty shape", {"direction": "out", "schema": "array", "shape": []}, False),
    ("array zero shape", {"direction": "out", "schema": "array", "shape": [0]}, False),
    (
        "array non-integer shape",
        {"direction": "out", "schema": "array", "shape": ["2"]},
        False,
    ),
    (
        "array empty labels",
        {"direction": "out", "schema": "array", "labels": []},
        False,
    ),
    (
        "array duplicate labels",
        {"direction": "out", "schema": "array", "labels": ["a", "a"]},
        False,
    ),
    (
        "array blank label",
        {"direction": "out", "schema": "array", "labels": [""]},
        False,
    ),
    ("array empty axes", {"direction": "out", "schema": "array", "axes": []}, False),
    (
        "array duplicate axes",
        {"direction": "out", "schema": "array", "axes": ["a", "a"]},
        False,
    ),
    (
        "number items",
        {"direction": "out", "schema": "number", "items": "number"},
        False,
    ),
    (
        "array unknown items",
        {"direction": "out", "schema": "array", "items": "bogus"},
        False,
    ),
    (
        "array non-string items",
        {"direction": "out", "schema": "array", "items": ["number"]},
        False,
    ),
    ("blank unit", {"direction": "out", "schema": "number", "unit": ""}, False),
    ("non-string clock", {"direction": "out", "schema": "number", "clock": 3}, False),
    (
        "collect scalar",
        {"direction": "in", "schema": "number", "reducer": "collect"},
        False,
    ),
    (
        "collect item_port schema",
        {
            "direction": "in",
            "schema": "array",
            "items": "number",
            "reducer": "collect",
            "item_port": {"schema": "number"},
        },
        False,
    ),
    (
        "collect item_port unknown key",
        {
            "direction": "in",
            "schema": "array",
            "items": "number",
            "reducer": "collect",
            "item_port": {"unit": "cm"},
        },
        False,
    ),
    (
        "collect item_port empty shape",
        {
            "direction": "in",
            "schema": "array",
            "items": "array",
            "reducer": "collect",
            "item_port": {"shape": []},
        },
        False,
    ),
    (
        "collect item_port integral float shape",
        {
            "direction": "in",
            "schema": "array",
            "items": "array",
            "reducer": "collect",
            "item_port": {"shape": [2.0]},
        },
        True,
    ),
    (
        "collect item_port fractional shape",
        {
            "direction": "in",
            "schema": "array",
            "items": "array",
            "reducer": "collect",
            "item_port": {"shape": [2.5]},
        },
        False,
    ),
    (
        "collect item_port shape needs array items",
        {
            "direction": "in",
            "schema": "array",
            "items": "number",
            "reducer": "collect",
            "item_port": {"shape": [2]},
        },
        False,
    ),
    (
        "collect item_port labels need matching items",
        {
            "direction": "in",
            "schema": "array",
            "items": "number",
            "reducer": "collect",
            "item_port": {"labels": ["a", "b"]},
        },
        False,
    ),
    (
        "mixture missing labels",
        {"direction": "in", "schema": "array", "reducer": "mixture"},
        False,
    ),
    (
        "mixture scalar",
        {"direction": "in", "schema": "number", "reducer": "mixture"},
        False,
    ),
    (
        "mixture integer labeled",
        {
            "direction": "in",
            "schema": "integer",
            "labels": ["a", "b"],
            "reducer": "mixture",
        },
        False,
    ),
    (
        "bayes not independent",
        {
            "direction": "in",
            "schema": "array",
            "labels": ["a", "b"],
            "reducer": {
                "kind": "bayes",
                "prior": [0.5, 0.5],
                "independent": False,
            },
        },
        False,
    ),
    (
        "bayes missing prior",
        {
            "direction": "in",
            "schema": "array",
            "labels": ["a", "b"],
            "reducer": {"kind": "bayes", "independent": True},
        },
        False,
    ),
    (
        "reducer on output",
        {"direction": "out", "schema": "array", "reducer": "collect"},
        False,
    ),
    (
        "string bayes reducer",
        {
            "direction": "in",
            "schema": "array",
            "labels": ["a", "b"],
            "reducer": "bayes",
        },
        False,
    ),
    ("missing schema", {"direction": "out"}, False),
    (
        "invalid direction",
        {"direction": "sideways", "schema": "number"},
        False,
    ),
    (
        "non-string schema",
        {"direction": "out", "schema": ["number"]},
        False,
    ),
]


def _load_schema(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _resolve_pointer(document, pointer):
    if pointer in ("", "/"):
        return document
    if not pointer.startswith("/"):
        raise ValueError(f"unsupported JSON pointer {pointer!r}")
    current = document
    for token in pointer[1:].split("/"):
        token = token.replace("~1", "/").replace("~0", "~")
        if isinstance(current, list):
            current = current[int(token)]
        else:
            if token not in current:
                raise KeyError(pointer)
            current = current[token]
    return current


def _equal(left, right):
    return json.dumps(left, sort_keys=True, separators=(",", ":")) == json.dumps(
        right, sort_keys=True, separators=(",", ":")
    )


def _has_type(value, kind):
    if kind == "object":
        return isinstance(value, dict)
    if kind == "array":
        return isinstance(value, list)
    if kind == "string":
        return isinstance(value, str)
    if kind == "boolean":
        return type(value) is bool
    if kind == "null":
        return value is None
    if kind == "integer":
        return type(value) is int or (
            isinstance(value, float) and value.is_integer()
        )
    if kind == "number":
        return type(value) in (int, float)
    return False


def _valid(instance, schema, root=None, base_dir=SCHEMA_DIR):
    """Evaluate the Draft 2020-12 keywords used by this repository's schemas."""
    if schema is True:
        return True
    if schema is False:
        return False
    if root is None:
        root = schema
    if "$ref" in schema:
        ref = schema["$ref"]
        if ref.startswith("#"):
            target = _resolve_pointer(root, ref[1:])
            if not _valid(instance, target, root, base_dir):
                return False
            siblings = {key: value for key, value in schema.items() if key != "$ref"}
            return _valid(instance, siblings, root, base_dir) if siblings else True
        file_name, _, fragment = ref.partition("#")
        path = Path(base_dir) / file_name
        target_doc = _load_schema(path)
        target = _resolve_pointer(target_doc, fragment) if fragment else target_doc
        return _valid(instance, target, target_doc, path.parent)
    if "type" in schema:
        kinds = schema["type"]
        if not isinstance(kinds, list):
            kinds = [kinds]
        if not any(_has_type(instance, kind) for kind in kinds):
            return False
    if "const" in schema and not _equal(instance, schema["const"]):
        return False
    if "enum" in schema and not any(_equal(instance, item) for item in schema["enum"]):
        return False
    if "allOf" in schema and not all(
        _valid(instance, part, root, base_dir) for part in schema["allOf"]
    ):
        return False
    if "anyOf" in schema and not any(
        _valid(instance, part, root, base_dir) for part in schema["anyOf"]
    ):
        return False
    if "oneOf" in schema:
        if sum(_valid(instance, part, root, base_dir) for part in schema["oneOf"]) != 1:
            return False
    if "not" in schema and _valid(instance, schema["not"], root, base_dir):
        return False
    if "if" in schema:
        if _valid(instance, schema["if"], root, base_dir):
            if "then" in schema and not _valid(
                instance, schema["then"], root, base_dir
            ):
                return False
        elif "else" in schema and not _valid(
            instance, schema["else"], root, base_dir
        ):
            return False
    if isinstance(instance, dict):
        if "required" in schema and not all(
            key in instance for key in schema["required"]
        ):
            return False
        if "minProperties" in schema and len(instance) < schema["minProperties"]:
            return False
        properties = schema.get("properties", {})
        for key, subschema in properties.items():
            if key in instance and not _valid(
                instance[key], subschema, root, base_dir
            ):
                return False
        additional = schema.get("additionalProperties", True)
        if additional is not True:
            extras = [key for key in instance if key not in properties]
            if additional is False:
                if extras:
                    return False
            elif not all(
                _valid(instance[key], additional, root, base_dir) for key in extras
            ):
                return False
        if "propertyNames" in schema and not all(
            _valid(key, schema["propertyNames"], root, base_dir) for key in instance
        ):
            return False
    if isinstance(instance, list):
        if "minItems" in schema and len(instance) < schema["minItems"]:
            return False
        if "maxItems" in schema and len(instance) > schema["maxItems"]:
            return False
        if schema.get("uniqueItems"):
            seen = []
            for item in instance:
                if any(_equal(item, previous) for previous in seen):
                    return False
                seen.append(item)
        if "items" in schema and not all(
            _valid(item, schema["items"], root, base_dir) for item in instance
        ):
            return False
    if isinstance(instance, str):
        if "minLength" in schema and len(instance) < schema["minLength"]:
            return False
        if "pattern" in schema and re.search(schema["pattern"], instance) is None:
            return False
    if type(instance) in (int, float):
        if "minimum" in schema and instance < schema["minimum"]:
            return False
    return True


def _packaged_schema(name):
    return json.loads(
        files("gnn_router").joinpath("schemas").joinpath(name).read_bytes()
    )


class SchemaArtifactTests(unittest.TestCase):
    def test_delivery_requires_input_digests(self):
        schema = _packaged_schema("delivery.schema.json")
        topology = Topology(
            json.loads((EXAMPLES / "thermometers.json").read_text(encoding="utf-8"))
        )
        messages = json.loads(
            (EXAMPLES / "thermometer-messages.json").read_text(encoding="utf-8")
        )
        (delivery,) = route(topology, messages)
        self.assertTrue(_valid(delivery, schema, schema))
        missing = deepcopy(delivery)
        del missing["provenance"]["input_digests"]
        self.assertFalse(_valid(missing, schema, schema))
        for bad in (
            [],
            "sha256:" + "0" * 64,
            ["sha256:" + "A" * 64],
            ["sha256:" + "0" * 63],
            ["not-a-digest"],
            [1],
        ):
            malformed = deepcopy(delivery)
            malformed["provenance"]["input_digests"] = bad
            with self.subTest(bad=bad):
                self.assertFalse(_valid(malformed, schema, schema))

    def _check_ref(self, ref, root, base_dir):
        if ref.startswith("#"):
            _resolve_pointer(root, ref[1:])
            return
        file_name, _, fragment = ref.partition("#")
        path = Path(base_dir) / file_name
        self.assertTrue(path.is_file(), f"missing schema reference {ref}")
        target = _load_schema(path)
        if fragment:
            _resolve_pointer(target, fragment)

    def _walk_refs(self, node, root, base_dir):
        if isinstance(node, dict):
            for key, value in node.items():
                if key == "$ref":
                    self._check_ref(value, root, base_dir)
                else:
                    self._walk_refs(value, root, base_dir)
        elif isinstance(node, list):
            for value in node:
                self._walk_refs(value, root, base_dir)

    def test_packaged_schemas_parse_resolve_refs_and_match_sources(self):
        packaged = files("gnn_router").joinpath("schemas")
        expected = {path.name for path in SCHEMA_DIR.glob("*.schema.json")}
        actual = {item.name for item in packaged.iterdir() if item.is_file()}
        self.assertEqual(
            actual,
            expected,
            f"packaged schemas differ: missing={sorted(expected - actual)}, "
            f"extra={sorted(actual - expected)}",
        )
        for name in sorted(expected):
            with self.subTest(schema=name):
                raw = (packaged / name).read_bytes()
                self.assertEqual(raw, (SCHEMA_DIR / name).read_bytes())
                document = json.loads(raw)
                self.assertEqual(
                    document.get("$schema"),
                    "https://json-schema.org/draft/2020-12/schema",
                )
                self._walk_refs(document, document, SCHEMA_DIR)

    def test_cli_outputs_validate_against_shipped_schemas(self):
        topology_path = EXAMPLES / "thermometers.json"
        messages = json.loads(
            (EXAMPLES / "thermometer-messages.json").read_text(encoding="utf-8")
        )
        topology_schema = _packaged_schema("topology.schema.json")
        envelope_schema = _packaged_schema("envelope.schema.json")
        delivery_schema = _packaged_schema("delivery.schema.json")
        schedule_schema = _packaged_schema("schedule.schema.json")
        batch_schema = _packaged_schema("batch.schema.json")
        batch_result_schema = _packaged_schema("batch-result.schema.json")
        for path in (topology_path, EXAMPLES / "cir/ownership-topology.json"):
            with self.subTest(topology=path.name):
                document = json.loads(path.read_text(encoding="utf-8"))
                self.assertTrue(_valid(document, topology_schema, topology_schema))
        for message in messages:
            self.assertTrue(_valid(message, envelope_schema, envelope_schema))

        def call(*args, stdin=b""):
            return subprocess.run(
                [sys.executable, "-m", "gnn_router", *args],
                input=stdin,
                check=False,
                capture_output=True,
            )

        schedule = call("explain", str(topology_path), "--schedule")
        self.assertEqual(schedule.returncode, 0, schedule.stderr)
        self.assertTrue(
            _valid(
                json.loads(schedule.stdout), schedule_schema, schedule_schema
            )
        )
        routed = call(
            "route",
            str(topology_path),
            stdin=(EXAMPLES / "thermometer-messages.json").read_bytes(),
        )
        self.assertEqual(routed.returncode, 0, routed.stderr)
        for delivery in json.loads(routed.stdout):
            self.assertTrue(_valid(delivery, delivery_schema, delivery_schema))
        validated = call("validate", str(topology_path))
        self.assertEqual(validated.returncode, 0, validated.stderr)
        receipt = json.loads(validated.stdout)
        request = {
            "schema": "gnn-route-batch/v1",
            "runtime": receipt["runtime"],
            "topology_digest": receipt["topology_digest"],
            "frontiers": [
                {
                    "participant": "station",
                    "tick": messages[0]["tick"],
                    "messages": messages,
                }
            ],
        }
        self.assertTrue(_valid(request, batch_schema, batch_schema))
        batched = call(
            "route-batch", str(topology_path), stdin=json.dumps(request).encode()
        )
        self.assertEqual(batched.returncode, 0, batched.stderr)
        self.assertTrue(
            _valid(
                json.loads(batched.stdout), batch_result_schema, batch_result_schema
            )
        )


class TopologyConformanceTests(unittest.TestCase):
    def test_schema_acceptance_agrees_with_compiler(self):
        schema = _packaged_schema("topology.schema.json")
        for name, port, expected in CONFORMANCE:
            spec = {
                "schema": "gnn-topology/v1",
                "participants": [{"id": "p", "ports": {"v": port}}],
                "routes": [],
            }
            with self.subTest(contract=name):
                self.assertEqual(_valid(spec, schema, schema), expected)
                if expected:
                    Topology(spec)
                else:
                    with self.assertRaises(RoutingError):
                        Topology(spec)

    def test_integral_float_integer_fields_agree_with_schema(self):
        schema = _packaged_schema("topology.schema.json")
        envelope_schema = _packaged_schema("envelope.schema.json")
        base = {
            "schema": "gnn-topology/v1",
            "participants": [
                {"id": "p", "ports": {"v": {"direction": "out", "schema": "number"}}},
                {"id": "q", "ports": {"v": {"direction": "in", "schema": "number"}}},
            ],
            "routes": [{"from": "p.v", "to": "q.v"}],
        }
        cases = []
        max_ticks = deepcopy(base)
        max_ticks["max_ticks"] = 2.0
        cases.append(("max_ticks integral float", max_ticks, True))
        max_ticks = deepcopy(base)
        max_ticks["max_ticks"] = 2.5
        cases.append(("max_ticks fractional", max_ticks, False))
        delay = deepcopy(base)
        delay["routes"][0]["delay"] = 1.0
        cases.append(("delay integral float", delay, True))
        delay = deepcopy(base)
        delay["routes"][0]["delay"] = 1.5
        cases.append(("delay fractional", delay, False))
        condition = deepcopy(base)
        condition["routes"][0]["when"] = {"path": [0.0], "equals": 1}
        cases.append(("condition path integral float", condition, True))
        condition = deepcopy(base)
        condition["routes"][0]["when"] = {"path": [0.5], "equals": 1}
        cases.append(("condition path fractional", condition, False))
        for name, spec, expected in cases:
            with self.subTest(name=name):
                self.assertEqual(_valid(spec, schema, schema), expected)
                if expected:
                    Topology(spec)
                else:
                    with self.assertRaises(RoutingError):
                        Topology(spec)

        message = {
            "id": "m",
            "run_id": "r",
            "source": "p.v",
            "tick": 2.0,
            "payload": 1,
        }
        self.assertTrue(_valid(message, envelope_schema, envelope_schema))
        top = Topology(base)
        self.assertTrue(validate_envelopes(top, [message])["valid"])
        fractional = {**message, "tick": 2.5}
        self.assertFalse(_valid(fractional, envelope_schema, envelope_schema))
        with self.assertRaises(RoutingError):
            validate_envelopes(top, [fractional])


if __name__ == "__main__":
    unittest.main()
