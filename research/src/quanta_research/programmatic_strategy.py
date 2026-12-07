"""Declarative Python strategy interface for close-driven spot replay."""

from dataclasses import asdict, dataclass
from decimal import Decimal
from hashlib import sha256
import json

from quanta_research.python_components import (
    MAX_WARMUP_BARS,
    MAX_WIRE_INTEGER,
    IntegerParameter,
    is_identifier,
    is_sha256,
    parse_parameters,
)
from quanta_research.source_validation import validate_source
from quanta_research.strategy_runtime import MarketIntent, StrategyView

TIMEFRAME_MS = 60_000
CANDLE_FIELDS = ("openTimeMs", "closeTimeMs", "availableTimeMs", "open", "high", "low", "close", "volume")


@dataclass(frozen=True, slots=True)
class ProgrammaticPlan:
    """Pin the callable identity, bounded candle grant and resolved parameters."""

    strategy_id: str
    revision: str
    lookback_bars: int
    source_sha256: str
    dependencies_sha256: str
    parameters: tuple[tuple[str, IntegerParameter], ...]
    values: tuple[tuple[str, int], ...]

    def metadata(self) -> dict:
        """Return parameter discovery and the resolved strategy revision."""
        return {
            "revision": self.revision,
            "timeframe": "1m",
            "lookback_bars": self.lookback_bars,
            "parameters": {name: {"type": "integer", **asdict(parameter)} for name, parameter in self.parameters},
            "values": dict(self.values),
        }

    def request(self, view: StrategyView) -> dict | None:
        """Grant a detached, chronological snapshot or abstain during warm-up."""
        if any(event.time_ms > view.trigger.time_ms for event in view.history):
            raise ValueError("History contains a future observation.")
        window = view.history[-self.lookback_bars :]
        if not window or len(window) < self.lookback_bars or window[-1] != view.trigger:
            return None
        if any(event.candle["timeframeMs"] != TIMEFRAME_MS or not event.candle["complete"] for event in window):
            raise ValueError("Programmatic v1 needs completed one-minute candles.")
        if any(
            current.candle["openTimeMs"] - previous.candle["openTimeMs"] != TIMEFRAME_MS
            for previous, current in zip(window, window[1:])
        ):
            return None
        return {
            "candles": [{field: event.candle[field] for field in CANDLE_FIELDS} for event in window],
            "portfolio": {"cash": format(view.portfolio.cash, "f"), "quantity": format(view.portfolio.quantity, "f")},
            "parameters": dict(self.values),
        }


def compile_programmatic(spec: object) -> ProgrammaticPlan:
    """Validate a source-free strategy declaration and resolve its parameters."""
    fields = {"schema", "id", "timeframe", "lookback_bars", "source_sha256", "dependencies_sha256", "parameters"}
    if not isinstance(spec, dict) or spec.keys() - {"values"} != fields:
        raise ValueError("Invalid programmatic strategy fields.")
    if type(spec["schema"]) is not int or spec["schema"] != 1 or not is_identifier(spec["id"]):
        raise ValueError("Unsupported programmatic strategy schema or ID.")
    if spec["timeframe"] != "1m":
        raise ValueError("Programmatic v1 requires one-minute candles.")
    lookback = spec["lookback_bars"]
    if type(lookback) is not int or not 1 <= lookback <= MAX_WARMUP_BARS:
        raise ValueError("Invalid programmatic lookback.")
    if not all(is_sha256(spec[field]) for field in ("source_sha256", "dependencies_sha256")):
        raise ValueError("Expected Python source and dependency SHA-256 identities.")
    parameters = parse_parameters(spec["parameters"])
    overrides = spec.get("values", {})
    if not isinstance(overrides, dict) or overrides.keys() - dict(parameters).keys():
        raise ValueError("Unexpected programmatic parameter values.")
    values = {}
    for name, parameter in parameters:
        value = overrides.get(name, parameter.default)
        if type(value) is not int or not parameter.min <= value <= parameter.max:
            raise ValueError(f"{name}: invalid programmatic parameter value.")
        values[name] = value
    canonical = json.dumps(
        {"kind": "programmatic", **spec, "values": values}, sort_keys=True, separators=(",", ":"),
    ).encode()
    return ProgrammaticPlan(
        spec["id"], sha256(canonical).hexdigest(), lookback, spec["source_sha256"],
        spec["dependencies_sha256"], parameters, tuple(values.items()),
    )


def compile_programmatic_draft(draft: object) -> tuple[dict, ProgrammaticPlan]:
    """Resolve a bounded manifest and compile the declared strategy without executing source."""
    if not isinstance(draft, dict):
        raise ValueError("Expected a Python strategy draft.")
    manifest = draft.get("manifest")
    if not isinstance(manifest, str) or len(manifest.encode()) > 16 * 1024:
        raise ValueError("Expected a bounded Python strategy manifest.")
    try:
        definition = json.loads(manifest)
    except (ValueError, RecursionError) as error:
        raise ValueError("The programmatic manifest is not valid JSON.") from error
    if not isinstance(definition, dict):
        raise ValueError("Expected a programmatic manifest object.")
    identity = validate_source(draft.get("source"), entry_point="on_close", positional_args=1)
    if "error" in identity:
        raise ValueError(f"Python source: {identity['error']}")
    definition.update(identity)
    plan = compile_programmatic(definition)
    definition["values"] = dict(plan.values)
    return definition, plan


def decode_intent(value: object) -> MarketIntent | None:
    """Convert one worker reply into the existing simulated spot order contract."""
    if value is None:
        return None
    if not isinstance(value, dict) or value.keys() - {"quantity_atoms"} != {"side"}:
        raise ValueError("Expected one simulated market intent or null.")
    quantity = None
    if "quantity_atoms" in value:
        atoms = value["quantity_atoms"]
        if type(atoms) is not int or not 1 <= atoms <= MAX_WIRE_INTEGER:
            raise ValueError("Expected positive base atoms for the simulated market intent.")
        quantity = Decimal(f"{atoms}e-8")
    return MarketIntent(value["side"], quantity)
