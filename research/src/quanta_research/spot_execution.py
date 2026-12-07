"""Exact spot settlement on explicit price, quantity and quote increments."""

from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from math import ceil, floor

from quanta_research.market_data import parse_market_record
from quanta_research.sim_orders import OrderBook
from quanta_research.simulation_clock import OpenEvent


@dataclass(frozen=True, slots=True)
class ExecutionPolicy:
    fee_bps: int = 0
    slippage_bps: int = 0
    quote_atom: Decimal = Decimal("0.00000001")

    max_position: Decimal | None = None

    def __post_init__(self):
        if self.max_position is not None and (not isinstance(self.max_position, Decimal) or not self.max_position.is_finite() or self.max_position <= 0):
            raise ValueError("Invalid maximum spot position.")
        if any(type(x) is not int or not 0 <= x < 10000 for x in (self.fee_bps,self.slippage_bps)):
            raise ValueError("Costs must be integer basis points in [0,10000).")
        if not isinstance(self.quote_atom,Decimal) or not self.quote_atom.is_finite() or self.quote_atom <= 0:
            raise ValueError("Expected a positive quote increment.")


@dataclass(frozen=True, slots=True)
class Fill:
    order_id: int
    at_ms: int
    side: str
    reference: Fraction
    price: Fraction
    quantity: Fraction
    gross: Fraction
    fee: Fraction
    slippage: Fraction
    realized: Fraction


@dataclass(frozen=True, slots=True)
class Equity:
    cash: Fraction
    quantity: Fraction
    cost_basis: Fraction
    realized: Fraction
    unrealized: Fraction
    equity: Fraction


class SpotAccount:
    def __init__(self, instrument, cash, policy=ExecutionPolicy()):
        self.instrument = parse_market_record(instrument)
        if self.instrument["kind"] != "instrument" or not isinstance(cash, Decimal) or not cash.is_finite() or cash < 0:
            raise ValueError("Invalid spot account.")
        self.policy = policy
        self.atom = Fraction(policy.quote_atom)
        self.tick = Fraction(self.instrument["priceTick"])
        self.step = Fraction(self.instrument["quantityStep"])
        self.cash = Fraction(cash)
        if (self.cash / self.atom).denominator != 1:
            raise ValueError("Initial cash must be representable in quote atoms.")
        self.quantity = self.basis = self.realized = Fraction(0)
        self.orders = OrderBook()
        self.fills: list[Fill] = []
        self._expected_ms = None

    def submit_at_close(self, intent, trigger):
        expected = trigger.candle["closeTimeMs"]
        order = self.orders.submit(intent, trigger.time_ms)
        if expected < trigger.time_ms:
            self.orders.resolve(order.id, "cancelled", trigger.time_ms, "missed_eligible_open")
        else:
            self._expected_ms = expected
        return order.id

    def consume_open(self, event):
        if self.orders.pending is not None:
            self.execute(event, self._expected_ms)

    def finish(self, at_ms):
        if self.orders.pending is not None:
            self.orders.resolve(self.orders.pending.id, "cancelled", at_ms, "end_of_data")

    def execute(self, event: OpenEvent, expected_ms: int):
        order = self.orders.pending
        if order is None:
            return
        if (event.venue,event.instrument_id) != (self.instrument["venue"], self.instrument["instrumentId"]):
            raise ValueError("Execution instrument mismatch.")
        if event.time_ms < order.submitted_ms or expected_ms < order.submitted_ms:
            raise ValueError("Execution would precede submission.")
        if event.time_ms < expected_ms:
            return
        if event.time_ms > expected_ms:
            self.orders.resolve(order.id,"cancelled",event.time_ms,"missing_open")
            return
        ref = Fraction(event.price)
        if ref <= 0:
            raise ValueError("Invalid open price.")
        buy = order.intent.side == "buy"
        rounding = ceil if buy else floor
        direction = 1 if buy else -1
        price = self.tick * rounding(ref * (10000 + direction*self.policy.slippage_bps) / (10000*self.tick))
        fee_rate = Fraction(self.policy.fee_bps, 10000)
        if order.intent.quantity is not None:
            quantity = Fraction(order.intent.quantity)
        elif buy:
            budget = self.atom * floor(self.cash / ((1+fee_rate)*self.atom))
            quantity = self.step * floor(budget / (price*self.step))
        else:
            quantity = self.quantity
        quantity = self.step * floor(quantity / self.step)
        gross = self.atom * rounding(price*quantity/self.atom)
        fee = self.atom * ceil(gross*fee_rate/self.atom)
        if quantity <= 0 or gross <= 0 or (buy and gross+fee > self.cash) or (not buy and quantity > self.quantity):
            self.orders.resolve(order.id,"rejected",event.time_ms,"insufficient_balance_or_size")
            return
        if buy and self.policy.max_position is not None and self.quantity + quantity > self.policy.max_position:
            self.orders.resolve(order.id, "rejected", event.time_ms, "position_limit")
            return
        realized = Fraction(0)
        if buy:
            cost = gross + fee
            self.basis += cost
            self.cash -= cost
            self.quantity += quantity
        else:
            basis_sold = self.atom * floor(self.basis*quantity/(self.quantity*self.atom))
            self.basis -= basis_sold
            self.quantity -= quantity
            self.cash += gross-fee
            realized = gross-fee-basis_sold
            self.realized += realized
        reference_gross = self.atom * rounding(ref*quantity/self.atom)
        self.fills.append(Fill(order.id,event.time_ms,order.intent.side,ref,price,quantity,gross,fee,
                               direction*(gross-reference_gross),realized))
        self.orders.resolve(order.id,"filled",event.time_ms)

    def mark(self, close):
        price = Fraction(close)
        if price <= 0:
            raise ValueError("Invalid mark price.")
        value = self.atom * floor(self.quantity*price/self.atom)
        return Equity(self.cash,self.quantity,self.basis,self.realized,value-self.basis,self.cash+value)
