from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from quanta_research.backtest_worker import run
from quanta_research.experiment import Experiment
from quanta_research.market_catalog import DatasetCatalog
from quanta_research.market_normalize import normalize_history
from quanta_research.result_summary import decision_page, summary

from test_market_quality import INSTRUMENT, candle


class DecisionSummaryTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        records = [
            dict(candle(n * 60000), open=price, high=price, low=price, close=price)
            for n, price in enumerate(("1", "10", "1", "1"))
        ]
        dataset_id = DatasetCatalog(self.root).publish(normalize_history(INSTRUMENT, 60000, records), {})
        definition = {
            "schema": 1, "id": "inspect", "timeframe": "1m", "entry": "yes", "exit": "yes",
            "allocation": {"quantity_atoms": 200000000}, "nodes": [
                {"id": "price", "op": "close", "version": 1},
                {"id": "yes", "op": "ge", "version": 1, "left": "price", "right": "price"},
            ],
        }
        self.key = run(self.root, self.root, Experiment(dataset_id, "10", strategy="structured", definition=definition))

    def test_verified_projection_joins_signal_to_actual_outcome(self):
        page = decision_page(self.root, self.key, 0, "all")
        self.assertEqual([row["outcome"] for row in page["rows"]], ["rejected", "filled", "filled", "cancelled"])
        rejected = page["rows"][0]
        self.assertEqual(rejected["action"], "buy")
        self.assertEqual(rejected["reason"], "strategy_signal")
        self.assertEqual(rejected["settlement_reason"], "insufficient_balance_or_size")
        self.assertEqual(rejected["resolved_ms"], 60000)
        self.assertEqual(page["rows"][-1]["settlement_reason"], "end_of_data")

    def test_filter_and_page_validation(self):
        page = decision_page(self.root, self.key, 1, "filled")
        self.assertEqual(page["total"], 2)
        self.assertEqual([row["action"] for row in page["rows"]], ["sell"])
        self.assertEqual(decision_page(self.root, self.key, 0, "no_order")["rows"], [])
        for offset, kind in ((-1, "filled"), (0, "unsupported")):
            with self.assertRaises(ValueError):
                decision_page(self.root, self.key, offset, kind)

    def test_diagnostics_count_actual_outcomes_and_reason_filter_keeps_order_links(self):
        diagnostics = summary(self.root, self.key)["signalDiagnostics"]
        self.assertEqual(diagnostics["actions"], {"buy": 3, "sell": 1})
        self.assertEqual(diagnostics["outcomes"], {"rejected": 1, "filled": 2, "cancelled": 1})
        self.assertEqual(diagnostics["reasons"]["rejected"], [{"reason": "insufficient_balance_or_size", "count": 1}])
        page = decision_page(self.root, self.key, 0, "cancelled", reason="end_of_data")
        self.assertEqual(page["total"], 1)
        self.assertEqual(page["rows"][0]["order_id"], 4)
        self.assertEqual(decision_page(self.root, self.key, 0, "rejected", reason="end_of_data")["total"], 0)
        with self.assertRaises(ValueError):
            decision_page(self.root, self.key, 0, "all", reason="not a code")
