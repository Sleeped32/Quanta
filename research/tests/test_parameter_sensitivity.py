from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from quanta_research.backtest_worker import persist_result, reopen_result
from quanta_research.parameter_sensitivity import compare_trials, run


class ParameterSensitivityTests(unittest.TestCase):
    def test_adjacent_effects_only_compare_trials_with_equal_controls(self):
        trials = [
            ({"period": 1, "fee_bps": 0}, Fraction(1, 10), "a"),
            ({"period": 2, "fee_bps": 0}, Fraction(1, 5), "b"),
            ({"period": 1, "fee_bps": 10}, Fraction(1, 20), "c"),
            ({"period": 2, "fee_bps": 10}, Fraction(3, 20), "d"),
            ({"period": 3, "fee_bps": 20}, Fraction(1, 1), "e"),
        ]
        effects = compare_trials(trials)
        fee, period = effects
        self.assertEqual((fee["parameter"], fee["from"], fee["to"]), ("fee_bps", 0, 10))
        self.assertEqual((period["parameter"], period["from"], period["to"]), ("period", 1, 2))
        self.assertEqual(fee["median"], "-0.05")
        self.assertEqual(period["median"], "0.1")
        self.assertEqual(period["pairs"], [
            {"controls": {"fee_bps": 0}, "fromResult": "a", "toResult": "b", "delta": "0.1"},
            {"controls": {"fee_bps": 10}, "fromResult": "c", "toResult": "d", "delta": "0.1"},
        ])

    def test_saved_reader_checks_pins_and_reproducible_report(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            entries = []
            for period, gain in ((1, [1, 10]), (2, [1, 5]), (3, None)):
                payload = {"config": {"period": period, "dataset_id": "a" * 64},
                           "metrics": {"net_return": gain}}
                entries.append({"parameters": {"period": period},
                                "resultId": persist_result(root / "experiments", payload)})
            request = {"id": 1, "kind": "grid", "trialCount": 3, "trials": entries}
            result = run(root, request)
            self.assertEqual(result["comparedTrials"], 2)
            self.assertEqual(result, run(root, request))
            self.assertEqual(reopen_result(root / "sensitivity", result["id"])["batchId"], 1)

            other = persist_result(root / "experiments", {
                "config": {"period": 2, "dataset_id": "b" * 64}, "metrics": {"net_return": [1, 5]},
            })
            entries[1]["resultId"] = other
            with self.assertRaisesRegex(ValueError, "pinned"):
                run(root, request)
