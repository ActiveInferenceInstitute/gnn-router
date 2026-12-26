import json
import os
import subprocess
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from gnn_router import RoutingError, Topology, read_model, route, validate_envelopes
from gnn_router.data import READER_COMMIT, canonical, digest, load_json, read_json

ROOT = Path(__file__).resolve().parents[1]


def port(direction, schema="number", **metadata):
    return {"direction": direction, "schema": schema, **metadata}


def wire(sources=None, dest=None):
    sources = sources or {"p": port("out")}
    target = {"id": "q", "ports": {"input": dest or port("in")}}
    return {
        "schema": "gnn-topology/v1",
        "participants": [{"id": k, "ports": {"v": v}} for k, v in sources.items()]
        + [target],
        "routes": [{"from": k + ".v", "to": "q.input"} for k in sources],
    }


def envelope(source="p", payload=3, **metadata):
    return {
        "id": source,
        "run_id": "run",
        "source": source + ".v",
        "tick": 0,
        "payload": payload,
        **metadata,
    }


class RouterTests(unittest.TestCase):
    def test_non_string_object_keys_cannot_alias_a_delivery(self):
        spec = wire({"p": port("out", "object")}, port("in", "object"))
        top = Topology(spec)
        valid = envelope(payload={"row": [{"1": 3}]})
        (delivery,) = route(top, [valid])
        self.assertEqual(
            delivery["id"],
            "sha256:847c32d061444a96ac2c7d533014a6339193b3c84ec664422dada781cb14d6a4",
        )
        for row in ({1: 3}, {1: 3, "1": 4}, {None: 3}, {False: 3}):
            with (
                self.subTest(row=row),
                self.assertRaisesRegex(RoutingError, "string keys"),
            ):
                route(top, [envelope(payload={"row": [row]})])
        spec["routes"][0]["when"] = {"path": ["row", 0, "1"], "equals": 3}
        conditional = Topology(spec)
        self.assertEqual(len(route(conditional, [valid])), 1)
        with self.assertRaisesRegex(RoutingError, "string keys"):
            route(conditional, [envelope(payload={"row": [{1: 3}]})])

    def test_reducer_cannot_supply_ambiguous_object_keys(self):
        spec = wire(
            {"p": port("out", "object")}, port("in", "object", reducer="annotate")
        )
        top = Topology(spec, reducers=["annotate"])
        with self.assertRaisesRegex(RoutingError, "string keys"):
            route(
                top,
                [envelope(payload={})],
                reducers={"annotate": lambda *_: {"row": ({1: 3},)}},
            )

    def test_transform_keys_checked_before_reduction(self):
        spec = wire(
            {"p": port("out", "object")}, port("in", "object", reducer="annotate")
        )
        spec["routes"][0]["transform"] = {"kind": "map"}
        top = Topology(spec, reducers=["annotate"], transforms=["map"])
        with self.assertRaisesRegex(RoutingError, "string keys"):
            route(
                top,
                [envelope(payload={})],
                transforms={"map": lambda *_: {1: 3}},
                reducers={
                    "annotate": lambda *_: self.fail(
                        "invalid transform reached reducer"
                    )
                },
            )

    def test_asymmetric_likelihood_in_reversed_state_order(self):
        # Rows are observations, columns are [dry, wet]. A transpose changes
        # the first likelihood from [9/10, 2/10] to [9/10, 1/10].
        likelihood = [[0.9, 0.2], [0.1, 0.8]]
        prior = {"kind": "bayes", "prior": [0.4, 0.6], "independent": True}
        spec = wire(
            {"p": port("out", "array", labels=["wet", "dry"])},
            port("in", "array", labels=["dry", "wet"], reducer=prior),
        )
        spec["routes"][0]["transform"] = {"kind": "relabel"}
        top = Topology(spec)
        for row, expected in zip(likelihood, (3 / 4, 1 / 13), strict=True):
            msg = envelope(payload=row[::-1], evidence_ids=["observation"])
            (result,) = route(top, [msg])
            self.assertAlmostEqual(result["payload"][0], expected)
            self.assertAlmostEqual(result["payload"][1], 1 - expected)
            self.assertEqual(result["parents"], ["p"])
            self.assertEqual(result["evidence_ids"], ["observation"])
            self.assertEqual(result["provenance"]["sources"], ["p.v"])
            self.assertEqual(route(top, [msg]), [result])
            fields = {k: v for k, v in result.items() if k != "id"}
            self.assertEqual(result["id"], digest(canonical(fields)))

    def test_single_and_hash_stability(self):
        top = Topology(wire())
        send = [envelope()]
        (result,) = route(top, send)
        self.assertEqual(result["parents"], ["p"])
        self.assertEqual(result["evidence_ids"], ["p"])
        self.assertEqual(result["target"], "q.input")
        self.assertEqual(result["payload"], 3)
        self.assertEqual(route(top, send), [result])
        self.assertEqual(
            digest(canonical({k: v for k, v in result.items() if k != "id"})),
            result["id"],
        )
        with self.assertRaisesRegex(RoutingError, "duplicate message"):
            route(top, send + send)
        with self.assertRaisesRegex(RoutingError, "multiple messages"):
            route(top, send + [envelope(id="other")])

    def test_conditions_and_fanout(self):
        spec = wire({"p": port("out", "object")}, port("in", "object"))
        spec["participants"].append(
            {"id": "sink", "ports": {"x": port("in", "object")}}
        )
        spec["routes"].append(
            {
                "from": "p.v",
                "to": "sink.x",
                "when": {"path": ["items", 0], "equals": True},
            }
        )
        top = Topology(spec)
        self.assertEqual(len(route(top, [envelope(payload={"items": [True]})])), 2)
        for value in ({"items": [1]}, {}, {"items": False}):
            with self.subTest(value=value):
                trace = []
                self.assertEqual(
                    len(route(top, [envelope(payload=value)], decisions=trace)), 1
                )
                self.assertEqual(trace[-1]["decision"], "condition_false")
        integral = wire({"p": port("out", "array")}, port("in", "array"))
        integral["routes"][0]["when"] = {"path": [0.0], "equals": True}
        self.assertEqual(
            len(route(Topology(integral), [envelope(payload=[True])])), 1
        )

    def test_reducers_and_batch_order(self):
        src = {"p": port("out"), "a": port("out")}
        data = [envelope("a", 4), envelope("p", 3)]
        spec = wire(src, port("in", "array", items="number", reducer="collect"))
        top = Topology(spec)
        (merged,) = route(top, data)
        self.assertEqual(merged["payload"], [3, 4])
        self.assertEqual(merged["provenance"]["sources"], ["p.v", "a.v"])
        self.assertEqual(route(top, data[::-1]), [merged])
        spec["participants"][-1]["ports"]["input"] = port("in", reducer="passthrough")
        self.assertEqual([d["payload"] for d in route(Topology(spec), data)], [3, 4])
        self.assertEqual(
            len(route(Topology(spec), [data[0], {**data[0], "run_id": "another"}])), 2
        )

    def test_probability_coordinates_and_unnormalized_likelihoods(self):
        prior = {"kind": "bayes", "independent": True, "prior": [1 + 5e-10, 0]}
        labels = ["low", "high"]
        config = wire(
            {"p": port("out", "array", labels=labels)},
            port("in", "array", labels=labels, reducer=prior),
        )
        with self.assertRaisesRegex(RoutingError, "normalized"):
            Topology(config)
        prior["prior"] = [0.5, 0.5]
        (posterior,) = route(Topology(config), [envelope("p", [3, 1])])
        self.assertAlmostEqual(posterior["payload"][0], 0.75)

    def test_mixture_tolerance_applies_to_total_only(self):
        labels = ["low", "high"]
        top = Topology(
            wire(
                {"p": port("out", "array", labels=labels)},
                port("in", "array", labels=labels, reducer={"kind": "mixture"}),
            )
        )
        for row in ([1 + 5e-10, 0], [10**400, 0], [True, 0], [1, -5e-10]):
            with self.subTest(row=row), self.assertRaises(RoutingError):
                route(top, [envelope("p", row)])
        for valid in ([0.5, 0.5000000005], [1, 0]):
            (receipt,) = route(top, [envelope("p", valid)])
            self.assertEqual(receipt["payload"], valid)

    def test_probabilistic_reducers(self):
        r = {"kind": "bayes", "prior": [0.5, 0.5], "independent": True}
        src = {p: port("out", "array", labels=["low", "high"]) for p in ("p", "a")}
        spec = wire(src, port("in", "array", labels=["low", "high"], reducer=r))
        data = [envelope("p", [0.9, 0.3]), envelope("a", [0.2, 0.6])]
        (posterior,) = route(Topology(spec), data)
        self.assertAlmostEqual(posterior["payload"][0], 0.5)
        self.assertEqual(posterior["evidence_ids"], ["p", "a"])
        tiny = [envelope("p", [1e-300, 2e-300]), envelope("a", [1e-300, 2e-300])]
        self.assertAlmostEqual(route(Topology(spec), tiny)[0]["payload"][0], 0.2)
        with self.assertRaisesRegex(RoutingError, "duplicate evidence"):
            route(Topology(spec), [{**m, "evidence_ids": ["one"]} for m in data])
        with self.assertRaisesRegex(RoutingError, "zero Bayesian"):
            route(Topology(spec), [envelope("p", [1, 0]), envelope("a", [0, 1])])
        r["independent"] = False
        with self.assertRaisesRegex(RoutingError, "independence"):
            Topology(spec)
        r.clear()
        r.update(kind="mixture", weights={"p.v": 3, "a.v": 1})
        (result,) = route(
            Topology(spec), [envelope("p", [0, 1]), envelope("a", [1, 0])]
        )
        self.assertEqual(result["payload"], [0.25, 0.75])
        with self.assertRaisesRegex(RoutingError, "normalized"):
            route(Topology(spec), [envelope("p", [0.9, 0.3])])
        r["weights"] = {"unknown.v": 1}
        with self.assertRaisesRegex(RoutingError, "weights"):
            Topology(spec)

    def test_semantics_shape_and_conversions(self):
        spec = read_json(ROOT / "examples/thermometers.json")
        messages = read_json(ROOT / "examples/thermometer-messages.json")
        (msg,) = route(Topology(spec), messages)
        self.assertAlmostEqual(msg["payload"][0], 0.75)
        del spec["routes"][1]["transform"]
        with self.assertRaisesRegex(RoutingError, "labels mismatch"):
            Topology(spec)
        spec = wire({"p": port("out", unit="cm")}, port("in", unit="m"))
        with self.assertRaisesRegex(RoutingError, "unit mismatch"):
            Topology(spec)
        spec["routes"][0]["transform"] = {"kind": "scale", "factor": 0.01}
        self.assertEqual(
            route(Topology(spec), [envelope(payload=125)])[0]["payload"], 1.25
        )
        for key, (a, b) in {
            "clock": ("hour", "day"),
            "axes": (["i", "j"], ["j", "i"]),
            "shape": ([2, 3], [3, 2]),
        }.items():
            with self.subTest(key=key), self.assertRaises(RoutingError):
                Topology(
                    wire(
                        {"p": port("out", "array", **{key: a})},
                        port("in", "array", **{key: b}),
                    )
                )
        matrix = {"shape": [2, 2], "axes": ["obs", "state"]}
        top = Topology(
            wire({"p": port("out", "array", **matrix)}, port("in", "array", **matrix))
        )
        with self.assertRaisesRegex(RoutingError, "shape"):
            route(top, [envelope(payload=[[1, 2], [2]])])
        index = {"schema": "integer", "labels": ["off", "on"]}
        top = Topology(wire({"p": port("out", **index)}, port("in", **index)))
        for bad in (-1, True, 2):
            with self.subTest(bad=bad), self.assertRaises(RoutingError):
                route(top, [envelope(payload=bad)])

    def test_plugins_and_focused_delivery(self):
        spec = wire(dest=port("in", reducer="max"))
        spec["participants"].append({"id": "danger", "ports": {"in": port("in")}})
        spec["routes"].insert(
            0, {"from": "p.v", "to": "danger.in", "transform": {"kind": "explode"}}
        )
        with self.assertRaisesRegex(RoutingError, "unavailable"):
            Topology(spec)
        top = Topology(spec, reducers=["max"], transforms=["explode"])

        def explode(value, config):
            raise AssertionError("unselected routes must not run")

        plug = {"max": lambda msgs, c: max(m["payload"] for m in msgs)}
        (result,) = route(
            top,
            [envelope()],
            participant="q",
            tick=0,
            reducers=plug,
            transforms={"explode": explode},
        )
        self.assertEqual(result["provenance"]["routes"], [1])
        self.assertEqual(result["provenance"]["topology_digest"], top.hash)
        self.assertEqual(route(top, [envelope()], participant="q", tick=1), [])

    def test_alphabet_mapping_and_collection_elements(self):
        src = port("out", "integer", labels=["clear", "alarm"])
        dest = port("in", "integer", labels=["yes", "no"])
        spec = wire({"p": src}, dest)
        spec["routes"][0]["transform"] = {
            "kind": "relabel",
            "map": {"clear": "no", "alarm": "yes"},
        }
        self.assertEqual(route(Topology(spec), [envelope(payload=1)])[0]["payload"], 0)
        spec["routes"][0]["transform"]["map"]["clear"] = "yes"
        with self.assertRaisesRegex(RoutingError, "bijection"):
            Topology(spec)
        spec = wire(
            {"p": port("out", "array", labels=["present", "absent"])},
            port("in", "array", items="array", reducer="collect"),
        )
        with self.assertRaisesRegex(RoutingError, "labels"):
            Topology(spec)
        spec["participants"][1]["ports"]["input"]["item_port"] = {
            "labels": ["present", "absent"]
        }
        self.assertEqual(
            route(Topology(spec), [envelope(payload=[1, 0])])[0]["payload"], [[1, 0]]
        )

    def test_isolation_from_source_topology_and_output_payload(self):
        spec = wire({"p": port("out", "object")}, port("in", "object"))
        top = Topology(spec)
        spec["routes"][0]["to"] = "absent.receiver"
        msg = envelope(payload={"choices": [1, 2]})
        out = route(top, [msg])[0]
        self.assertEqual(out["provenance"]["input_digests"], [digest(canonical(msg))])
        out["payload"]["choices"].append(3)
        self.assertEqual(msg["payload"]["choices"], [1, 2])

    def test_feedback_bounds(self):
        spec = wire()
        spec["participants"][0]["ports"]["input"] = port("in")
        spec["participants"][1]["ports"]["out"] = port("out")
        back = {"from": "q.out", "to": "p.input"}
        spec["routes"].append(back)
        with self.assertRaisesRegex(RoutingError, "delay"):
            Topology(spec)
        back["delay"] = 1
        with self.assertRaisesRegex(RoutingError, "finite"):
            Topology(spec)
        spec["max_ticks"] = 2
        top = Topology(spec)
        outputs = [{**envelope(), "source": "q.out", "tick": 1}]
        self.assertEqual(route(top, outputs)[0]["tick"], 2)
        outputs[0]["tick"] = 2
        self.assertEqual(route(top, outputs), [])

    def test_model_binding_source_record_and_dimensions(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "model.md").write_text("fixture")
            sha = digest(b"fixture")
            record = {
                "schema": "gnn-model-record/v1",
                "compliant": True,
                "parse": {"success": True, "errors": []},
                "compliance": {"valid": True, "errors": []},
                "typecheck": {"valid": True, "errors": []},
                "source": {"sha256": sha},
                "gnn": {"version": "6.0.0", "commit": READER_COMMIT},
                "model": {"variables": [{"name": "o", "dimensions": [2]}]},
            }

            def save():
                (base / "model.json").write_text(json.dumps(record))

            save()
            src = port("out", "integer", variable="o", labels=["low", "high"])
            spec = wire({"p": src}, port("in", "integer", labels=["low", "high"]))
            spec["participants"][0]["model"] = {
                "source": "model.md",
                "record": "model.json",
                "sha256": sha,
            }
            top = Topology(spec, base)
            self.assertEqual(top.models["p"], sha)
            for unconstrained in (
                port("out", "array", variable="o"),
                port("out", "array", variable="o", items="any"),
            ):
                staged = deepcopy(spec)
                staged["participants"][0]["ports"]["v"] = unconstrained
                with self.subTest(port=unconstrained), self.assertRaisesRegex(
                    RoutingError, "model-bound array"
                ):
                    Topology(staged, base)
            self.assertEqual(top.records["p"]["sha256"], digest(canonical(record)))
            record["extraction"] = {"extra": "different interpreter output"}
            save()
            self.assertNotEqual(Topology(spec, base).hash, top.hash)
            for key, bad in (
                ("shape", [3]),
                ("labels", ["L", "M", "H"]),
                ("axes", ["a", "b"]),
                ("variable", "z"),
            ):
                with self.subTest(key=key), self.assertRaises(RoutingError):
                    staged = deepcopy(spec)
                    staged["participants"][0]["ports"]["v"][key] = bad
                    Topology(staged, base)
            record["gnn"]["commit"] = "wrong"
            save()
            with self.assertRaisesRegex(RoutingError, "pin"):
                Topology(spec, base)
            record["gnn"]["commit"] = None
            save()
            (base / "model.md").write_text("altered")
            with self.assertRaisesRegex(RoutingError, "source digest"):
                Topology(spec, base)
            record["compliant"] = False
            save()
            with self.assertRaisesRegex(RoutingError, "noncompliant"):
                read_model(None, base / "model.json")

            # The record's verdicts are independent: a compliant summary with a
            # failed parse, compliance or typecheck must not be admitted.
            record["compliant"] = True
            for key, verdict, message in (
                ("parse", {"success": False}, "failed parse"),
                ("compliance", {"valid": False}, "failed compliance"),
                ("typecheck", {"valid": False}, "failed typecheck"),
            ):
                with self.subTest(key=key):
                    original = record[key]
                    record[key] = verdict
                    save()
                    with self.assertRaisesRegex(RoutingError, message):
                        read_model(None, base / "model.json")
                    record[key] = original

    def test_validate_envelopes_checks_unwired_and_skips_execution(self):
        spec = wire(dest=port("in", reducer="single"))
        spec["participants"][0]["ports"]["terminal"] = port(
            "out", "integer", labels=["a", "b"]
        )
        top = Topology(spec)
        good = [
            envelope(id="1"),
            envelope(id="2"),
            {**envelope(id="3", payload=1), "source": "p.terminal"},
        ]
        self.assertEqual(
            validate_envelopes(top, good),
            {"valid": True, "count": 3, "topology_digest": top.hash},
        )
        # Two incoming messages would fail the destination's single reducer, but are valid outputs.
        with self.assertRaisesRegex(RoutingError, "multiple messages"):
            route(top, good)
        with self.assertRaisesRegex(RoutingError, "outside labeled"):
            validate_envelopes(top, [{**good[-1], "payload": 3}])

    def test_real_connector_ownership_projection_and_swapped_slots(self):
        spec = read_json(ROOT / "examples/cir/ownership-topology.json")
        top = Topology(spec)
        graph_id, projection = next(iter(spec["cir_ownership"].items()))
        owner = top.explain()["cir_ownership"]["alice"]
        self.assertEqual(owner["graph_id"], graph_id)
        self.assertEqual(owner["agent_node_id"], "agent:alice")
        self.assertEqual(owner["ownership_sha256"], digest(canonical(projection)))
        self.assertEqual(
            owner["ports"]["action"], {"role": "actions", "node_id": "v:u_a"}
        )
        (delivery,) = route(top, [{**envelope(), "source": "alice.action"}])
        self.assertEqual(delivery["provenance"]["topology_digest"], top.hash)
        for role, node in (
            ("actions", "v:u_b"),
            ("preferences", "d:C_b"),
            ("observations", "v:o_b"),
            ("actions", "z"),
        ):
            with (
                self.subTest(role=role, node=node),
                self.assertRaisesRegex(RoutingError, "does not own"),
            ):
                broken = deepcopy(spec)
                broken["participants"][0]["ports"]["action"]["cir_slot"] = {
                    "role": role,
                    "node_id": node,
                }
                Topology(broken)
        changed = deepcopy(spec)
        changed["cir_ownership"][graph_id]["moves"] = "sequential"
        self.assertNotEqual(Topology(changed).hash, top.hash)
        for binding, error in (
            ({"node_id": "agent:absent", "graph_id": graph_id}, "unknown CIR agent"),
            (
                {"node_id": "agent:alice", "graph_id": digest(b"other")},
                "unknown CIR ownership graph",
            ),
        ):
            with (
                self.subTest(binding=binding),
                self.assertRaisesRegex(RoutingError, error),
            ):
                broken = deepcopy(spec)
                broken["participants"][0]["cir_agent"] = binding
                Topology(broken)
        del spec["participants"][0]["cir_agent"]
        with self.assertRaisesRegex(RoutingError, "explicit CIR agent"):
            Topology(spec)
        projection["graph_id"] = digest(b"wrong")
        with self.assertRaisesRegex(RoutingError, "graph_id mismatch"):
            Topology(spec)

    def test_cli_transport_and_errors(self):
        top = str(ROOT / "examples/thermometers.json")
        data = (ROOT / "examples/thermometer-messages.json").read_bytes()

        def call(*args, stdin=b""):
            return subprocess.run(
                [sys.executable, "-m", "gnn_router", *args],
                input=stdin,
                check=False,
                capture_output=True,
            )

        self.assertTrue(json.loads(call("validate", top).stdout)["valid"])
        check = json.loads(call("validate-envelopes", top, stdin=data).stdout)
        self.assertEqual(check["count"], 2)
        self.assertEqual(
            check["topology_digest"],
            json.loads(call("validate", top).stdout)["topology_digest"],
        )
        trace = json.loads(call("explain", top, "--messages", stdin=data).stdout)
        actual = call(
            "route", top, "--participant", "station", "--tick", "0", stdin=data
        )
        self.assertEqual(actual.returncode, 0)
        self.assertEqual(trace["deliveries"], json.loads(actual.stdout))
        broken = call("route", top, stdin=b'[{"id":"s"}]')
        self.assertEqual(broken.returncode, 2)
        self.assertEqual(broken.stdout, b"")
        self.assertIn("run_id", json.loads(broken.stderr)["error"])
        for text in ('{"duplicate":1,"duplicate":3}', "NaN", "1e10000"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                load_json(text)


if __name__ == "__main__":
    unittest.main()


class PortMetadataTests(unittest.TestCase):
    def test_shape_and_axes_are_limited_to_array_payloads(self):
        """A port the router can never deliver to must not validate."""
        for schema in ("string", "number", "object", "integer"):
            for extra in ({"shape": [2]}, {"axes": ["row"]}):
                with self.subTest(schema=schema, extra=extra):
                    spec = wire({"p": port("out", schema, **extra)}, port("in", schema))
                    with self.assertRaisesRegex(RoutingError, "array payloads only"):
                        Topology(spec)

    def test_labels_are_limited_to_arrays_and_categorical_integers(self):
        for schema in ("string", "number", "object"):
            with self.subTest(schema=schema):
                spec = wire(
                    {"p": port("out", schema, labels=["low", "high"])},
                    port("in", schema),
                )
                with self.assertRaisesRegex(RoutingError, "categorical integer"):
                    Topology(spec)


class ModelPathTests(unittest.TestCase):
    def test_model_paths_must_stay_inside_the_declared_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "inside.md").write_text("fixture")
            outside = base.parent / "outside.md"
            outside.write_text("fixture")
            for key in ("source", "record"):
                for ref in ("../outside.md", str(outside)):
                    with self.subTest(key=key, ref=ref):
                        spec = wire({"p": port("out", "integer")}, port("in", "integer"))
                        spec["participants"][0]["model"] = {key: ref}
                        with self.assertRaisesRegex(RoutingError, "must stay inside"):
                            Topology(spec, base)


