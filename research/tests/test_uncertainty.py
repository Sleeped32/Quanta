from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from quanta_research.backtest_worker import persist_result, reopen_result
from quanta_research.uncertainty import run, summarize_outcomes


class UncertaintyTests(unittest.TestCase):
    def test_interpolates_path_percentiles_and_reports_binomial_monte_carlo_error(self):
        outcomes = [
            {"netReturn": gain, "maxDrawdown": depth}
            for gain, depth in [("0.50", "0"), ("-0.25", "0.4"), ("-0.50", "0.3"),
                                ("0.25", "0.1"), ("0", "0.2")]
        ]
        summary = summarize_outcomes(outcomes)
        self.assertEqual(summary["paths"], 5)
        self.assertEqual({key: Decimal(value) for key, value in summary["netReturn"].items()},
                         {"p05": Decimal("-0.45"), "median": Decimal("0"), "p95": Decimal("0.45")})
        self.assertEqual({key: Decimal(value) for key, value in summary["maxDrawdown"].items()},
                         {"p05": Decimal("0.02"), "median": Decimal("0.20"), "p95": Decimal("0.38")})
        loss = summary["lossRate"]
        self.assertEqual(loss["count"], 2)
        self.assertEqual(float(loss["estimate"]), 0.4)
        self.assertAlmostEqual(float(loss["lower95"]), 0.117620774, places=8)
        self.assertAlmostEqual(float(loss["upper95"]), 0.769275719, places=8)

    def test_constant_paths_and_invalid_outcomes(self):
        for gain, estimate in [("0", 0), ("-1", 1)]:
            summary = summarize_outcomes([{"netReturn": gain, "maxDrawdown": "1"}] * 4)
            self.assertEqual(float(summary["lossRate"]["estimate"]), estimate)
            self.assertEqual(float(summary["netReturn"]["p05"]), float(gain))
            self.assertEqual(float(summary["netReturn"]["p95"]), float(gain))
        for invalid in ([], [{"netReturn": "NaN", "maxDrawdown": "0"}],
                        [{"netReturn": "0", "maxDrawdown": "1.05"}]):
            with self.assertRaises(ValueError):
                summarize_outcomes(invalid)

    def test_analysis_reopens_and_verifies_a_saved_resampling_report(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            result_id = "a" * 64
            source = {"version": 1, "method": "moving_block", "paths": 2, "resultId": result_id,
                      "outcomes": [{"netReturn": "0.25", "maxDrawdown": "0"},
                                   {"netReturn": "-0.5", "maxDrawdown": "0.5"}]}
            key = persist_result(root / "resampling", source)
            report = run(root, key)
            self.assertEqual(report["resultId"], result_id)
            self.assertEqual(report["resamplingId"], key)
            self.assertEqual(report, run(root, key))
            self.assertEqual(reopen_result(root / "uncertainty", report["id"])["paths"], 2)
            (root / "resampling" / (key + ".json")).write_text("{}")
            with self.assertRaisesRegex(ValueError, "checksum"):
                run(root, key)
