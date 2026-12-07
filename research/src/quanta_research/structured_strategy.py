"""Compile and evaluate versioned structured spot strategies."""

import hashlib
import json
from collections import deque
from collections.abc import Callable
from dataclasses import asdict, dataclass
from fractions import Fraction
from math import isqrt
from decimal import Decimal
from quanta_research.component_metadata import BUILTIN_METADATA
from quanta_research.isolated_python import ApprovedPython, ApprovedSource
from quanta_research.python_components import PythonComponent, is_identifier, resolve_components
from quanta_research.simulation_clock import CloseEvent
from quanta_research.strategy_runtime import MarketIntent

ATOMS = 100_000_000
CANDLE_PRICES = {"close", "high", "low"}

Scalar = int | bool | None
FIELDS = {
    "close": (),
    "high": (),
    "low": (),
    "difference": ("left", "right"),
    "bollinger_upper": ("input", "period"),
    "bollinger_lower": ("input", "period"),
    "constant": ("value",),
    "sma": ("input", "period"),
    "ema": ("input", "period"),
    "rolling_high": ("input", "period"),
    "rolling_low": ("input", "period"),
    "lag": ("input", "period"),
    "ge": ("left", "right"),
    "le": ("left", "right"),
    "rsi": ("input", "period"),
    "or": ("left", "right"),
    "not": ("input",),
    "lt": ("left", "right"),
    "gt": ("left", "right"),
    "cross_above": ("left", "right"),
    "cross_below": ("left", "right"),
    "and": ("left", "right"),
}
PREDICATES = {"lt", "gt", "ge", "le", "cross_above", "cross_below", "and", "or", "not"}


@dataclass(frozen=True, slots=True)
class Node:
    name: str
    op: str
    refs: tuple[str, ...]
    param: int = 0
    component: PythonComponent | None = None
    arguments: tuple[tuple[str, int], ...] = ()

    @property
    def output_type(self) -> str:
        if self.component:
            return self.component.output
        return "boolean" if self.op in PREDICATES else "number"

    @property
    def input_types(self) -> tuple[str, ...]:
        if self.component:
            return tuple(kind for _, kind in self.component.inputs)
        return ("boolean" if self.op in ("and", "or", "not") else "number",) * len(self.refs)


@dataclass(frozen=True, slots=True)
class Plan:
    strategy_id: str
    revision: str
    nodes: tuple[Node, ...]
    entry: str
    exit: str
    quantity_atoms: int | None
    cash_bps: int | None
    cap_atoms: int | None


def component_catalog(python_components=None):
    """Discover built-ins and optionally declared Python components."""
    builtin_entries = tuple({"id": name, "version": 1, "metadata": asdict(BUILTIN_METADATA[name]), "output": "boolean" if name in PREDICATES else "number",
                  "inputs": {k: "boolean" if name in ("and","or","not") else "number"
                             for k in fields if k in ("input","left","right")},
                  "parameters": {k: {"type": "integer", "min": 1 if k == "period" else -(2**63),
                                     "max": 512 if k == "period" else 2**63-1}
                                 for k in fields if k in ("value","period")}}
                 for name,fields in sorted(FIELDS.items()))

    custom = resolve_components(python_components, set(FIELDS)) if python_components is not None else {}
    return (*builtin_entries, *(entry.catalog_entry() for _, entry in sorted(custom.items())))


def _parse_python_node(raw: dict, component: PythonComponent) -> Node:
    name = raw["id"]
    if raw.keys() != {"id", "op", "version", *dict(component.inputs), *dict(component.parameters)}:
        raise ValueError(f"{name}: invalid Python component fields")
    refs = tuple(raw[port] for port, _ in component.inputs)
    if not all(is_identifier(ref) for ref in refs):
        raise ValueError(f"{name}: invalid component reference")
    arguments = []
    for key, bounds in component.parameters:
        value = raw[key]
        if type(value) is not int or not bounds.min <= value <= bounds.max:
            raise ValueError(f"{name}: invalid integer {key}")
        arguments.append((key, value))
    return Node(name, component.id, refs, component=component, arguments=tuple(arguments))


