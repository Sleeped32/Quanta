"""Confirm the pinned Quanta Lab runtime and exit when its host closes stdin."""

import sys


def main() -> int:
    """Send the startup marker after checking the interpreter and its dependency."""
    if (
        sys.implementation.name != "cpython"
        or sys.version_info[:3] != (3, 14, 10)
        or sys.version_info.releaselevel != "final"
    ):
        return 42

    try:
        import packaging
    except ModuleNotFoundError as error:
        if error.name == "packaging":
            return 41
        raise

    if packaging.__version__ != "25.0":
        return 43

    print("QUANTA_PYTHON_READY", flush=True)
    sys.stdin.buffer.read(1)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
