"""Configurable, deterministic one-minute spot scenarios for local research."""

from hashlib import sha256
import json
from pathlib import Path
from random import Random
import signal
import sys

from quanta_research.market_catalog import DatasetCatalog
from quanta_research.market_normalize import normalize_history


INSTRUMENT = {
    "version": 1, "kind": "instrument", "marketType": "spot", "instrumentId": "SYNTHUSD",
    "venue": "synthetic", "baseAsset": "SYNTH", "quoteAsset": "USD",
    "priceTick": "0.01", "quantityStep": "0.00001",
}
TIMEFRAME_MS = 60_000
START_MS = 1_735_689_600_000
GENERATOR_VERSION = 1
LIMITS = {
    "seed": ("Seed", 0, 4_294_967_295),
    "candles": ("Candles", 1, 10_000),
    "startPriceCents": ("Starting price in cents", 1, 100_000_000),
    "trendBps": ("Total trend", -9_000, 20_000),
    "volatilityBps": ("Volatility", 0, 2_500),
}

SCENARIO_TEMPLATES = (
    {
        "id": "quiet-range", "name": "Quiet range", "version": 1,
        "description": "Small price moves around a flat trend.",
        "settings": {"seed": 7, "candles": 240, "startPriceCents": 10_000, "trendBps": 0, "volatilityBps": 45},
    },
    {
        "id": "steady-rise", "name": "Steady rise", "version": 1,
        "description": "An upward trend with modest price variation.",
        "settings": {"seed": 19, "candles": 240, "startPriceCents": 10_000, "trendBps": 1_700, "volatilityBps": 120},
    },
    {
        "id": "volatile-decline", "name": "Volatile decline", "version": 1,
        "description": "A downward trend with larger price swings.",
        "settings": {"seed": 31, "candles": 240, "startPriceCents": 10_000, "trendBps": -2_200, "volatilityBps": 900},
    },
)


def scenario_templates() -> list[dict]:
    return [{**template, "settings": dict(template["settings"])} for template in SCENARIO_TEMPLATES]


def _price(cents: int) -> str:
    return f"{cents // 100}.{cents % 100:02d}"


def _candles(settings: dict, snapshot_id: str):
    rng = Random(settings["seed"])
    start = opened = settings["startPriceCents"]
    count = settings["candles"]
    trend = settings["trendBps"]
    volatility = settings["volatilityBps"]
    for index in range(count):
        timestamp = START_MS + index * TIMEFRAME_MS
        target = start + start * trend * (index + 1) // (10_000 * count)
        change = rng.randint(-volatility, volatility)
        closed = max(1, target + target * change // 10_000)
        high_base, low_base = max(opened, closed), min(opened, closed)
        high = high_base + high_base * rng.randint(0, volatility) // 20_000
        low = max(1, low_base - low_base * rng.randint(0, volatility) // 20_000)
        yield {
            "version": 1, "kind": "candle", "instrumentId": INSTRUMENT["instrumentId"],
            "venue": INSTRUMENT["venue"], "provider": "quanta-scenario",
            "sourceSnapshotId": snapshot_id, "timeframeMs": TIMEFRAME_MS,
            "openTimeMs": timestamp, "closeTimeMs": timestamp + TIMEFRAME_MS,
            "availableTimeMs": timestamp + TIMEFRAME_MS, "complete": True,
            "open": _price(opened), "high": _price(high), "low": _price(low),
            "close": _price(closed), "volume": str(rng.randint(1, 250)),
        }
        opened = closed


def publish_scenario(catalog: DatasetCatalog, settings: object, *, template_id: str | None = None) -> str:
    """Publish a versioned scenario as an immutable, explicitly synthetic dataset."""
    if not isinstance(settings, dict) or settings.keys() != LIMITS.keys():
        raise ValueError("Provide all synthetic scenario settings.")
    for key, (label, lower, upper) in LIMITS.items():
        value = settings[key]
        if type(value) is not int or not lower <= value <= upper:
            raise ValueError(f"{label} must be an integer from {lower} to {upper}.")
    source = {
        "kind": "synthetic", "generator": "bounded-spot-trend", "generatorVersion": GENERATOR_VERSION,
        "seed": settings["seed"], "startMs": START_MS,
        "endMs": START_MS + settings["candles"] * TIMEFRAME_MS,
        "parameters": settings,
    }
    if template_id is not None:
        template = next((entry for entry in SCENARIO_TEMPLATES if entry["id"] == template_id), None)
        if template is None:
            raise ValueError("Unknown synthetic scenario template.")
        source["template"] = {"id": template["id"], "version": template["version"]}
    canonical = json.dumps(source, sort_keys=True, separators=(",", ":")).encode()
    snapshot = sha256(canonical).hexdigest()
    history = normalize_history(INSTRUMENT, TIMEFRAME_MS, _candles(settings, snapshot))
    return catalog.publish(history, source)


if __name__ == "__main__":
    signal.alarm(30)
    try:
        arguments = sys.argv[1:]
        if arguments == ["--templates"]:
            print(json.dumps({"valid": True, "templates": scenario_templates()}))
        else:
            root, payload, *template = arguments
            if len(template) > 1:
                raise ValueError("Expected one scenario template.")
            dataset_id = publish_scenario(
                DatasetCatalog(Path(root)), json.loads(payload), template_id=template[0] if template else None,
            )
            print(json.dumps({"valid": True, "datasetId": dataset_id}))
    except (ValueError, OSError) as error:
        print(json.dumps({"valid": False, "error": str(error) if isinstance(error, ValueError)
                          else "Could not publish the synthetic scenario."}))
