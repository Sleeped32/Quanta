"""Exact peak, trough and recovery analysis for chronological equity marks."""

from collections.abc import Iterable, Mapping
from dataclasses import asdict, dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class DrawdownEpisode:
    """One interval below a known peak, closed by recovery or the end of the result."""

    peak_ms: int
    peak_equity: Fraction
    trough_ms: int
    trough_equity: Fraction
    end_ms: int
    recovered_ms: int | None

    @property
    def duration_ms(self) -> int:
        return self.end_ms - self.peak_ms

    @property
    def depth(self) -> Fraction:
        return (self.peak_equity - self.trough_equity) / self.peak_equity

    def payload(self) -> dict:
        """Return timeline references, exact quote amounts and relative depth."""
        return {**asdict(self), "depth": self.depth.as_integer_ratio(), "duration_ms": self.duration_ms}


@dataclass(frozen=True, slots=True)
class DrawdownAnalysis:
    """Episodes plus indices for the largest loss and the longest interval."""

    episodes: tuple[DrawdownEpisode, ...]
    max_depth: Fraction | None
    deepest_index: int | None
    longest_index: int | None

    @property
    def longest_duration_ms(self) -> int | None:
        return self.episodes[self.longest_index].duration_ms if self.longest_index is not None else None

    def payload(self) -> dict:
        """Publish every episode and stable indices for result projections."""
        return {
            "episodes": [episode.payload() for episode in self.episodes],
            "deepestIndex": self.deepest_index,
            "longestIndex": self.longest_index,
        }


def analyze_drawdowns(marks: Iterable[Mapping], starting_equity: Fraction) -> DrawdownAnalysis:
    """Measure peak-to-recovery or end-of-data intervals using exact equity."""
    if starting_equity <= 0:
        return DrawdownAnalysis((), None, None, None)
    peak = starting_equity
    peak_ms = last_ms = None
    trough = None
    episodes = []
    for mark in marks:
        timestamp = mark["at_ms"]
        if last_ms is not None and timestamp < last_ms:
            raise ValueError("Drawdown marks moved backwards.")
        last_ms = timestamp
        equity = Fraction(mark["equity"])
        if peak_ms is None:
            peak_ms = timestamp
        if equity >= peak:
            if trough is not None:
                trough_ms, trough_equity = trough
                episodes.append(DrawdownEpisode(peak_ms, peak, trough_ms, trough_equity, timestamp, timestamp))
                trough = None
            peak, peak_ms = equity, timestamp
        elif trough is None or equity < trough[1]:
            trough = timestamp, equity
    if trough is not None:
        trough_ms, trough_equity = trough
        episodes.append(DrawdownEpisode(peak_ms, peak, trough_ms, trough_equity, last_ms, None))
    if not episodes:
        return DrawdownAnalysis((), Fraction(0), None, None)
    deepest = max(range(len(episodes)), key=lambda index: episodes[index].depth)
    longest = max(range(len(episodes)), key=lambda index: episodes[index].duration_ms)
    return DrawdownAnalysis(tuple(episodes), episodes[deepest].depth, deepest, longest)
