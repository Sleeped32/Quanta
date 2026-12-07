"""Column-wise signal evaluation and single-pass settlement for eligible spot runs."""

import hashlib
from collections.abc import Iterable
from dataclasses import dataclass, replace

from reference_spot import (
    POLICY,
    Candle,
    Config,
    Decision,
    Order,
    Portfolio,
    Result,
    _execution,
    _validate_candle,
)
from spot_strategy import Plan, StrategyRun, batch_columns, intent_for

MAX_ROWS = 100_000


class FastUnsupported(ValueError):
    """The reference path must handle this input or strategy."""


@dataclass(frozen=True, slots=True)
class Prepared:
    candles: tuple[Candle, ...]
    input_sha256: str


def prepare(candles: Iterable[Candle]) -> Prepared:
    """Validate one contiguous timeline and fingerprint it for reuse across strategies."""
    rows = []
    digest = hashlib.sha256()
    previous = None
    for candle in candles:
        if len(rows) == MAX_ROWS:
            raise FastUnsupported(f"Fast mode accepts at most {MAX_ROWS:,} candles")
        _validate_candle(candle)
        if previous is not None:
            if candle.open_ms == previous.open_ms:
                if candle != previous:
                    raise ValueError("Duplicate candle has conflicting values")
                raise FastUnsupported("Fast mode does not accept a duplicate candle")
            if candle.open_ms < previous.open_ms:
                raise ValueError("Candles must be ordered by UTC open")
            if candle.open_ms != previous.available_ms:
                raise FastUnsupported("Fast mode does not accept a market gap")
        digest.update(
            (
                f"[{candle.open_ms},{candle.available_ms},{candle.open_ticks},"
                f"{candle.high_ticks},{candle.low_ticks},{candle.close_ticks},"
                f"{candle.volume_atoms}]\n"
            ).encode("ascii")
        )
        rows.append(candle)
        previous = candle
    return Prepared(tuple(rows), digest.hexdigest())


def require_supported(plan: Plan) -> None:
    """Reject strategy features outside the batch contract before reading input."""
    if plan.extension_sha256 is not None:
        raise FastUnsupported("Fast mode does not execute Python components")


def run_fast(data: Prepared, config: Config, plan: Plan) -> StrategyRun:
    """Evaluate price-only conditions in batches and settle in timestamp order."""
    require_supported(plan)
    columns = batch_columns(plan, tuple(candle.close_ticks for candle in data.candles))
    entry, exit_ = columns[plan.entry], columns[plan.exit]
    portfolio = Portfolio(config.initial_cash)
    pending = None
    orders = []
    marks = []
    decisions = []
    conditions = []
    for i, candle in enumerate(data.candles):
        if pending is not None:
            orders.append(_execution(pending, candle, config, portfolio))
            pending = None
        marks.append(portfolio.mark(candle))
        now = candle.available_ms
        if i + 1 < config.warmup_bars:
            decisions.append(Decision(now, "warmup"))
            continue
        condition = (entry[i], exit_[i])
        conditions.append(condition)
        intent = intent_for(condition, portfolio.quantity, plan)
        if intent is None:
            decisions.append(Decision(now, "hold"))
        else:
            pending = Order(len(orders) + 1, now, now, intent, "pending")
            decisions.append(Decision(now, "submitted", pending.id))
    if pending is not None:
        orders.append(replace(pending, status="cancelled", reason="end_of_data"))

    net_return = None
    return_unavailable = None
    if not marks:
        return_unavailable = "no_marks"
    elif config.initial_cash == 0:
        return_unavailable = "zero_initial_cash"
    else:
        net_return = (marks[-1].equity - config.initial_cash, config.initial_cash)
    result = Result(
        POLICY,
        config,
        data.input_sha256,
        0,
        (),
        tuple(decisions),
        tuple(orders),
        tuple(marks),
        net_return,
        return_unavailable,
    )
    return StrategyRun(plan.revision, tuple(conditions), result)
