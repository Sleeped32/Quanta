"""Versioned finite integer search spaces for historical spot experiments."""

from dataclasses import asdict, dataclass
from hashlib import sha256
from itertools import product
import json
from math import prod
import operator
import sys

BOUNDS = {
    "period": (1, 500),
    "fee_bps": (0, 9999),
    "slippage_bps": (0, 9999),
    "stop_bps": (1, 9999),
    "target_bps": (1, 9999),
}
COMPARISONS = {"<": operator.lt, "<=": operator.le, "==": operator.eq,
               "!=": operator.ne, ">=": operator.ge, ">": operator.gt}
MAX_COMBINATIONS = 100_000


@dataclass(frozen=True, slots=True)
class Constraint:
    left: str
    op: str
    right: str | int

    def matches(self, candidate: dict[str, int]) -> bool:
        right = candidate[self.right] if isinstance(self.right, str) else self.right
        return COMPARISONS[self.op](candidate[self.left], right)


@dataclass(frozen=True, slots=True)
class SearchSpace:
    parameters: tuple[tuple[str, tuple[int, ...]], ...]
    constraints: tuple[Constraint, ...]

    def candidates(self):
        names, domains = zip(*self.parameters, strict=True)
        for values in product(*domains):
            candidate = dict(zip(names, values, strict=True))
            if all(constraint.matches(candidate) for constraint in self.constraints):
                yield candidate

    def identifier(self) -> str:
        """Fingerprint the canonical domains and constraints."""
        constraints = sorted((asdict(rule) for rule in self.constraints), key=lambda rule: json.dumps(rule, sort_keys=True))
        canonical = {"version": 1, "parameters": dict(self.parameters), "constraints": constraints}
        encoded = json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode()
        return sha256(encoded).hexdigest()

    def preview(self) -> dict:
        """Give exact counts and one candidate without submitting an experiment."""
        candidates = self.candidates()
        first = next(candidates, None)
        eligible = (1 + sum(1 for _ in candidates)) if first is not None else 0
        return {"spaceId": self.identifier(), "version": 1,
                "combinations": prod(len(domain) for _, domain in self.parameters), "eligible": eligible, "first": first}


def _domain(name: str, raw: object) -> tuple[int, ...]:
    if name not in BOUNDS or not isinstance(raw, dict):
        raise ValueError(f"Unsupported search parameter {name}.")
    lower, upper = BOUNDS[name]
    if raw.keys() == {"values"}:
        values = raw["values"]
        if not isinstance(values, list) or not values or any(type(value) is not int for value in values):
            raise ValueError(f"{name} requires a nonempty list of integers.")
        if len(values) != len(set(values)):
            raise ValueError(f"{name} contains duplicate search values.")
        domain = tuple(sorted(values))
    elif raw.keys() == {"min", "max", "step"}:
        first, last, step = (raw[key] for key in ("min", "max", "step"))
        if any(type(value) is not int for value in (first, last, step)) or not lower <= first <= last <= upper or step < 1:
            raise ValueError(f"{name} requires valid integer range endpoints within {lower}–{upper} and a positive step.")
        domain = tuple(range(first, last + 1, step))
    else:
        raise ValueError(f"{name} requires values or a range with min, max and step.")
    if not lower <= domain[0] <= domain[-1] <= upper:
        raise ValueError(f"{name} search values must be between {lower} and {upper}.")
    return domain


def _constraint(fields: dict, raw: object) -> Constraint:
    if not isinstance(raw, dict) or raw.keys() != {"left", "op", "right"}:
        raise ValueError("A search constraint requires left, op and right.")
    left, op, right = (raw[key] for key in ("left", "op", "right"))
    if not isinstance(left, str) or left not in fields or not isinstance(op, str) or op not in COMPARISONS:
        raise ValueError("A search constraint needs a declared parameter and a supported comparison.")
    if type(right) is not int and (not isinstance(right, str) or right not in fields):
        raise ValueError("A search constraint compares with a declared parameter or an integer.")
    return Constraint(left, op, right)


def parse_search_space(raw: object) -> SearchSpace:
    if not isinstance(raw, dict) or raw.keys() - {"constraints"} != {"version", "parameters"}:
        raise ValueError("A search space requires version and parameters.")
    if type(raw["version"]) is not int or raw["version"] != 1:
        raise ValueError("Unsupported search space version.")
    parameters = raw["parameters"]
    if not isinstance(parameters, dict) or not parameters:
        raise ValueError("A search space must declare at least one parameter.")
    if any(not isinstance(name, str) for name in parameters):
        raise ValueError("Search parameter names are strings.")
    domains = tuple((name, _domain(name, value)) for name, value in sorted(parameters.items()))
    if prod(len(domain) for _, domain in domains) > MAX_COMBINATIONS:
        raise ValueError(f"Choose at most {MAX_COMBINATIONS:,} search combinations.")
    constraints = raw.get("constraints", [])
    if not isinstance(constraints, list) or len(constraints) > 16:
        raise ValueError("Choose up to sixteen search constraints.")
    return SearchSpace(domains, tuple(_constraint(parameters, rule) for rule in constraints))


if __name__ == "__main__":
    try:
        print(json.dumps({"valid": True, **parse_search_space(json.loads(sys.argv[1])).preview()}))
    except (IndexError, ValueError) as error:
        print(json.dumps({"valid": False, "error": str(error)}))
