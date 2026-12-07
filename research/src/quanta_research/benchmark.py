"""Comparable buy-and-hold facts from the independently settled reference account."""

from collections.abc import Sequence
from dataclasses import dataclass
from fractions import Fraction

from quanta_research.drawdown_analysis import analyze_drawdowns
from quanta_research.spot_execution import SpotAccount


@dataclass(frozen=True, slots=True)
class Benchmark:
    equity: Fraction
    net_pnl: Fraction
    net_return: Fraction | None
    drawdown: Fraction | None
    fees: Fraction
    fills: int
    entry_ms: int | None
    entry_outcome: str | None
    entry_reason: str | None

    def payload(self) -> dict:
        return {
            "strategy": "buy-hold", "equity": self.equity, "fills": self.fills, "fees": self.fees,
            "entryMs": self.entry_ms, "entryOutcome": self.entry_outcome, "entryReason": self.entry_reason,
        }


def summarize_benchmark(account: SpotAccount, marks: Sequence[dict], initial: Fraction) -> Benchmark:
    equity = marks[-1]["equity"] if marks else initial
    pnl = equity - initial
    orders = account.orders.orders
    entry = orders[0] if orders else None
    return Benchmark(
        equity, pnl, pnl / initial if initial else None, analyze_drawdowns(marks, initial).max_depth,
        sum((fill.fee for fill in account.fills), Fraction(0)), len(account.fills),
        account.fills[0].at_ms if account.fills else None, entry.status if entry else None, entry.reason if entry else None,
    )
