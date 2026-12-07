from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from quanta_research.backtest_worker import persist_result, reopen_result
from quanta_research.market_catalog import DatasetCatalog
from quanta_research.market_normalize import normalize_history
from quanta_research.resampling import resample_equity, run
from test_market_quality import INSTRUMENT, candle


def marks(points):
    return [
        {"at_ms": (index + 1) * 60_000, "source_open_ms": index * 60_000, "equity": str(equity)}
        for index, equity in points
    ]


class ResamplingTests(unittest.TestCase):
    def test_seeded_moving_blocks_preserve_sequence_and_never_cross_gaps(self):
        source = marks([(0, 100), (1, 110), (2, 121), (4, 200), (5, 160), (6, 80)])
        args = {"paths": 16, "steps": 2, "block": 2, "seed": 42}
        report = resample_equity(source, 60_000, **args)
        self.assertEqual(report, resample_equity(source, 60_000, **args))
        self.assertNotEqual(report["outcomes"], resample_equity(source, 60_000, **{**args, "seed": 43})["outcomes"])
        self.assertEqual(report["availableReturns"], 4)
        self.assertEqual(report["eligibleBlocks"], 2)
        self.assertEqual(
            {(float(path["netReturn"]), float(path["maxDrawdown"])) for path in report["outcomes"]},
            {(0.21, 0.0), (-0.60, 0.60)},
        )

    def test_truncates_final_block_and_rejects_bridging_a_nonpositive_baseline(self):
        source = marks([(0, 100), (1, 200), (2, 100)])
        result = resample_equity(source, 60_000, paths=2, steps=3, block=2, seed=0)
        self.assertEqual({float(path["netReturn"]) for path in result["outcomes"]}, {1.0})
        self.assertEqual({float(path["maxDrawdown"]) for path in result["outcomes"]}, {0.5})
        unavailable = marks([(0, 100), (1, 0), (2, 100), (3, 100)])
        with self.assertRaisesRegex(ValueError, "contiguous"):
            resample_equity(unavailable, 60_000, paths=1, steps=2, block=2, seed=0)

    def test_saved_resampling_reproduces_the_content_addressed_report(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            dataset = DatasetCatalog(root).publish(normalize_history(INSTRUMENT, 60_000,
                [candle(index * 60_000) for index in range(3)]), {})
            result_id = persist_result(root / "experiments", {
                "config": {"dataset_id": dataset}, "marks": marks([(0, 100), (1, 110), (2, 121)]),
            })
            settings = {"paths": 8, "steps": 2, "block": 2, "seed": 42}
            report = run(root, result_id, settings)
            self.assertEqual(report, run(root, result_id, settings))
            self.assertEqual(report["resultId"], result_id)
            self.assertEqual(report["datasetId"], dataset)
            self.assertEqual(reopen_result(root / "resampling", report["id"]),
                             {key: value for key, value in report.items() if key != "id"})
            with self.assertRaisesRegex(ValueError, "2,000,000"):
                resample_equity([], 60_000, paths=512, steps=100_000, block=2, seed=42)
