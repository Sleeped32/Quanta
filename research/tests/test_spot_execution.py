from decimal import Decimal as D
from fractions import Fraction as F
import unittest

from quanta_research.cost_attribution import attribute_costs
from quanta_research.spot_execution import ExecutionPolicy, SpotAccount
from quanta_research.strategy_runtime import MarketIntent
from quanta_research.simulation_clock import OpenEvent
from test_market_quality import INSTRUMENT


def opening(t, price):
    return OpenEvent(t, "BTCUSDT", "binance", price)


class ExecutionTests(unittest.TestCase):
    def test_costs_rounding_partial_and_full_liquidation(self):
        account = SpotAccount(dict(INSTRUMENT,quantityStep="0.1"),D("100"),ExecutionPolicy(100,100,D(".01")))
        account.orders.submit(MarketIntent("buy",D("2.09")),0)
        account.execute(opening(0,"10"),0)
        fill, = account.fills
        self.assertEqual((fill.price,fill.quantity,fill.gross,fill.fee,fill.slippage),
                         (F("10.1"),2,F("20.20"),F(".21"),F(".20")))
        self.assertEqual(account.cash,F("79.59"))
        self.assertEqual(account.mark("11").equity,F("101.59"))
        account.orders.submit(MarketIntent("sell",D("1")),1)
        account.execute(opening(1,"12"),1)
        self.assertEqual((account.quantity, account.cash, account.basis, account.realized),
                         (1,F("91.35"),F("10.21"),F("1.56")))
        account.orders.submit(MarketIntent("sell"),2)
        account.execute(opening(2,"12"),2)
        self.assertEqual((account.quantity,account.basis,account.cash,account.realized),
                         (0,0,F("103.11"),F("3.11")))
        account.execute(opening(2,"12"),2)
        self.assertEqual(len(account.fills),3)
        costs = attribute_costs(account.fills)
        self.assertEqual((costs.buy_fees, costs.sell_fees), (F(".21"), F(".24")))
        self.assertEqual((costs.buy_slippage, costs.sell_slippage), (F(".20"), F(".24")))
        self.assertEqual((costs.fees, costs.slippage, costs.total), (F(".45"), F(".44"), F(".89")))
        self.assertEqual(costs.total + account.realized, F(4))
        self.assertEqual(attribute_costs([]).total, 0)

    def test_chronology_rejection_and_gap(self):
        account = SpotAccount(INSTRUMENT,D("20"))
        for side,qty in [("buy","3"),("sell","1"),("buy","0.000001")]:
            account.orders.submit(MarketIntent(side,D(qty)),1)
            account.execute(opening(1,"10"),1)
            self.assertEqual(account.orders.orders[-1].status,"rejected")
        account.orders.submit(MarketIntent("buy"),2)
        account.execute(opening(2,"10"),3)
        self.assertIsNotNone(account.orders.pending)
        account.execute(opening(4,"10"),3)
        self.assertEqual(account.orders.orders[-1].reason,"missing_open")
        self.assertEqual((account.cash,account.quantity,len(account.fills)),(20,0,0))
        account.orders.submit(MarketIntent("buy"),5)
        account.execute(opening(5,"10"),5)
        self.assertEqual((account.cash,account.quantity),(0,2))

    def test_close_eligibility_and_end_of_data(self):
        from quanta_research.simulation_clock import market_events
        from test_market_quality import candle
        account = SpotAccount(INSTRUMENT,D("10"))
        _, late = market_events(INSTRUMENT,60000,[dict(candle(0),availableTimeMs=70000)])
        account.submit_at_close(MarketIntent("buy"),late)
        self.assertEqual(account.orders.orders[-1].reason,"missed_eligible_open")
        _, close = market_events(INSTRUMENT,60000,[candle(60000)])
        account.submit_at_close(MarketIntent("buy"),close)
        account.finish(120000)
        self.assertEqual(account.orders.orders[-1].reason,"end_of_data")
        self.assertEqual(account.cash,10)

    def test_position_limit_is_checked_before_booking(self):
        account = SpotAccount(INSTRUMENT,D("100"),ExecutionPolicy(max_position=D("1")))
        account.orders.submit(MarketIntent("buy",D("2")),1)
        account.execute(opening(1,"10"),1)
        self.assertEqual(account.orders.orders[-1].reason,"position_limit")
        self.assertEqual((account.cash,account.quantity,account.basis,account.fills),(100,0,0,[]))
