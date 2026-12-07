"""Read-only schema and compilation operations for the structured editor."""

from hashlib import sha256
import json
import sys

from quanta_research.isolated_python import SOURCE_LIMIT, STDLIB_SHA256
from quanta_research.programmatic_strategy import compile_programmatic
from quanta_research.structured_strategy import compile_strategy, component_catalog


def _validate_source(source: object) -> dict:
    if not isinstance(source, str) or not source.strip():
        raise ValueError("Enter Python source.")
    try:
        data = source.encode("utf-8")
    except UnicodeError as error:
        raise ValueError("Source must be valid UTF-8.") from error
    if len(data) > SOURCE_LIMIT:
        raise ValueError("Python source exceeds the 64 KiB limit.")
    try:
        compile(source, "<strategy source>", "exec", dont_inherit=True)
    except SyntaxError as error:
        line = error.lineno or 1
        column = max(1, error.offset or 1)
        if error.text:
            column = len(error.text[:column - 1].encode("utf-16-le")) // 2 + 1
        return {"error": error.msg, "line": line, "column": column}
    return {"source_sha256": sha256(data).hexdigest(), "dependencies_sha256": STDLIB_SHA256}


def respond(request: object) -> object:
    """Dispatch editor requests without resolving files or loading source."""
    if not isinstance(request, dict):
        raise ValueError("Unknown editor operation.")
    try:
        if request.keys() == {"op", "source"} and request["op"] == "validate_source":
            return _validate_source(request["source"])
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
