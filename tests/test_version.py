"""Release metadata consistency checks."""

import json
import re
import tomllib
import unittest
from pathlib import Path

from gnn_router import __version__

ROOT = Path(__file__).resolve().parents[1]


class VersionConsistencyTests(unittest.TestCase):
    def test_release_version_metadata_agrees(self):
        pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        project = pyproject["project"]
        citation = (ROOT / "CITATION.cff").read_text(encoding="utf-8")
        citation_version = re.search(
            r"""^version:\s*["']?([^"'\s]+)""",
            citation,
            flags=re.MULTILINE,
        )
        self.assertIsNotNone(citation_version)
        calendar = json.loads(
            (ROOT / ".github/calendar-release.json").read_text(encoding="utf-8")
        )
        tag = calendar["tag"]
        self.assertTrue(tag.startswith("v"))
        lock = tomllib.loads((ROOT / "uv.lock").read_text(encoding="utf-8"))
        locked = [
            package["version"]
            for package in lock["package"]
            if package.get("name") == project["name"]
        ]
        self.assertEqual(len(locked), 1)
        tag_version = ".".join(str(int(p)) for p in tag.removeprefix("v").split("."))
        self.assertEqual(
            {
                __version__,
                project["version"],
                citation_version.group(1),
                tag_version,
                locked[0],
            },
            {__version__},
        )


if __name__ == "__main__":
    unittest.main()
