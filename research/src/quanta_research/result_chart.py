"""Bounded analytical chart projection over verified replay marks."""

from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

from quanta_research.backtest_worker import reopen_result

CHART_BUCKETS = 64
MAX_CHART_POINTS = CHART_BUCKETS * 3 + 2


@dataclass(frozen=True, slots=True)
class _Point:
    at_ms: int
    equity: str
    value: Fraction
    drawdown: Fraction | None

    def payload(self) -> dict:
        return {
            "at_ms": self.at_ms, "equity": self.equity,
            "drawdown": self.drawdown.as_integer_ratio() if self.drawdown is not None else None,
        }


def _sample(points: list[_Point]) -> list[_Point]:
    if len(points) <= MAX_CHART_POINTS:
        return points
    sampled = [points[0]]
    interior = len(points) - 2
    for bucket in range(CHART_BUCKETS):
        first = 1 + interior * bucket // CHART_BUCKETS
        end = 1 + interior * (bucket + 1) // CHART_BUCKETS
        candidates = points[first:end]
        low = min(candidates, key=lambda point: point.value)
        high = max(candidates, key=lambda point: point.value)
        deepest = max(candidates, key=lambda point: point.drawdown or Fraction(0))
        sampled.extend(sorted({low, high, deepest}, key=lambda point: point.at_ms))
    sampled.append(points[-1])
    return sampled


def chart_projection(root: Path, key: str) -> dict:
    """Return the first and last marks and preserve local extrema within a fixed point budget."""
    result = reopen_result(root / "experiments", key)
    peak = initial = Fraction(result["config"]["initial_cash"])
    points = []
    for mark in result["marks"]:
        value = Fraction(mark["equity"])
        peak = max(peak, value)
        point = _Point(mark["at_ms"], mark["equity"], value, (peak - value) / peak if initial > 0 else None)
        if points and points[-1].at_ms == point.at_ms:
            points[-1] = point
        else:
            points.append(point)
    return {"total": len(points), "points": [point.payload() for point in _sample(points)]}
