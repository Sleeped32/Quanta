"""Phase 0 strategy contract, independent indicators and fast-engine parity."""

import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from fast_spot import FastUnsupported, prepare, run_fast
from reference_spot import ATOMS, MINUTE_MS, Candle, Config
from spot_strategy import batch_columns, compile_strategy, run_strategy

FIXTURE = json.loads(Path(__file__).with_name("spot-strategy-v1.json").read_text())


def candles(values):
    return tuple(
        Candle(
            i * MINUTE_MS,
            (i + 1) * MINUTE_MS,
            close * ATOMS,
            close * ATOMS,
            close * ATOMS,
            close * ATOMS,
            0,
        )
        for i, close in enumerate(values)
    )


def sample(period=45):
    return candles(
        [100 + (i % 14 if i % 28 < 14 else 14 - i % 14) for i in range(period)]
    )


class StrategyParity(unittest.TestCase):
    def test_identity_and_schema_fail_closed(self):
        plan = compile_strategy(FIXTURE)
        reordered = dict(FIXTURE, nodes=list(reversed(FIXTURE["nodes"])))
        self.assertEqual(compile_strategy(reordered), plan)
        different = copy.deepcopy(FIXTURE)
        different["allocation"]["quantity_atoms"] += 1
        self.assertNotEqual(compile_strategy(different).revision, plan.revision)
        for field, value, reason in [
            ("schema", True, "schema"),
            ("timeframe", "5m", "timeframe"),
            ("entry", "close", "condition"),
            ("allocation", {"quantity_atoms": True}, "allocation"),
            ("risk", "stop_target", "fields"),
        ]:
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, reason):
                compile_strategy(dict(FIXTURE, **{field: value}))

    def test_ports_cycles_versions_and_ranges(self):
        for node, changes, reason in [
            ("short", {"period": 0}, "period"),
            ("short", {"input": "under"}, "type"),
            ("short", {"input": "long"}, "cycle"),
            ("long", {"input": "unavailable"}, "reference"),
            ("close", {"version": 2}, "version"),
            ("close", {"extra": "import"}, "fields"),
        ]:
            with self.subTest(node=node, changes=changes):
                spec = copy.deepcopy(FIXTURE)
                target = next(item for item in spec["nodes"] if item["id"] == node)
                target.update(changes)
                if reason == "cycle":
                    next(item for item in spec["nodes"] if item["id"] == "long")[
                        "input"
                    ] = "short"
                with self.assertRaisesRegex(ValueError, reason):
                    compile_strategy(spec)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            compile_strategy(
                dict(FIXTURE, nodes=FIXTURE["nodes"] + FIXTURE["nodes"][:1])
            )

    def test_indicators_match_hand_values(self):
        spec = dict(
            FIXTURE,
            nodes=[
                {"id": "close", "op": "close", "version": 1},
                {"id": "sma", "op": "sma", "version": 1, "input": "close", "period": 3},
                {"id": "ema", "op": "ema", "version": 1, "input": "close", "period": 3},
                {"id": "rsi", "op": "rsi", "version": 1, "input": "close", "period": 2},
                {
                    "id": "up",
                    "op": "cross_above",
                    "version": 1,
                    "left": "ema",
                    "right": "sma",
                },
                {
                    "id": "down",
                    "op": "cross_below",
                    "version": 1,
                    "left": "ema",
                    "right": "sma",
                },
            ],
            entry="up",
            exit="down",
        )
        columns = batch_columns(
            compile_strategy(spec),
            tuple(value * ATOMS for value in [10, 11, 12, 11, 13, 12]),
        )
        self.assertEqual(
            columns["sma"], (None, None, 1100000000, 1133333333, 1200000000, 1200000000)
        )
        self.assertEqual(
            columns["ema"], (None, None, 1100000000, 1100000000, 1200000000, 1200000000)
        )
        self.assertEqual(
            columns["rsi"],
            (None, None, 10000000000, 5000000000, 8333333333, 5000000000),
        )
        self.assertEqual(columns["down"], (None, None, None, True, False, False))
        self.assertEqual(
            batch_columns(compile_strategy(spec), (ATOMS,) * 4)["rsi"],
            (None, None, 50 * ATOMS, 50 * ATOMS),
        )

    def test_full_trace_parity_and_warmup_eligibility(self):
        plan = compile_strategy(FIXTURE)
        data = sample(60)
        for config in (
            Config(1000 * ATOMS, 10, 15),
            Config(0),
            Config(1000 * ATOMS, warmup_bars=12),
        ):
            with self.subTest(config=config):
                expected = run_strategy(data, config, plan)
                observed = run_fast(prepare(data), config, plan)
                self.assertEqual(observed, expected)
        replay = run_strategy(data, Config(1000 * ATOMS), plan).result
        self.assertGreater(len(replay.orders), 1)
        self.assertIn("filled", [order.status for order in replay.orders])
        self.assertIn(
            "rejected",
            [
                order.status
                for order in run_strategy(data, Config(0), plan).result.orders
            ],
        )

    def test_mutating_future_suffix_does_not_change_prefix(self):
        plan = compile_strategy(FIXTURE)
        config = Config(1000 * ATOMS)
        original = sample(60)
        revised = original[:40] + tuple(
            Candle(
                c.open_ms,
                c.available_ms,
                1000 * ATOMS,
                1000 * ATOMS,
                1000 * ATOMS,
                1000 * ATOMS,
                0,
            )
            for c in original[40:]
        )
        for evaluate in (
            lambda rows: run_strategy(rows, config, plan),
            lambda rows: run_fast(prepare(rows), config, plan),
        ):
            base, changed = evaluate(original), evaluate(revised)
            self.assertEqual(base.conditions[:40], changed.conditions[:40])
            self.assertEqual(base.result.decisions[:40], changed.result.decisions[:40])
            self.assertEqual(base.result.marks[:40], changed.result.marks[:40])
            cutoff = original[39].available_ms
            self.assertEqual(
                [o for o in base.result.orders if o.at_ms < cutoff],
                [o for o in changed.result.orders if o.at_ms < cutoff],
            )

    def test_fast_rejects_gaps_duplicates_and_python_before_running(self):
        plan = compile_strategy(FIXTURE)
        data = sample()
        for rows, word in [
            (data[:2] + data[3:], "gap"),
            (data[:1] + data, "duplicate"),
        ]:
            with self.subTest(word=word), self.assertRaisesRegex(FastUnsupported, word):
                prepare(rows)
            self.assertGreater(
                len(run_strategy(rows, Config(1000 * ATOMS), plan).result.marks), 0
            )
        python_spec = copy.deepcopy(FIXTURE)
        python_spec["nodes"].append(
            {
                "id": "fixture",
                "op": "python_offset",
                "version": 1,
                "input": "close",
                "offset": ATOMS,
            }
        )
        python_spec["nodes"][2]["input"] = "fixture"
        python_plan = compile_strategy(python_spec)
        self.assertIsNotNone(python_plan.extension_sha256)
        self.assertGreater(
            len(run_strategy(data, Config(1000 * ATOMS), python_plan).conditions), 0
        )
        with self.assertRaisesRegex(FastUnsupported, "Python"):
            run_fast(prepare(data), Config(1000 * ATOMS), python_plan)
        python_spec["nodes"][-1]["op"] = "unapproved_module"
        with self.assertRaisesRegex(ValueError, "component"):
            compile_strategy(python_spec)

    def test_empty_and_final_pending_order_match(self):
        spec = dict(
            FIXTURE,
            nodes=[
                {"id": "close", "op": "close", "version": 1},
                {
                    "id": "threshold",
                    "op": "constant",
                    "version": 1,
                    "value": 100 * ATOMS,
                },
                {
                    "id": "entry",
                    "op": "gt",
                    "version": 1,
                    "left": "close",
                    "right": "threshold",
                },
                {
                    "id": "exit",
                    "op": "lt",
                    "version": 1,
                    "left": "close",
                    "right": "threshold",
                },
            ],
            entry="entry",
            exit="exit",
        )
        plan = compile_strategy(spec)
        config = Config(1000 * ATOMS)
        empty = run_fast(prepare(()), config, plan)
        self.assertEqual(empty, run_strategy((), config, plan))
        self.assertEqual(empty.result.return_unavailable, "no_marks")
        data = candles([98, 101])
        last = run_fast(prepare(data), config, plan)
        self.assertEqual(last, run_strategy(data, config, plan))
        self.assertEqual(last.result.orders[0].reason, "end_of_data")

    def test_trusted_python_component_changes_reference_decision(self):
        spec = dict(
            FIXTURE,
            nodes=[
                {"id": "close", "op": "close", "version": 1},
                {
                    "id": "adjusted",
                    "op": "python_offset",
                    "version": 1,
                    "input": "close",
                    "offset": ATOMS,
                },
                {
                    "id": "threshold",
                    "op": "constant",
                    "version": 1,
                    "value": 100 * ATOMS + ATOMS // 2,
                },
                {
                    "id": "enter",
                    "op": "gt",
                    "version": 1,
                    "left": "adjusted",
                    "right": "threshold",
                },
                {
                    "id": "leave",
                    "op": "lt",
                    "version": 1,
                    "left": "adjusted",
                    "right": "threshold",
                },
            ],
            entry="enter",
            exit="leave",
        )
        plan = compile_strategy(spec)
        observed = run_strategy(candles([100, 100]), Config(1000 * ATOMS), plan)
        self.assertEqual(observed.conditions[0], (True, False))
        self.assertEqual(observed.result.orders[0].fill.at_ms, MINUTE_MS)

    def test_runner_exposes_both_modes_without_changing_scheduled_scenarios(self):
        root = Path(__file__).resolve().parents[2]
        runner = root / "prototypes/quanta-lab/python/run_reference_spot.py"
        strategy = Path(__file__).with_name("spot-strategy-v1.json")
        with tempfile.TemporaryDirectory() as scratch:
            scenario = Path(scratch) / "history.json"
            scenario.write_text(
                json.dumps(
                    {
                        "config": {"initial_cash": 1000 * ATOMS},
                        "candles": [
                            [
                                c.open_ms,
                                c.available_ms,
                                c.open_ticks,
                                c.high_ticks,
                                c.low_ticks,
                                c.close_ticks,
                                c.volume_atoms,
                            ]
                            for c in sample()
                        ],
                    }
                )
            )
            command = [sys.executable, runner, scenario, "--strategy", strategy]
            reference = json.loads(subprocess.check_output(command, timeout=10))
            fast = json.loads(
                subprocess.check_output([*command, "--engine", "fast"], timeout=10)
            )
            self.assertEqual(
                (reference.pop("strategy_engine"), fast.pop("strategy_engine")),
                ("reference", "fast"),
            )
            self.assertEqual(
                set(fast.pop("strategy_sources_sha256")), {"spot_strategy", "fast_spot"}
            )
            self.assertEqual(
                set(reference.pop("strategy_sources_sha256")), {"spot_strategy"}
            )
            self.assertEqual(reference, fast)


if __name__ == "__main__":
    unittest.main()
