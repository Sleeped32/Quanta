"""Replay a pinned spot dataset with auditable decisions, fills and mark-to-market results."""

from dataclasses import asdict, dataclass
from decimal import Decimal, localcontext
from fractions import Fraction
import re

from quanta_research.replay_history import close_windows, replay_version
from quanta_research.simulation_clock import OpenEvent
from quanta_research.spot_execution import ExecutionPolicy, SpotAccount
from quanta_research.spot_exits import ExitPolicy
from quanta_research.strategy_runtime import CloseMeanStrategy, Portfolio, StrategyView, decide


@dataclass(frozen=True, slots=True)
class Experiment:
    dataset_id: str
    initial_cash: str
    period: int = 20
    fee_bps: int = 0
    slippage_bps: int = 0
    stop_bps: int | None = None
    target_bps: int | None = None

    def __post_init__(self):
        if not re.fullmatch("[0-9a-f]{64}",self.dataset_id):
            raise ValueError("Invalid pinned version.")
        if not isinstance(self.initial_cash,str) or not re.fullmatch(r"(0|[1-9][0-9]{0,31})(\.[0-9]{1,8})?",self.initial_cash):
            raise ValueError("Invalid starting quote cash.")
        CloseMeanStrategy(self.period)
        ExecutionPolicy(self.fee_bps,self.slippage_bps)
        ExitPolicy(self.stop_bps,self.target_bps)


def exact(value):
    """Encode terminating quote/base decimals without converting through float."""
    if isinstance(value, Fraction):
        with localcontext() as ctx:
            ctx.prec = len(str(abs(value.numerator))) + len(str(value.denominator))*4 + 4
            return format(Decimal(value.numerator)/Decimal(value.denominator),"f")
    if isinstance(value, Decimal):
        return format(value,"f")
    if isinstance(value, dict):
        return {k:exact(v) for k,v in value.items()}
    return value


def run_experiment(catalog, config: Experiment, check_cancelled=lambda:None):
    check_cancelled()
    manifest,_ = catalog.resolve(config.dataset_id)
    initial = Decimal(config.initial_cash)
    account = SpotAccount(manifest["instrument"],initial,ExecutionPolicy(config.fee_bps,config.slippage_bps))
    exits = ExitPolicy(config.stop_bps,config.target_bps)
    strategy = CloseMeanStrategy(config.period)
    events = replay_version(catalog,config.dataset_id)
    windows = close_windows(events,config.period)
    decisions, marks = [], []
    peak = Fraction(initial)
    max_drawdown = Fraction(0)
    for event in events:
        check_cancelled()
        if isinstance(event,OpenEvent):
            account.consume_open(event)
            continue
        trigger,history = next(windows)
        latest = history[-1]
        mark = account.mark(latest.candle["close"])
        marks.append(dict(at_ms=event.time_ms, source_open_ms=latest.candle["openTimeMs"], **exact(asdict(mark))))
        peak = max(peak,mark.equity)
        if peak:
            max_drawdown = max(max_drawdown,(peak-mark.equity)/peak)
        balances = Portfolio(Decimal(exact(account.cash)),Decimal(exact(account.quantity)))
        view = StrategyView(trigger,history,balances)
        reason = "hold"
        intent = None
        if trigger != latest:
            reason = "late_observation"
        elif account.orders.pending is not None:
            reason = "pending_order"
        elif protective := exits.evaluate(account,trigger):
            reason,intent = protective
        else:
            intent = decide(strategy,view)
            if intent:
                reason = "strategy_signal"
            elif len(history) < config.period or history[-1].candle["openTimeMs"]-history[0].candle["openTimeMs"] != (config.period-1)*manifest["timeframeMs"]:
                reason = "warmup"
        order_id = None
        if intent:
            order_id = account.submit_at_close(intent,trigger)
        decisions.append(dict(at_ms=event.time_ms,source_open_ms=event.candle["openTimeMs"],
                              action=intent.side if intent else "hold",reason=reason,order_id=order_id))
    account.finish(events[-1].time_ms if events else 0)
    equity = Fraction(marks[-1]["equity"]) if marks else Fraction(initial)
    net = (equity-Fraction(initial))/Fraction(initial) if initial else None
    return {"version":1, "policy":"spot-close-v1", "config":asdict(config), "decisions":decisions,
            "orders":[exact(asdict(o)) for o in account.orders.orders],
            "fills":[exact(asdict(f)) for f in account.fills], "marks":marks,
            "metrics":{"final_equity":exact(equity),"fills":len(account.fills),
                       "fees":exact(sum((f.fee for f in account.fills),Fraction(0))),
                       "net_return":net.as_integer_ratio() if net is not None else None,
                       "max_drawdown":max_drawdown.as_integer_ratio() if initial else None}}
