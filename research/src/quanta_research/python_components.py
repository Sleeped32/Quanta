"""Declarative interface for Python nodes in structured strategies."""

import re
from dataclasses import asdict, dataclass

from quanta_research.component_metadata import ComponentMetadata

IDENTIFIER = re.compile(r"[a-z][a-z0-9_-]{0,47}")
PORT = re.compile(r"[a-z][a-z0-9_]{0,31}")
SHA256 = re.compile(r"[0-9a-f]{64}")
PORT_TYPES = ("number", "boolean")
MAX_WIRE_INTEGER = 2**53 - 1
MAX_WARMUP_BARS = 512
MAX_VERSION = 2**31 - 1


def is_identifier(value: object) -> bool:
    """Check a structured strategy or component ID."""
    return isinstance(value, str) and IDENTIFIER.fullmatch(value) is not None


def is_sha256(value: object) -> bool:
    """Check a lowercase SHA-256 identity without touching source files."""
    return isinstance(value, str) and SHA256.fullmatch(value) is not None


@dataclass(frozen=True, slots=True)
class IntegerParameter:
    """Inclusive wire-safe bounds and a default for a Python parameter."""

    min: int
    max: int
    default: int

    @classmethod
    def parse(cls, raw: object) -> "IntegerParameter":
        """Validate a parameter declaration received over JSON."""
        if (
            not isinstance(raw, dict)
            or raw.keys() != {"min", "max", "default"}
            or not all(type(value) is int for value in raw.values())
            or not -MAX_WIRE_INTEGER <= raw["min"] <= raw["default"] <= raw["max"] <= MAX_WIRE_INTEGER
        ):
            raise ValueError("Invalid Python integer parameter bounds or default.")
        return cls(raw["min"], raw["max"], raw["default"])


def parse_parameters(raw: object) -> tuple[tuple[str, IntegerParameter], ...]:
    """Read at most eight named integer parameter definitions."""
    if (
        not isinstance(raw, dict)
        or len(raw) > 8
        or any(not isinstance(name, str) or not PORT.fullmatch(name) for name in raw)
    ):
        raise ValueError("Invalid Python parameter declarations.")
    return tuple((name, IntegerParameter.parse(value)) for name, value in sorted(raw.items()))


@dataclass(frozen=True, slots=True)
class PythonComponent:
    """Versioned scalar component contract resolved without loading Python code."""

    id: str
    version: int
    inputs: tuple[tuple[str, str], ...]
    output: str
    parameters: tuple[tuple[str, IntegerParameter], ...]
    warmup_bars: int
    source_sha256: str
    dependencies_sha256: str
    metadata: ComponentMetadata | None = None

    @classmethod
    def parse(cls, raw: object) -> "PythonComponent":
        """Read and validate an untrusted declaration."""
        fields = {
            "id", "version", "inputs", "output", "parameters", "warmup_bars",
            "source_sha256", "dependencies_sha256",
        }
        if not isinstance(raw, dict) or raw.keys() - {"metadata"} != fields or not is_identifier(raw["id"]):
            raise ValueError("Invalid Python component declaration.")
        name = raw["id"]
        if type(raw["version"]) is not int or not 1 <= raw["version"] <= MAX_VERSION:
            raise ValueError(f"{name}: invalid Python component version.")
        if type(raw["warmup_bars"]) is not int or not 1 <= raw["warmup_bars"] <= MAX_WARMUP_BARS:
            raise ValueError(f"{name}: invalid Python component warm-up.")
        if raw["output"] not in PORT_TYPES:
            raise ValueError(f"{name}: unsupported Python component output type.")
        if not all(is_sha256(raw[field]) for field in ("source_sha256", "dependencies_sha256")):
            raise ValueError(f"{name}: expected Python source and dependency SHA-256 identities.")
        inputs, parameters = raw["inputs"], raw["parameters"]
        if not all(isinstance(group, dict) and len(group) <= 8 for group in (inputs, parameters)):
            raise ValueError(f"{name}: invalid Python component input or parameter declarations.")
        names = (*inputs, *parameters)
        if (
            any(not isinstance(key, str) or not PORT.fullmatch(key) or key in {"id", "op", "version"} for key in names)
            or len(set(names)) != len(names)
            or any(kind not in PORT_TYPES for kind in inputs.values())
        ):
            raise ValueError(f"{name}: invalid or conflicting Python component ports and parameters.")
        try:
            parsed_parameters = parse_parameters(parameters)
        except ValueError as error:
            raise ValueError(f"{name}: {error}") from error
        metadata = ComponentMetadata.parse(raw["metadata"]) if "metadata" in raw else None
        return cls(
            name, raw["version"], tuple(sorted(inputs.items())), raw["output"], parsed_parameters,
            raw["warmup_bars"], raw["source_sha256"], raw["dependencies_sha256"], metadata,
        )

    def catalog_entry(self) -> dict:
        """Expose detached, declarative metadata to editors."""
        return {
            "id": self.id,
            "version": self.version,
            "inputs": dict(self.inputs),
            "output": self.output,
            "parameters": {name: {"type": "integer", **asdict(parameter)} for name, parameter in self.parameters},
            "runtime": "python",
            "warmup_bars": self.warmup_bars,
            "source_sha256": self.source_sha256,
            "dependencies_sha256": self.dependencies_sha256,
            **({"metadata": asdict(self.metadata)} if self.metadata else {}),
        }


def resolve_components(raw: object, builtins: set[str]) -> dict[tuple[str, int], PythonComponent]:
    """Index bounded declarations by their stable component ID and version."""
    if not isinstance(raw, list) or len(raw) > 16:
        raise ValueError("Expected up to 16 Python component declarations.")
    components = {}
    for declaration in raw:
        component = PythonComponent.parse(declaration)
        key = (component.id, component.version)
        if component.id in builtins or key in components:
            raise ValueError(f"{component.id}: duplicate or reserved component ID and version.")
        components[key] = component
    return components
