from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from quanta_research.engine_compatibility import check_compatibility
from quanta_research.experiment import Experiment, run_experiment
from quanta_research.market_catalog import DatasetCatalog
from quanta_research.market_normalize import normalize_history
from test_market_quality import INSTRUMENT, candle


class EngineCompatibilityTests(unittest.TestCase):
    def test_dataset_reasons_match_authoritative_execution_validation(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            catalog = DatasetCatalog(root)
            fixtures = (
                ([candle(0), candle(60000)], None),
                ([candle(0), candle(120000)], "market_gap"),
                ([dict(candle(0), availableTimeMs=65000), candle(60000)], "delayed_close"),
            )
            for rows, reason in fixtures:
                with self.subTest(reason=reason):
                    key = catalog.publish(normalize_history(INSTRUMENT, 60000, rows), {})
                    config = Experiment(key, "10", engine="fast")
                    result = check_compatibility(root, config)
                    self.assertEqual(result["compatible"], reason is None)
                    self.assertEqual(result["reason"], reason)
                    if reason is None:
                        self.assertEqual(run_experiment(catalog, config)["engine"], "spot-fast-v1")
                    else:
                        with self.assertRaisesRegex(ValueError, result["message"].replace(".", r"\.")):
                            run_experiment(catalog, config)

    def test_programmatic_strategy_is_rejected_before_requiring_a_runtime(self):
        config = Experiment("a" * 64, "10", engine="fast", strategy="programmatic",
                            strategy_revision_id="b" * 64)
        result = check_compatibility(Path("/unneeded-dataset"), config)
        self.assertFalse(result["compatible"])
        self.assertEqual(result["reason"], "python_strategy")