class RecordErrorContractTests(unittest.TestCase):
    def test_malformed_retained_record_is_a_routing_error(self):
        """Callers and the CLI expect RoutingError, not a parser traceback."""
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "record.json"
            bad.write_text("not json", encoding="utf-8")
            with self.assertRaises(RoutingError) as raised:
                read_model(None, bad)
            self.assertIn("retained model record", str(raised.exception))
            with self.assertRaises(RoutingError):
                read_model(None, Path(tmp) / "absent.json")


class TopologyStateTests(unittest.TestCase):
    def test_explain_is_isolated_from_topology_state(self):
        messages = read_json(ROOT / "examples/thermometer-messages.json")
        top = Topology(read_json(ROOT / "examples/thermometers.json"))
        expected_route = route(top, messages)
        expected_hash = top.hash
        expected_explain = top.explain()
        view = top.explain()
        view["routes"][1]["transform"]["kind"] = "scale"
        view["routes"].clear()
        view["models"]["extra"] = "sha256:" + "0" * 64
        self.assertEqual(top.hash, expected_hash)
        self.assertEqual(top.explain(), expected_explain)
        self.assertEqual(route(top, messages), expected_route)

        models = ROOT / "examples/reader-profiles"
        beacon = Topology(
            {
                "schema": "gnn-topology/v1",
                "participants": [
                    {
                        "id": "beacon",
                        "model": {"record": "beacon-calver-accepted.record.json"},
                        "ports": {
                            "belief": {"direction": "out", "schema": "array", "variable": "s"}
                        },
                    }
                ],
                "routes": [],
            },
            models,
        )
        expected_model = beacon.explain()
        view = beacon.explain()
        view["models"]["beacon"] = "sha256:" + "0" * 64
        view["model_records"]["beacon"]["gnn"]["version"] = "tampered"
        self.assertEqual(beacon.explain(), expected_model)
        self.assertEqual(beacon.hash, expected_model["topology_digest"])


