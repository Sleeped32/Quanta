"""Offline conformance checks for a historical provider."""
import json
import unittest
from dataclasses import replace
from pathlib import Path

from quanta_research.market_provider import Capabilities, HistoryRequest, read_history

FIXTURES = Path(__file__).resolve().parents[2] / "packages/contracts/fixtures/market-data-v1.json"
CASES = {case["name"]: case["record"] for case in json.loads(FIXTURES.read_text())}
INSTRUMENT = CASES["spot instrument"]
BAR = CASES["completed candle with matching instrument"]
REQUEST = HistoryRequest(BAR["venue"], BAR["instrumentId"], BAR["timeframeMs"],
                         BAR["openTimeMs"], BAR["closeTimeMs"], BAR["availableTimeMs"])


class FixtureProvider:
    capabilities = Capabilities(BAR["provider"], (60000,), 2)

    def __init__(self):
        self.metadata = INSTRUMENT.copy()
        self.rows = [BAR.copy()]
        self.calls = []

    def instrument(self, venue, instrument_id):
        self.calls.append("instrument")
        return self.metadata

    def candles(self, request):
        self.calls.append("candles")
        return iter(self.rows)


class HistoricalProviderTests(unittest.TestCase):
    def test_reads_v1_and_detaches_results(self):
        provider = FixtureProvider()
        result = read_history(provider, REQUEST)
        provider.rows[0]["open"] = "1"
        self.assertEqual(result.candles, (BAR,))
        self.assertEqual(result.instrument, INSTRUMENT)
        self.assertEqual(provider.calls, ["instrument", "candles"])

    def test_empty_range_result(self):
        provider = FixtureProvider()
        provider.rows = []
        self.assertEqual(read_history(provider, REQUEST).candles, ())

    def test_rejects_requests_before_adapter_io(self):
        for change in ({"timeframe_ms": 1}, {"start_ms": True}, {"end_ms": REQUEST.start_ms},
                       {"venue": "../x"}, {"as_of_ms": -1}, {"end_ms": REQUEST.end_ms + 120000}):
            with self.subTest(change=change):
                provider = FixtureProvider()
                with self.assertRaises(ValueError):
                    read_history(provider, replace(REQUEST, **change))
                self.assertEqual(provider.calls, [])

    def test_metadata_must_resolve_requested_instrument(self):
        for metadata in (None, BAR, dict(INSTRUMENT, venue="other")):
            provider = FixtureProvider()
            provider.metadata = metadata
            with self.assertRaises(ValueError):
                read_history(provider, REQUEST)
            self.assertEqual(provider.calls, ["instrument"])

    def test_rejects_invalid_or_unavailable_rows(self):
        for change in ({"provider": "other"}, {"venue": "other"}, {"instrumentId": "other"},
                       {"volume": 1}, {"complete": False, "availableTimeMs": None},
                       {"availableTimeMs": REQUEST.end_ms + 1},
                       {"timeframeMs": 1, "closeTimeMs": REQUEST.start_ms + 1},
                       {"openTimeMs": REQUEST.end_ms, "closeTimeMs": REQUEST.end_ms + 60000,
                        "availableTimeMs": REQUEST.end_ms + 60000}):
            with self.subTest(change=change):
                provider = FixtureProvider()
                provider.rows = [BAR, dict(BAR, **change)]
                with self.assertRaises(ValueError):
                    read_history(provider, REQUEST)

    def test_bounds_stream_even_if_adapter_ignores_limit(self):
        provider = FixtureProvider()
        provider.rows *= 3
        with self.assertRaisesRegex(ValueError, "limit"):
            read_history(provider, REQUEST)

    def test_invalid_capabilities(self):
        for args in (("", (60000,), 1), ("p", (), 1), ("p", (True,), 1), ("p", (60000,), 0)):
            with self.assertRaises(ValueError):
                Capabilities(*args)
