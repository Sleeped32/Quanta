"""Bounded Binance public spot history through the market-data-only API."""

import hashlib
import json
import re
from urllib.parse import urlencode
from urllib.request import urlopen

from quanta_research.market_provider import Capabilities, HistoryRequest

_MINUTE = 60_000
_MAX_BYTES = 1_048_576


def _get(resource, **params):
    url = "https://data-api.binance.vision/api/v3/" + resource
    if params:
        url += "?" + urlencode(params)
    with urlopen(url, timeout=15) as response:
        body = response.read(_MAX_BYTES + 1)
    if len(body) > _MAX_BYTES:
        raise ValueError("Oversized Binance response.")
    return body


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
