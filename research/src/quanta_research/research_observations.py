"""Versioned observations based solely on verified experiment evidence."""

from decimal import Decimal, ROUND_HALF_EVEN, localcontext
from fractions import Fraction

OBSERVATION_VERSION = 1


def _fraction(value: list[int] | None) -> Fraction | None:
    return Fraction(*value) if value is not None else None


def _percent(value: Fraction) -> str:
    with localcontext() as context:
        context.prec = 80
        context.rounding = ROUND_HALF_EVEN
        return f"{Decimal(value.numerator) * 100 / value.denominator:.2f}"


def research_observations(result: dict, diagnostics: dict) -> dict:
    """Evaluate stable rules and attach the owning Results section to each finding."""
    metrics = result["metrics"]
    items = []
    rejected = diagnostics["outcomes"].get("rejected", 0)
    if rejected:
        reasons = diagnostics["reasons"].get("rejected", ())
        message = f"{rejected} decisions ended in order rejection."
        if reasons:
            reason = reasons[0]
            label = reason["reason"].replace("_", " ")
            message += f" Most common reason was {label} ({reason['count']})."
        items.append({"target": "signals", "title": "Order rejections", "message": message})

    episodes = (result.get("drawdownAnalysis") or {}).get("episodes", ())
    if episodes and episodes[-1]["recovered_ms"] is None:
        depth = Fraction(*episodes[-1]["depth"])
        items.append({
            "target": "drawdown", "title": "Drawdown remained open",
            "message": f"The final episode reached {_percent(depth)}% and remained below its previous equity peak.",
        })

    concentration = (result.get("profitConcentration") or {}).get("winnerCount", 0)
    share = _fraction(metrics.get("largest_winning_trade_share"))
    if concentration >= 2 and share is not None and share >= Fraction(1, 2):
        items.append({
            "target": "concentration", "title": "Profit concentrated in the largest winner",
            "message": f"The largest of {concentration} winning trades contributed {_percent(share)}% of positive closed-trade P&L.",
        })

    baseline_fills = (result.get("benchmark") or {}).get("fills", 0)
    excess = _fraction(metrics.get("excess_net_return"))
    if baseline_fills and excess is not None and excess < 0:
        items.append({
            "target": "benchmark", "title": "Return trailed buy and hold",
            "message": f"Strategy return was {_percent(-excess)} percentage points below the filled buy-and-hold benchmark.",
        })
    return {"version": OBSERVATION_VERSION, "items": items}
