import unittest

from quanta_research.experiment import Experiment
from quanta_research.grid_search import build_grid


class GridSearchTests(unittest.TestCase):
    def test_exhaustive_plan_contains_each_eligible_candidate_once(self):
        base = Experiment("a" * 64, "100", fee_bps=7)
        raw = {
            "version": 1, "parameters": {"period": {"values": [5, 2]}, "slippage_bps": {"values": [0, 5]}},
            "constraints": [{"left": "period", "op": "!=", "right": "slippage_bps"}],
        }
        plan = build_grid(base, raw)
        trials = plan["trials"]
        self.assertEqual([item["parameters"] for item in trials], [
            {"period": 2, "slippage_bps": 0}, {"period": 2, "slippage_bps": 5}, {"period": 5, "slippage_bps": 0},
        ])
        for trial in trials:
            config = Experiment(**trial["config"])
            self.assertEqual(config.dataset_id, base.dataset_id)
            self.assertEqual(config.fee_bps, 7)
            self.assertEqual(config.period, trial["parameters"]["period"])
        self.assertEqual(base.period, 20)

    def test_rejects_empty_and_over_capacity_grids_and_unused_strategy_period(self):
        raw = {"version": 1, "parameters": {"period": {"min": 1, "max": 17, "step": 1}}}
        with self.assertRaisesRegex(ValueError, "16"):
            build_grid(Experiment("a" * 64, "10"), raw)
        with self.assertRaisesRegex(ValueError, "close versus moving average"):
            build_grid(Experiment("a" * 64, "10", strategy="buy-hold"), raw)
        impossible = {**raw, "constraints": [{"left": "period", "op": "<", "right": 0}]}
        with self.assertRaisesRegex(ValueError, "no eligible"):
            build_grid(Experiment("a" * 64, "10"), impossible)
