from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from quanta_research.backtest_worker import reopen_result
from quanta_research.component_ablation import ablate, run
from quanta_research.market_catalog import DatasetCatalog
from quanta_research.market_normalize import normalize_history
from quanta_research.strategy_store import StrategyStore
from quanta_research.structured_strategy import compile_strategy
from test_market_quality import INSTRUMENT, candle


def definition():
    return {"schema": 1, "id": "fixture", "timeframe": "1m", "allocation": {"cash_bps": 5000},
            "entry": "enter", "exit": "leave", "nodes": [
                {"id": "price", "op": "close", "version": 1},
                {"id": "enter", "op": "ge", "version": 1, "left": "price", "right": "price"},
                {"id": "leave", "op": "lt", "version": 1, "left": "price", "right": "price"},
            ]}


class AblationTests(unittest.TestCase):
    def test_builds_one_valid_override_without_mutating_the_baseline(self):
        baseline = definition()
        variant = ablate(baseline, "enter", False)
        self.assertEqual(baseline, definition())
        self.assertNotEqual(compile_strategy(variant).revision, compile_strategy(baseline).revision)
        self.assertEqual({key: value for key, value in variant.items() if key != "nodes"},
                         {key: value for key, value in baseline.items() if key != "nodes"})
        for before, after in zip(baseline["nodes"], variant["nodes"], strict=True):
            self.assertEqual(before["id"], after["id"])
            if before["id"] != "enter":
                self.assertEqual(before, after)
        with self.assertRaisesRegex(ValueError, "boolean"):
            ablate(baseline, "price", False)
        with self.assertRaisesRegex(ValueError, "reachable"):
            ablate({**baseline, "nodes": [*baseline["nodes"], {
                "id": "unused", "op": "ge", "version": 1, "left": "price", "right": "price",
            }]}, "unused", True)

    def test_replays_pair_on_same_dataset_and_keeps_both_references(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            control = root / "control"
            control.mkdir()
            rows = [dict(candle(index * 60_000), open=str(price), high=str(price), low=str(price), close=str(price))
                    for index, price in enumerate([100, 125, 150])]
            dataset = DatasetCatalog(root).publish(normalize_history(INSTRUMENT, 60_000, rows), {})
            config = {"base": {"dataset_id": dataset, "strategy": "structured", "initial_cash": "100",
                               "definition": definition()},
                      "node": "enter", "forced": False}
            identity = run(root, control, config)
            self.assertEqual(identity, run(root, control, config))
            report = reopen_result(root / "component-ablation", identity)
            baseline = reopen_result(root / "experiments", report["baseline"]["resultId"])
            variant = reopen_result(root / "experiments", report["variant"]["resultId"])
            self.assertEqual(baseline["config"]["dataset_id"], variant["config"]["dataset_id"])
            self.assertEqual((len(baseline["fills"]), len(variant["fills"])), (1, 0))
            self.assertLess(report["deltaNetReturn"][0], 0)

            store = StrategyStore(root)
            pinned = store.publish("structured", {"definition": definition()})
            published = {"dataset_id": dataset, "strategy": "structured", "initial_cash": "100",
                         "strategy_revision_id": pinned["id"]}
            published_report = reopen_result(root / "component-ablation",
                                             run(root, control, {**config, "base": published}))
            for field in ("strategyRevision", "netReturn", "maxDrawdown", "fills"):
                self.assertEqual(published_report["variant"][field], report["variant"][field])
            self.assertEqual(published_report["baseline"]["strategyRevision"], pinned["compiled_revision"])
            self.assertEqual(store.resolve(pinned["id"])["definition"]["entry"], "enter")
