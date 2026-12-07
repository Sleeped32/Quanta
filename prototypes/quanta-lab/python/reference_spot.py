"""Deterministic, close-driven BTC/USDT spot reference simulation."""

import hashlib
import json
from collections import deque
from collections.abc import Callable, Iterable
from dataclasses import astuple, dataclass, replace

ATOMS = 100_000_000
BPS = 10_000
MINUTE_MS = 60_000
POLICY = "quanta-spot-market-v1"


@dataclass(frozen=True, slots=True)
class Candle:
    open_ms: int
    available_ms: int
    open_ticks: int
    high_ticks: int
    low_ticks: int
    close_ticks: int
    volume_atoms: int


@dataclass(frozen=True, slots=True)
class Config:
    initial_cash: int
    fee_bps: int = 0
    slippage_bps: int = 0
    history_bars: int = 32
    warmup_bars: int = 1

    def __post_init__(self) -> None:
        if any(type(value) is not int for value in astuple(self)):
            raise ValueError("Configuration must use integers")
        if self.initial_cash < 0:
            raise ValueError("Initial quote cash cannot be negative")
        if not 0 <= self.fee_bps < BPS or not 0 <= self.slippage_bps < BPS:
            raise ValueError("Costs must be between 0 and 9,999 basis points")
        if not 1 <= self.warmup_bars <= self.history_bars <= 512:
            raise ValueError("Require 1 <= warmup_bars <= history_bars <= 512")


@dataclass(frozen=True, slots=True)
class Intent:
    side: str
    quantity: int | None = None  # Maximum affordable buy or all inventory on sell.
    order_type: str = "market"


@dataclass(frozen=True, slots=True)
class View:
    at_ms: int
    history: tuple[Candle, ...]
    cash: int
    quantity: int


@dataclass(frozen=True, slots=True)
class Fill:
    at_ms: int
    quantity: int
    reference_ticks: int
    price_ticks: int
    gross: int
    fee: int
    slippage_quote: int
    cash_delta: int
    basis_change: int
    realized: int


@dataclass(frozen=True, slots=True)
class Order:
    id: int
    submitted_ms: int
    at_ms: int
    intent: Intent
    status: str
    reason: str | None = None
    fill: Fill | None = None


@dataclass(frozen=True, slots=True)
class Mark:
    open_ms: int
    at_ms: int
    close_ticks: int
    cash: int
    quantity: int
    basis: int
    mark_value: int
    equity: int
    realized: int
    unrealized: int


@dataclass(frozen=True, slots=True)
class Decision:
    at_ms: int
    action: str
    order_id: int | None = None


@dataclass(frozen=True, slots=True)
class Gap:
    start_ms: int
    end_ms: int
    missing: int


@dataclass(frozen=True, slots=True)
class Result:
    policy: str
    config: Config
    input_sha256: str
    duplicates: int
    gaps: tuple[Gap, ...]
    decisions: tuple[Decision, ...]
    orders: tuple[Order, ...]
    marks: tuple[Mark, ...]
    net_return: tuple[int, int] | None
    return_unavailable: str | None


@dataclass(slots=True)
class Portfolio:
    cash: int
    quantity: int = 0
    basis: int = 0
    realized: int = 0

    def book(self, fill: Fill, buying: bool) -> None:
        self.cash += fill.cash_delta
        self.quantity += fill.quantity if buying else -fill.quantity
        self.basis += fill.basis_change
        self.realized += fill.realized

    def mark(self, candle: Candle) -> Mark:
        value = candle.close_ticks * self.quantity // ATOMS
        return Mark(
            candle.open_ms,
            candle.available_ms,
            candle.close_ticks,
            self.cash,
            self.quantity,
            self.basis,
            value,
            self.cash + value,
            self.realized,
            value - self.basis,
        )


def _ceil(numerator: int, denominator: int) -> int:
    return (numerator + denominator - 1) // denominator


def _validate_candle(candle: Candle) -> None:
    if any(type(value) is not int for value in astuple(candle)):
        raise ValueError("Candle fields must use integers")
    if (
        candle.open_ms < 0
        or candle.open_ms % MINUTE_MS
        or candle.available_ms != candle.open_ms + MINUTE_MS
    ):
        raise ValueError("Invalid UTC candle interval or availability")
    if (
        not 0
        < candle.low_ticks
        <= min(candle.open_ticks, candle.close_ticks)
        <= max(candle.open_ticks, candle.close_ticks)
        <= candle.high_ticks
    ):
        raise ValueError("Invalid candle OHLC bounds")
    if candle.volume_atoms < 0:
        raise ValueError("Invalid candle volume")


