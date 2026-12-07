"""Choose one feasible historical replay using an Optuna study of prior trials."""

from itertools import islice
import json
import math
import random
import signal
import sys
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from quanta_research.experiment import Experiment


def next_trial(
    config: "Experiment",
    raw: object,
    trials: int,
    seed: int,
    history: list[tuple[dict[str, int], float | tuple[float | None, ...] | None]],
    mode: str = "net_return",
) -> dict:
    """Reconstruct the study and select a unique eligible parameter assignment."""
    import optuna
    from optuna.trial import TrialState, create_trial

    from quanta_research.grid_search import MAX_TRIALS, _plan, _validated_space

    if optuna.__version__ != "5.1.0":
        raise ValueError("Intelligent search requires the locked Optuna 5.1.0 runtime.")
    directions = {
        "net_return": ["maximize"],
        "return_drawdown": ["maximize", "minimize"],
        "worst_window_return": ["maximize"],
    }
    if mode not in directions:
        raise ValueError("Unsupported intelligent search objectives.")
    space = _validated_space(config, raw)
    if type(trials) is not int or not 1 <= trials <= MAX_TRIALS:
        raise ValueError(f"Choose between 1 and {MAX_TRIALS} intelligent search trials.")
    if type(seed) is not int or not 0 <= seed < 2**32:
        raise ValueError("Choose a whole-number seed between 0 and 4294967295.")
    if len(history) >= trials:
        raise ValueError("Intelligent search trial budget is exhausted.")
    if len(list(islice(space.candidates(), trials))) < trials:
        raise ValueError("The intelligent search trial count exceeds the eligible candidate count.")

    # A separate deterministic stream per evaluation allows reconstruction without an RNG checkpoint.
    random_stream = random.Random(seed * MAX_TRIALS + len(history))
    sampler = optuna.samplers.TPESampler(seed=random_stream.getrandbits(32), n_startup_trials=2)
    optuna.logging.set_verbosity(optuna.logging.WARNING)
    study = optuna.create_study(sampler=sampler, directions=directions[mode])
    distributions = {
        name: optuna.distributions.CategoricalDistribution(domain)
        for name, domain in space.parameters
    }
    used = set()
    for parameters, value in history:
        if parameters.keys() != distributions.keys():
            raise ValueError("Saved trial has a different parameter space.")
        used.add(tuple(parameters[name] for name in distributions))
        values = value if isinstance(value, (list, tuple)) else (value,)
        if len(values) != len(directions[mode]):
            raise ValueError("Saved trial has a different objective vector.")
        if all(item is not None and math.isfinite(item) for item in values):
            study.add_trial(create_trial(params=parameters, distributions=distributions, values=values))

    for _ in range(12):
        trial = study.ask(distributions)
        candidate = trial.params
        if (tuple(candidate[name] for name in distributions) not in used
                and all(rule.matches(candidate) for rule in space.constraints)):
            return _plan(config, space, [candidate])
        study.tell(trial, state=TrialState.FAIL)

    # Sparse constraints or an almost exhausted space can defeat rejection sampling.
    # Reservoir sampling keeps this fallback bounded in memory.
    remaining = 0
    for candidate in space.candidates():
        if tuple(candidate[name] for name in distributions) not in used:
            remaining += 1
            if random_stream.randrange(remaining) == 0:
                fallback = candidate
    if remaining == 0:
        raise ValueError("No unused eligible candidate remains.")
    return _plan(config, space, [fallback])


if __name__ == "__main__":
    signal.alarm(10)
    from quanta_research.experiment import Experiment

    try:
        config, source, request, *history = sys.argv[1:]
        plan = next_trial(
            Experiment(**json.loads(config)), json.loads(source),
            **json.loads(request), history=json.loads(history[0]) if history else [],
        )
        print(json.dumps({"valid": True, **plan}))
    except (ValueError, TypeError, KeyError) as error:
        print(json.dumps({"valid": False, "error": str(error)}))
