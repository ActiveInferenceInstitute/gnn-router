import json
import subprocess
import sys
import unittest
from copy import deepcopy
from pathlib import Path

from gnn_router import RoutingError
from gnn_router.data import (
    CALVER_CANDIDATE_VERSION,
    CALVER_DEC15_REWRITTEN_COMMIT,
    CALVER_MATRIX_REWRITTEN_COMMIT,
    CALVER_SENSING_REWRITTEN_COMMIT,
    READER_COMMIT,
    READER_FORMER_COMMIT,
    check_reader,
)

ROOT = Path(__file__).resolve().parents[1]


class BatchTests(unittest.TestCase):
    def call(self, cmd, payload=None, *args, error=False):
        proc = subprocess.run(
            [
                sys.executable,
                "-m",
                "gnn_router",
                cmd,
                ROOT / "examples/thermometers.json",
                *args,
            ],
            input=json.dumps(payload),
            check=False,
            capture_output=True,
            text=True,
        )
        if error:
            self.assertEqual(proc.returncode, 2)
            self.assertFalse(proc.stdout)
            return json.loads(proc.stderr)["error"]
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return json.loads(proc.stdout)

    def setUp(self):
        receipt = self.call("validate")
        self.messages = json.loads(
            (ROOT / "examples/thermometer-messages.json").read_text()
        )
        self.tick = self.messages[0]["tick"]
        self.row = {
            "participant": "station",
            "tick": self.tick,
            "messages": self.messages,
        }
        self.request = {
            "schema": "gnn-route-batch/v1",
            "runtime": receipt["runtime"],
            "topology_digest": receipt["topology_digest"],
            "frontiers": [self.row],
        }

    def test_many_destinations_identical_to_filtered_routes(self):
        self.request["frontiers"].append({**self.row, "tick": self.tick + 1})
        receipt = self.call("route-batch", self.request)
        self.assertEqual(receipt["schema"], "gnn-route-batch-result/v1")
        for key in ("topology_digest", "runtime"):
            self.assertEqual(receipt[key], self.request[key])
        for row in receipt["frontiers"]:
            self.assertEqual(
                row["deliveries"],
                self.call(
                    "route",
                    self.messages,
                    "--participant",
                    row["participant"],
                    "--tick",
                    str(row["tick"]),
                ),
            )
        self.assertEqual(
            receipt["frontiers"][0]["deliveries"][0]["id"],
            "sha256:83a0f1ab8ee29c029bff39afb400fc657b5c5f2005ae0a9d732dd171f1deb91c",
        )
        self.assertEqual(receipt["frontiers"][1]["deliveries"], [])

    def test_partial_batches_never_escape_and_bind_runtime(self):
        conflicting = deepcopy(self.row)
        conflicting["tick"] += 1
        conflicting["messages"][0]["evidence_ids"] = ["different-reading"]
        for updates in (
            {"frontiers": [self.row, conflicting]},
            {"runtime": {}},
            {"topology_digest": "stale"},
            {"frontiers": [self.row, self.row]},
            {"frontiers": [self.row, {**self.row, "participant": "absent"}]},
            {"frontiers": [self.row, {**self.row, "tick": False}]},
        ):
            with self.subTest(updates=updates):
                self.assertTrue(
                    self.call(
                        "route-batch", {**deepcopy(self.request), **updates}, error=True
                    )
                )

    def test_reader_allowlist_is_exact(self):
        for commit in (None, READER_COMMIT, READER_FORMER_COMMIT):
            check_reader({"version": "6.0.0", "commit": commit})
        for commit in (
            CALVER_DEC15_REWRITTEN_COMMIT,
            CALVER_SENSING_REWRITTEN_COMMIT,
            CALVER_MATRIX_REWRITTEN_COMMIT,
        ):
            check_reader({"version": CALVER_CANDIDATE_VERSION, "commit": commit})
            for version in ("6.0.0", "2099.1.1"):
                with (
                    self.subTest(version=version, commit=commit),
                    self.assertRaises(RoutingError),
                ):
                    check_reader({"version": version, "commit": commit})
        for version, commit in (
            ("6.0.0", "wrong"),
            ("2099.1.1", None),
            ("2099.1.1", READER_COMMIT),
        ):
            with (
                self.subTest(version=version, commit=commit),
                self.assertRaises(RoutingError),
            ):
                check_reader({"version": version, "commit": commit})