def _intent_error(intent: Intent) -> str | None:
    if intent.order_type != "market":
        return "unsupported_order_type"
    if intent.side not in ("buy", "sell"):
        return "invalid_side"
    if intent.quantity is not None and (
        type(intent.quantity) is not int or intent.quantity <= 0
    ):
        return "invalid_quantity"
    return None


def _execution(
    order: Order, candle: Candle, config: Config, portfolio: Portfolio
) -> Order:
    buy = order.intent.side == "buy"
    reference = candle.open_ticks
    if buy:
        price = _ceil(reference * (BPS + config.slippage_bps), BPS)
        max_gross = portfolio.cash * BPS // (BPS + config.fee_bps)
        quantity = (
            max_gross * ATOMS // price
            if order.intent.quantity is None
            else order.intent.quantity
        )
        gross = _ceil(price * quantity, ATOMS)
        fee = _ceil(gross * config.fee_bps, BPS)
        cash_delta = -(gross + fee)
        if quantity == 0 or -cash_delta > portfolio.cash:
            return replace(
                order,
                status="rejected",
                reason="insufficient_cash",
                at_ms=candle.open_ms,
            )
        slip = gross - _ceil(reference * quantity, ATOMS)
        basis_change = -cash_delta
        realized = 0
    else:
        price = reference * (BPS - config.slippage_bps) // BPS
        quantity = (
            portfolio.quantity
            if order.intent.quantity is None
            else order.intent.quantity
        )
        if not 0 < quantity <= portfolio.quantity:
            return replace(
                order,
                status="rejected",
                reason="insufficient_inventory",
                at_ms=candle.open_ms,
            )
        gross = price * quantity // ATOMS
        if gross == 0:
            return replace(
                order,
                status="rejected",
                reason="below_quote_atom",
                at_ms=candle.open_ms,
            )
        fee = _ceil(gross * config.fee_bps, BPS)
        slip = reference * quantity // ATOMS - gross
        cash_delta = gross - fee
        basis_change = -(portfolio.basis * quantity // portfolio.quantity)
        realized = cash_delta + basis_change

    fill = Fill(
        candle.open_ms,
        quantity,
        reference,
        price,
        gross,
        fee,
        slip,
        cash_delta,
        basis_change,
        realized,
    )
    portfolio.book(fill, buy)
    return replace(order, status="filled", fill=fill, at_ms=candle.open_ms)


def simulate(
    candles: Iterable[Candle], config: Config, decide: Callable[[View], Intent | None]
) -> Result:
    """Advance a single market clock, supplying trusted strategies only closed history."""
    portfolio = Portfolio(config.initial_cash)
    history: deque[Candle] = deque(maxlen=config.history_bars)
    previous = None
    pending = None
    orders = []
    marks = []
    decisions = []
    gaps = []
    duplicates = 0
    digest = hashlib.sha256()

    for candle in candles:
        _validate_candle(candle)
        if previous is not None:
            if candle.open_ms < previous.open_ms:
                raise ValueError("Candles must be ordered by UTC open")
            if candle.open_ms == previous.open_ms:
                if candle != previous:
                    raise ValueError("Duplicate candle has conflicting values")
                duplicates += 1
                continue
            if candle.open_ms > previous.available_ms:
                gaps.append(
                    Gap(
                        previous.available_ms,
                        candle.open_ms,
                        (candle.open_ms - previous.available_ms) // MINUTE_MS,
                    )
                )
        if pending is not None:
            if candle.open_ms != pending.submitted_ms:
                orders.append(
                    replace(
                        pending,
                        status="cancelled",
                        reason="missing_open",
                        at_ms=candle.open_ms,
                    )
                )
            else:
                orders.append(_execution(pending, candle, config, portfolio))
            pending = None

        # The open has already been consumed before observing this candle's close.
        digest.update(
            json.dumps(astuple(candle), separators=(",", ":")).encode("ascii") + b"\n"
        )
        previous = candle
        history.append(candle)
        marks.append(portfolio.mark(candle))
        now = candle.available_ms
        if len(history) < config.warmup_bars:
            decisions.append(Decision(now, "warmup"))
            continue
        intent = decide(View(now, tuple(history), portfolio.cash, portfolio.quantity))
        if intent is None:
            decisions.append(Decision(now, "hold"))
            continue
        order = Order(len(orders) + 1, now, now, intent, "pending")
        reason = _intent_error(intent)
        if reason is not None:
            orders.append(replace(order, status="rejected", reason=reason))
            decisions.append(Decision(now, "rejected", order.id))
        else:
            pending = order
            decisions.append(Decision(now, "submitted", order.id))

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
    return Result(
        POLICY,
        config,
        digest.hexdigest(),
        duplicates,
        tuple(gaps),
        tuple(decisions),
        tuple(orders),
        tuple(marks),
        net_return,
        return_unavailable,
    )
