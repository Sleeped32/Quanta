"""Entry point for the desktop-owned research process."""

import sys


def main() -> int:
    """Confirm the pinned interpreter and wait for the parent to close stdin."""
    if (
        sys.implementation.name != "cpython"
        or sys.version_info[:3] != (3, 14, 10)
        or sys.version_info.releaselevel != "final"
    ):
        return 42
    sys.stdout.buffer.write(b"Q")
    sys.stdout.buffer.flush()
    sys.stdin.buffer.read()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
