"""Recompute the measurements cited in the router paper from the shipped fixtures."""

import json
from copy import deepcopy
from pathlib import Path

from gnn_router import RoutingError, Topology, route
from gnn_router.data import read_json

ROOT = Path(__file__).resolve().parents[1]


def refusal(build):
    try:
        build()
    except RoutingError as exc:
        return str(exc)
    raise AssertionError("expected this negative control to be rejected")


def main():
    spec = read_json(ROOT / "examples/thermometers.json")
    messages = read_json(ROOT / "examples/thermometer-messages.json")
    top = Topology(spec)
    (delivery,) = route(top, messages)
    mismatched = deepcopy(spec)
    mismatched["routes"][1].pop("transform")
    ownership = read_json(ROOT / "examples/cir/ownership-topology.json")
    bound = Topology(ownership)
    ownership["participants"][0]["ports"]["action"]["cir_slot"]["node_id"] = "v:u_b"
    bayes = deepcopy(spec)
    bayes["participants"][2]["ports"]["belief"]["reducer"] = {
        "kind": "bayes",
        "prior": [0.5, 0.5],
        "independent": True,
    }
    joint = Topology(bayes)
    repeated = [{**m, "evidence_ids": ["same"]} for m in messages]
    result = {
        "schema": "gnn-router-paper-evidence/v1",
        "inputs": [
            {
                "source": m["source"],
                "labels": top.ports[m["source"]]["labels"],
                "probabilities": m["payload"],
            }
            for m in messages
        ],
        "target_labels": top.ports[delivery["target"]]["labels"],
        "weights": top.ports[delivery["target"]]["reducer"]["weights"],
        "mixture": delivery["payload"],
        "delivery": delivery["id"],
        "parents": delivery["parents"],
        "same_id_after_reversing_input": route(top, messages[::-1])[0]["id"]
        == delivery["id"],
        "schedule": top.schedule(),
        "bayes": route(joint, messages)[0]["payload"],
        "ownership": bound.ownership,
        "refusals": {
            "removed_relabel": refusal(lambda: Topology(mismatched)),
            "swapped_action_owner": refusal(lambda: Topology(ownership)),
            "reused_bayesian_evidence": refusal(lambda: route(joint, repeated)),
        },
    }
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
