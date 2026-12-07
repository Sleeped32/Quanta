"""Count and categorise decisions from the saved signal and order ledgers."""

from collections import Counter

DIAGNOSTIC_OUTCOMES = ("rejected", "cancelled", "no_order")
DIAGNOSTIC_REASON_LIMIT = 12


def joined_decisions(result: dict):
    orders = {order["id"]: order for order in result["orders"]}
    for index, decision in enumerate(result["decisions"]):
        order_id = decision["order_id"]
        order = orders[order_id] if order_id is not None else None
        outcome = order["status"] if order is not None else "no_order"
        yield index, decision, order, outcome


def diagnostic_reason(decision: dict, order: dict | None) -> str:
    return (order["reason"] or "unspecified") if order is not None else decision["reason"]


def signal_diagnostics(result: dict) -> dict:
    """Count actions, outcomes and decision or settlement reasons from the saved journal."""
    actions: Counter[str] = Counter()
    outcomes: Counter[str] = Counter()
    reasons: dict[str, Counter[str]] = {outcome: Counter() for outcome in DIAGNOSTIC_OUTCOMES}
    for _, decision, order, outcome in joined_decisions(result):
        actions[decision["action"]] += 1
        outcomes[outcome] += 1
        if outcome in reasons:
            reasons[outcome][diagnostic_reason(decision, order)] += 1
    return {
        "actions": dict(actions), "outcomes": dict(outcomes),
        "reasons": {
            outcome: [{"reason": reason, "count": count}
                      for reason, count in sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:DIAGNOSTIC_REASON_LIMIT]]
            for outcome, counts in reasons.items()
        },
    }
