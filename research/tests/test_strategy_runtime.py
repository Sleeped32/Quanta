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

    def test_close_mean_evaluates_only_ready_new_observations(self):
        from quanta_research.replay_history import close_windows
        from quanta_research.strategy_runtime import CloseMeanStrategy
        rows = [dict(candle(i*60000), high="5", close=str(p)) for i,p in enumerate([1,3,2,2])]
        windows = list(close_windows(market_events(INSTRUMENT,60000,rows),2))
        strategy = CloseMeanStrategy(2)
        flat = Portfolio(Decimal(100),Decimal(0))
        held = Portfolio(Decimal(0),Decimal(2))
        outputs = [decide(strategy,StrategyView(e,h,p)) for (e,h),p in zip(windows,[flat,flat,held,held])]
        self.assertEqual(outputs,[None,MarketIntent("buy"),MarketIntent("sell"),None])
        e,h=windows[2]
        self.assertIsNone(decide(strategy,StrategyView(e,h,flat)))
