"""Build a complete queue admission plan from a validated finite search space."""

from dataclasses import asdict, replace
from itertools import islice
import json
import random
import sys

from quanta_research.experiment import Experiment
from quanta_research.search_space import SearchSpace, parse_search_space

MAX_TRIALS = 16


def _validated_space(config: Experiment, raw: object) -> SearchSpace:
    space = parse_search_space(raw)
    if config.strategy != "close-mean" and any(name == "period" for name, _ in space.parameters):
        raise ValueError("The period parameter applies to close versus moving average.")
    return space


def build_grid(config: Experiment, raw: object) -> dict:
    space = _validated_space(config, raw)
    candidates = list(islice(space.candidates(), MAX_TRIALS + 1))
    if not candidates:
        raise ValueError("This grid has no eligible candidates.")
    if len(candidates) > MAX_TRIALS:
        raise ValueError(f"Choose a grid with at most {MAX_TRIALS} eligible candidates for one queue submission.")
    return _plan(config, space, candidates)


def build_random(config: Experiment, raw: object, trials: int, seed: int) -> dict:
    space = _validated_space(config, raw)
    if type(trials) is not int or not 1 <= trials <= MAX_TRIALS:
        raise ValueError(f"Choose between 1 and {MAX_TRIALS} random trials.")
    if type(seed) is not int or not 0 <= seed < 2**32:
        raise ValueError("Choose a whole-number seed between 0 and 4294967295.")
    rng = random.Random(seed)
    sample = []
    for count, candidate in enumerate(space.candidates(), 1):
        if count <= trials:
            sample.append((count, candidate))
            continue
        slot = rng.randrange(count)
        if slot < trials:
            sample[slot] = (count, candidate)
    if len(sample) < trials:
        raise ValueError("The random trial count exceeds the eligible candidate count.")
    candidates = [candidate for _, candidate in sorted(sample)]
    return {**_plan(config, space, candidates), "seed": seed}


def _plan(config: Experiment, space: SearchSpace, candidates: list[dict[str, int]]) -> dict:
    return {"spaceId": space.identifier(), "trials": [
        {"config": asdict(replace(config, **values)), "parameters": values} for values in candidates
    ]}


if __name__ == "__main__":
    try:
        base = Experiment(**json.loads(sys.argv[1]))
        space = json.loads(sys.argv[2])
        plan = build_random(base, space, **json.loads(sys.argv[3])) if len(sys.argv) == 4 else build_grid(base, space)
        print(json.dumps({"valid": True, **plan}))
    except (IndexError, ValueError, TypeError) as error:
        print(json.dumps({"valid": False, "error": str(error)}))
