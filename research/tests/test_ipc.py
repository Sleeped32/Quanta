"""Run the common IPC examples against the Python contract."""

import json
from pathlib import Path
import unittest

from quanta_research.ipc import parse_message


class IpcContractTests(unittest.TestCase):
    def test_shared_examples(self) -> None:
        fixtures = (
            Path(__file__).resolve().parents[2] / "packages/contracts/fixtures/ipc-v1.json"
        )
        for case in json.loads(fixtures.read_text(encoding="utf-8")):
            with self.subTest(case=case["name"]):
                if case["valid"]:
                    actual = parse_message(case["message"])
                    expected = case.get("canonical", case["message"])
                    self.assertEqual(json.dumps(actual, sort_keys=True), json.dumps(expected, sort_keys=True))
                else:
                    with self.assertRaises(ValueError):
                        parse_message(case["message"])
