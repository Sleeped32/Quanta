from dataclasses import replace
from decimal import Decimal
import json
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
import unittest

from quanta_research.backtest_worker import reopen_result, run
from quanta_research.experiment import Experiment, run_experiment
from quanta_research.market_catalog import DatasetCatalog
from quanta_research.market_normalize import normalize_history
from test_market_quality import INSTRUMENT, candle

GRAPH_FIXTURE = Path(__file__).resolve().parents[2] / "tests/reference/spot-strategy-v1.json"


def rows_for(prices):
    return [dict(candle(i * 60000), open=str(price), high=str(price + 1), low=str(price - 1), close=str(price))
            for i, price in enumerate(prices)]


class EngineEquivalenceTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.catalog = DatasetCatalog(Path(directory.name))

    def publish(self, prices):
        return self.catalog.publish(
            normalize_history(INSTRUMENT, 60000, rows_for(prices)), {"kind": "synthetic-equivalence"},
        )

    def equivalent(self, config):
        reference = run_experiment(self.catalog, config)
        candidate = run_experiment(self.catalog, replace(config, engine="fast"))
        self.assertEqual(reference["engine"], "spot-reference-v1")
        self.assertEqual(candidate["engine"], "spot-fast-v1")
        candidate["engine"] = reference["engine"]
        candidate["config"]["engine"] = reference["config"]["engine"]
        self.assertEqual(reference, candidate)
        return reference

    def test_builtin_graphs_match_with_capped_cash_and_fixed_sizing(self):
        random = Random(18)
        key = self.publish([100 + random.randrange(-25, 26) for _ in range(180)])
        spec = json.loads(GRAPH_FIXTURE.read_text())
        for allocation in ({"quantity_atoms": 100_000_000}, {"cash_bps": 9500, "cap_atoms": 200_000_000}):
            with self.subTest(allocation=allocation):
                result = self.equivalent(Experiment(
                    key, "500", strategy="structured", definition={**spec, "allocation": allocation},
                    fee_bps=17, slippage_bps=21,
                ))
                self.assertGreater(len(result["fills"]), 2)
                self.assertTrue(result["tradeStatistics"]["closed"])
                self.assertEqual(len(result["marks"]), 180)

    def test_protective_exit_precedence_fees_and_rounding_are_equivalent(self):
        key = self.publish((100, 100, 88, 121, 105, 99, 110))
        run = self.equivalent(Experiment(
            key, "99.12345678", strategy="buy-hold", stop_bps=100, target_bps=50, fee_bps=15, slippage_bps=9,
        ))
        self.assertEqual([fill["side"] for fill in run["fills"]], ["buy", "sell"])
        self.assertIn("stop_loss", [row["reason"] for row in run["decisions"]])
        self.assertGreater(Decimal(run["metrics"]["total_execution_cost"]), 0)

    def test_zero_equity_rejections_and_end_of_data_cancellation(self):
        key = self.publish((100, 101, 102))
        rejected = self.equivalent(Experiment(key, "0", strategy="buy-hold"))
        self.assertEqual(rejected["orders"][0]["reason"], "insufficient_balance_or_size")
        self.assertIsNone(rejected["metrics"]["net_return"])
        close_only = self.equivalent(Experiment(self.publish((100,)), "250", strategy="buy-hold"))
        self.assertEqual(close_only["orders"][0]["reason"], "end_of_data")
        self.assertEqual(close_only["fills"], [])

    def test_future_suffix_change_leaves_earlier_outputs_intact(self):
        start = tuple(100 + n % 9 for n in range(30))
        baseline = self.equivalent(Experiment(self.publish((*start, 108, 109, 110, 111)), "1000", period=6))
        changed = self.equivalent(Experiment(self.publish((*start, 300, 140, 170, 140)), "1000", period=6))
        boundary = len(start) * 60000
        for group in ("decisions", "fills", "marks"):
            before = [row for row in baseline[group] if row["at_ms"] < boundary]
            after = [row for row in changed[group] if row["at_ms"] < boundary]
            self.assertEqual(before, after)
        self.assertNotEqual(baseline["metrics"]["final_equity"], changed["metrics"]["final_equity"])

    def test_worker_reopens_distinct_immutable_results_with_matching_evidence(self):
        config = Experiment(self.publish((100, 100, 101, 105, 103, 104)), "500", period=2)
        root = self.catalog.root
        reference_id = run(root, root, config)
        fast_id = run(root, root, replace(config, engine="fast"))
        self.assertNotEqual(reference_id, fast_id)
        self.assertEqual(fast_id, run(root, root, replace(config, engine="fast")))
        reference = reopen_result(root / "experiments", reference_id)
        fast = reopen_result(root / "experiments", fast_id)
        self.assertEqual(fast["engine"], "spot-fast-v1")
        fast["engine"] = reference["engine"]
        fast["config"]["engine"] = reference["config"]["engine"]
        self.assertEqual(fast, reference)
