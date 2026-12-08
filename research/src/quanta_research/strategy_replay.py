"""Evaluate a pinned, built-in strategy over the native observed replay prefix."""

from decimal import Decimal
from pathlib import Path

from quanta_research.manual_replay import INITIAL_CASH, _decimal_text, account_snapshot
from quanta_research.simulation_clock import CloseEvent, OpenEvent
from quanta_research.spot_execution import SpotAccount
from quanta_research.strategy_runtime import MarketIntent, Portfolio, StrategyView
from quanta_research.structured_strategy import StructuredEvaluator, compile_strategy

RECENT_ORDERS = 32


def resolve_replay_strategy(root: Path, selection: str, timeframe_ms: int) -> dict:
    """Pin a published graph and confirm its compiler and supported components."""
    if selection == "buy-hold":
        return {"id": selection, "name": "Buy and hold"}
    from quanta_research.strategy_store import StrategyStore

    version = StrategyStore(root).resolve(selection)
    if version["kind"] != "structured":
        raise ValueError("Interactive replay requires a published structured strategy.")
    if timeframe_ms != 60_000:
        raise ValueError("Published structured strategies require a one-minute dataset.")
    plan = compile_strategy(version["definition"])
    if any(node.component is not None for node in plan.nodes):
        raise ValueError("Run strategies with Python components in Results.")
    if plan.revision != version["compiled_revision"]:
        raise ValueError("The published strategy requires a compatible compiler.")
    return {
        "id": selection, "name": version["strategy_id"], "definition": version["definition"],
    }


def simulate_strategy_replay(
    instrument: dict, timeframe_ms: int, events: list, strategy: dict, complete: bool,
    *, signal_after: int | None = None,
) -> dict:
    """Replay in availability order, optionally stopping at the first new order intent."""
    if signal_after is not None and (type(signal_after) is not int or not 0 <= signal_after < len(events)):
        raise ValueError("Invalid signal step cursor.")
    graph = None if strategy["id"] == "buy-hold" else StructuredEvaluator(
        compile_strategy(strategy["definition"]),
    )
    account = SpotAccount(instrument, INITIAL_CASH)
    latest_open = -1
    entered = False
    mark = decision = None
    position = 0
    for position, event in enumerate(events, start=1):
        timestamp = event["atMs"]
        if event["kind"] == "open":
            mark = event["price"]
            account.consume_open(OpenEvent(timestamp, instrument["instrumentId"], instrument["venue"], mark))
            continue

        candle = event["candle"]
        mark = candle["close"]
        trigger = CloseEvent(timestamp, {**candle, "timeframeMs": timeframe_ms})
        intent = None
        if candle["openTimeMs"] <= latest_open:
            reason = "late_observation"
        else:
            latest_open = candle["openTimeMs"]
            if graph is not None:
                balances = Portfolio(Decimal(_decimal_text(account.cash)), Decimal(_decimal_text(account.quantity)))
                reason, intent = graph.evaluate(StrategyView(trigger, (), balances))
            else:
                reason = "hold"
                if not entered:
                    reason, intent = "strategy_signal", MarketIntent("buy")
                    entered = True
            if account.orders.pending is not None:
                reason, intent = "pending_order", None
        if intent is not None:
            account.submit_at_close(intent, trigger)
        decision = {
            "position": position, "atMs": timestamp, "action": intent.side if intent else "hold", "reason": reason,
        }
        if intent is not None and signal_after is not None and position > signal_after:
            break
    if complete and position == len(events) and events:
        account.finish(events[-1]["atMs"])
    return {"account": account_snapshot(account, mark, RECENT_ORDERS), "decision": decision, "position": position}
