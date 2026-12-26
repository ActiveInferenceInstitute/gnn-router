import json
import tempfile
import unittest
from pathlib import Path

from gnn_router import RoutingError, Topology, read_model
from gnn_router.data import (
    CALVER_ACCEPTED_COMMIT,
    CALVER_CANDIDATE_COMMIT,
    CALVER_CANDIDATE_REWRITTEN_COMMIT,
    CALVER_CANDIDATE_VERSION,
    CALVER_DEC15_COMMIT,
    CALVER_DEC15_REWRITTEN_COMMIT,
    CALVER_MATRIX_COMMIT,
    CALVER_MATRIX_REWRITTEN_COMMIT,
    CALVER_REWRITTEN_COMMIT,
    CALVER_SENSING_COMMIT,
    CALVER_SENSING_REWRITTEN_COMMIT,
    QUALIFIED_READERS,
    READER_COMMIT,
    READER_FORMER_COMMIT,
    canonical,
    check_reader,
    digest,
)

MODELS = Path(__file__).resolve().parents[1] / "examples/reader-profiles"
SOURCE = MODELS / "beacon.gnn.md"
CANDIDATE = MODELS / "beacon-calver-candidate.record.json"
HISTORICAL = MODELS / "beacon-v6.record.json"
ACCEPTED = MODELS / "beacon-calver-accepted.record.json"