def _parse_node(raw: object, components: dict[tuple[str, int], PythonComponent]) -> Node:
    if not isinstance(raw, dict) or not is_identifier(raw.get("id")):
        raise ValueError("Invalid component ID")
    name = raw["id"]
    op = raw.get("op")
    version = raw.get("version")
    if not isinstance(op, str):
        raise ValueError(f"{name}: unsupported component")
    if type(version) is not int:
        raise ValueError(f"{name}: unsupported component version")
    component = components.get((op, version))
    if component:
        return _parse_python_node(raw, component)
    if op not in FIELDS or version != 1:
        raise ValueError(f"{name}: unsupported component or version")
    fields = FIELDS[op]
    if raw.keys() != {"id", "op", "version", *fields}:
        raise ValueError(f"{name}: invalid component fields")
    refs = tuple(raw[field] for field in fields if field in {"input", "left", "right"})
    if not all(is_identifier(ref) for ref in refs):
        raise ValueError(f"{name}: invalid component reference")
    param = 0
    for field in fields:
        if field in {"value", "period", "offset"}:
            param = raw[field]
            if type(param) is not int or not -(2**63) <= param < 2**63:
                raise ValueError(f"{name}: invalid integer {field}")
            if field == "period" and not 1 <= param <= 512:
                raise ValueError(f"{name}: period must be 1–512")
    return Node(name, op, refs, param)


