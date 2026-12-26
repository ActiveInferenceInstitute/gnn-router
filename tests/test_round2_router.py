"""Round-two regressions: plugin failures, unbound variables and belief rank."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from gnn_router import RoutingError, Topology, cli, route
from gnn_router.data import READER_COMMIT, digest


def port(direction, schema="number", **metadata):
    return {"direction": direction, "schema": schema, **metadata}


def wire(dest=None, transform=None):
    target = {"id": "q", "ports": {"input": dest or port("in")}}
    connection = {"from": "p.v", "to": "q.input"}
    if transform is not None:
        connection["transform"] = transform
    return {
        "schema": "gnn-topology/v1",
        "participants": [
            {"id": "p", "ports": {"v": port("out")}},
            target,
        ],
        "routes": [connection],
    }


def envelope(payload=3, **metadata):
    return {
        "id": "m",
        "run_id": "run",
        "source": "p.v",
        "tick": 0,
        "payload": payload,
        **metadata,
    }


class _Stdin:
    def __init__(self, payload):
        self.buffer = io.BytesIO(payload)


class PluginFailureTests(unittest.TestCase):
    def test_transform_plugin_failure_is_routing_error_with_cause(self):
        top = Topology(wire(transform={"kind": "explode"}), transforms=["explode"])
        failure = ZeroDivisionError("bad transform")

        def explode(payload, config):
            raise failure

        with self.assertRaisesRegex(
            RoutingError, "explode plugin failed: bad transform"
        ) as raised:
            route(top, [envelope()], transforms={"explode": explode})
        self.assertIs(raised.exception.__cause__, failure)

    def test_reducer_plugin_failure_is_routing_error_with_cause(self):
        top = Topology(
            wire(dest=port("in", reducer="summarize")),
            reducers=["summarize"],
        )
        failure = RuntimeError("bad reducer")

        def summarize(messages, config):
            raise failure

        with self.assertRaisesRegex(
            RoutingError, "summarize plugin failed: bad reducer"
        ) as raised:
            route(top, [envelope()], reducers={"summarize": summarize})
        self.assertIs(raised.exception.__cause__, failure)

    def test_missing_plugin_mapping_at_route_is_routing_error(self):
        top = Topology(wire(transform={"kind": "explode"}), transforms=["explode"])
        for transforms in (
            None,
            {},
            {"other": lambda payload, config: payload},
        ):
            with (
                self.subTest(transforms=transforms),
                self.assertRaisesRegex(
                    RoutingError, "unavailable transform explode"
                ),
            ):
                route(top, [envelope()], transforms=transforms)

        reducer_top = Topology(
            wire(dest=port("in", reducer="summarize")),
            reducers=["summarize"],
        )
        with self.assertRaisesRegex(RoutingError, "reducer summarize is unavailable"):
            route(reducer_top, [envelope()], reducers={})

    def test_process_control_exceptions_are_not_wrapped(self):
        transform_top = Topology(
            wire(transform={"kind": "explode"}), transforms=["explode"]
        )
        reducer_top = Topology(
            wire(dest=port("in", reducer="summarize")),
            reducers=["summarize"],
        )
        for failure in (KeyboardInterrupt(), SystemExit(7)):
            def explode(payload, config, failure=failure):
                raise failure

            def summarize(messages, config, failure=failure):
                raise failure

            with (
                self.subTest(kind="transform", failure=type(failure).__name__),
                self.assertRaises(type(failure)),
            ):
                route(
                    transform_top,
                    [envelope()],
                    transforms={"explode": explode},
                )
            with (
                self.subTest(kind="reducer", failure=type(failure).__name__),
                self.assertRaises(type(failure)),
            ):
                route(
                    reducer_top,
                    [envelope()],
                    reducers={"summarize": summarize},
                )

    def test_cli_plugin_failures_exit_two_with_json_and_no_traceback(self):
        cases = (
            (
                "transform",
                "transforms",
                "explode",
                wire(transform={"kind": "explode"}),
            ),
            (
                "reducer",
                "reducers",
                "summarize",
                wire(dest=port("in", reducer="summarize")),
            ),
        )
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            for label, category, plugin_name, spec in cases:
                with self.subTest(category=category):
                    path = base / f"{label}.json"
                    path.write_text(json.dumps(spec), encoding="utf-8")
                    message = f"{label} plugin exploded"
                    failure = RuntimeError(message)

                    def plugin(*args, failure=failure):
                        raise failure

                    def plugins(
                        requested,
                        category=category,
                        plugin_name=plugin_name,
                        plugin=plugin,
                    ):
                        if requested == category:
                            return {plugin_name: plugin}, {plugin_name: {}}
                        return {}, {}

                    stdout, stderr = io.StringIO(), io.StringIO()
                    with (
                        patch("gnn_router.cli._plugins", side_effect=plugins),
                        patch(
                            "sys.stdin",
                            _Stdin(json.dumps([envelope()]).encode()),
                        ),
                        contextlib.redirect_stdout(stdout),
                        contextlib.redirect_stderr(stderr),
                    ):
                        status = cli.main(["route", str(path)])
                    self.assertEqual(status, 2)
                    self.assertEqual(stdout.getvalue(), "")
                    text = stderr.getvalue()
                    self.assertNotIn("Traceback", text)
                    error = json.loads(text)["error"]
                    self.assertIn(f"{plugin_name} plugin failed", error)
                    self.assertIn(message, error)


class TopologyBoundaryTests(unittest.TestCase):
    def test_unbound_variable_without_model_is_rejected(self):
        spec = {
            "schema": "gnn-topology/v1",
            "participants": [
                {"id": "p", "ports": {"v": port("out", variable="s")}}
            ],
            "routes": [],
        }
        with self.assertRaisesRegex(RoutingError, "without a model"):
            Topology(spec)
        spec["participants"][0]["ports"]["v"] = port("out")
        Topology(spec)

    def test_belief_ports_reject_rank_two_metadata(self):
        labels = ["quiet", "ringing"]
        configs = (
            {"kind": "mixture"},
            {"kind": "bayes", "prior": [0.5, 0.5], "independent": True},
        )

        def topology(config, metadata):
            return {
                "schema": "gnn-topology/v1",
                "participants": [
                    {
                        "id": "q",
                        "ports": {
                            "belief": port(
                                "in",
                                "array",
                                labels=labels,
                                reducer=config,
                                **metadata,
                            )
                        },
                    }
                ],
                "routes": [],
            }

        for config in configs:
            for metadata in ({"shape": [2, 2]}, {"axes": ["row", "column"]}):
                with (
                    self.subTest(config=config["kind"], metadata=metadata),
                    self.assertRaisesRegex(RoutingError, "rank-1"),
                ):
                    Topology(topology(config, metadata))
            for metadata in ({}, {"shape": [2]}, {"axes": ["state"]}):
                with self.subTest(config=config["kind"], metadata=metadata):
                    Topology(topology(config, metadata))

    def test_model_bound_rank_two_belief_port_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "model.md").write_text("fixture")
            record = {
                "schema": "gnn-model-record/v1",
                "compliant": True,
                "parse": {"success": True, "errors": []},
                "compliance": {"valid": True, "errors": []},
                "typecheck": {"valid": True, "errors": []},
                "source": {"sha256": digest(b"fixture")},
                "gnn": {"version": "6.0.0", "commit": READER_COMMIT},
                "model": {"variables": [{"name": "A", "dimensions": [2, 2]}]},
            }
            (base / "model.json").write_text(json.dumps(record))
            spec = {
                "schema": "gnn-topology/v1",
                "participants": [
                    {
                        "id": "q",
                        "model": {"source": "model.md", "record": "model.json"},
                        "ports": {
                            "belief": {
                                "direction": "in",
                                "schema": "array",
                                "labels": ["quiet", "ringing"],
                                "items": "array",
                                "variable": "A",
                                "reducer": "mixture",
                            }
                        },
                    }
                ],
                "routes": [],
            }
            with self.assertRaisesRegex(RoutingError, "rank-1"):
                Topology(spec, base)


if __name__ == "__main__":
    unittest.main()
