"""Profile equality on the same asymmetric input and refusal at other revisions."""

import json
import unittest
from pathlib import Path

from gnn_router.data import RoutingError, check_reader, read_model


class ReaderAgreement(unittest.TestCase):
    def test_reader(self):
        d = Path(__file__).resolve().parents[1] / "examples/reader-profiles"
        previous = json.loads((d / "beacon-calver-accepted.record.json").read_bytes())
        for suffix, revision in (
            ("dec15", "65363ceda82a1ee5e048e307bef96078de625829"),
            ("sensing", "7a50479c0f899f95022b224432092f01a789c354"),
            ("matrix", "736e74491ccecaa41101e4b117582be36122f09c"),
        ):
            with self.subTest(revision=revision):
                actual = read_model(
                    d / "beacon.gnn.md", d / f"beacon-calver-{suffix}.record.json", None
                )
                self.assertEqual(actual["gnn"]["commit"], revision)
                self.assertEqual(actual, previous | {"gnn": actual["gnn"]})
                for bogus in [None, "a" * 40]:
                    with self.assertRaises(RoutingError):
                        check_reader(dict(actual["gnn"], commit=bogus))
                with self.assertRaises(RoutingError):
                    check_reader(dict(actual["gnn"], version="2026.12.13"))
