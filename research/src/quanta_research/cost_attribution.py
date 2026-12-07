"""Execution costs attributed to the side of each settled spot fill."""

from collections.abc import Iterable
from dataclasses import dataclass
from fractions import Fraction

from quanta_research.spot_execution import Fill


@dataclass(frozen=True, slots=True)
class ExecutionCosts:
    buy_fees: Fraction = Fraction(0)
    sell_fees: Fraction = Fraction(0)
    buy_slippage: Fraction = Fraction(0)
    sell_slippage: Fraction = Fraction(0)

    @property
    def fees(self) -> Fraction:
        return self.buy_fees + self.sell_fees

    @property
    def slippage(self) -> Fraction:
        return self.buy_slippage + self.sell_slippage

    @property
    def total(self) -> Fraction:
        return self.fees + self.slippage


def attribute_costs(fills: Iterable[Fill]) -> ExecutionCosts:
    fees = {"buy": Fraction(0), "sell": Fraction(0)}
    slippage = fees.copy()
    for fill in fills:
        fees[fill.side] += fill.fee
        slippage[fill.side] += fill.slippage
    return ExecutionCosts(fees["buy"], fees["sell"], slippage["buy"], slippage["sell"])
