from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from quanta_research.backtest_worker import persist_result, reopen_result, run
from quanta_research.experiment import Experiment, exact
from quanta_research.market_catalog import DatasetCatalog
from quanta_research.market_normalize import normalize_history
from quanta_research.metric_registry import MetricInputs, calculate_metrics, metric_catalog
from quanta_research.result_summary import summary

from test_market_quality import INSTRUMENT, candle


class MetricRegistryTests(unittest.TestCase):
    def test_catalog_defines_every_exact_metric_and_detaches_metadata(self):
        inputs = MetricInputs(Fraction(10), Fraction(23, 2), 4, Fraction(2, 25), Fraction(1, 5), Fraction(1), Fraction(1, 2))
        metrics = exact(calculate_metrics(inputs))
        self.assertEqual(metrics, {"final_equity": "11.5", "fills": 4, "fees": "0.08",
                                   "net_return": (3, 20), "max_drawdown": (1, 5), "net_pnl": "1.5",
                                   "realized_pnl": "1", "unrealized_pnl": "0.5",
                                   "risk_return_count": 0, "annualized_volatility": None, "sharpe": None, "sortino": None,
                                   "max_drawdown_duration_ms": None, "period_return_p25": None,
                                   "period_return_median": None, "period_return_p75": None, "closed_trade_count": 0,
                                   "trade_win_rate": None, "trade_expectancy": None, "average_trade_win": None,
                                   "average_trade_loss": None, "profit_factor": None,
                                   "mean_holding_period_ms": None, "median_holding_period_ms": None,
                                   "shortest_holding_period_ms": None, "longest_holding_period_ms": None,
                                   "open_position_age_ms": None,
                                   "maximum_favorable_excursion": None, "maximum_adverse_excursion": None,
                                   "longest_winning_streak": 0, "longest_losing_streak": 0,
                                   "buy_execution_fees": "0", "sell_execution_fees": "0",
                                   "buy_execution_slippage": "0", "sell_execution_slippage": "0",
                                   "execution_slippage": "0", "total_execution_cost": "0",
                                   "invested_duration_ms": 0, "exposure_duration_ms": 0, "time_in_market": None,
                                   "mean_gross_exposure": None, "peak_gross_exposure": None, "exposure_mark_count": 0,
                                   "largest_winning_trade_share": None, "top_five_winning_trades_share": None,
                                   "top_decile_winning_trades_share": None,
                                   "benchmark_net_pnl": None, "benchmark_net_return": None, "benchmark_max_drawdown": None,
                                   "excess_net_pnl": None, "excess_net_return": None})
        catalog = metric_catalog()
        self.assertEqual({metric["key"] for metric in catalog}, set(metrics))
        for metric in catalog:
            self.assertTrue(all(metric[name] for name in ("name", "formula", "unit", "sampling", "annualization", "baseline")))
        original = catalog[0]["formula"]
        catalog[0]["formula"] = "changed"
        self.assertEqual(metric_catalog()[0]["formula"], original)

    def test_zero_initial_equity_keeps_relative_metrics_undefined(self):
        inputs = MetricInputs(Fraction(0), Fraction(0), 0, Fraction(0), None, Fraction(0), Fraction(0))
        metrics = calculate_metrics(inputs)
        self.assertIsNone(metrics["net_return"])
        self.assertIsNone(metrics["max_drawdown"])
        self.assertEqual(metrics["final_equity"], 0)
        undefined = {metric["key"]: metric["undefined_when"] for metric in metric_catalog()}
        self.assertEqual(undefined["net_return"], "Starting equity is zero.")

    def test_worker_records_registry_version_and_results_exposes_matching_definitions(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            dataset = DatasetCatalog(root).publish(normalize_history(INSTRUMENT, 60000, [candle(0), candle(60000)]), {})
            result_id = run(root, root, Experiment(dataset, "10", strategy="buy-hold"))
            result = reopen_result(root / "experiments", result_id)
            projection = summary(root, result_id)
        self.assertEqual(result["metricRegistryVersion"], 13)
        self.assertEqual(projection["metricRegistryVersion"], 13)
        self.assertEqual({metric["key"] for metric in projection["metricDefinitions"]}, set(result["metrics"]))

    def test_definition_help_exposes_only_the_metrics_in_compatible_saved_results(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            result = {"config": {"initial_cash": "0"}, "decisions": [], "orders": [], "fills": [],
                      "metrics": {"net_return": None}}
            legacy = persist_result(root / "experiments", result)
            future = persist_result(root / "experiments", {**result, "metricRegistryVersion": 999})
            definition, = summary(root, legacy)["metricDefinitions"]
            self.assertEqual(definition["key"], "net_return")
            self.assertEqual(definition["undefined_when"], "Starting equity is zero.")
            self.assertEqual(summary(root, future)["metricDefinitions"], [])
