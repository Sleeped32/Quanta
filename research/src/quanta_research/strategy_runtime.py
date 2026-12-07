"""Trusted close-driven strategy boundary for historical spot simulation."""

from dataclasses import dataclass
from decimal import Decimal
from typing import Literal, Protocol

from quanta_research.simulation_clock import CloseEvent


@dataclass(frozen=True, slots=True)
class Portfolio:
    cash: Decimal
    quantity: Decimal

    def __post_init__(self):
        for value in (self.cash, self.quantity):
            if not isinstance(value, Decimal) or not value.is_finite() or value < 0:
                raise ValueError("Expected finite nonnegative spot balances.")


@dataclass(frozen=True, slots=True)
class StrategyView:
    trigger: CloseEvent
    history: tuple[CloseEvent, ...]
    portfolio: Portfolio


@dataclass(frozen=True, slots=True)
class MarketIntent:
    side: Literal["buy", "sell"]
    quantity: Decimal | None = None

    def __post_init__(self):
        if self.side not in ("buy", "sell"):
            raise ValueError("Unsupported spot intent side.")
        if self.quantity is not None and (
                not isinstance(self.quantity, Decimal) or not self.quantity.is_finite() or self.quantity <= 0):
            raise ValueError("Expected a finite positive base quantity.")


class Strategy(Protocol):
    def on_close(self, view: StrategyView) -> MarketIntent | None:
        """Return one simulated intent or abstain at this observation."""
        ...


def decide(strategy: Strategy, view: StrategyView) -> MarketIntent | None:
    if any(event.time_ms > view.trigger.time_ms for event in view.history):
        raise ValueError("History contains a future observation.")
    intent = strategy.on_close(view)
    if intent is not None and not isinstance(intent, MarketIntent):
        raise ValueError("Unexpected strategy return type.")
    return intent
