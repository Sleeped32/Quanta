"""Replay a pinned spot dataset with auditable decisions, fills and mark-to-market results."""

from dataclasses import asdict, dataclass
from decimal import Decimal, localcontext
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
import re

from quanta_research.benchmark import summarize_benchmark
from quanta_research.cost_attribution import attribute_costs
from quanta_research.drawdown_analysis import analyze_drawdowns
from quanta_research.experiment_progress import snapshot
from quanta_research.exposure import ExposureTracker
from quanta_research.fast_replay import FastMean, fast_events, fast_price_fields
from quanta_research.isolated_python import ApprovedPython
from quanta_research.python_components import is_sha256
from quanta_research.market_regimes import MarketRegimes
from quanta_research.metric_registry import METRIC_REGISTRY_VERSION, MetricInputs, calculate_metrics
from quanta_research.profit_concentration import analyze_concentration
from quanta_research.programmatic_strategy import compile_programmatic, decode_intent
from quanta_research.regime_performance import analyze_regime_performance
from quanta_research.replay_history import close_windows, replay_path
from quanta_research.return_distribution import analyze_returns
from quanta_research.risk_metrics import risk_statistics
from quanta_research.simulation_clock import OpenEvent
from quanta_research.spot_execution import ExecutionPolicy, SpotAccount
from quanta_research.spot_exits import ExitPolicy
from quanta_research.structured_strategy import compile_strategy, StructuredEvaluator
from quanta_research.strategy_store import StrategyStore
from quanta_research.trade_excursions import TradeExcursionTracker
from quanta_research.trade_statistics import analyze_trades
from quanta_research.strategy_runtime import CloseMeanStrategy, MarketIntent, Portfolio, StrategyView, close_mean_intent, decide


@dataclass(frozen=True, slots=True)
class Experiment:
    dataset_id: str
    initial_cash: str
    period: int = 20
    fee_bps: int = 0
    slippage_bps: int = 0
    stop_bps: int | None = None
    target_bps: int | None = None
    strategy: str = "close-mean"
    definition: dict | None = None
    strategy_revision_id: str | None = None
    engine: str = "reference"

    def __post_init__(self):
        if not re.fullmatch("[0-9a-f]{64}",self.dataset_id):
            raise ValueError("Invalid pinned version.")
        if not isinstance(self.initial_cash,str) or not re.fullmatch(r"(0|[1-9][0-9]{0,31})(\.[0-9]{1,8})?",self.initial_cash):
            raise ValueError("Invalid starting quote cash.")
        if self.strategy not in ("close-mean","buy-hold","structured","programmatic"):
            raise ValueError("Unsupported strategy.")
        if self.strategy_revision_id is not None:
            if self.strategy not in ("structured", "programmatic") or not is_sha256(self.strategy_revision_id):
                raise ValueError("Invalid published strategy selection.")
            if self.definition is not None:
                raise ValueError("A published strategy selection already pins its definition.")
        elif self.strategy == "structured":
            compile_strategy(self.definition)
        elif self.strategy == "programmatic":
            compile_programmatic(self.definition)
        elif self.definition is not None:
            raise ValueError("Unexpected strategy definition.")
        if self.engine not in ("reference", "fast"):
            raise ValueError("Unsupported research engine.")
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
    if isinstance(value, list):
        return [exact(item) for item in value]
    return value


def engine_fingerprint() -> str:
    """Fingerprint the production replay and analytics code used by a saved result."""
    code = sha256()
    for name in ("experiment","indicators","simulation_clock","replay_history","strategy_runtime",
                 "sim_orders","structured_strategy","python_components","programmatic_strategy","isolated_python",
                 "_isolated_entry","source_validation","strategy_store","metric_registry","risk_metrics","drawdown_analysis","return_distribution","trade_statistics","trade_excursions","cost_attribution","exposure","market_regimes","regime_performance","profit_concentration","benchmark","fast_replay","spot_execution","spot_exits","market_data"):
        code.update(name.encode()+b"\0"+Path(__file__).with_name(name+".py").read_bytes()+b"\0")
    return code.hexdigest()


