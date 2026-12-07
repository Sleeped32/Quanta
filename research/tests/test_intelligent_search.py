import unittest

from quanta_research.experiment import Experiment
from quanta_research.intelligent_search import next_trial


class IntelligentSearchTests(unittest.TestCase):
    def test_replays_the_same_candidate_sequence_and_uses_observed_values(self):
        config = Experiment("a" * 64, "100")
        space = {
            "version": 1,
            "parameters": {"period": {"min": 1, "max": 20, "step": 1}},
            "constraints": [{"left": "period", "op": ">", "right": 2}],
        }
        history = []
        for _ in range(6):
            planned = next_trial(config, space, 8, 42, history)
            self.assertEqual(planned, next_trial(config, space, 8, 42, history))
            parameters = planned["trials"][0]["parameters"]
            self.assertGreater(parameters["period"], 2)
            self.assertNotIn(parameters, [item[0] for item in history])
            self.assertEqual(planned["trials"][0]["config"]["dataset_id"], config.dataset_id)
            history.append((parameters, float(parameters["period"])))
        reversed_feedback = [(parameters, -score) for parameters, score in history]
        self.assertTrue(any(
            next_trial(config, space, 8, seed, history) !=
            next_trial(config, space, 8, seed, reversed_feedback)
            for seed in range(8)
        ))

    def test_sparse_space_exhausts_feasible_candidates_including_after_a_failure(self):
        config = Experiment("a" * 64, "100")
        space = {
            "version": 1,
            "parameters": {
                "period": {"min": 1, "max": 100, "step": 1},
                "fee_bps": {"min": 99, "max": 100, "step": 1},
            },
            "constraints": [{"left": "period", "op": "==", "right": "fee_bps"}],
        }
        with self.assertRaisesRegex(ValueError, "eligible"):
            next_trial(config, space, 3, 42, [])
        first = next_trial(config, space, 2, 42, [])["trials"][0]["parameters"]
        second = next_trial(config, space, 2, 42, [(first, None)])["trials"][0]["parameters"]
        self.assertEqual({first["period"], second["period"]}, {99, 100})
