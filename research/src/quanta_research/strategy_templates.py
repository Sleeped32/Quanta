"""Built-in historical spot research templates and detached clone requests."""

from copy import deepcopy

from quanta_research.python_components import is_identifier
from quanta_research.strategy_verification import verify_structured

TEMPLATE_VERSION = 1


def _node(id_: str, operation: str, **fields) -> dict:
    return {"id": id_, "op": operation, "version": 1, **fields}


_TEMPLATES = {
    "sma-crossover": (
        "Moving-average crossover",
        "Buy when the 3-bar SMA crosses above the 6-bar SMA. Exit on the reverse cross.",
        (
            _node("close", "close"),
            _node("fast", "sma", input="close", period=3),
            _node("slow", "sma", input="close", period=6),
            _node("enter", "cross_above", left="fast", right="slow"),
            _node("exit", "cross_below", left="fast", right="slow"),
        ),
    ),
    "rsi-reversion": (
        "RSI mean reversion",
        "Buy below an RSI of 30 and exit above 70, using 14 price changes.",
        (
            _node("close", "close"),
            _node("rsi", "rsi", input="close", period=14),
            _node("oversold", "constant", value=3000000000),
            _node("overbought", "constant", value=7000000000),
            _node("enter", "lt", left="rsi", right="oversold"),
            _node("exit", "gt", left="rsi", right="overbought"),
        ),
    ),
    "bollinger-reversion": (
        "Bollinger Bands reversion",
        "Buy below the 20-bar lower band and exit above the upper band. Each band is two standard deviations from the mean.",
        (
            _node("close", "close"),
            _node("lower", "bollinger_lower", input="close", period=20),
            _node("upper", "bollinger_upper", input="close", period=20),
            _node("enter", "lt", left="close", right="lower"),
            _node("exit", "gt", left="close", right="upper"),
        ),
    ),
    "donchian-breakout": (
        "Donchian breakout",
        "Buy above the prior 20 completed candles' highs and exit below their lows.",
        (
            _node("close", "close"),
            _node("high", "high"),
            _node("low", "low"),
            _node("upper", "rolling_high", input="high", period=20),
            _node("lower", "rolling_low", input="low", period=20),
            _node("prior-high", "lag", input="upper", period=1),
            _node("prior-low", "lag", input="lower", period=1),
            _node("enter", "gt", left="close", right="prior-high"),
            _node("exit", "lt", left="close", right="prior-low"),
        ),
    ),
    "macd-momentum": (
        "MACD momentum",
        "Trade crosses between the 12-bar minus 26-bar EMA difference and its 9-bar EMA signal line.",
        (
            _node("close", "close"),
            _node("fast", "ema", input="close", period=12),
            _node("slow", "ema", input="close", period=26),
            _node("macd", "difference", left="fast", right="slow"),
            _node("signal", "ema", input="macd", period=9),
            _node("enter", "cross_above", left="macd", right="signal"),
            _node("exit", "cross_below", left="macd", right="signal"),
        ),
    ),
}


def clone_template(template_id: str, strategy_id: str) -> dict:
    """Return a fresh structured draft with the exact template origin."""
    if not is_identifier(template_id) or template_id not in _TEMPLATES:
        raise ValueError("Choose a known strategy template.")
    if not is_identifier(strategy_id):
        raise ValueError("Choose a valid strategy ID for the clone.")
    _, _, nodes = _TEMPLATES[template_id]
    definition = {
        "schema": 1, "id": strategy_id, "timeframe": "1m",
        "allocation": {"quantity_atoms": 1000000}, "nodes": deepcopy(list(nodes)),
        "entry": "enter", "exit": "exit",
    }
    return {"definition": definition, "template_origin": {"id": template_id, "version": TEMPLATE_VERSION}}


def template_catalog() -> list[dict]:
    """Expose template intent, scope and compiler-derived warm-up."""
    return [
        {
            "id": key, "version": TEMPLATE_VERSION, "title": title, "description": summary,
            "timeframe": "1m", "warmup": max(verify_structured(clone_template(key, key)["definition"])["warmup"].values()),
        }
        for key, (title, summary, _) in _TEMPLATES.items()
    ]
