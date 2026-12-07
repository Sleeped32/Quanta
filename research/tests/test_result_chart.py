from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from quanta_research.backtest_worker import persist_result
from quanta_research.result_chart import chart_projection


class ResultChartTests(unittest.TestCase):
    def test_large_projection_preserves_peak_trough_and_endpoints(self):
        marks = [{"at_ms": i * 60000, "equity": "100"} for i in range(1000)]
        marks[108]["equity"] = "130"
        marks[112]["equity"] = "65"
        with TemporaryDirectory() as folder:
            root = Path(folder)
            key = persist_result(root / "experiments", {"config": {"initial_cash": "100"}, "marks": marks})
            view = chart_projection(root, key)
        points = {point["at_ms"]: point for point in view["points"]}
        self.assertEqual(view["total"], 1000)
        self.assertLessEqual(len(points), 194)
        self.assertEqual(min(points), 0)
        self.assertEqual(max(points), 999 * 60000)
        self.assertEqual(points[108 * 60000]["equity"], "130")
        self.assertEqual(points[112 * 60000]["drawdown"], (1, 2))

    def test_same_time_marks_keep_last_observation_and_zero_start_has_no_drawdown(self):
        result = {"config": {"initial_cash": "0"}, "marks": [
            {"at_ms": 60000, "equity": "0"}, {"at_ms": 60000, "equity": "1"},
        ]}
        with TemporaryDirectory() as folder:
            root = Path(folder)
            key = persist_result(root / "experiments", result)
            view = chart_projection(root, key)
        self.assertEqual(view, {"total": 1, "points": [{"at_ms": 60000, "equity": "1", "drawdown": None}]})
