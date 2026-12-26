"""CLI commands, plugin identity loading and upstream reader diagnostics."""

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from gnn_router import RoutingError, __version__, cli
from gnn_router.data import digest

ROOT = Path(__file__).resolve().parents[1]
MODELS = ROOT / "examples/reader-profiles"
TOPOLOGY = ROOT / "examples/thermometers.json"
MESSAGES = ROOT / "examples/thermometer-messages.json"


def call(*args, stdin=b"", env=None):
    environment = os.environ.copy()
    if env:
        environment.update(env)
    return subprocess.run(
        [sys.executable, "-m", "gnn_router", *args],
        input=stdin,
        check=False,
        capture_output=True,
        env=environment,
    )


def reader_environment(base):
    pythonpath = os.environ.get("PYTHONPATH")
    return {
        "GNN_ROUTER_READER": sys.executable,
        "PYTHONPATH": str(base)
        if not pythonpath
        else f"{base}{os.pathsep}{pythonpath}",
    }


def write_reader(directory, source):
    package = Path(directory) / "gnn"
    package.mkdir(parents=True, exist_ok=True)
    (package / "__init__.py").write_text("", encoding="utf-8")
    (package / "model_record.py").write_text(source, encoding="utf-8")
    return Path(directory)


class FakeDistribution:
    def __init__(
        self,
        name="fake-distribution",
        version="1.2.3",
        record=None,
        record_error=None,
    ):
        self.metadata = {"Name": name}
        self.version = version
        self._record = record
        self._record_error = record_error

    def read_text(self, filename):
        if filename != "RECORD":
            raise AssertionError(filename)
        if self._record_error is not None:
            raise self._record_error
        return self._record


class FakeEntryPoint:
    def __init__(self, name, value, dist, loaded=None, load_error=None):
        self.name = name
        self.value = value
        self.dist = dist
        self._loaded = loaded
        self._load_error = load_error

    def load(self):
        if self._load_error is not None:
            raise self._load_error
        return self._loaded


