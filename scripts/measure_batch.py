"""Compare actual CLI processes for one broadcast to eight typed participants."""

import hashlib
import json
import os
import platform
import statistics
import subprocess
import tempfile
import time
from pathlib import Path


def run_cli(binary, command, topology, request, *options):
    return json.loads(
        subprocess.check_output(
            [binary, command, topology, *options],
            input=json.dumps(request),
            text=True,
            timeout=30,
        )
    )


def measure(destinations=8, repeats=3):
    binary = os.environ.get("GNN_ROUTER_BIN", "gnn-router")
    nodes = [f"sensor_{i}" for i in range(destinations)]
    participants = [
        {"id": "source", "ports": {"v": {"direction": "out", "schema": "number"}}}
    ]
    participants.extend(
        {"id": n, "ports": {"v": {"direction": "in", "schema": "number"}}}
        for n in nodes
    )
    routes = [{"from": "source.v", "to": n + ".v"} for n in nodes]
    message = {
        "id": "fixture",
        "run_id": "fanout",
        "source": "source.v",
        "tick": 0,
        "payload": 3.5,
    }
    frontiers = [{"participant": n, "tick": 0, "messages": [message]} for n in nodes]
    timings = {"single": [], "batch": []}
    with tempfile.TemporaryDirectory() as tmp:
        topology = Path(tmp) / "topology.json"
        topology.write_text(
            json.dumps(
                {
                    "schema": "gnn-topology/v1",
                    "participants": participants,
                    "routes": routes,
                }
            )
        )
        contract = run_cli(binary, "validate", topology, None)
        request = {
            "schema": "gnn-route-batch/v1",
            "runtime": contract["runtime"],
            "topology_digest": contract["topology_digest"],
            "frontiers": frontiers,
        }
        for trial in range(repeats):
            results = {}
            for mode in ("single", "batch") if trial % 2 == 0 else ("batch", "single"):
                started = time.perf_counter_ns()
                if mode == "single":
                    results[mode] = [
                        run_cli(
                            binary,
                            "route",
                            topology,
                            [message],
                            "--participant",
                            n,
                            "--tick",
                            "0",
                        )
                        for n in nodes
                    ]
                else:
                    receipt = run_cli(binary, "route-batch", topology, request)
                    results[mode] = [r["deliveries"] for r in receipt["frontiers"]]
                timings[mode].append((time.perf_counter_ns() - started) / 1e6)
            if results["single"] != results["batch"]:
                raise ValueError("different deliveries invalidated comparison")
    ids = [r[0]["id"] for r in results["batch"]]
    return {
        "python": platform.python_version(),
        "system": platform.system(),
        "router_version": contract["runtime"]["version"],
        "topology_digest": contract["topology_digest"],
        "destinations": destinations,
        "repeats": repeats,
        "cli_processes_per_trial": {"single": destinations, "batch": 1},
        "median_elapsed_ms": {
            k: round(statistics.median(v), 3) for k, v in timings.items()
        },
        "identical_deliveries_sha256": hashlib.sha256(
            json.dumps(ids, separators=(",", ":")).encode()
        ).hexdigest(),
    }


if __name__ == "__main__":
    print(json.dumps(measure(), sort_keys=True, indent=2))
