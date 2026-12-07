"""Typed and versioned component definitions for the Quanta Lab spot prototype."""

import hashlib
import inspect
import json
import re
from collections import deque
from collections.abc import Callable, Iterable
from dataclasses import dataclass

from reference_spot import ATOMS, Candle, Config, Intent, Result, View, simulate

Scalar = int | bool | None
Condition = tuple[bool | None, bool | None]
IDENTIFIER = re.compile(r"[a-z][a-z0-9_-]{0,47}")
FIELDS = {
    "close": (),
    "constant": ("value",),
    "sma": ("input", "period"),
    "ema": ("input", "period"),
    "rsi": ("input", "period"),
    "python_offset": ("input", "offset"),
    "lt": ("left", "right"),
    "gt": ("left", "right"),
    "cross_above": ("left", "right"),
    "cross_below": ("left", "right"),
    "and": ("left", "right"),
}
PREDICATES = {"lt", "gt", "cross_above", "cross_below", "and"}


@dataclass(frozen=True, slots=True)
class Node:
    name: str
    op: str
    refs: tuple[str, ...]
    param: int = 0


@dataclass(frozen=True, slots=True)
class Plan:
    strategy_id: str
    revision: str
    nodes: tuple[Node, ...]
    entry: str
    exit: str
    quantity_atoms: int
    extension_sha256: str | None


@dataclass(frozen=True, slots=True)
class StrategyRun:
    revision: str
    conditions: tuple[Condition, ...]
    result: Result


def _identifier(value: object) -> bool:
    return isinstance(value, str) and IDENTIFIER.fullmatch(value) is not None


def _parse_node(raw: object) -> Node:
    if not isinstance(raw, dict) or not _identifier(raw.get("id")):
        raise ValueError("Invalid component ID")
    name = raw["id"]
    op = raw.get("op")
    if not isinstance(op, str) or op not in FIELDS:
        raise ValueError(f"{name}: unsupported component")
    if type(raw.get("version")) is not int or raw["version"] != 1:
        raise ValueError(f"{name}: unsupported component version")
    fields = FIELDS[op]
    if raw.keys() != {"id", "op", "version", *fields}:
        raise ValueError(f"{name}: invalid component fields")
    refs = tuple(raw[field] for field in fields if field in {"input", "left", "right"})
    if not all(_identifier(ref) for ref in refs):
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


def _trusted_offset(value: int, offset: int) -> int:
    """Built-in demonstration of a Python scalar component, with no external imports."""
    return value + offset


def compile_strategy(spec: object) -> Plan:
    """Validate ports and dependencies, then pin the canonical strategy revision."""
    if not isinstance(spec, dict) or spec.keys() != {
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
        or not _identifier(spec["id"])
    ):
        raise ValueError("Unsupported strategy schema or ID")
    if spec["timeframe"] != "1m":
        raise ValueError("Unsupported timeframe, expected 1m")
    allocation = spec["allocation"]
    if (
        not isinstance(allocation, dict)
        or allocation.keys() != {"quantity_atoms"}
        or type(allocation["quantity_atoms"]) is not int
        or not 0 < allocation["quantity_atoms"] < 2**63
    ):
        raise ValueError("Invalid fixed allocation")
    if not isinstance(spec["nodes"], list) or not 1 <= len(spec["nodes"]) <= 64:
        raise ValueError("Expected 1–64 component nodes")
    nodes = {}
    for raw in spec["nodes"]:
        node = _parse_node(raw)
        if node.name in nodes:
            raise ValueError(f"{node.name}: duplicate component ID")
        nodes[node.name] = node
    for node in nodes.values():
        for ref in node.refs:
            if ref not in nodes:
                raise ValueError(f"{node.name}: missing component reference {ref}")
            if (nodes[ref].op in PREDICATES) != (node.op == "and"):
                raise ValueError(f"{node.name}: incompatible input type for {ref}")
    for action in ("entry", "exit"):
        name = spec[action]
        if (
            not _identifier(name)
            or name not in nodes
            or nodes[name].op not in PREDICATES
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
    extension = None
    if any(node.op == "python_offset" for node in nodes.values()):
        extension = hashlib.sha256(
            inspect.getsource(_trusted_offset).encode()
        ).hexdigest()
    canonical = {
        **spec,
        "nodes": sorted(spec["nodes"], key=lambda raw: raw["id"]),
        "extension_sha256": extension,
    }
    revision = hashlib.sha256(
        json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    return Plan(
        spec["id"],
        revision,
        tuple(ordered.values()),
        spec["entry"],
        spec["exit"],
        allocation["quantity_atoms"],
        extension,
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
    if node.op in {"sma", "ema"}:
        return _average(node.op, node.param)
    if node.op == "rsi":
        return _rsi(node.param)
    if node.op.startswith("cross_"):
        return _crossover(node.op == "cross_above")
    if node.op == "python_offset":
        return lambda value: (
            None if value is None else _trusted_offset(value, node.param)
        )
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


def intent_for(condition: Condition, quantity: int, plan: Plan) -> Intent | None:
    entry, exit_ = condition
    if quantity == 0 and entry is True:
        return Intent("buy", plan.quantity_atoms)
    if quantity > 0 and exit_ is True:
        return Intent("sell")
    return None


def run_strategy(candles: Iterable[Candle], config: Config, plan: Plan) -> StrategyRun:
    """Evaluate components only as the P0-11 simulator reveals completed candles."""
    evaluators = tuple(
        (node, _operation(node) if node.refs else None) for node in plan.nodes
    )
    conditions = []

    def decide(view: View) -> Intent | None:
        for candle in view.history if not conditions else view.history[-1:]:
            values = {}
            for node, evaluate in evaluators:
                if evaluate is not None:
                    value = evaluate(*(values[ref] for ref in node.refs))
                else:
                    value = candle.close_ticks if node.op == "close" else node.param
                values[node.name] = value
        condition = (values[plan.entry], values[plan.exit])
        conditions.append(condition)
        return intent_for(condition, view.quantity, plan)

    result = simulate(candles, config, decide)
    return StrategyRun(plan.revision, tuple(conditions), result)