def resolve_experiment_definition(config: Experiment, strategy_store: StrategyStore | None):
    definition = config.definition
    verified_revision = None
    if config.strategy_revision_id:
        if strategy_store is None:
            raise ValueError("The published strategy library is unavailable.")
        resolved = strategy_store.resolve(config.strategy_revision_id)
        if resolved["kind"] != config.strategy:
            raise ValueError("The published strategy type does not match the experiment.")
        definition = resolved["definition"]
        verified_revision = resolved["compiled_revision"]
    return definition, verified_revision


def run_experiment(catalog, config: Experiment, check_cancelled=lambda:None, *,
                   python_worker: ApprovedPython | None = None, strategy_store: StrategyStore | None = None,
                   report_progress=None):
    check_cancelled()
    if report_progress is not None:
        report_progress(snapshot("preparing"))
    fast = config.engine == "fast"
    price_fields = fast_price_fields(config.strategy) if fast else frozenset()
    definition, verified_revision = resolve_experiment_definition(config, strategy_store)
    program = None
    graph = None
    if config.strategy == "programmatic":
        if python_worker is None:
            raise ValueError("Programmatic strategies require approved code and an isolated worker.")
        program = compile_programmatic(definition)
        source = python_worker.bind(program.source_sha256, program.dependencies_sha256)
        python_worker.probe()
    elif config.strategy == "structured":
        plan = compile_strategy(definition)
        if fast:
            price_fields = fast_price_fields(config.strategy, plan)
        graph = StructuredEvaluator(plan, python_worker)
    strategy_revision = graph.plan.revision if graph else program.revision if program else config.strategy
    if verified_revision is not None and strategy_revision != verified_revision:
        raise ValueError("The published strategy requires a compatible compiler.")
    manifest, path = catalog.resolve(config.dataset_id)
    initial = Decimal(config.initial_cash)
    account = SpotAccount(manifest["instrument"],initial,ExecutionPolicy(config.fee_bps,config.slippage_bps))
    exits = ExitPolicy(config.stop_bps,config.target_bps)
    strategy = CloseMeanStrategy(config.period)
    events = fast_events(path, check_cancelled, price_fields) if fast else replay_path(path)
    fast_mean = FastMean(config.period) if fast and config.strategy == "close-mean" else None
    benchmark = SpotAccount(manifest["instrument"],initial,account.policy)
    benchmark_entry = False
    first_strategy_signal = True
    windows = None if fast else close_windows(events, program.lookback_bars if program else config.period)
    decisions, marks, benchmark_marks = [], [], []
    excursion_tracker = TradeExcursionTracker()
    exposure_tracker = ExposureTracker()
    regimes = MarketRegimes(manifest["timeframeMs"])
    mark = None
    total, quote_asset = manifest["rowCount"], manifest["instrument"]["quoteAsset"]
    if report_progress is not None:
        report_progress(snapshot("replaying", total=total, quote_asset=quote_asset))
    for event in events:
        check_cancelled()
        if isinstance(event,OpenEvent):
            benchmark.consume_open(event)
            fill_count = len(account.fills)
            cash_before = account.cash
            account.consume_open(event)
            if len(account.fills) != fill_count:
                excursion_tracker.settle(
                    account.fills[-1].order_id, event.time_ms, cash_before, account.mark(event.price).equity,
                    position_open=bool(account.quantity),
                )
            continue
        if windows is None:
            trigger = latest = event
            history = ()
        else:
            trigger, history = next(windows)
            latest = history[-1]
        mean_values = fast_mean.observe(latest.candle["close"]) if fast_mean is not None else None
        if not benchmark_entry:
            benchmark.submit_at_close(MarketIntent("buy"),trigger)
            benchmark_entry = True
        mark = account.mark(latest.candle["close"])
        benchmark_marks.append({"at_ms": event.time_ms, "equity": benchmark.mark(latest.candle["close"]).equity})
        if trigger == latest:
            regimes.observe(latest.candle["openTimeMs"], event.time_ms, latest.candle["close"])
            exposure_tracker.observe(mark.equity, mark.cash)
            excursion_tracker.observe_close(event.time_ms, latest.candle["closeTimeMs"], mark.equity)
        marks.append(dict(at_ms=event.time_ms, source_open_ms=latest.candle["openTimeMs"], **exact(asdict(mark))))
        balances = Portfolio(Decimal(exact(account.cash)),Decimal(exact(account.quantity)))
        view = StrategyView(trigger,history,balances)
        evaluated = graph.evaluate(view) if graph and trigger == latest else None
        reason = "hold"
        intent = None
        if trigger != latest:
            reason = "late_observation"
        elif account.orders.pending is not None:
            reason = "pending_order"
        elif protective := exits.evaluate(account,trigger):
            reason,intent = protective
        elif evaluated is not None:
            reason,intent = evaluated
        elif program:
            grant = program.request(view)
            if grant is None:
                reason = "warmup"
            else:
                intent = decode_intent(python_worker.invoke(source, "on_close", grant))
                if intent:
                    reason = "strategy_signal"
        elif config.strategy == "buy-hold":
            if first_strategy_signal:
                reason,intent = "strategy_signal",MarketIntent("buy")
                first_strategy_signal = False
        elif mean_values is not None:
            close, mean = mean_values
            if mean is None:
                reason = "warmup"
            else:
                intent = close_mean_intent(close, mean, balances)
                if intent:
                    reason = "strategy_signal"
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
        if report_progress is not None and (len(marks) % 256 == 0 or len(marks) == total):
            report_progress(snapshot("replaying", total, len(marks), len(account.fills), marks[-1], quote_asset))
    if report_progress is not None:
        report_progress(snapshot("analyzing", total, len(marks), len(account.fills), marks[-1] if marks else None,
                                 quote_asset))
    account.finish(events[-1].time_ms if events else 0)
    equity = mark.equity if mark is not None else Fraction(initial)
    benchmark.finish(events[-1].time_ms if events else 0)
    baseline = summarize_benchmark(benchmark, benchmark_marks, Fraction(initial))
    drawdowns = analyze_drawdowns(marks, Fraction(initial))
    distribution = analyze_returns(marks, manifest["timeframeMs"])
    trades = analyze_trades(account.fills, marks[-1]["at_ms"] if marks else None)
    excursions = excursion_tracker.summarize()
    performance = analyze_regime_performance(marks, regimes.samples, trades.closed, manifest["timeframeMs"])
    costs = attribute_costs(account.fills)
    concentration = analyze_concentration(trades)
    exposure = exposure_tracker.summarize(trades, events[0].time_ms if events else 0,
                                          marks[-1]["at_ms"] if marks else 0)
    metrics = calculate_metrics(MetricInputs(
        Fraction(initial), equity, len(account.fills),
        costs.fees,
        drawdowns.max_depth,
        mark.realized if mark is not None else Fraction(0),
        mark.unrealized if mark is not None else Fraction(0),
        risk_statistics(marks, manifest["timeframeMs"]),
        drawdowns.longest_duration_ms, distribution, trades, excursions, costs, exposure, concentration, baseline,
    ))
    return {"engine":"spot-fast-v1" if fast else "spot-reference-v1", "strategyRevision":strategy_revision,"engineSha256":engine_fingerprint(),"candleSha256":manifest["candleSha256"],
            "benchmark":exact(baseline.payload()),
            "version":1, "policy":"spot-close-v1", "config":asdict(config), "decisions":decisions,
            "orders":[exact(asdict(o)) for o in account.orders.orders],
            "fills":[exact(asdict(f)) for f in account.fills], "marks":marks,
            "metricRegistryVersion": METRIC_REGISTRY_VERSION, "quoteAsset": manifest["instrument"]["quoteAsset"],
            "metrics": exact(metrics), "drawdownAnalysis": exact(drawdowns.payload()),
            "returnDistribution": exact(distribution.payload()), "tradeStatistics": exact(trades.payload()),
            "tradeExcursions": exact(excursions.payload()), "tradeStreaks": trades.streak_payload(),
            "marketRegimes": regimes.payload(), "regimePerformance": exact(performance),
            "profitConcentration": exact(concentration.payload())}
