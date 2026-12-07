"""Build a complete queue admission plan from a validated finite search space."""

from dataclasses import asdict, replace
from itertools import islice
import json
import sys

from quanta_research.experiment import Experiment
from quanta_research.search_space import parse_search_space

MAX_TRIALS = 16


def build_grid(config: Experiment, raw: object) -> dict:
    space = parse_search_space(raw)
    if config.strategy != "close-mean" and any(name == "period" for name, _ in space.parameters):
        raise ValueError("The period parameter applies to close versus moving average.")
    candidates = list(islice(space.candidates(), MAX_TRIALS + 1))
    if not candidates:
        raise ValueError("This grid has no eligible candidates.")
    if len(candidates) > MAX_TRIALS:
        raise ValueError(f"Choose a grid with at most {MAX_TRIALS} eligible candidates for one queue submission.")
    return {"spaceId": space.identifier(), "trials": [
        {"config": asdict(replace(config, **values)), "parameters": values} for values in candidates
    ]}


if __name__ == "__main__":
    try:
        base = Experiment(**json.loads(sys.argv[1]))
        print(json.dumps({"valid": True, **build_grid(base, json.loads(sys.argv[2]))}))
    except (IndexError, ValueError, TypeError) as error:
        print(json.dumps({"valid": False, "error": str(error)}))