class ReaderProfiles(unittest.TestCase):
    def test_qualified_profiles_preserve_scientific_content_and_distinguish_topologies(
        self,
    ):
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

        profiles = (
            (HISTORICAL, "6.0.0", READER_FORMER_COMMIT),
            (CANDIDATE, CALVER_CANDIDATE_VERSION, CALVER_CANDIDATE_COMMIT),
            (ACCEPTED, CALVER_CANDIDATE_VERSION, CALVER_ACCEPTED_COMMIT),
        )
        source_sha256 = digest(SOURCE.read_bytes())
        records, topology_hashes = [], set()
        for path, version, commit in profiles:
            with self.subTest(commit=commit):
                record = read_model(SOURCE, path)
                self.assertEqual(record["gnn"], {"version": version, "commit": commit})
                self.assertEqual(record["source"]["sha256"], source_sha256)
                self.assertEqual(record["extraction_errors"], [])
                self.assertEqual(
                    record["extraction"]["A_matrix"], [[0.8, 0.2], [0.2, 0.8]]
                )
                self.assertEqual(record["extraction"]["D_vector"], [0.5, 0.5])
                topology_hashes.add(topology(path.name, record).hash)
                self.assertEqual(
                    record.pop("gnn")["version"],
                    record["extraction"].pop("gnn_version"),
                )
                records.append(record)
        self.assertEqual(len(topology_hashes), len(profiles))
        self.assertEqual(records[0], records[1])
        self.assertEqual(records[0], records[2])

    def test_new_profile_rejects_missing_wrong_and_legacy_reader_revisions(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "record.json"
            record = json.loads(ACCEPTED.read_text())
            for identity in (
                {"version": CALVER_CANDIDATE_VERSION},
                {"version": CALVER_CANDIDATE_VERSION, "commit": None},
                {"version": CALVER_CANDIDATE_VERSION, "commit": READER_COMMIT},
                {"version": CALVER_CANDIDATE_VERSION, "commit": "a" * 40},
                {
                    "version": CALVER_CANDIDATE_VERSION,
                    "commit": CALVER_ACCEPTED_COMMIT[:12],
                },
                {
                    "version": CALVER_CANDIDATE_VERSION,
                    "commit": "4a766e7ddb33f5d5b9ec06cddece9bb34f05df84",
                },
                {"version": "6.0.0", "commit": CALVER_CANDIDATE_COMMIT},
                {"version": "6.0.0", "commit": CALVER_ACCEPTED_COMMIT},
            ):
                with (
                    self.subTest(identity=identity),
                    self.assertRaisesRegex(RoutingError, "commit"),
                ):
                    path.write_text(json.dumps({**record, "gnn": identity}))
                    read_model(SOURCE, path)

    def test_rewritten_calver_commits_and_exact_allowlist(self):
        self.assertEqual(
            QUALIFIED_READERS,
            {
                "6.0.0": frozenset((None, READER_COMMIT, READER_FORMER_COMMIT)),
                CALVER_CANDIDATE_VERSION: frozenset(
                    (
                        CALVER_CANDIDATE_COMMIT,
                        CALVER_CANDIDATE_REWRITTEN_COMMIT,
                        CALVER_ACCEPTED_COMMIT,
                        CALVER_REWRITTEN_COMMIT,
                        CALVER_DEC15_COMMIT,
                        CALVER_DEC15_REWRITTEN_COMMIT,
                        CALVER_SENSING_COMMIT,
                        CALVER_SENSING_REWRITTEN_COMMIT,
                        CALVER_MATRIX_COMMIT,
                        CALVER_MATRIX_REWRITTEN_COMMIT,
                    )
                ),
            },
        )
        for commit in (
            CALVER_CANDIDATE_COMMIT,
            CALVER_CANDIDATE_REWRITTEN_COMMIT,
            CALVER_ACCEPTED_COMMIT,
            CALVER_REWRITTEN_COMMIT,
            CALVER_DEC15_COMMIT,
            CALVER_DEC15_REWRITTEN_COMMIT,
            CALVER_SENSING_COMMIT,
            CALVER_SENSING_REWRITTEN_COMMIT,
            CALVER_MATRIX_COMMIT,
            CALVER_MATRIX_REWRITTEN_COMMIT,
        ):
            with self.subTest(commit=commit):
                check_reader({"version": CALVER_CANDIDATE_VERSION, "commit": commit})
        for version, commit in (
            (CALVER_CANDIDATE_VERSION, None),
            (CALVER_CANDIDATE_VERSION, CALVER_CANDIDATE_REWRITTEN_COMMIT[:12]),
            (CALVER_CANDIDATE_VERSION, READER_COMMIT),
            (CALVER_CANDIDATE_VERSION, "a" * 40),
            ("6.0.0", CALVER_CANDIDATE_REWRITTEN_COMMIT),
            ("6.0.0", CALVER_REWRITTEN_COMMIT),
            ("6.0.0", CALVER_DEC15_REWRITTEN_COMMIT),
            ("6.0.0", CALVER_SENSING_REWRITTEN_COMMIT),
            ("6.0.0", CALVER_MATRIX_REWRITTEN_COMMIT),
        ):
            with (
                self.subTest(version=version, commit=commit),
                self.assertRaisesRegex(RoutingError, "commit"),
            ):
                check_reader({"version": version, "commit": commit})
        for commit in (
            CALVER_DEC15_REWRITTEN_COMMIT,
            CALVER_SENSING_REWRITTEN_COMMIT,
            CALVER_MATRIX_REWRITTEN_COMMIT,
        ):
            with (
                self.subTest(wrong_version=commit),
                self.assertRaisesRegex(RoutingError, "qualified"),
            ):
                check_reader({"version": "2026.12.13", "commit": commit})
        record = json.loads(ACCEPTED.read_text())
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "record.json"
            for commit in (
                CALVER_CANDIDATE_REWRITTEN_COMMIT,
                CALVER_REWRITTEN_COMMIT,
                CALVER_DEC15_REWRITTEN_COMMIT,
                CALVER_SENSING_REWRITTEN_COMMIT,
                CALVER_MATRIX_REWRITTEN_COMMIT,
            ):
                with self.subTest(rewritten=commit):
                    path.write_text(
                        json.dumps(
                            {
                                **record,
                                "gnn": {
                                    "version": CALVER_CANDIDATE_VERSION,
                                    "commit": commit,
                                },
                            }
                        )
                    )
                    self.assertEqual(
                        read_model(SOURCE, path)["gnn"]["commit"], commit
                    )

    def test_v6_retained_record_can_omit_commit(self):
        record = json.loads(HISTORICAL.read_text())
        record["gnn"] = {"version": "6.0.0"}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "record.json"
            path.write_text(json.dumps(record))
            self.assertEqual(read_model(SOURCE, path), record)
