import unittest
from quanta_research.sim_orders import OrderBook
from quanta_research.strategy_runtime import MarketIntent


class OrderTests(unittest.TestCase):
    def test_lifecycle_and_invalid_transitions(self):
        book = OrderBook()
        intent = MarketIntent("buy")
        for i,(state,reason) in enumerate([("filled",None),("cancelled","gap"),("rejected","cash")],1):
            order = book.submit(intent,i*10)
            self.assertEqual(order.id,i)
            with self.assertRaises(ValueError):
                book.submit(intent,i*10)
            with self.assertRaises(ValueError):
                book.resolve(i,state,i*10-1,reason)
            terminal = book.resolve(i,state,i*10+1,reason)
            self.assertEqual((order.status, terminal.status),("pending",state))
            with self.assertRaises(ValueError):
                book.resolve(i,state,i*10+1,reason)
        self.assertEqual(len(book.orders),3)
