"""Single-instrument simulated market order lifecycle."""

from dataclasses import dataclass, replace
from typing import Literal

from quanta_research.strategy_runtime import MarketIntent


@dataclass(frozen=True, slots=True)
class SimOrder:
    id: int
    intent: MarketIntent
    submitted_ms: int
    status: Literal["pending", "filled", "cancelled", "rejected"] = "pending"
    resolved_ms: int | None = None
    reason: str | None = None


class OrderBook:
    """One pending order; immutable snapshots retain each terminal outcome."""
    def __init__(self):
        self._orders: list[SimOrder] = []

    @property
    def orders(self):
        return tuple(self._orders)

    @property
    def pending(self):
        if self._orders and self._orders[-1].status == "pending":
            return self._orders[-1]
        return None

    def submit(self, intent, at_ms):
        if self.pending is not None:
            raise ValueError("A simulated order is pending.")
        previous = self._orders[-1].resolved_ms if self._orders else 0
        if not isinstance(intent, MarketIntent) or type(at_ms) is not int or at_ms < previous:
            raise ValueError("Invalid simulated order submission.")
        order = SimOrder(len(self._orders) + 1, intent, at_ms)
        self._orders.append(order)
        return order

    def resolve(self, order_id, status, at_ms, reason=None):
        order = self.pending
        if order is None or order.id != order_id:
            raise ValueError("No matching pending order.")
        if (status not in ("filled", "cancelled", "rejected") or type(at_ms) is not int
                or at_ms < order.submitted_ms or (status != "filled" and not reason)):
            raise ValueError("Invalid terminal transition.")
        terminal = replace(order, status=status, resolved_ms=at_ms, reason=reason)
        self._orders[-1] = terminal
        return terminal
