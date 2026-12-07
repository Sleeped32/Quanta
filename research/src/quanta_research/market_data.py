"""Version 1 records for historical spot market data."""

from decimal import Decimal
import re
from typing import Literal, TypedDict

MARKET_DATA_VERSION = 1
_MAX_SAFE_INTEGER = 9_007_199_254_740_991
_IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]*")
_AMOUNT = re.compile(r"(?:0|[1-9][0-9]*)(?:\.[0-9]*[1-9])?")


class _RecordIdentity(TypedDict):
    version: Literal[1]
    instrumentId: str
    venue: str


class Instrument(_RecordIdentity):
    """Identify a spot instrument and its price and quantity increments."""

    kind: Literal["instrument"]
    marketType: Literal["spot"]
    baseAsset: str
    quoteAsset: str
    priceTick: str
    quantityStep: str


class Candle(_RecordIdentity):
    """Represent an exact OHLCV observation with UTC timing and provenance."""

    kind: Literal["candle"]
    provider: str
    sourceSnapshotId: str
    timeframeMs: int
    openTimeMs: int
    closeTimeMs: int
    availableTimeMs: int | None
    complete: bool
    open: str
    high: str
    low: str
    close: str
    volume: str


MarketRecord = Instrument | Candle
_IDENTITY_FIELDS = {"version", "kind", "instrumentId", "venue"}
_INSTRUMENT_FIELDS = _IDENTITY_FIELDS | {"marketType", "baseAsset", "quoteAsset", "priceTick", "quantityStep"}
_CANDLE_FIELDS = _IDENTITY_FIELDS | {
    "provider", "sourceSnapshotId", "timeframeMs", "openTimeMs", "closeTimeMs", "availableTimeMs",
    "complete", "open", "high", "low", "close", "volume",
}


def market_identifier(value: object) -> str:
    """Validate a v1 market identifier shared by records and provider requests."""
    if not isinstance(value, str) or len(value) > 128 or not _IDENTIFIER.fullmatch(value):
        raise ValueError("Invalid market-data identifier.")
    return value


def _amount(value: object) -> str:
    if not isinstance(value, str) or len(value) > 64 or not _AMOUNT.fullmatch(value):
        raise ValueError("Invalid market-data decimal amount.")
    return value


def _positive_amount(value: object) -> str:
    decimal = _amount(value)
    if decimal == "0":
        raise ValueError("Expected a positive market-data decimal amount.")
    return decimal


def _milliseconds(value: object) -> int:
    if (
        isinstance(value, int | float)
        and not isinstance(value, bool)
        and 0 <= value <= _MAX_SAFE_INTEGER
        and value == int(value)
    ):
        return int(value)
    raise ValueError("Invalid market-data milliseconds.")


def _parse_instrument(value: dict[str, object], identity: _RecordIdentity) -> Instrument:
    if value.keys() != _INSTRUMENT_FIELDS:
        raise ValueError("Unexpected or missing instrument fields.")
    base_asset = market_identifier(value["baseAsset"])
    quote_asset = market_identifier(value["quoteAsset"])
    if value["marketType"] != "spot" or base_asset == quote_asset:
        raise ValueError("Expected a spot instrument with distinct base and quote assets.")
    return {
        **identity,
        "kind": "instrument",
        "marketType": "spot",
        "baseAsset": base_asset,
        "quoteAsset": quote_asset,
        "priceTick": _positive_amount(value["priceTick"]),
        "quantityStep": _positive_amount(value["quantityStep"]),
    }


def _parse_candle(value: dict[str, object], identity: _RecordIdentity) -> Candle:
    if value.keys() != _CANDLE_FIELDS:
        raise ValueError("Unexpected or missing candle fields.")
    timeframe_ms = _milliseconds(value["timeframeMs"])
    open_time_ms = _milliseconds(value["openTimeMs"])
    close_time_ms = _milliseconds(value["closeTimeMs"])
    if timeframe_ms == 0 or close_time_ms - open_time_ms != timeframe_ms:
        raise ValueError("Candle close must be one positive timeframe after open.")

    complete = value["complete"]
    available_time_ms = value["availableTimeMs"]
    if complete is True:
        available_time_ms = _milliseconds(available_time_ms)
        if available_time_ms < close_time_ms:
            raise ValueError("Candle is available before its close.")
    elif complete is not False or available_time_ms is not None:
        raise ValueError("Invalid candle completeness or availability.")

    open_price = _positive_amount(value["open"])
    high = _positive_amount(value["high"])
    low = _positive_amount(value["low"])
    close = _positive_amount(value["close"])
    lower, upper = Decimal(low), Decimal(high)
    if any(not lower <= Decimal(price) <= upper for price in (open_price, close)):
        raise ValueError("Candle open and close must be within its price bounds.")

    return {
        **identity,
        "kind": "candle",
        "provider": market_identifier(value["provider"]),
        "sourceSnapshotId": market_identifier(value["sourceSnapshotId"]),
        "timeframeMs": timeframe_ms,
        "openTimeMs": open_time_ms,
        "closeTimeMs": close_time_ms,
        "availableTimeMs": available_time_ms,
        "complete": complete,
        "open": open_price,
        "high": high,
        "low": low,
        "close": close,
        "volume": _amount(value["volume"]),
    }


def parse_market_record(value: object) -> MarketRecord:
    """Validate a decoded market record and return its canonical JSON representation."""
    if not isinstance(value, dict):
        raise ValueError("Expected a market-data record.")
    if _milliseconds(value.get("version")) != MARKET_DATA_VERSION:
        raise ValueError("Unsupported market-data version.")
    identity: _RecordIdentity = {
        "version": MARKET_DATA_VERSION,
        "instrumentId": market_identifier(value.get("instrumentId")),
        "venue": market_identifier(value.get("venue")),
    }
    match value.get("kind"):
        case "instrument":
            return _parse_instrument(value, identity)
        case "candle":
            return _parse_candle(value, identity)
        case _:
            raise ValueError("Unknown market-data record kind.")


def validate_candle_for_instrument(candle: Candle, instrument: Instrument) -> None:
    """Check the instrument identity of a parsed candle."""
    if candle["instrumentId"] != instrument["instrumentId"] or candle["venue"] != instrument["venue"]:
        raise ValueError("Candle instrument identity does not match its metadata.")
