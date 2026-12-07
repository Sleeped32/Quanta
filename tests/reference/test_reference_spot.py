"""Independent Phase 0 spot accounting and clock fixtures."""

import json
import subprocess
import sys
import tempfile
import unittest
from dataclasses import replace
from fractions import Fraction
from math import ceil, floor
from pathlib import Path

from reference_spot import Candle, Config, Intent, simulate

ATOMS = 100_000_000
MINUTE = 60_000
ROOT = Path(__file__).resolve().parents[2]
CLI = ROOT / "prototypes/quanta-lab/python/run_reference_spot.py"
GOLDEN = json.loads(Path(__file__).with_name("spot-accounting.json").read_text())


def bar(index, opened, closed=None):
    closed = opened if closed is None else closed
    return raw_bar(index, opened * ATOMS, closed * ATOMS)


def raw_bar(index, opened, closed):
    start = index * MINUTE
    return Candle(
        start,
        start + MINUTE,
        opened,
        max(opened, closed),
        min(opened, closed),
        closed,
        0,
    )


def scheduled(orders):
    return lambda view: orders.get(view.history[-1].open_ms // MINUTE)


class SpotReference(unittest.TestCase):
    def reconcile(self, result):
        for mark in result.marks:
            self.assertGreaterEqual(mark.cash, 0)
            self.assertGreaterEqual(mark.quantity, 0)
            self.assertEqual(
                mark.mark_value,
                floor(Fraction(mark.close_ticks * mark.quantity, ATOMS)),
            )
            self.assertEqual(mark.equity, mark.cash + mark.mark_value)
            self.assertEqual(mark.unrealized, mark.mark_value - mark.basis)
            self.assertEqual(
                mark.equity - result.config.initial_cash,
                mark.realized + mark.unrealized,
            )

    def test_hand_calculated_fee_rising_falling_and_constant(self):
        for case in GOLDEN["round_trips"]:
            with self.subTest(case=case["case"]):
                budget = GOLDEN["initial_quote_atoms"]
                fee = Fraction(GOLDEN["fee_bps"], 10_000)
                entry = GOLDEN["buy_open_quote"]
                exit_price = case["sell_open_quote"]
                # Independent rational sizing for the integer-price fixture.
                ideal_atoms = Fraction(budget, entry) / (1 + fee)
                quantity = floor(ideal_atoms)
                self.assertGreater(
                    (quantity + 1) * entry + ceil((quantity + 1) * entry * fee), budget
                )
                gross_out = quantity * exit_price
                self.assertEqual(
                    case["final_quote"],
                    budget
                    - quantity * entry
                    - ceil(quantity * entry * fee)
                    + gross_out
                    - ceil(gross_out * fee),
                )

                result = simulate(
                    [bar(0, entry), bar(1, entry), bar(2, exit_price)],
                    Config(budget, fee_bps=GOLDEN["fee_bps"]),
                    scheduled({0: Intent("buy"), 1: Intent("sell")}),
                )
                buy, sell = (order.fill for order in result.orders)
                self.assertEqual(buy.quantity, quantity)
                for key, expected in GOLDEN["expected_buy"].items():
                    self.assertEqual(getattr(buy, key), expected, key)
                self.assertEqual(
                    (sell.gross, sell.fee), (case["sell_gross"], case["sell_fee"])
                )
                self.assertEqual((buy.at_ms, sell.at_ms), (MINUTE, 2 * MINUTE))
                self.assertEqual(buy.basis_change, budget)
                self.assertEqual(sell.basis_change, -budget)
                final = result.marks[-1]
                self.assertEqual(
                    (final.cash, final.equity, final.realized),
                    (case["final_quote"], case["final_quote"], case["realized"]),
                )
                self.assertEqual(
                    (final.quantity, final.basis, final.unrealized), (0, 0, 0)
                )
                if case["case"] == "constant":
                    self.assertEqual(-final.realized, buy.fee + sell.fee)
                self.reconcile(result)

    def test_all_in_quantity_matches_brute_force_fraction_oracle(self):
        for cash in (1, 17, 41):
            for opened in (ATOMS + 1, 3 * ATOMS // 2, 9 * ATOMS + 11):
                for fee_bps in (0, 10, 9_999):
                    with self.subTest(cash=cash, opened=opened, fee_bps=fee_bps):
                        fee_rate = Fraction(fee_bps, 10_000)

                        def purchase_cost(atoms):
                            gross = ceil(Fraction(atoms * opened, ATOMS))
                            return gross + ceil(gross * fee_rate)

                        expected = max(
                            qty for qty in range(cash + 1) if purchase_cost(qty) <= cash
                        )
                        result = simulate(
                            [raw_bar(0, opened, opened), raw_bar(1, opened, opened)],
                            Config(cash, fee_bps),
                            scheduled({0: Intent("buy")}),
                        )
                        self.assertEqual(result.marks[-1].quantity, expected)
                        self.assertEqual(
                            result.marks[-1].cash, cash - purchase_cost(expected)
                        )
                        self.assertGreater(purchase_cost(expected + 1), cash)
                        self.reconcile(result)

    def test_no_trade_empty_and_zero_denominator(self):
        config = Config(1_000 * ATOMS)
        data = [bar(0, 100), bar(1, 150), bar(2, 70)]
        result = simulate(data, config, scheduled({}))
        self.assertEqual(result.orders, ())
        self.assertEqual(
            [mark.equity for mark in result.marks], [config.initial_cash] * 3
        )
        self.assertEqual(result.net_return, (0, config.initial_cash))
        self.assertEqual(
            simulate([], config, scheduled({})).return_unavailable, "no_marks"
        )
        self.assertEqual(
            simulate(data, Config(0), scheduled({})).return_unavailable,
            "zero_initial_cash",
        )
        self.reconcile(result)

    def test_slippage_in_both_directions_and_cost_attribution(self):
        result = simulate(
            [bar(0, 98), bar(1, 100), bar(2, 120)],
            Config(1_000 * ATOMS, 10, 25),
            scheduled({0: Intent("buy", 2 * ATOMS), 1: Intent("sell")}),
        )
        buy, sell = (order.fill for order in result.orders)
        self.assertEqual(
            (
                buy.reference_ticks,
                buy.price_ticks,
                buy.gross,
                buy.fee,
                buy.slippage_quote,
            ),
            (10_000_000_000, 10_025_000_000, 20_050_000_000, 20_050_000, 50_000_000),
        )
        self.assertEqual(
            (
                sell.reference_ticks,
                sell.price_ticks,
                sell.gross,
                sell.fee,
                sell.slippage_quote,
            ),
            (12_000_000_000, 11_970_000_000, 23_940_000_000, 23_940_000, 60_000_000),
        )
        self.assertEqual(result.marks[-1].realized, 3_846_010_000)
        self.reconcile(result)

    def test_partial_sale_retains_rounding_residue_until_final_exit(self):
        data = [raw_bar(index, ATOMS + 1, ATOMS + 1) for index in range(4)]
        result = simulate(
            data,
            Config(10, fee_bps=1),
            scheduled(
                {
                    0: Intent("buy", 3),
                    1: Intent("sell", 1),
                    2: Intent("sell"),
                }
            ),
        )
        fills = [order.fill for order in result.orders]
        self.assertEqual(
            [(f.gross, f.fee, f.cash_delta, f.basis_change) for f in fills],
            [(4, 1, -5, 5), (1, 1, 0, -1), (2, 1, 1, -4)],
        )
        self.assertEqual([mark.basis for mark in result.marks], [0, 5, 4, 0])
        self.assertEqual((result.marks[-1].cash, result.marks[-1].realized), (6, -4))
        self.reconcile(result)

    def test_invalid_and_unfunded_orders_leave_balances_unchanged(self):
        data = [bar(index, 100) for index in range(7)]
        result = simulate(
            data,
            Config(10 * ATOMS),
            scheduled(
                {
                    0: Intent("buy", -1),
                    1: Intent("buy", True),
                    2: Intent("buy", ATOMS),
                    3: Intent("sell", ATOMS),
                    4: Intent("sell", None, "stop_target"),
                    5: Intent("buy", None, "limit"),
                }
            ),
        )
        self.assertEqual([order.status for order in result.orders], ["rejected"] * 6)
        self.assertEqual(
            [order.reason for order in result.orders],
            [
                "invalid_quantity",
                "invalid_quantity",
                "insufficient_cash",
                "insufficient_inventory",
                "unsupported_order_type",
                "unsupported_order_type",
            ],
        )
        self.assertTrue(all(order.fill is None for order in result.orders))
        self.assertTrue(
            all(mark.cash == 10 * ATOMS and mark.quantity == 0 for mark in result.marks)
        )
        self.reconcile(result)

    def test_gap_cancels_next_open_and_duplicate_never_books_twice(self):
        data = [bar(0, 100), bar(2, 110), bar(3, 120)]
        result = simulate(
            [data[0], data[0], data[1], data[2], data[2]],
            Config(1_000 * ATOMS),
            scheduled({0: Intent("buy"), 2: Intent("buy", ATOMS)}),
        )
        self.assertEqual(result.duplicates, 2)
        self.assertEqual(
            [(gap.start_ms, gap.end_ms, gap.missing) for gap in result.gaps],
            [(MINUTE, 2 * MINUTE, 1)],
        )
        self.assertEqual(
            (result.orders[0].status, result.orders[0].reason, result.orders[0].at_ms),
            ("cancelled", "missing_open", 2 * MINUTE),
        )
        self.assertEqual(result.orders[1].fill.at_ms, 3 * MINUTE)
        self.assertEqual(result.marks[-1].quantity, ATOMS)
        self.assertEqual(
            [mark.open_ms for mark in result.marks], [0, 2 * MINUTE, 3 * MINUTE]
        )
        self.reconcile(result)
        for broken, reason in [
            ([data[0], bar(0, 101)], "conflicting"),
            ([data[1], data[0]], "ordered"),
            ([replace(data[0], available_ms=MINUTE - 1)], "interval"),
            ([replace(data[0], high_ticks=1)], "OHLC"),
        ]:
            with (
                self.subTest(reason=reason),
                self.assertRaisesRegex(ValueError, reason),
            ):
                simulate(broken, Config(1), scheduled({}))

    def test_next_open_and_future_suffix_leave_preceding_trace_identical(self):
        observations = []

        def strategy(view):
            self.assertTrue(1 <= len(view.history) <= 2)
            self.assertTrue(all(c.available_ms <= view.at_ms for c in view.history))
            observations.append(
                (view.at_ms, tuple(c.close_ticks for c in view.history))
            )
            return Intent("buy", ATOMS) if view.at_ms == MINUTE else None

        config = Config(1_000 * ATOMS, history_bars=2)
        shared = [bar(0, 95, 100), bar(1, 117, 119)]
        left = simulate([*shared, bar(2, 120)], config, strategy)
        first_observations = observations[:2]
        observations.clear()
        right = simulate([*shared, bar(2, 500)], config, strategy)
        self.assertEqual(first_observations, observations[:2])
        self.assertEqual(left.decisions[:2], right.decisions[:2])
        self.assertEqual(left.marks[:2], right.marks[:2])
        self.assertEqual(left.orders, right.orders)
        self.assertEqual(left.orders[0].fill.price_ticks, 117 * ATOMS)
        self.assertEqual(left.orders[0].submitted_ms, left.orders[0].fill.at_ms)
        self.assertNotEqual(left.input_sha256, right.input_sha256)
        self.reconcile(left)
        self.reconcile(right)

    def test_warmup_end_of_data_and_mark_to_market(self):
        result = simulate(
            [bar(0, 99), bar(1, 100), bar(2, 100, 110)],
            Config(1_000 * ATOMS, 10, warmup_bars=2),
            scheduled({0: Intent("buy"), 1: Intent("buy"), 2: Intent("sell")}),
        )
        self.assertEqual(
            [decision.action for decision in result.decisions],
            ["warmup", "submitted", "submitted"],
        )
        self.assertEqual(result.orders[0].status, "filled")
        self.assertEqual(
            (result.orders[1].status, result.orders[1].reason),
            ("cancelled", "end_of_data"),
        )
        self.assertEqual(
            (
                result.marks[-1].equity,
                result.marks[-1].quantity,
                result.marks[-1].realized,
                result.marks[-1].unrealized,
            ),
            (109_890_109_890, 999_000_999, 0, 9_890_109_890),
        )
        self.reconcile(result)

    def test_cli_is_deterministic_and_loads_only_data(self):
        with tempfile.TemporaryDirectory() as scratch:
            spec = Path(scratch) / "run.json"
            request = json.loads(
                Path(__file__).with_name("spot-rising-run.json").read_text()
            )
            spec.write_text(json.dumps(request))
            command = [sys.executable, CLI, spec]
            first = subprocess.check_output(command, timeout=10)
            self.assertEqual(first, subprocess.check_output(command, timeout=10))
            self.assertEqual(json.loads(first)["marks"][-1]["equity"], 119_760_239_760)
            request["orders"].append(request["orders"][0])
            spec.write_text(json.dumps(request))
            invalid = subprocess.run(command, capture_output=True, timeout=10)
            self.assertEqual(invalid.returncode, 2)
            self.assertEqual(invalid.stdout, b"")
            self.assertIn(b"duplicate", invalid.stderr)


if __name__ == "__main__":
    unittest.main()
