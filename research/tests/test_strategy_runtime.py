import unittest
from decimal import Decimal
from unittest.mock import Mock
from quanta_research.simulation_clock import market_events
from quanta_research.strategy_runtime import MarketIntent, Portfolio, StrategyView, decide
from test_market_quality import INSTRUMENT, candle


class StrategyTests(unittest.TestCase):
    def test_strategy_outputs_and_invalid_history(self):
        _, first, _, second = market_events(INSTRUMENT, 60000, [candle(0),candle(60000)])
        account = Portfolio(Decimal("20"), Decimal(0))
        view = StrategyView(first, (first,), account)
        for output in (MarketIntent("buy", Decimal("0.01")), MarketIntent("sell"), None):
            strategy = Mock()
            strategy.on_close.return_value = output
            self.assertEqual(decide(strategy, view), output)
        with self.assertRaises(ValueError):
            decide(Mock(), view)
        strategy = Mock()
        with self.assertRaises(ValueError):
            decide(strategy, StrategyView(first, (second,), account))
        strategy.on_close.assert_not_called()

    def test_invalid_amounts(self):
        for value in (Decimal("NaN"), Decimal("Infinity"), Decimal(0), Decimal("-1"), 0.1):
            with self.assertRaises(ValueError):
                MarketIntent("buy", value)
