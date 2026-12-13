"""Exact checks for partial identification at the two-sensor boundary."""

import json
import unittest
from fractions import Fraction as F
from pathlib import Path


class RoutingEvidence(unittest.TestCase):
    def test_possible_joint_readings(self):
        path = Path(__file__).resolve().parents[1] / "docs/manuscript/evidence.json"
        data = json.loads(path.read_text(), parse_float=F)
        sensors = [
            dict(zip(x["labels"], x["probabilities"], strict=True))
            for x in data["inputs"]
        ]
        bounds = {}
        independent = {}
        for state in ("cold", "warm"):
            a, b = [d[state] for d in sensors]
            independent[state] = a * b
            bounds[state] = max(0, a + b - 1), min(a, b)
            for j in bounds[state]:
                cells = (j, a - j, b - j, 1 - a - b + j)
                self.assertEqual(sum(cells), 1)
                self.assertGreaterEqual(min(cells), 0)
        candidates = [c / (c + w) for c in bounds["cold"] for w in bounds["warm"]]
        self.assertEqual((min(candidates), max(candidates)), (F(2, 3), 1))
        point = independent["cold"] / sum(independent.values())
        self.assertEqual(point, F(6, 7))
        self.assertAlmostEqual(float(point), float(data["bayes"][0]))
