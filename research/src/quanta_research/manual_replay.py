"""Settle manual spot orders against an already observed replay prefix."""

from dataclasses import asdict
from decimal import Decimal, localcontext
from fractions import Fraction
import json
import re
import signal
import sys

from quanta_research.simulation_clock import OpenEvent
from quanta_research.spot_execution import SpotAccount
from quanta_research.strategy_runtime import MarketIntent

INITIAL_CASH = Decimal("10000")
MAX_ORDERS = 256
MAX_INPUT_BYTES = 16 * 1024 * 1024


def _decimal_text(value: Decimal | Fraction) -> str:
    """Encode terminating account amounts independently of Decimal's ambient precision."""
    if isinstance(value, Fraction):
        with localcontext() as context:
            context.prec = len(str(abs(value.numerator))) + 4 * len(str(value.denominator))
            value = Decimal(value.numerator) / Decimal(value.denominator)
    return format(value, "f")


def simulate_manual_replay(
    instrument: dict, events: list, submissions: list, clock_ms: int | None, complete: bool,
) -> dict:
    """Replay orders at their cursor positions and settle at the next observed open."""
    if len(submissions) > MAX_ORDERS:
        raise ValueError("The manual order limit for this window has been reached.")
    if not events and submissions:
        raise ValueError("Observe a market event before placing an order.")
    account = SpotAccount(instrument, INITIAL_CASH)
    submissions = iter(submissions)
    order = next(submissions, None)
    mark = None

    for position, event in enumerate(events, start=1):
        timestamp = event["atMs"]
        if event["kind"] == "open":
            mark = event["price"]
            account.execute(
                OpenEvent(timestamp, instrument["instrumentId"], instrument["venue"], mark),
                timestamp,
            )
        else:
            mark = event["candle"]["close"]
        while order is not None and order["position"] == position:
            submitted = order["atMs"]
            quantity = order["quantity"]
            if not re.fullmatch(r"[0-9]{1,16}(\.[0-9]{1,8})?", quantity):
                raise ValueError("Enter a positive base quantity with up to eight decimal places.")
            next_time = events[position]["atMs"] if position < len(events) else clock_ms
            if type(submitted) is not int or not timestamp <= submitted <= next_time:
                raise ValueError("Invalid submission time for this replay position.")
            account.orders.submit(MarketIntent(order["side"], Decimal(quantity)), submitted)
            order = next(submissions, None)
    if order is not None:
        raise ValueError("Invalid manual order position.")
    if complete:
        account.finish(clock_ms)

    equity = account.mark(mark) if mark is not None else None
    orders = [asdict(item) for item in account.orders.orders]
    for item in orders:
        item["intent"]["quantity"] = _decimal_text(item["intent"]["quantity"])
    fills = [
        {key: _decimal_text(value) if isinstance(value, Fraction) else value
         for key, value in asdict(item).items()}
        for item in account.fills
    ]
    return {
        "cash": _decimal_text(account.cash),
        "quantity": _decimal_text(account.quantity),
        "realized": _decimal_text(account.realized),
        "equity": _decimal_text(equity.equity if equity else account.cash),
        "baseAsset": instrument["baseAsset"],
        "quoteAsset": instrument["quoteAsset"],
        "orders": orders,
        "fills": fills,
    }


if __name__ == "__main__":
    signal.alarm(10)
    try:
        body = sys.stdin.buffer.read(MAX_INPUT_BYTES + 1)
        if len(body) > MAX_INPUT_BYTES:
            raise ValueError("The replay context exceeded the manual order size limit.")
        data = json.loads(body)
        result = simulate_manual_replay(
            data["instrument"], data["events"], data["orders"], data["clockMs"], data["complete"],
        )
        print(json.dumps({"valid": True, "account": result}))
    except ValueError as error:
        print(json.dumps({"valid": False, "error": str(error)}))
    except (KeyError, TypeError):
        print(json.dumps({"valid": False, "error": "Invalid manual replay context."}))
