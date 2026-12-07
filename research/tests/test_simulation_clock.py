import unittest
from quanta_research.simulation_clock import CloseEvent, OpenEvent, market_events
from test_market_quality import INSTRUMENT, candle


class ClockTests(unittest.TestCase):
    def test_delayed_closes_tie_and_gaps(self):
        rows = [dict(candle(0), availableTimeMs=120000), candle(60000), candle(120000), candle(300000)]
        events = market_events(INSTRUMENT, 60000, rows)
        self.assertEqual([e.time_ms for e in events], [0,60000,120000,120000,120000,180000,300000,360000])
        self.assertEqual([type(e) for e in events[2:5]], [CloseEvent,CloseEvent,OpenEvent])
        self.assertEqual([e.candle["openTimeMs"] for e in events[2:4]], [0,60000])
        self.assertFalse(hasattr(events[0], "candle"))
        rows[0]["close"] = "9"
        self.assertEqual(events[2].candle["close"], "1")
        with self.assertRaises(TypeError):
            events[2].candle["close"] = "9"

    def test_invalid_input(self):
        for rows in ([candle(0),candle(0)], [candle(120000),candle(0)], [candle(0,False)]):
            with self.assertRaises(ValueError):
                market_events(INSTRUMENT, 60000, rows)
