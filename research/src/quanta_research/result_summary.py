"""Bounded desktop projection of a verified experiment artifact."""

from collections import Counter
import json
from pathlib import Path
import re
import sys

from quanta_research.backtest_worker import reopen_result
from quanta_research.metric_registry import COMPATIBLE_METRIC_REGISTRIES, metric_catalog
from quanta_research.research_observations import research_observations
from quanta_research.result_chart import chart_projection


def _drawdown_links(result: dict, episodes: tuple[dict | None, ...]) -> tuple[dict | None, ...]:
    targets = {(episode["trough_ms"], episode["trough_equity"]) for episode in episodes if episode is not None}
    sources = {}
    for mark in result["marks"]:
        key = (mark["at_ms"], mark["equity"])
        if key in targets and key not in sources:
            sources[key] = mark.get("source_open_ms")
    return tuple(
        {**episode, "trough_source_open_ms": sources.get((episode["trough_ms"], episode["trough_equity"]))}
        if episode is not None else None for episode in episodes
    )


def summary(root,key):
    result=reopen_result(root/"experiments",key)
    version = result.get("metricRegistryVersion")
    definitions = [metric for metric in metric_catalog() if metric["key"] in result["metrics"]]
    drawdown_analysis = result.get("drawdownAnalysis")
    drawdowns = None
    if drawdown_analysis is not None:
        episodes = drawdown_analysis["episodes"]
        deepest = drawdown_analysis["deepestIndex"]
        longest = drawdown_analysis["longestIndex"]
        deepest_row, longest_row, open_row = _drawdown_links(result, (
            episodes[deepest] if deepest is not None else None,
            episodes[longest] if longest is not None else None,
            episodes[-1] if episodes and episodes[-1]["recovered_ms"] is None else None,
        ))
        drawdowns = {
            "count": len(episodes), "deepest": deepest_row, "longest": longest_row, "open": open_row,
        }
    trade_statistics = result.get("tradeStatistics")
    trade_projection = ({key: trade_statistics[key] for key in ("wins", "losses", "flat", "open_position")}
                        if trade_statistics is not None else None)
    excursions = result.get("tradeExcursions")
    excursion_projection = {"open": excursions["open"]} if excursions is not None else None
    regimes = result.get("marketRegimes")
    regime_projection = None
    if regimes is not None:
        samples = regimes["samples"]
        regime_projection = {
            "policy": regimes["policy"], "latest": samples[-1] if samples else None,
            "trendCounts": regimes["trendCounts"], "volatilityCounts": regimes["volatilityCounts"],
        }
    diagnostics = signal_diagnostics(result)
    return {"id":key,"benchmark":result.get("benchmark"),"config":result["config"],"metrics":result["metrics"],
            "metricRegistryVersion":version, "quoteAsset":result.get("quoteAsset"), "drawdowns":drawdowns,
            "returnDistribution":result.get("returnDistribution"), "tradeStatistics":trade_projection,
            "tradeExcursions":excursion_projection, "tradeStreaks":result.get("tradeStreaks"), "marketRegimes":regime_projection,
            "regimePerformance":result.get("regimePerformance"),
            "profitConcentration":result.get("profitConcentration"),
            "signalDiagnostics":diagnostics, "observations":research_observations(result, diagnostics),
            "metricDefinitions": definitions if version in COMPATIBLE_METRIC_REGISTRIES else [],
            "decisions":len(result["decisions"]),"orders":len(result["orders"]),
            "fillCount":len(result["fills"]),"recentFills":result["fills"][-10:]}


DECISION_PAGE_SIZE = 24
TRADE_PAGE_SIZE = 24
DECISION_FILTERS = ("all", "filled", "rejected", "cancelled", "no_order", "pending")
DIAGNOSTIC_OUTCOMES = ("rejected", "cancelled", "no_order")
DIAGNOSTIC_REASON_LIMIT = 12


def _joined_decisions(result: dict):
    orders = {order["id"]: order for order in result["orders"]}
    for index, decision in enumerate(result["decisions"]):
        order_id = decision["order_id"]
        order = orders[order_id] if order_id is not None else None
        outcome = order["status"] if order is not None else "no_order"
        yield index, decision, order, outcome


def _diagnostic_reason(decision: dict, order: dict | None) -> str:
    return (order["reason"] or "unspecified") if order is not None else decision["reason"]


def signal_diagnostics(result: dict) -> dict:
    """Count actions, outcomes and decision or settlement reasons from the saved journal."""
    actions: Counter[str] = Counter()
    outcomes: Counter[str] = Counter()
    reasons: dict[str, Counter[str]] = {outcome: Counter() for outcome in DIAGNOSTIC_OUTCOMES}
    for _, decision, order, outcome in _joined_decisions(result):
        actions[decision["action"]] += 1
        outcomes[outcome] += 1
        if outcome in reasons:
            reasons[outcome][_diagnostic_reason(decision, order)] += 1
    return {
        "actions": dict(actions), "outcomes": dict(outcomes),
        "reasons": {
            outcome: [{"reason": reason, "count": count}
                      for reason, count in sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:DIAGNOSTIC_REASON_LIMIT]]
            for outcome, counts in reasons.items()
        },
    }


