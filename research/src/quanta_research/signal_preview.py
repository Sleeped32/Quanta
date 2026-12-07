"""Bounded, availability-ordered previews of structured strategy nodes."""

from itertools import islice

from quanta_research.market_parquet import CandleFile
from quanta_research.python_components import is_identifier, is_sha256
from quanta_research.replay_history import close_windows
from quanta_research.simulation_clock import market_events
from quanta_research.structured_strategy import FIELDS, Scalar, StructuredEvaluator, compile_strategy

MAX_PREVIEW_CANDLES = 2048
MAX_PAGE_SIZE = 120


def _value(value: Scalar) -> str | bool | None:
    return str(value) if type(value) is int else value


def preview_signal(catalog, dataset_id: str, definition: object, node_id: str, offset: int, count: int) -> dict:
    """Project one node and its inputs from the initial bounded replay window."""
    if type(offset) is not int or not 0 <= offset < MAX_PREVIEW_CANDLES:
        raise ValueError("Invalid signal preview page offset.")
    if type(count) is not int or not 1 <= count <= MAX_PAGE_SIZE:
        raise ValueError("Invalid signal preview page size.")
    if not is_sha256(dataset_id) or not is_identifier(node_id):
        raise ValueError("Choose a dataset and component to preview.")
    plan = compile_strategy(definition)
    if any(node.component for node in plan.nodes):
        raise ValueError("Signal previews currently support built-in components.")
    selected = next((node for node in plan.nodes if node.name == node_id), None)
    if selected is None:
        raise ValueError("The selected component is missing from the draft.")
    _, path = catalog.resolve(dataset_id)
    with CandleFile(path) as source:
        if source.timeframe_ms != 60000:
            raise ValueError("Signal previews require one-minute candles.")
        prefix = list(islice(source.candles(), MAX_PREVIEW_CANDLES + 1))
        truncated = len(prefix) > MAX_PREVIEW_CANDLES
        cutoff = prefix.pop()["openTimeMs"] if truncated else None
        events = market_events(source.instrument, source.timeframe_ms, prefix)
    evaluator = StructuredEvaluator(plan)
    ports = tuple(field for field in FIELDS[selected.op] if field in {"input", "left", "right"})
    rows = []
    total = 0
    for event, history in close_windows(events, 1):
        if cutoff is not None and event.time_ms > cutoff:
            break
        total += 1
        if total > offset + count:
            continue
        values = evaluator.observe(event) if history[-1] == event else None
        if total <= offset:
            continue
        present = values is not None
        output = values[node_id] if present else None
        rows.append({
            "open_ms": event.candle["openTimeMs"],
            "available_ms": event.time_ms,
            "state": "late" if not present else "unavailable" if output is None else "value",
            "value": _value(output),
            "inputs": {
                port: _value(values[ref]) if present else None
                for port, ref in zip(ports, selected.refs, strict=True)
            },
        })
    return {
        "node": node_id, "revision": plan.revision, "output": selected.output_type,
        "offset": offset, "total": total, "truncated": truncated, "rows": rows,
    }