def compile_strategy(spec: object) -> Plan:
    """Validate ports and dependencies, then pin the canonical strategy revision."""
    if not isinstance(spec, dict) or spec.keys() - {"python_components"} != {
        "schema",
        "id",
        "timeframe",
        "allocation",
        "nodes",
        "entry",
        "exit",
    }:
        raise ValueError("Invalid or unsupported strategy fields")
    if (
        type(spec["schema"]) is not int
        or spec["schema"] != 1
        or not is_identifier(spec["id"])
    ):
        raise ValueError("Unsupported strategy schema or ID")
    if spec["timeframe"] != "1m":
        raise ValueError("Unsupported timeframe, expected 1m")
    allocation = spec["allocation"]
    if not isinstance(allocation, dict) or set(allocation).difference({"quantity_atoms","cash_bps","cap_atoms"}):
        raise ValueError("Invalid allocation fields.")
    if ("quantity_atoms" in allocation) == ("cash_bps" in allocation):
        raise ValueError("Declare exactly one sizing rule.")
    for key, value in allocation.items():
        maximum = 10000 if key == "cash_bps" else 2**63-1
        if type(value) is not int or not 0 < value <= maximum:
            raise ValueError("Invalid allocation limit.")
    if not isinstance(spec["nodes"], list) or not 1 <= len(spec["nodes"]) <= 64:
        raise ValueError("Expected 1–64 component nodes")
    components = resolve_components(spec.get("python_components", []), set(FIELDS))
    nodes = {}
    for raw in spec["nodes"]:
        node = _parse_node(raw, components)
        if node.name in nodes:
            raise ValueError(f"{node.name}: duplicate component ID")
        nodes[node.name] = node
    for node in nodes.values():
        for ref, kind in zip(node.refs, node.input_types, strict=True):
            if ref not in nodes:
                raise ValueError(f"{node.name}: missing component reference {ref}")
            if nodes[ref].output_type != kind:
                raise ValueError(f"{node.name}: incompatible input type for {ref}")
    for action in ("entry", "exit"):
        name = spec[action]
        if (
            not is_identifier(name)
            or name not in nodes
            or nodes[name].output_type != "boolean"
        ):
            raise ValueError(f"{action} must reference a condition")
    ordered = {}
    pending = set()

    def visit(name: str) -> None:
        if name in ordered:
            return
        if name in pending:
            raise ValueError(f"{name}: component cycle")
        pending.add(name)
        node = nodes[name]
        for ref in node.refs:
            visit(ref)
        pending.remove(name)
        ordered[name] = node

    for name in sorted(nodes):
        visit(name)
    canonical = {
        **spec,
        "nodes": sorted(spec["nodes"], key=lambda raw: raw["id"]),
        "extension_sha256": None,
    }
    if components:
        canonical["python_components"] = sorted(spec["python_components"], key=lambda item: (item["id"], item["version"]))
    else:
        canonical.pop("python_components", None)
    revision = hashlib.sha256(
        json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    return Plan(
        spec["id"],
        revision,
        tuple(ordered.values()),
        spec["entry"],
        spec["exit"],
        allocation.get("quantity_atoms"), allocation.get("cash_bps"), allocation.get("cap_atoms"),
    )


def _average(op: str, period: int) -> Callable[[Scalar], Scalar]:
    window: deque[int] = deque()
    total = 0
    ema = None

    def update(value: Scalar) -> Scalar:
        nonlocal total, ema
        if value is None:
            window.clear()
            total = 0
            ema = None
            return None
        if op == "ema" and ema is not None:
            ema = (2 * value + (period - 1) * ema) // (period + 1)
            return ema
        if len(window) == period:
            total -= window.popleft()
        window.append(value)
        total += value
        if len(window) < period:
            return None
        ema = total // period
        return ema

    return update


def _rsi(period: int) -> Callable[[Scalar], Scalar]:
    previous = None
    samples = up = down = 0

    def update(value: Scalar) -> Scalar:
        nonlocal previous, samples, up, down
        if value is None:
            previous = None
            samples = up = down = 0
            return None
        prior, previous = previous, value
        if prior is None:
            return None
        gain, loss = max(0, value - prior), max(0, prior - value)
        if samples < period:
            samples += 1
            up, down = up + gain, down + loss
            if samples < period:
                return None
            up, down = up // period, down // period
        else:
            up = ((period - 1) * up + gain) // period
            down = ((period - 1) * down + loss) // period
        return 100 * ATOMS * up // (up + down) if up + down else 50 * ATOMS

    return update


def _bollinger(period: int, upper: bool) -> Callable[[Scalar], Scalar]:
    window: deque[int] = deque()
    total = squares = 0

    def update(value: Scalar) -> Scalar:
        nonlocal total, squares
        if value is None:
            window.clear()
            total = squares = 0
            return None
        if len(window) == period:
            oldest = window.popleft()
            total -= oldest
            squares -= oldest * oldest
        window.append(value)
        total += value
        squares += value * value
        if len(window) < period:
            return None
        mean = total // period
        deviations = 2 * (isqrt(period * squares - total * total) // period)
        return mean + deviations if upper else mean - deviations

    return update


def _crossover(above: bool) -> Callable[[Scalar, Scalar], Scalar]:
    prior_left = prior_right = None

    def update(left: Scalar, right: Scalar) -> Scalar:
        nonlocal prior_left, prior_right
        old_left, old_right = prior_left, prior_right
        prior_left, prior_right = left, right
        if left is None or right is None or old_left is None or old_right is None:
            return None
        if above:
            return old_left <= old_right and left > right
        return old_left >= old_right and left < right

    return update


def _operation(node: Node) -> Callable[..., Scalar]:
    if node.op in {"rolling_high", "rolling_low", "lag"}:
        window = deque(maxlen=node.param)
        def update(value):
            if value is None:
                window.clear()
                return None
            previous = window[0] if len(window) == node.param else None
            window.append(value)
            if node.op == "lag":
                return previous
            if len(window) != node.param:
                return None
            return max(window) if node.op == "rolling_high" else min(window)
        return update
    if node.op in {"ge", "le"}:
        return lambda a,b: None if a is None or b is None else (a >= b if node.op == "ge" else a <= b)
    if node.op == "difference":
        return lambda left, right: None if left is None or right is None else left - right
    if node.op in {"bollinger_upper", "bollinger_lower"}:
        return _bollinger(node.param, node.op == "bollinger_upper")
    if node.op in {"sma", "ema"}:
        return _average(node.op, node.param)
    if node.op == "rsi":
        return _rsi(node.param)
    if node.op.startswith("cross_"):
        return _crossover(node.op == "cross_above")
    if node.op == "not":
        return lambda value: None if value is None else not value
    if node.op == "or":
        return lambda left, right: None if left is None or right is None else left or right
    if node.op == "lt":
        return lambda left, right: (
            None if left is None or right is None else left < right
        )
    if node.op == "gt":
        return lambda left, right: (
            None if left is None or right is None else left > right
        )
    if node.op == "and":
        return lambda left, right: (
            None if left is None or right is None else left and right
        )
    raise ValueError(f"No evaluator for {node.op}")


def batch_columns(plan: Plan, closes: tuple[int, ...]) -> dict[str, tuple[Scalar, ...]]:
    """Evaluate each column forward in time, with separate state for each node."""
    if any(node.component for node in plan.nodes):
        raise ValueError("Python components require the reference evaluator.")
    if any(node.op in {"high", "low"} for node in plan.nodes):
        raise ValueError("Candle high and low components require the reference evaluator.")
    columns = {}
    for node in plan.nodes:
        if node.op == "close":
            values = closes
        elif node.op == "constant":
            values = (node.param,) * len(closes)
        else:
            values = tuple(map(_operation(node), *(columns[ref] for ref in node.refs)))
        columns[node.name] = values
    return columns


def instantiate_composite(spec, *, instance, nodes, bindings, output):
    """Expand a reusable subgraph into validated v1 nodes with a namespaced output."""
    if not is_identifier(instance) or not isinstance(nodes,list) or not nodes:
        raise ValueError("Invalid composite instance.")
    components = resolve_components(spec.get("python_components", []), set(FIELDS))
    parsed = [_parse_node(raw, components) for raw in nodes]
    names = {node.name: f"{instance}-{node.name}" for node in parsed}
    if len(names) != len(nodes) or output not in names or set(names).intersection(bindings):
        raise ValueError("Invalid composite ports or node IDs.")
    sources = {**bindings, **names}
    expanded = []
    for raw,node in zip(nodes,parsed):
        mapped = dict(raw,id=names[node.name])
        ports = dict(node.component.inputs) if node.component else ("input", "left", "right")
        for port in ports:
            if port in raw:
                if raw[port] not in sources:
                    raise ValueError("Unbound composite input.")
                mapped[port] = sources[raw[port]]
        expanded.append(mapped)
    result = {**spec, "nodes": [*spec["nodes"], *expanded]}
    compile_strategy(result)
    return result, names[output]

def _python_operation(node: Node, worker: ApprovedPython, source: ApprovedSource) -> Callable[..., Scalar]:
    component = node.component
    window = deque(maxlen=component.warmup_bars)
    ports = tuple(name for name, _ in component.inputs)

    def update(*values: Scalar) -> Scalar:
        if any(value is None for value in values):
            window.clear()
            return None
        window.append(values)
        if len(window) < component.warmup_bars:
            return None
        inputs = dict(zip(ports, zip(*window), strict=True))
        result = worker.invoke(source, "evaluate", {"inputs": inputs, "parameters": dict(node.arguments)})
        if result is None:
            return None
        if component.output == "boolean" and type(result) is bool:
            return result
        if component.output == "number" and type(result) is int and -(2**63) <= result < 2**63:
            return result
        raise ValueError(f"{node.name}: Python output does not match the declared type.")

    return update


class StructuredEvaluator:
    """Evaluate one chronological stream. Reset state across missing market intervals."""
    def __init__(self, plan, python_worker: ApprovedPython | None = None):
        sources = {}
        for node in plan.nodes:
            component = node.component
            if component is None or component in sources:
                continue
            if python_worker is None:
                raise ValueError("Python components require approved code and an isolated worker.")
            sources[component] = python_worker.bind(component.source_sha256, component.dependencies_sha256)
        if sources:
            python_worker.probe()
        self.sources = sources
        self.python_worker = python_worker
        self.plan = plan
        self.operations = {}
        self.previous = None

    def observe(self, event: CloseEvent) -> dict[str, Scalar] | None:
        """Evaluate the nodes at one available close and advance their state."""
        bar = event.candle
        opened = bar["openTimeMs"]
        if self.previous is not None and opened <= self.previous:
            return None
        atoms = Fraction(bar["close"]) * ATOMS
        if atoms.denominator != 1 or bar["timeframeMs"] != 60000:
            raise ValueError("Structured v1 requires one-minute closes at eight-decimal precision.")
        if self.previous is None or opened != self.previous + 60000:
            self.operations = {
                node.name: _python_operation(node, self.python_worker, self.sources[node.component])
                if node.component else _operation(node)
                for node in self.plan.nodes if node.op not in CANDLE_PRICES and node.op != "constant"
            }
        self.previous = opened
        values = {}
        for node in self.plan.nodes:
            if node.op in CANDLE_PRICES:
                price = atoms if node.op == "close" else Fraction(bar[node.op]) * ATOMS
                if price.denominator != 1:
                    raise ValueError("Structured v1 requires candle prices at eight-decimal precision.")
                values[node.name] = int(price)
            elif node.op == "constant":
                values[node.name] = node.param
            else:
                values[node.name] = self.operations[node.name](*(values[ref] for ref in node.refs))
        return values

    def evaluate(self, view):
        values = self.observe(view.trigger)
        if values is None:
            return "late_observation", None
        holding = view.portfolio.quantity > 0
        signal = values[self.plan.exit if holding else self.plan.entry]
        if signal is None:
            return "warmup", None
        if not signal:
            return "hold", None
        if holding:
            return "strategy_signal", MarketIntent("sell")
        size = self.plan.quantity_atoms
        if size is None:
            close = Fraction(view.trigger.candle["close"])
            size = int(Fraction(view.portfolio.cash)*self.plan.cash_bps*ATOMS/(10000*close))
        if self.plan.cap_atoms is not None:
            size = min(size,self.plan.cap_atoms)
        if size == 0:
            return "below_base_atom", None
        return "strategy_signal", MarketIntent("buy", Decimal(f"{size}e-8"))
