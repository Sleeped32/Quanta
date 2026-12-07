from decimal import Decimal
import unittest
from quanta_research.simulation_clock import market_events
from quanta_research.spot_execution import SpotAccount
from quanta_research.spot_exits import ExitPolicy
from quanta_research.strategy_runtime import MarketIntent
from test_market_quality import INSTRUMENT, candle


class ExitTests(unittest.TestCase):
    def test_ambiguous_and_individual_thresholds(self):
        base = dict(candle(0),open="10",close="10",high="12",low="8")
        opening, close = market_events(INSTRUMENT,60000,[base])
        acct=SpotAccount(INSTRUMENT,Decimal("100"))
        self.assertIsNone(ExitPolicy(1000,1000).evaluate(acct,close))
        acct.orders.submit(MarketIntent("buy"),0)
        acct.execute(opening,0)
        for policy,expected in [(ExitPolicy(1000,1000),"stop_loss"),(ExitPolicy(None,1000),"take_profit"),
                                (ExitPolicy(1000,None),"stop_loss")]:
            reason,intent=policy.evaluate(acct,close)
            self.assertEqual((reason,intent.side),(expected,"sell"))
        self.assertIsNone(ExitPolicy(3000,3000).evaluate(acct,close))
        self.assertEqual(len(acct.fills),1)
