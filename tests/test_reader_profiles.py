import json
import tempfile
import unittest
from pathlib import Path

from gnn_router import RoutingError, Topology, read_model
from gnn_router.data import (
    CALVER_CANDIDATE_COMMIT,
    CALVER_CANDIDATE_VERSION,
    READER_COMMIT,
    canonical,
    digest,
)

MODELS = Path(__file__).resolve().parents[1] / "examples/reader-profiles"
SOURCE = MODELS / "beacon.gnn.md"
CANDIDATE = MODELS / "beacon-calver-candidate.record.json"
HISTORICAL = MODELS / "beacon-v6.record.json"


class ReaderProfiles(unittest.TestCase):
    def test_two_real_profiles_preserve_scientific_content_and_distinguish_topologies(
        self,
    ):
        old = read_model(SOURCE, HISTORICAL)
        new = read_model(SOURCE, CANDIDATE)
        self.assertEqual(old["gnn"], {"version": "6.0.0", "commit": READER_COMMIT})
        self.assertEqual(
            new["gnn"],
            {"version": CALVER_CANDIDATE_VERSION, "commit": CALVER_CANDIDATE_COMMIT},
        )
        self.assertEqual(new["source"]["sha256"], digest(SOURCE.read_bytes()))
        self.assertEqual(new["extraction_errors"], [])
        self.assertEqual(new["extraction"]["A_matrix"], [[0.8, 0.2], [0.2, 0.8]])
        self.assertEqual(new["extraction"]["D_vector"], [0.5, 0.5])

        def topology(name, record):
            participant = {
                "id": "beacon",
                "model": {
                    "source": SOURCE.name,
                    "record": name,
                    "record_sha256": digest(canonical(record)),
                },
                "ports": {
                    "posterior": {
                        "schema": "array",
                        "direction": "out",
                        "variable": "s",
                        "shape": [2],
                    }
                },
            }
            return Topology(
                {
                    "schema": "gnn-topology/v1",
                    "participants": [participant],
                    "routes": [],
                },
                MODELS,
            )

        self.assertNotEqual(
            topology(CANDIDATE.name, new).hash, topology(HISTORICAL.name, old).hash
        )
        for record in (old, new):
            self.assertEqual(
                record.pop("gnn")["version"], record["extraction"].pop("gnn_version")
            )
        self.assertEqual(new, old)

    def test_new_profile_rejects_missing_wrong_and_legacy_reader_revisions(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "record.json"
            record = json.loads(CANDIDATE.read_text())
            for identity in (
                {"version": CALVER_CANDIDATE_VERSION},
                {"version": CALVER_CANDIDATE_VERSION, "commit": None},
                {"version": CALVER_CANDIDATE_VERSION, "commit": READER_COMMIT},
                {"version": CALVER_CANDIDATE_VERSION, "commit": "a" * 40},
                {"version": "6.0.0", "commit": CALVER_CANDIDATE_COMMIT},
            ):
                with (
                    self.subTest(identity=identity),
                    self.assertRaisesRegex(RoutingError, "commit"),
                ):
                    path.write_text(json.dumps({**record, "gnn": identity}))
                    read_model(SOURCE, path)
