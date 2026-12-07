"""Bounded Binance public spot history through the market-data-only API."""

import hashlib
from http.client import IncompleteRead
import json
import re
import socket
import threading
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen

from quanta_research.market_provider import Capabilities, HistoryRequest

_MINUTE = 60_000
_MAX_BYTES = 1_048_576


_MAX_ATTEMPTS = 3
_MAX_WAIT_SECONDS = 30
_cooldown_until = 0.0
_cooldown_lock = threading.Lock()


class BinanceCooldown(RuntimeError):
    """The public host has requested a pause shared by reads in this process."""


def _record_cooldown(seconds):
    global _cooldown_until
    with _cooldown_lock:
        _cooldown_until = max(_cooldown_until, time.monotonic() + seconds)


def _read_body(url):
    with urlopen(url, timeout=15) as response:
        body = response.read(_MAX_BYTES + 1)
        length = response.headers.get("Content-Length")
        if length is not None and len(body) <= _MAX_BYTES and len(body) < int(length):
            raise IncompleteRead(body, int(length) - len(body))
    if len(body) > _MAX_BYTES:
        raise ValueError("Oversized Binance response.")
    return body


def _get(resource, **params):
    url = "https://data-api.binance.vision/api/v3/" + resource
    if params:
        url += "?" + urlencode(params)
    for attempt in range(_MAX_ATTEMPTS):
        with _cooldown_lock:
            remaining = _cooldown_until - time.monotonic()
        if remaining > 0:
            raise BinanceCooldown(f"Binance cooldown active for {remaining:.1f} more seconds.")
        delay = 2 ** attempt
        try:
            return _read_body(url)
        except HTTPError as error:
            error.close()
            if error.code not in (408, 418, 429, 500, 502, 503, 504):
                raise
            # Binance specifies Retry-After in whole seconds.
            header = error.headers.get("Retry-After", "").strip()
            if header and not re.fullmatch(r"[0-9]+", header):
                if error.code in (418, 429):
                    _record_cooldown(120)
                raise
            if header:
                delay = max(delay, float(header))
            if error.code in (418, 429):
                if error.code == 418 and not header:
                    delay = max(delay, 120)
                _record_cooldown(delay)
            if error.code == 418 or delay > _MAX_WAIT_SECONDS or attempt + 1 == _MAX_ATTEMPTS:
                raise
        except URLError as error:
            reason = error.reason
            transient = (isinstance(reason, (TimeoutError, ConnectionError))
                         or isinstance(reason, socket.gaierror) and reason.errno == socket.EAI_AGAIN)
            if not transient or attempt + 1 == _MAX_ATTEMPTS:
                raise
        except (TimeoutError, ConnectionError, IncompleteRead):
            if attempt + 1 == _MAX_ATTEMPTS:
                raise
        time.sleep(delay)


def _amount(value):
    if not isinstance(value, str) or not re.fullmatch(r"(0|[1-9][0-9]*)(\.[0-9]+)?", value):
        raise ValueError("Invalid Binance decimal.")
    return value.rstrip("0").rstrip(".") if "." in value else value


class BinanceSpotProvider:
    """One-minute BTCUSDT reads with exchange-reported spot increments."""

    capabilities = Capabilities("binance-spot-rest", (_MINUTE,), 1000)

    def instrument(self, venue: str, instrument_id: str):
        if (venue, instrument_id) != ("binance", "BTCUSDT"):
            return None
        payload = json.loads(_get("exchangeInfo", symbol=instrument_id))
        try:
            symbol, = payload["symbols"]
            if (symbol["symbol"] != instrument_id or symbol["isSpotTradingAllowed"] is not True
                    or (symbol["baseAsset"], symbol["quoteAsset"]) != ("BTC", "USDT")):
                raise ValueError("Unexpected Binance spot instrument.")
            filters = {item["filterType"]: item for item in symbol["filters"]}
            return {
                "version": 1, "kind": "instrument", "marketType": "spot", "venue": venue,
                "instrumentId": instrument_id, "baseAsset": "BTC", "quoteAsset": "USDT",
                "priceTick": _amount(filters["PRICE_FILTER"]["tickSize"]),
                "quantityStep": _amount(filters["LOT_SIZE"]["stepSize"]),
            }
        except (KeyError, TypeError) as exc:
            raise ValueError("Malformed Binance instrument metadata.") from exc

    def candles(self, request: HistoryRequest):
        first = -(-request.start_ms // _MINUTE) * _MINUTE
        end = min(request.end_ms, request.as_of_ms)
        if first + _MINUTE > end:
            return
        # An as-of time in the future cannot make an active exchange bar final.
        clock = json.loads(_get("time"))
        if not isinstance(clock, dict) or type(clock.get("serverTime")) is not int:
            raise ValueError("Malformed Binance server clock.")
        count = (min(end, clock["serverTime"]) - first) // _MINUTE
        if count <= 0:
            return
        last = first + (count - 1) * _MINUTE
        body = _get("klines", symbol=request.instrument_id, interval="1m",
                    startTime=first, endTime=last, limit=count)
        rows = json.loads(body)
        if not isinstance(rows, list) or len(rows) > count:
            raise ValueError("Unexpected Binance kline response.")
        snapshot = "sha256:" + hashlib.sha256(body).hexdigest()
        for row in rows:
            if not isinstance(row, list) or len(row) != 12:
                raise ValueError("Malformed Binance kline.")
            opened, closed = row[0], row[6]
            if (type(opened) is not int or type(closed) is not int or opened % _MINUTE
                    or not first <= opened <= last or closed != opened + _MINUTE - 1):
                raise ValueError("Invalid Binance kline timestamps.")
            yield {
                "version": 1, "kind": "candle", "venue": request.venue,
                "instrumentId": request.instrument_id, "provider": self.capabilities.provider,
                "sourceSnapshotId": snapshot, "timeframeMs": _MINUTE, "openTimeMs": opened,
                "closeTimeMs": closed + 1, "availableTimeMs": closed + 1, "complete": True,
                **dict(zip(("open", "high", "low", "close", "volume"), map(_amount, row[1:6]))),
            }