class ModelCompatibilityTests(unittest.TestCase):
    MODELS = ROOT / "examples/reader-profiles"

    def topology(self, port_spec):
        return {
            "schema": "gnn-topology/v1",
            "participants": [
                {
                    "id": "beacon",
                    "model": {"record": "beacon-calver-accepted.record.json"},
                    "ports": {"v": port_spec},
                }
            ],
            "routes": [],
        }

    def test_rejects_rank_type_and_dimension_mismatches(self):
        for variable, schema in (
            ("A", "number"),
            ("A", "string"),
            ("A", "object"),
            ("A", "integer"),
            ("o", "number"),
            ("o", "string"),
            ("o", "object"),
            ("s", "number"),
        ):
            with self.subTest(variable=variable, schema=schema):
                spec = self.topology(
                    {"direction": "out", "schema": schema, "variable": variable}
                )
                with self.assertRaises(RoutingError):
                    Topology(spec, self.MODELS)

    def test_model_dimensions_constrain_arrays_and_unlabeled_integers(self):
        array_top = Topology(
            self.topology(
                {"direction": "out", "schema": "array", "variable": "A"}
            ),
            self.MODELS,
        )
        self.assertEqual(array_top.ports["beacon.v"]["shape"], [2, 2])
        matrix = [[0.8, 0.2], [0.2, 0.8]]
        self.assertTrue(validate_envelopes(array_top, [envelope("beacon", matrix)])["valid"])
        with self.assertRaisesRegex(RoutingError, "shape"):
            validate_envelopes(array_top, [envelope("beacon", [[0.8, 0.2]])])

        integer_top = Topology(
            self.topology(
                {"direction": "out", "schema": "integer", "variable": "o"}
            ),
            self.MODELS,
        )
        self.assertTrue(validate_envelopes(integer_top, [envelope("beacon", 1)])["valid"])
        for bad in (-1, 2):
            with self.subTest(bad=bad), self.assertRaisesRegex(
                RoutingError, "model dimension"
            ):
                validate_envelopes(integer_top, [envelope("beacon", bad)])

    def test_scalar_timestep_does_not_relax_singleton_categorical_bounds(self):
        for variable, metadata, valid, rejection in (
            ("t", {}, 1, None),
            ("t", {"labels": ["start"]}, 0, "labeled alphabet"),
            ("u", {}, 0, "model dimension"),
        ):
            with self.subTest(variable=variable, **metadata):
                top = Topology(
                    self.topology(port("out", "integer", variable=variable, **metadata)),
                    self.MODELS,
                )
                self.assertTrue(validate_envelopes(top, [envelope("beacon", valid)])["valid"])
                if rejection is not None:
                    with self.assertRaisesRegex(RoutingError, rejection):
                        validate_envelopes(top, [envelope("beacon", 1)])

    def test_model_bound_arrays_derive_and_validate_item_types(self):
        for variable, item_type, valid, bad_values in (
            ("o", "integer", [0, 1], ([True, False], ["0", "1"], [0, 1.5])),
            ("s", "number", [0.25, 0.75], ([True, False], ["0.25", "0.75"])),
        ):
            with self.subTest(variable=variable):
                top = Topology(
                    self.topology(
                        {"direction": "out", "schema": "array", "variable": variable}
                    ),
                    self.MODELS,
                )
                self.assertEqual(top.ports["beacon.v"]["items"], item_type)
                self.assertEqual(top.ports["beacon.v"]["shape"], [2])
                self.assertTrue(
                    validate_envelopes(top, [envelope("beacon", valid)])["valid"]
                )
                for bad in bad_values:
                    with self.subTest(bad=bad), self.assertRaisesRegex(
                        RoutingError, "elements must have type"
                    ):
                        validate_envelopes(top, [envelope("beacon", bad)])
        matrix = Topology(
            self.topology({"direction": "out", "schema": "array", "variable": "A"}),
            self.MODELS,
        )
        self.assertEqual(matrix.ports["beacon.v"]["items"], "array")
        self.assertEqual(matrix.ports["beacon.v"]["leaf_items"], "number")
        self.assertTrue(
            validate_envelopes(
                matrix, [envelope("beacon", [[0.8, 0.2], [0.2, 0.8]])]
            )["valid"]
        )
        for bad in (
            [[True, False], [False, True]],
            [["a", "b"], ["c", "d"]],
            [[0.8, 0.2], ["0.2", 0.8]],
        ):
            with self.subTest(bad=bad), self.assertRaisesRegex(
                RoutingError, "elements must have type number"
            ):
                validate_envelopes(matrix, [envelope("beacon", bad)])
        with self.assertRaisesRegex(RoutingError, "item type"):
            Topology(
                self.topology(
                    {
                        "direction": "out",
                        "schema": "array",
                        "items": "any",
                        "variable": "o",
                    }
                ),
                self.MODELS,
            )


