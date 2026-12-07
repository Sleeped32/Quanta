"""Bounded deterministic workload used to verify the production job lifecycle."""

import resource
import time


def main() -> None:
    """Compute and publish one fixture integer."""
    resource.setrlimit(resource.RLIMIT_AS, (128 * 1024 * 1024,) * 2)
    resource.setrlimit(resource.RLIMIT_CPU, (2, 2))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    total = 0
    for offset in range(0, 64, 4):
        total += sum(value * value for value in range(offset, offset + 4))
        time.sleep(0.07)
    print(total, flush=True)


if __name__ == "__main__":
    main()
