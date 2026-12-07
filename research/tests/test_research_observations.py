import copy
import unittest

from quanta_research.research_observations import research_observations


class ResearchObservationTests(unittest.TestCase):
    def test_rules_use_exact_ratios_and_link_to_saved_evidence(self):
        result = {
            "metrics": {"largest_winning_trade_share": [1, 2], "excess_net_return": [-1, 10]},
            "benchmark": {"fills": 1},
            "profitConcentration": {"winnerCount": 4},
            "drawdownAnalysis": {"episodes": [{"recovered_ms": None, "depth": [1, 5]}]},
        }
        diagnostics = {"outcomes": {"rejected": 2}, "reasons": {
            "rejected": [{"reason": "position_limit", "count": 2}],
        }}
        original = copy.deepcopy(result)
        observed = research_observations(result, diagnostics)
        self.assertEqual(observed, research_observations(original, diagnostics))
        self.assertEqual(original, result)
        self.assertEqual(observed["version"], 1)
        self.assertEqual([row["target"] for row in observed["items"]], ["signals", "drawdown", "concentration", "benchmark"])
        self.assertIn("50.00%", observed["items"][2]["message"])
        self.assertIn("position limit", observed["items"][0]["message"])

    def test_missing_evidence_and_a_single_winner_do_not_trigger_rows(self):
        artifact = {"metrics": {"largest_winning_trade_share": [1, 1], "excess_net_return": [-1, 10]},
                    "profitConcentration": {"winnerCount": 1}, "benchmark": {"fills": 0}}
        self.assertEqual(research_observations(artifact, {"outcomes": {}, "reasons": {}})["items"], [])
