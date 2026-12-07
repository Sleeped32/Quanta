"""Syntax validation and stable identities for Python source documents."""

import ast
from hashlib import sha256

from quanta_research.isolated_python import SOURCE_LIMIT, STDLIB_SHA256


def validate_source(source: object, *, entry_point: str | None = None, positional_args: int | None = None) -> dict:
    """Compile editor text for syntax without importing or executing it."""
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
    if entry_point:
        tree = ast.parse(source)
        function = next((item for item in reversed(tree.body)
                         if isinstance(item, ast.FunctionDef) and item.name == entry_point), None)
        if function is None:
            return {"error": f"Declare a top-level {entry_point} function."}
        if positional_args is not None:
            arguments = function.args
            capacity = len(arguments.posonlyargs) + len(arguments.args)
            required = capacity - len(arguments.defaults)
            if (
                required > positional_args
                or (capacity < positional_args and arguments.vararg is None)
                or any(default is None for default in arguments.kw_defaults)
            ):
                noun = "argument" if positional_args == 1 else "arguments"
                return {"error": f"The {entry_point} function must accept {positional_args} positional {noun}."}
    return {"source_sha256": sha256(data).hexdigest(), "dependencies_sha256": STDLIB_SHA256}
