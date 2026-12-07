"""Check the Python validator against the shared market-data fixtures."""

import json
from pathlib import Path
import unittest

from quanta_research.market_data import parse_market_record, validate_candle_for_instrument


class MarketDataContractTests(unittest.TestCase):
    def test_shared_market_data_examples(self) -> None:
        fixtures = (
            Path(__file__).resolve().parents[2] / "packages/contracts/fixtures/market-data-v1.json"
        )
        for case in json.loads(fixtures.read_text(encoding="utf-8")):
            with self.subTest(case=case["name"]):
                record = case["record"]
                if "instrument" in case:
                    candle = parse_market_record(record)
                    instrument = parse_market_record(case["instrument"])
                    assert candle["kind"] == "candle" and instrument["kind"] == "instrument"
                    if not case["valid"]:
                        with self.assertRaises(ValueError):
                            validate_candle_for_instrument(candle, instrument)
                        continue
                    validate_candle_for_instrument(candle, instrument)
                if case["valid"]:
                    expected = case.get("canonical", record)
                    parsed = parse_market_record(record)
                    canonical = json.dumps(parsed, sort_keys=True)
                    self.assertEqual(canonical, json.dumps(expected, sort_keys=True))
                    self.assertEqual(parse_market_record(json.loads(canonical)), parsed)
                else:
                    with self.assertRaises(ValueError):
                        parse_market_record(record)
