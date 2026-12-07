"""Bounded desktop projection of a verified experiment artifact."""

import json
from pathlib import Path
import sys

from quanta_research.backtest_worker import reopen_result
from quanta_research.metric_registry import COMPATIBLE_METRIC_REGISTRIES, metric_catalog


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
        drawdowns = {
            "count": len(episodes),
            "deepest": episodes[deepest] if deepest is not None else None,
            "longest": episodes[longest] if longest is not None else None,
            "open": episodes[-1] if episodes and episodes[-1]["recovered_ms"] is None else None,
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
    return {"id":key,"benchmark":result.get("benchmark"),"config":result["config"],"metrics":result["metrics"],
            "metricRegistryVersion":version, "quoteAsset":result.get("quoteAsset"), "drawdowns":drawdowns,
            "returnDistribution":result.get("returnDistribution"), "tradeStatistics":trade_projection,
            "tradeExcursions":excursion_projection, "tradeStreaks":result.get("tradeStreaks"), "marketRegimes":regime_projection,
            "regimePerformance":result.get("regimePerformance"),
            "profitConcentration":result.get("profitConcentration"),
            "metricDefinitions": definitions if version in COMPATIBLE_METRIC_REGISTRIES else [],
            "decisions":len(result["decisions"]),"orders":len(result["orders"]),
            "fillCount":len(result["fills"]),"recentFills":result["fills"][-10:]}


DECISION_PAGE_SIZE = 24
DECISION_FILTERS = ("all", "filled", "rejected", "cancelled", "no_order")


def decision_page(root: Path, key: str, offset: int, outcome: str) -> dict:
    """Read one page of saved decisions joined to actual simulated order outcomes."""
    if type(offset) is not int or offset < 0 or outcome not in DECISION_FILTERS:
        raise ValueError("Invalid signal inspection page.")
    result = reopen_result(root / "experiments", key)
    orders = {order["id"]: order for order in result["orders"]}
    rows = []
    total = 0
    for index, decision in enumerate(result["decisions"]):
        order_id = decision["order_id"]
        order = orders[order_id] if order_id is not None else None
        state = order["status"] if order else "no_order"
        if outcome != "all" and outcome != state:
            continue
        if offset <= total < offset + DECISION_PAGE_SIZE:
            rows.append({
                "index": index,
                "at_ms": decision["at_ms"],
                "source_open_ms": decision["source_open_ms"],
                "action": decision["action"],
                "reason": decision["reason"],
                "order_id": order_id,
                "outcome": state,
                "settlement_reason": order["reason"] if order else None,
                "resolved_ms": order["resolved_ms"] if order else None,
            })
        total += 1
    return {"offset": offset, "total": total, "rows": rows}


if __name__ == "__main__":
    root, key = Path(sys.argv[1]), sys.argv[2]
    view = decision_page(root, key, int(sys.argv[3]), sys.argv[4]) if len(sys.argv) == 5 else summary(root, key)
    print(json.dumps(view))
