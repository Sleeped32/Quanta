"""Audit the source order and observed coverage of one spot candle series."""

from collections.abc import Iterable
from dataclasses import dataclass

from quanta_research.market_data import parse_market_record, validate_candle_for_instrument


@dataclass(frozen=True, slots=True)
class Issue:
    kind: str
    row: int
    detail: str


@dataclass(frozen=True, slots=True)
class QualityReport:
    rows: int
    unique_opens: int
    issues: tuple[Issue, ...]
    gaps: tuple[tuple[int, int], ...]  # Half-open UTC millisecond ranges.


def audit_sequence(metadata: object, timeframe_ms: int, records: Iterable[object]) -> QualityReport:
    """Report row indexes in input order and internal gaps in chronological order."""
    instrument = parse_market_record(metadata)
    if instrument["kind"] != "instrument" or type(timeframe_ms) is not int or timeframe_ms <= 0:
        raise ValueError("Expected an instrument and a positive integer timeframe.")
    first_rows: dict[int, int] = {}
    issues = []
    latest = None
    rows = 0
    for index, raw in enumerate(records):
        rows += 1
        try:
            candle = parse_market_record(raw)
            if candle["kind"] != "candle" or candle["timeframeMs"] != timeframe_ms:
                raise ValueError("Unexpected record kind or timeframe.")
            validate_candle_for_instrument(candle, instrument)
        except ValueError as error:
            issues.append(Issue("invalid", index, str(error)))
            continue
        opened = candle["openTimeMs"]
        if opened in first_rows:
            issues.append(Issue("duplicate", index, f"First observed at row {first_rows[opened]}."))
        else:
            first_rows[opened] = index
        if latest is not None and opened < latest:
            issues.append(Issue("out_of_order", index, f"Earlier than observed open {latest}."))
        latest = opened if latest is None else max(latest, opened)
        if not candle["complete"]:
            issues.append(Issue("incomplete", index, "Candle has no final availability."))
    opens = sorted(first_rows)
    gaps = tuple((a + timeframe_ms, b) for a, b in zip(opens, opens[1:]) if b > a + timeframe_ms)
    return QualityReport(rows, len(opens), tuple(issues), gaps)
