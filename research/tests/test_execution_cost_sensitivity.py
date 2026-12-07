from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from quanta_research.backtest_worker import reopen_result
from quanta_research.execution_cost_sensitivity import cost_scenarios, run
from quanta_research.experiment import Experiment
from quanta_research.market_catalog import DatasetCatalog
from quanta_research.market_normalize import normalize_history
from test_market_quality import INSTRUMENT, candle


class CostSensitivityTests(unittest.TestCase):
    def test_builds_one_axis_and_combined_cases_without_changing_other_settings(self):
        base = Experiment("a" * 64, "100", fee_bps=3, slippage_bps=7, stop_bps=20)
        scenarios = cost_scenarios(base, 10, 20)
        self.assertEqual([(label, spec.fee_bps, spec.slippage_bps) for label, spec in scenarios],
                         [("baseline", 3, 7), ("fee", 13, 7), ("slippage", 3, 27), ("combined", 13, 27)])
        self.assertTrue(all(spec.stop_bps == 20 and spec.dataset_id == base.dataset_id for _, spec in scenarios))
        self.assertEqual(len(cost_scenarios(base, 0, 20)), 2)
        for fee, slip in ((0, 0), (-1, 0), (9999, 0)):
            with self.subTest(fee=fee, slip=slip), self.assertRaises(ValueError):
                cost_scenarios(base, fee, slip)

    def test_replays_cost_scenarios_on_the_same_pinned_bars(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            control = root / "control"
            control.mkdir()
            rows = [dict(candle(index * 60_000), open=str(price), high=str(price), low=str(price), close=str(price))
                    for index, price in enumerate([100, 125, 150])]
            dataset = DatasetCatalog(root).publish(normalize_history(INSTRUMENT, 60_000, rows), {})
            request = {"base": {"dataset_id": dataset, "strategy": "buy-hold", "initial_cash": "100"},
                       "fee_increase": 25, "slippage_increase": 50}
            identity = run(root, control, request)
            self.assertEqual(identity, run(root, control, request))
            report = reopen_result(root / "execution-cost", identity)
            self.assertEqual(len(report["scenarios"]), 4)
            baseline, fees, slip, combined = report["scenarios"]
            self.assertEqual(baseline["deltaNetReturn"], [0, 1])
            self.assertGreater(float(fees["fees"]), 0)
            self.assertGreater(float(slip["slippageCost"]), 0)
            self.assertLess(combined["deltaNetReturn"][0], 0)
            for row in report["scenarios"]:
                replay = reopen_result(root / "experiments", row["resultId"])
                self.assertEqual(replay["config"]["dataset_id"], dataset)
                self.assertEqual(replay["config"]["fee_bps"], row["feeBps"])
                self.assertEqual(replay["config"]["slippage_bps"], row["slippageBps"])
