"""Read-only schema and compilation operations for the structured editor."""

import json
import sys

from quanta_research.programmatic_strategy import compile_programmatic
from quanta_research.structured_strategy import compile_strategy, component_catalog


def respond(request: object) -> object:
    """Dispatch editor requests without resolving files or loading source."""
    if not isinstance(request, dict):
        raise ValueError("Unknown editor operation.")
    try:
        if request == {"op": "catalog"}:
            return component_catalog()
        if request.keys() == {"op", "python_components"} and request["op"] == "catalog":
            if not isinstance(request["python_components"], list):
                raise ValueError("Expected Python component declarations.")
            return component_catalog(request["python_components"])
        if request.keys() == {"op", "definition"} and request["op"] == "validate":
            return {"revision": compile_strategy(request["definition"]).revision}
        if request.keys() == {"op", "definition"} and request["op"] == "validate_programmatic":
            return compile_programmatic(request["definition"]).metadata()
    except ValueError as error:
        return {"error": str(error)}
    raise ValueError("Unknown editor operation.")


if __name__ == "__main__":
    print(json.dumps(respond(json.load(sys.stdin))))
