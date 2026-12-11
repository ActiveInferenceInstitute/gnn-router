import json
import subprocess
import sys
import unittest
from pathlib import Path

from gnn_router import RoutingError, Topology
from gnn_router.data import read_json

ROOT = Path(__file__).resolve().parents[1]


class ScheduleContract(unittest.TestCase):
    def test_longest_zero_delay_path_parallel_edges_and_feedback(self):
        nodes = [
            {
                "id": n,
                "ports": {
                    "x": {"schema": "number", "direction": "out"},
                    "y": {"schema": "number", "direction": "in"},
                },
            }
            for n in ("a", "b", "c", "isolated")
        ]

        def edge(a, b, lag=0):
            return {"from": f"{a}.x", "to": f"{b}.y", "delay": lag}

        edges = [
            edge("a", "c"),
            edge("a", "b"),
            edge("a", "b"),
            edge("b", "c"),
            edge("c", "b", 1),
        ]
        spec = {
            "schema": "gnn-topology/v1",
            "participants": nodes,
            "routes": edges,
            "max_ticks": 5,
        }
        for routes, participants in ((edges, nodes), (edges[::-1], nodes[::-1])):
            top = Topology({**spec, "participants": participants, "routes": routes})
            receipt = top.schedule()
            self.assertEqual(receipt["ranks"], {"a": 0, "b": 1, "c": 2, "isolated": 0})
            self.assertEqual(receipt["topology_digest"], top.hash)
            receipt["ranks"].clear()
            self.assertEqual(top.schedule()["ranks"]["c"], 2)
        with self.assertRaisesRegex(RoutingError, "positive tick"):
            Topology({**spec, "routes": edges + [edge("c", "a")]})

    def test_cli_schedule_and_validation_agree_without_changing_delivery_ids(self):
        source = ROOT / "examples/thermometers.json"

        def call(*args, stdin=None):
            return json.loads(
                subprocess.check_output(
                    [sys.executable, "-m", "gnn_router", *args], input=stdin
                )
            )

        plan = call("explain", source, "--schedule")
        self.assertEqual(call("validate", source)["schedule"], plan)
        self.assertEqual(plan["schema"], "gnn-route-schedule/v1")
        self.assertEqual(plan["ranks"], {"indoor": 0, "outdoor": 0, "station": 1})
        self.assertEqual(
            plan["topology_digest"],
            "sha256:aff3f8b65bd85f98e45b55b3c7e3774c0abdacad14316f1ca305bccd3498c83e",
        )
        (result,) = call(
            "route",
            source,
            stdin=(ROOT / "examples/thermometer-messages.json").read_bytes(),
        )
        self.assertEqual(
            result["id"],
            "sha256:83a0f1ab8ee29c029bff39afb400fc657b5c5f2005ae0a9d732dd171f1deb91c",
        )

    def test_measured_results_match_retained_evidence(self):
        actual = json.loads(
            subprocess.check_output([sys.executable, ROOT / "scripts/measure.py"])
        )
        self.assertEqual(actual, read_json(ROOT / "docs/manuscript/evidence.json"))
