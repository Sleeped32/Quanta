"""Read-only schema and compilation operations for the structured editor."""

import json
import sys

from quanta_research.structured_strategy import compile_strategy, component_catalog


def respond(request):
    if request == {"op":"catalog"}:
        return component_catalog()
    if request.keys() == {"op","definition"} and request["op"] == "validate":
        try:
            plan=compile_strategy(request["definition"])
            return {"revision":plan.revision}
        except ValueError as error:
            return {"error":str(error)}
    raise ValueError("Unknown editor operation.")


if __name__ == "__main__":
    print(json.dumps(respond(json.load(sys.stdin))))