def decision_page(root: Path, key: str, offset: int, outcome: str, reason: str | None = None) -> dict:
    """Read one page of saved decisions joined to actual simulated order outcomes."""
    if type(offset) is not int or offset < 0 or outcome not in DECISION_FILTERS:
        raise ValueError("Invalid signal inspection page.")
    if reason is not None and not re.fullmatch(r"[a-z0-9_]{1,64}", reason):
        raise ValueError("Invalid signal reason filter.")
    result = reopen_result(root / "experiments", key)
    rows = []
    total = 0
    for index, decision, order, state in _joined_decisions(result):
        if outcome != "all" and outcome != state:
            continue
        if reason is not None and reason != _diagnostic_reason(decision, order):
            continue
        if offset <= total < offset + DECISION_PAGE_SIZE:
            rows.append({
                "index": index,
                "at_ms": decision["at_ms"],
                "source_open_ms": decision["source_open_ms"],
                "action": decision["action"],
                "reason": decision["reason"],
                "order_id": decision["order_id"],
                "outcome": state,
                "settlement_reason": order["reason"] if order else None,
                "resolved_ms": order["resolved_ms"] if order else None,
            })
        total += 1
    return {"offset": offset, "total": total, "rows": rows}


def _trade_row(result: dict, index: int, trade: dict) -> dict:
    entry_id, exit_id = trade["order_ids"][0], trade["order_ids"][-1]
    excursions = result.get("tradeExcursions")
    excursion = excursions["closed"][index] if excursions is not None else None
    if excursion is not None and (excursion["entry_order_id"], excursion["exit_order_id"]) != (entry_id, exit_id):
        raise ValueError("Trade and excursion references do not match.")
    return {
        "index": index, "entry_ms": trade["entry_ms"], "exit_ms": trade["exit_ms"],
        "duration_ms": trade.get("duration_ms", trade["exit_ms"] - trade["entry_ms"]),
        "entry_order_id": entry_id, "exit_order_id": exit_id,
        "net_pnl": trade["net_pnl"], "fill_count": len(trade["order_ids"]), "excursion": excursion,
    }


def trade_page(root: Path, key: str, offset: int) -> dict:
    """Read a bounded, chronological page of completed trades."""
    if type(offset) is not int or offset < 0:
        raise ValueError("Invalid trade page.")
    result = reopen_result(root / "experiments", key)
    trades = (result.get("tradeStatistics") or {}).get("closed", [])
    return {
        "offset": offset, "total": len(trades), "limit": TRADE_PAGE_SIZE,
        "rows": [_trade_row(result, index, trade)
                 for index, trade in enumerate(trades[offset:offset + TRADE_PAGE_SIZE], start=offset)],
    }


def trade_detail(root: Path, key: str, index: int, offset: int) -> dict:
    """Read a completed trade and one page of its linked settled fills."""
    if type(index) is not int or index < 0 or type(offset) is not int or offset < 0:
        raise ValueError("Invalid trade reference.")
    result = reopen_result(root / "experiments", key)
    trades = (result.get("tradeStatistics") or {}).get("closed", [])
    if index >= len(trades):
        raise ValueError("Trade unavailable in the saved result.")
    trade = trades[index]
    order_ids = trade["order_ids"][offset:offset + TRADE_PAGE_SIZE]
    requested = set(order_ids)
    fills = [fill for fill in result["fills"] if fill["order_id"] in requested]
    if [fill["order_id"] for fill in fills] != order_ids:
        raise ValueError("Trade fill references do not match the saved ledger.")
    return {
        "trade": _trade_row(result, index, trade),
        "offset": offset, "limit": TRADE_PAGE_SIZE, "fillCount": len(trade["order_ids"]), "fills": fills,
    }


if __name__ == "__main__":
    root, key = Path(sys.argv[1]), sys.argv[2]
    if len(sys.argv) == 4 and sys.argv[3] == "chart":
        view = chart_projection(root, key)
    elif len(sys.argv) == 5 and sys.argv[3] == "trades":
        view = trade_page(root, key, int(sys.argv[4]))
    elif len(sys.argv) == 6 and sys.argv[3] == "trades":
        view = trade_detail(root, key, int(sys.argv[5]), int(sys.argv[4]))
    elif len(sys.argv) >= 5:
        view = decision_page(root, key, int(sys.argv[3]), *sys.argv[4:])
    else:
        view = summary(root, key)
    print(json.dumps(view))
