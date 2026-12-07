from contextlib import ExitStack
from io import BytesIO
import unittest
from unittest.mock import call, patch
from urllib.error import HTTPError, URLError

from quanta_research import binance_spot as adapter


def http_error(code, seconds=None):
    headers = {} if seconds is None else {"Retry-After": seconds}
    return HTTPError("https://example.invalid", code, "fixture", headers, BytesIO())


def response(body, length=None):
    stream = BytesIO(body)
    stream.headers = {} if length is None else {"Content-Length": str(length)}
    return stream


class RetryTests(unittest.TestCase):
    def setUp(self):
        stack = self.enterContext(ExitStack())
        self.open = stack.enter_context(patch.object(adapter, "urlopen"))
        self.sleep = stack.enter_context(patch.object(adapter.time, "sleep"))
        stack.enter_context(patch.object(adapter, "_cooldown_until", 0.0))
        self.now = 100.0
        stack.enter_context(patch.object(adapter.time, "monotonic", side_effect=lambda: self.now))
        self.sleep.side_effect = self.advance

    def advance(self, seconds):
        self.now += seconds

    def test_rate_limit_then_partial_body_then_success(self):
        broken = response(b"partial", 20)
        self.open.side_effect = [http_error(429, "4"), broken, response(b"complete")]
        self.assertEqual(adapter._get("klines", limit=1), b"complete")
        self.assertEqual(self.sleep.call_args_list, [call(4), call(2)])
        self.assertEqual(self.open.call_args_list, [self.open.call_args] * 3)
        self.assertTrue(broken.closed)

    def test_exhaustion_preserves_final_error(self):
        final = http_error(503)
        self.open.side_effect = [URLError(TimeoutError()), http_error(502), final]
        with self.assertRaises(HTTPError) as caught:
            adapter._get("exchangeInfo")
        self.assertIs(caught.exception, final)
        self.assertEqual(self.sleep.call_args_list, [call(1), call(2)])
        self.assertEqual(self.open.call_count, 3)

    def test_long_cooldown_blocks_later_calls_until_expiry(self):
        self.open.side_effect = [http_error(429, "120"), response(b"ok")]
        with self.assertRaises(HTTPError):
            adapter._get("klines")
        with self.assertRaises(adapter.BinanceCooldown):
            adapter._get("time")
        self.sleep.assert_not_called()
        self.assertEqual(self.open.call_count, 1)
        self.advance(120)
        self.assertEqual(adapter._get("time"), b"ok")

    def test_permanent_errors_and_bans_stop_immediately(self):
        for code in (400, 403, 418):
            with self.subTest(code=code):
                self.open.side_effect = http_error(code, "5")
                with self.assertRaises(HTTPError):
                    adapter._get("time")
                self.open.assert_called_once()
                self.open.reset_mock()
        self.sleep.assert_not_called()
