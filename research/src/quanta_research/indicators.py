"""Contiguous-window close-price indicators for historical research."""

from collections import deque
from decimal import Decimal, localcontext


def rolling_prices(rows, timeframe_ms, period):
    """Yield SMA, window high/low closes and availability; None during warm-up."""
    if type(period) is not int or not 1 <= period <= 500:
        raise ValueError("Indicator period must be between 1 and 500 observations.")
    if type(timeframe_ms) is not int or timeframe_ms <= 0:
        raise ValueError("Expected a positive timeframe.")
    window = deque(maxlen=period)
    previous = None
    for row in rows:
        opened = row["openTimeMs"]
        if previous is not None and opened <= previous:
            raise ValueError("Expected chronological unique opens.")
        if previous is None or opened != previous + timeframe_ms:
            window.clear()
        previous = opened
        available = row["availableTimeMs"]
        if available is None:
            window.clear()
            yield None
            continue
        if available < opened + timeframe_ms:
            raise ValueError("Premature input availability.")
        window.append((Decimal(row["close"]), available))
        if len(window) < period:
            yield None
            continue
        prices = [price for price, _ in window]
        with localcontext() as ctx:
            ctx.prec = 140
            total = sum(prices)
            ctx.prec = 34
            mean = total / period
        yield {"sma": format(mean, "f"), "lowest": str(min(prices)), "highest": str(max(prices)),
               "availableTimeMs": max(t for _, t in window)}