class InputErrorBoundaryTests(unittest.TestCase):
    def test_non_finite_payload_uses_routing_error_boundary(self):
        top = Topology(wire({"p": port("out", "any")}, port("in", "any")))
        for value in (float("nan"), float("inf"), float("-inf")):
            with (
                self.subTest(value=value),
                self.assertRaisesRegex(RoutingError, "non-finite"),
            ):
                route(top, [envelope(payload=value)])
        with self.assertRaisesRegex(RoutingError, "non-finite"):
            canonical({"nested": [float("nan")]})

    def test_unhashable_schema_items_and_transform_kind_are_routing_errors(self):
        for port_spec in (
            {"direction": "out", "schema": ["number"]},
            {"direction": "out", "schema": {"name": "number"}},
            {"direction": "out", "schema": "array", "items": ["number"]},
            {"direction": "out", "schema": "array", "items": {"type": "number"}},
        ):
            with self.subTest(port=port_spec), self.assertRaises(RoutingError):
                Topology(wire({"p": port_spec}))
        for kind in (["scale"], {"kind": "scale"}):
            spec = wire()
            spec["routes"][0]["transform"] = {"kind": kind}
            with self.subTest(kind=kind), self.assertRaises(RoutingError):
                Topology(spec)

    def test_missing_model_source_is_a_routing_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            record = {
                "schema": "gnn-model-record/v1",
                "compliant": True,
                "parse": {"success": True, "errors": []},
                "compliance": {"valid": True, "errors": []},
                "typecheck": {"valid": True, "errors": []},
                "source": {"sha256": digest(b"fixture")},
                "gnn": {"version": "6.0.0", "commit": READER_COMMIT},
                "model": {"variables": []},
            }
            path = base / "record.json"
            path.write_text(json.dumps(record))
            with self.assertRaisesRegex(RoutingError, "model source"):
                read_model(base / "absent.md", path)

    def test_malformed_reader_stdout_is_a_routing_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            reader = base / "reader.sh"
            reader.write_text("#!/bin/sh\nprintf 'not json'\n")
            reader.chmod(0o755)
            source = base / "model.gnn.md"
            source.write_text("fixture")
            saved = os.environ.get("GNN_ROUTER_READER")
            os.environ["GNN_ROUTER_READER"] = str(reader)
            try:
                with self.assertRaisesRegex(RoutingError, "upstream"):
                    read_model(source)
            finally:
                if saved is None:
                    os.environ.pop("GNN_ROUTER_READER", None)
                else:
                    os.environ["GNN_ROUTER_READER"] = saved

    def test_deeply_nested_json_uses_error_boundary(self):
        nested = "[" * 2000 + "]" * 2000
        with self.assertRaises(RoutingError):
            load_json(nested)
        proc = subprocess.run(
            [
                sys.executable,
                "-m",
                "gnn_router",
                "route",
                str(ROOT / "examples/thermometers.json"),
            ],
            input=nested.encode(),
            check=False,
            capture_output=True,
        )
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(proc.stdout, b"")
        self.assertIn("error", json.loads(proc.stderr))