class CliContractTests(unittest.TestCase):
    def test_version_flag(self):
        proc = call("--version")
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(proc.stdout.decode(), f"gnn-router {__version__}\n")
        self.assertEqual(proc.stderr, b"")

    def test_describe_model_record_and_source_dispatch(self):
        record_path = MODELS / "beacon-v6.record.json"
        expected = json.loads(record_path.read_text(encoding="utf-8"))
        recorded = call("describe-model", str(record_path))
        self.assertEqual(recorded.returncode, 0, recorded.stderr)
        self.assertEqual(json.loads(recorded.stdout), expected)
        self.assertEqual(recorded.stderr, b"")

        with tempfile.TemporaryDirectory() as tmp:
            base = write_reader(
                tmp,
                "import sys\n"
                "from pathlib import Path\n"
                f"sys.stdout.write(Path({str(record_path)!r}).read_text())\n",
            )
            source = MODELS / "beacon.gnn.md"
            described = call(
                "describe-model",
                str(source),
                env=reader_environment(base),
            )
        self.assertEqual(described.returncode, 0, described.stderr)
        self.assertEqual(json.loads(described.stdout), expected)
        self.assertEqual(described.stderr, b"")

    def test_describe_model_refuses_noncompliant_and_unqualified_records(self):
        accepted = json.loads(
            (MODELS / "beacon-calver-accepted.record.json").read_text(
                encoding="utf-8"
            )
        )
        cases = (
            ("noncompliant", lambda record: record.update(compliant=False), "noncompliant"),
            (
                "unqualified commit",
                lambda record: record.update(
                    gnn={"version": "2026.12.12", "commit": "0" * 40}
                ),
                "commit",
            ),
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "record.json"
            for name, mutate, expected_error in cases:
                with self.subTest(case=name):
                    record = deepcopy(accepted)
                    mutate(record)
                    path.write_text(json.dumps(record), encoding="utf-8")
                    proc = call("describe-model", str(path))
                    self.assertEqual(proc.returncode, 2)
                    self.assertEqual(proc.stdout, b"")
                    self.assertIn(
                        expected_error, json.loads(proc.stderr)["error"]
                    )

    def test_unknown_participant_and_negative_validate_envelopes(self):
        messages = MESSAGES.read_bytes()
        unknown = call(
            "route",
            str(TOPOLOGY),
            "--participant",
            "absent",
            stdin=messages,
        )
        self.assertEqual(unknown.returncode, 2)
        self.assertEqual(unknown.stdout, b"")
        self.assertIn(
            "unknown destination participant absent",
            json.loads(unknown.stderr)["error"],
        )

        invalid = call(
            "validate-envelopes",
            str(TOPOLOGY),
            stdin=b'[{"id":"s"}]',
        )
        self.assertEqual(invalid.returncode, 2)
        self.assertEqual(invalid.stdout, b"")
        self.assertIn("run_id", json.loads(invalid.stderr)["error"])

    def test_upstream_reader_structured_errors_reach_cli_and_stay_bounded(self):
        cases = (
            (
                {
                    "schema": "gnn-model-record/v1",
                    "compliant": False,
                    "parse": {
                        "success": False,
                        "errors": ["parse-gate-marker " + "x" * 2000],
                    },
                    "typecheck": {
                        "valid": False,
                        "errors": ["typecheck-gate-marker " + "x" * 2000],
                    },
                    "compliance": {
                        "valid": False,
                        "errors": ["compliance-gate-marker " + "x" * 2000],
                    },
                },
                (
                    "parse-gate-marker",
                    "typecheck-gate-marker",
                    "compliance-gate-marker",
                ),
            ),
            (
                {
                    "status": "error",
                    "error": {
                        "type": "FileNotFoundError",
                        "message": "structured-error-marker " + "x" * 2000,
                    },
                },
                ("FileNotFoundError", "structured-error-marker"),
            ),
        )
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "model.gnn.md"
            source.write_text("fixture", encoding="utf-8")
            for payload, markers in cases:
                with self.subTest(markers=markers):
                    base = write_reader(
                        Path(tmp) / f"reader-{len(markers)}",
                        "import sys\n"
                        f"sys.stdout.write({json.dumps(payload)!r})\n"
                        "sys.exit(1)\n",
                    )
                    proc = call(
                        "describe-model",
                        str(source),
                        env=reader_environment(base),
                    )
                    self.assertEqual(proc.returncode, 2)
                    self.assertEqual(proc.stdout, b"")
                    error = json.loads(proc.stderr)["error"]
                    for marker in markers:
                        self.assertIn(marker, error)
                    self.assertLess(len(error), 1024)

    def test_upstream_reader_stderr_tail_is_bounded_and_reaches_cli(self):
        noise = "SECRET-PREFIX-" + "x" * 5000 + "\n"
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "model.gnn.md"
            source.write_text("fixture", encoding="utf-8")
            base = write_reader(
                Path(tmp) / "reader",
                "import sys\n"
                f"sys.stderr.write({noise!r} + 'distinct-stderr-marker\\n')\n"
                "sys.exit(1)\n",
            )
            proc = call(
                "describe-model",
                str(source),
                env=reader_environment(base),
            )
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(proc.stdout, b"")
        error = json.loads(proc.stderr)["error"]
        self.assertIn("distinct-stderr-marker", error)
        self.assertNotIn("SECRET-PREFIX-", error)
        self.assertLess(len(error), 1024)


class PluginLoadingTests(unittest.TestCase):
    def test_plugin_identity_records_digest_and_null_when_record_missing(self):
        def reducer(messages, config):
            return messages[0]["payload"]

        def transform(payload, config):
            return payload

        record = "fake_distribution-1.2.3.dist-info/RECORD\n"
        reducer_entry = FakeEntryPoint(
            "max",
            "fake_plugins.reducers:max",
            FakeDistribution("fake-distribution", "1.2.3", record=record),
            loaded=reducer,
        )
        transform_entry = FakeEntryPoint(
            "shift",
            "fake_plugins.transforms:shift",
            FakeDistribution(
                "fake-transform",
                "2.0.0",
                record_error=FileNotFoundError("RECORD"),
            ),
            loaded=transform,
        )

        def entry_points(*, group):
            return {
                "gnn_router.reducers": [reducer_entry],
                "gnn_router.transforms": [transform_entry],
            }[group]

        environment = {
            "GNN_ROUTER_REDUCERS": "max",
            "GNN_ROUTER_TRANSFORMS": "shift",
        }
        with (
            patch("importlib.metadata.entry_points", side_effect=entry_points),
            patch.dict(os.environ, environment, clear=True),
        ):
            reducers, reducer_ids = cli._plugins("reducers")
            transforms, transform_ids = cli._plugins("transforms")
        self.assertIs(reducers["max"], reducer)
        self.assertEqual(
            reducer_ids,
            {
                "max": {
                    "distribution": "fake-distribution",
                    "version": "1.2.3",
                    "entry_point": "fake_plugins.reducers:max",
                    "record_sha256": digest(record.encode()),
                }
            },
        )
        self.assertIs(transforms["shift"], transform)
        self.assertEqual(
            transform_ids,
            {
                "shift": {
                    "distribution": "fake-transform",
                    "version": "2.0.0",
                    "entry_point": "fake_plugins.transforms:shift",
                    "record_sha256": None,
                }
            },
        )

    def test_duplicate_plugin_is_rejected(self):
        duplicate = [
            FakeEntryPoint(
                "max",
                "fake_plugins.reducers:first",
                FakeDistribution(),
                loaded=lambda messages, config: messages,
            ),
            FakeEntryPoint(
                "max",
                "fake_plugins.reducers:second",
                FakeDistribution(),
                loaded=lambda messages, config: messages,
            ),
        ]
        with (
            patch("importlib.metadata.entry_points", return_value=duplicate),
            patch.dict(os.environ, {"GNN_ROUTER_REDUCERS": "max"}, clear=True),
        ):
            with self.assertRaisesRegex(RoutingError, "duplicate installed"):
                cli._plugins("reducers")

    def test_unavailable_plugin_error_names_missing_entries(self):
        present = FakeEntryPoint(
            "present",
            "fake_plugins.reducers:present",
            FakeDistribution(),
            loaded=lambda messages, config: messages,
        )
        with (
            patch("importlib.metadata.entry_points", return_value=[present]),
            patch.dict(
                os.environ,
                {"GNN_ROUTER_REDUCERS": "present, missing-one, missing-two"},
                clear=True,
            ),
        ):
            with self.assertRaises(RoutingError) as raised:
                cli._plugins("reducers")
        message = str(raised.exception)
        self.assertIn("GNN_ROUTER_REDUCERS lists unavailable plugins", message)
        self.assertIn("missing-one", message)
        self.assertIn("missing-two", message)

    def test_plugin_load_failure_is_routing_error_and_cli_refusal(self):
        failing = FakeEntryPoint(
            "broken",
            "fake_plugins.reducers:broken",
            FakeDistribution(),
            load_error=RuntimeError("cannot import extension"),
        )

        def entry_points(*, group):
            return [failing] if group == "gnn_router.reducers" else []

        with (
            patch("importlib.metadata.entry_points", side_effect=entry_points),
            patch.dict(os.environ, {"GNN_ROUTER_REDUCERS": "broken"}, clear=True),
        ):
            with self.assertRaisesRegex(RoutingError, "broken.*cannot import"):
                cli._plugins("reducers")
            stdout = io.StringIO()
            stderr = io.StringIO()
            with (
                contextlib.redirect_stdout(stdout),
                contextlib.redirect_stderr(stderr),
            ):
                status = cli.main(["validate", str(TOPOLOGY)])
        self.assertEqual(status, 2)
        self.assertEqual(stdout.getvalue(), "")
        error = json.loads(stderr.getvalue())["error"]
        self.assertIn("broken", error)
        self.assertIn("cannot import extension", error)


if __name__ == "__main__":
    unittest.main()
