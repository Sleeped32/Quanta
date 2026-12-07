"""Run one bounded, deterministic Quanta Lab worker fixture."""

import ctypes
import hashlib
import json
import os
import resource
import select
import signal
import sys
import time
from pathlib import Path

MEMORY_LIMIT = 192 * 1024**2
FILE_LIMIT = 1024**2
TICK = 0.16


def write_checkpoint(directory: Path, job: int, step: int, digest: str) -> None:
    checkpoint = {"version": 1, "job": job, "step": step, "sha256": digest}
    pending = directory / "checkpoint.pending"
    with pending.open("xb") as output:
        output.write(json.dumps(checkpoint).encode())
        output.flush()
        os.fsync(output.fileno())
    os.replace(pending, directory / "checkpoint.json")


def main() -> int:
    """Write complete checkpoints to the assigned job directory."""
    directory = Path(sys.argv[1])
    job, start, total, parent = map(int, sys.argv[2:6])
    scenario = sys.argv[6]

    # Install the signal before checking for a parent that already exited.
    prctl = ctypes.CDLL(None, use_errno=True).prctl
    if prctl(1, signal.SIGKILL, 0, 0, 0) != 0 or os.getppid() != parent:
        return 73
    resource.setrlimit(resource.RLIMIT_AS, (MEMORY_LIMIT, MEMORY_LIMIT))
    resource.setrlimit(resource.RLIMIT_FSIZE, (FILE_LIMIT, FILE_LIMIT))

    if scenario == "timeout":
        time.sleep(30)
        return 73

    digest = hashlib.sha256(f"quanta-worker-v1:{start}".encode()).hexdigest()
    if start:
        write_checkpoint(directory, job, start, digest)
    for step in range(start + 1, total + 1):
        if select.select([sys.stdin], [], [], TICK)[0]:
            return 75
        if step == 2 and scenario == "crash":
            os._exit(70)
        if step == 2 and scenario == "memory_limit":
            try:
                bytearray(MEMORY_LIMIT + 1)
            except MemoryError:
                return 71
            return 73

        digest = hashlib.sha256(f"quanta-worker-v1:{step}".encode()).hexdigest()
        write_checkpoint(directory, job, step, digest)

    with (directory / "result.pending").open("xb") as output:
        output.write(f"{digest}\n".encode())
        output.flush()
        os.fsync(output.fileno())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
