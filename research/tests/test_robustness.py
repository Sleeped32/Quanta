from fractions import Fraction
import unittest

from quanta_research.robustness import worst_window_return


class RobustnessTests(unittest.TestCase):
    def test_worst_chronological_third_can_be_negative_despite_positive_total_return(self):
        result = {
            "config": {"initial_cash": "100"},
            "marks": [{"equity": str(value)} for value in [110, 120, 125, 112, 105, 100, 110, 123, 126]],
            "fills": [{}],
        }
        self.assertEqual(worst_window_return(result), Fraction(-1, 5))

    def test_all_marks_contribute_when_the_count_is_not_divisible_by_three(self):
        result = {
            "config": {"initial_cash": "100"},
            "marks": [{"equity": str(value)} for value in [110, 132, 165, 99]],
            "fills": [{}],
        }
        self.assertEqual(worst_window_return(result), Fraction(-1, 4))

    def test_rejects_inactive_runs_and_runs_without_three_funded_windows(self):
        result = {
            "config": {"initial_cash": "100"},
            "marks": [{"equity": "100"} for _ in range(3)],
            "fills": [],
        }
        self.assertIsNone(worst_window_return(result))
        self.assertIsNone(worst_window_return({**result, "fills": [{}], "marks": result["marks"][:2]}))
        self.assertIsNone(worst_window_return({
            **result, "fills": [{}], "marks": [{"equity": "0"}, {"equity": "10"}, {"equity": "10"}],
        }))
