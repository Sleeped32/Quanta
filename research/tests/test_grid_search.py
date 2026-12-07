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

    def test_seeded_random_search_is_deterministic_and_respects_constraints(self):
        from quanta_research.grid_search import build_random

        raw = {"version": 1, "parameters": {
            "period": {"min": 1, "max": 20, "step": 1},
            "fee_bps": {"values": [0, 10, 20]}},
            "constraints": [{"left": "period", "op": ">", "right": "fee_bps"}]}
        config = Experiment("a" * 64, "100")
        plan = build_random(config, raw, 5, 32)
        self.assertEqual(plan, build_random(config, raw, 5, 32))
        self.assertNotEqual(plan["trials"], build_random(config, raw, 5, 33)["trials"])
        values = [trial["parameters"] for trial in plan["trials"]]
        self.assertEqual(len({tuple(candidate.items()) for candidate in values}), 5)
        self.assertTrue(all(value["period"] > value["fee_bps"] for value in values))
        self.assertEqual(plan["seed"], 32)

    def test_random_search_rejects_invalid_seed_and_oversized_sample(self):
        from quanta_research.grid_search import build_random

        raw = {"version": 1, "parameters": {"period": {"values": [2, 4]}}}
        config = Experiment("a" * 64, "100")
        for trials, seed in ((3, 7), (0, 7), (1, -1), (1, True), (1, 2**32)):
            with self.subTest(trials=trials, seed=seed), self.assertRaises(ValueError):
                build_random(config, raw, trials, seed)
