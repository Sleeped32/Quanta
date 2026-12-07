"""Normalize decoded spot candle records to completed chronological v1 history."""

from collections.abc import Iterable
from dataclasses import dataclass
import re
from typing import Literal

from quanta_research.market_data import Candle, Instrument, parse_market_record
from quanta_research.market_quality import QualityReport, audit_sequence


@dataclass(frozen=True, slots=True)
class NormalizedHistory:
    instrument: Instrument
    timeframe_ms: int
    candles: tuple[Candle, ...]
    quality: QualityReport


def _milliseconds(value, scale, inclusive=False):
    if type(value) is not int or value < 0:
        raise ValueError("Expected a nonnegative integer epoch timestamp.")
    milliseconds, remainder = divmod((value + int(inclusive)) * scale, 1_000_000)
    if remainder:
        raise ValueError("Timestamp loses precision at millisecond resolution.")
    return milliseconds


def normalize_history(metadata: object, timeframe_ms: int, records: Iterable[object], *,
                      timestamp_unit: Literal["s", "ms", "us", "ns"] = "ms",
                      inclusive_close: bool = False) -> NormalizedHistory:
    """Accept v1 field names, fixed-point text and explicitly declared epoch units."""
    instrument = parse_market_record(metadata)
    scales = {"s": 1_000_000_000, "ms": 1_000_000, "us": 1_000, "ns": 1}
    if instrument["kind"] != "instrument" or timestamp_unit not in scales:
        raise ValueError("Expected instrument metadata and a supported epoch unit.")
    scale = scales[timestamp_unit]
    parsed = []
    for index, raw in enumerate(records):
        if not isinstance(raw, dict):
            raise ValueError(f"Row {index}: expected a candle object.")
        row = raw.copy()
        try:
            for key in ("openTimeMs", "closeTimeMs", "availableTimeMs"):
                if key == "availableTimeMs" and row.get(key) is None:
                    continue
                row[key] = _milliseconds(row[key], scale, key == "closeTimeMs" and inclusive_close)
            for key in ("open", "high", "low", "close", "volume"):
                value = row[key]
                if not isinstance(value, str) or not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", value):
                    raise ValueError("Expected fixed-point decimal text.")
                whole, _, fraction = value.partition(".")
                row[key] = ((whole.lstrip("0") or "0") + "." + fraction.rstrip("0")).rstrip(".")
            candle = parse_market_record(row)
            if candle["kind"] != "candle":
                raise ValueError("Expected a candle.")
            parsed.append(candle)
        except (KeyError, ValueError) as error:
            raise ValueError(f"Row {index}: {error}") from error
    report = audit_sequence(instrument, timeframe_ms, parsed)
    by_open = {}
    for issue in report.issues:
        if issue.kind == "invalid":
            raise ValueError(f"Row {issue.row}: {issue.detail}")
    for index, candle in enumerate(parsed):
        opened = candle["openTimeMs"]
        if opened in by_open and by_open[opened] != candle:
            raise ValueError(f"Row {index}: conflicting candles at {opened}.")
        by_open[opened] = candle
    candles = tuple(by_open[t] for t in sorted(by_open) if by_open[t]["complete"])
    return NormalizedHistory(instrument, timeframe_ms, candles, report)
