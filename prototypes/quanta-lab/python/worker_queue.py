"""Own the bounded synthetic worker queue and its recoverable local records."""

import fcntl
import hashlib
import json
import os
import select
import stat
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from ipc_wire import VERSION, InvalidFrame, integer, read_request, write_frame

SLOTS = 2
STEPS = 16
MAX_JOBS = 64
WORKLOAD = "quanta-worker-v1"
SCENARIOS = {"normal", "crash", "memory_limit", "timeout"}
STATES = {"queued", "running", "succeeded", "failed", "cancelled", "interrupted"}
RECORD_KEYS = {
    "id",
    "scenario",
    "state",
    "total",
    "completed",
    "resumedFrom",
    "artifact",
    "reason",
}


def sync_directory(path: Path) -> None:
    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def atomic_json(path: Path, value: dict) -> None:
    temporary = path.with_suffix(".pending")
    temporary.unlink(missing_ok=True)
    with temporary.open("xb") as output:
        output.write(json.dumps(value, separators=(",", ":")).encode())
        output.flush()
        os.fsync(output.fileno())
    os.replace(temporary, path)
    sync_directory(path.parent)


def private_directory(path: Path, *, create: bool = False) -> Path:
    if create:
        path.mkdir(mode=0o700, exist_ok=True)
    info = path.stat(follow_symlinks=False)
    if (
        not stat.S_ISDIR(info.st_mode)
        or info.st_uid != os.geteuid()
        or info.st_mode & 0o077
    ):
        raise ValueError("Expected an owner-only job directory")
    return path


def private_file(path: Path, flags: int) -> int:
    descriptor = os.open(path, flags | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    info = os.fstat(descriptor)
    if (
        not stat.S_ISREG(info.st_mode)
        or info.st_uid != os.geteuid()
        or info.st_nlink != 1
        or info.st_mode & 0o077
    ):
        os.close(descriptor)
        raise ValueError("Expected an owner-only regular file")
    return descriptor


def bounded_read(path: Path, limit: int) -> bytes:
    with os.fdopen(private_file(path, os.O_RDONLY), "rb") as source:
        content = source.read(limit + 1)
    if len(content) > limit:
        raise ValueError("Persisted record exceeds its size limit")
    return content


def digest_for(step: int) -> str:
    return hashlib.sha256(f"{WORKLOAD}:{step}".encode()).hexdigest()


def checkpoint_step(directory: Path, job: dict) -> int:
    try:
        value = json.loads(bounded_read(directory / "checkpoint.json", 512))
        if (
            isinstance(value, dict)
            and value.keys() == {"version", "job", "step", "sha256"}
            and type(value["version"]) is int
            and value["version"] == VERSION
            and integer(value["job"], job["id"], job["id"])
            and integer(value["step"], 1, STEPS)
            and value["sha256"] == digest_for(value["step"])
        ):
            return value["step"]
    except (OSError, ValueError):
        pass
    return 0


def artifact_info(path: Path) -> dict:
    content = bounded_read(path, 65)
    if content != f"{digest_for(STEPS)}\n".encode():
        raise ValueError("Unexpected fixture result")
    return {"size": len(content), "sha256": hashlib.sha256(content).hexdigest()}


class Ledger:
    """Persist one ordered, versioned manifest with a single writer."""

    def __init__(self, root: Path) -> None:
        self.root = private_directory(root, create=True)
        self.path = root / "queue.json"
        self.jobs: list[dict] = []

    def load(self) -> None:
        self.path.with_suffix(".pending").unlink(missing_ok=True)
        try:
            data = json.loads(bounded_read(self.path, 128 * 1024))
        except FileNotFoundError:
            return
        if not (
            isinstance(data, dict)
            and data.get("version") == VERSION
            and data.get("workload") == WORKLOAD
            and isinstance(data.get("jobs"), list)
            and len(data["jobs"]) <= MAX_JOBS
        ):
            raise ValueError("Unsupported worker ledger")
        for expected_id, job in enumerate(data["jobs"], 1):
            if not (
                isinstance(job, dict)
                and job.keys() == RECORD_KEYS
                and integer(job["id"], expected_id, expected_id)
                and isinstance(job["scenario"], str)
                and job["scenario"] in SCENARIOS
                and isinstance(job["state"], str)
                and job["state"] in STATES
                and integer(job["completed"], 0, STEPS)
                and job["total"] == STEPS
                and (
                    job["resumedFrom"] is None
                    or integer(job["resumedFrom"], 1, expected_id - 1)
                )
                and (
                    job["reason"] is None
                    or isinstance(job["reason"], str)
                    and len(job["reason"]) <= 64
                )
            ):
                raise ValueError("Invalid job record")
        self.jobs = data["jobs"]
        for job in self.jobs:
            if job["state"] in {"queued", "running"}:
                self.interrupt(job)
            elif job["state"] == "succeeded":
                try:
                    if job["artifact"] != artifact_info(
                        self.directory(job) / "result.bin"
                    ):
                        raise ValueError("Persisted result descriptor does not match")
                except (OSError, ValueError):
                    self.finish(job, "failed", "artifact_invalid")
            else:
                self.tidy(job, keep_checkpoint=job["state"] == "interrupted")
        self.save()

    def save(self) -> None:
        atomic_json(
            self.path, {"version": VERSION, "workload": WORKLOAD, "jobs": self.jobs}
        )

    def directory(self, job: dict, *, create: bool = False) -> Path:
        path = self.root / f"job-{job['id']}"
        if create:
            return private_directory(path, create=True)
        try:
            return private_directory(path)
        except FileNotFoundError:
            return path

    def tidy(self, job: dict, *, keep_checkpoint: bool) -> None:
        directory = self.directory(job)
        for filename in ("checkpoint.pending", "result.pending", "result.bin"):
            (directory / filename).unlink(missing_ok=True)
        if not keep_checkpoint:
            (directory / "checkpoint.json").unlink(missing_ok=True)

    def finish(self, job: dict, state: str, reason: str | None = None) -> None:
        if state != "succeeded":
            self.tidy(job, keep_checkpoint=state == "interrupted")
            job["artifact"] = None
        job.update(state=state, reason=reason)
        self.save()

    def checkpoint(self, job: dict) -> int:
        while True:
            step = checkpoint_step(self.directory(job), job)
            if step or job["resumedFrom"] is None:
                return step
            job = self.jobs[job["resumedFrom"] - 1]

    def interrupt(self, job: dict) -> None:
        job["completed"] = self.checkpoint(job)
        self.finish(job, "interrupted", "coordinator_interrupted")

    def submit(self, scenario: str, previous: dict | None = None) -> None:
        if len(self.jobs) == MAX_JOBS:
            raise ValueError("queue_full")

        new_job = {
            "id": len(self.jobs) + 1,
            "scenario": scenario,
            "state": "queued",
            "total": STEPS,
            "completed": 0,
            "resumedFrom": None,
            "artifact": None,
            "reason": None,
        }
        if previous is not None:
            step = self.checkpoint(previous)
            if previous["state"] != "interrupted" or scenario != "normal" or not step:
                raise ValueError("checkpoint_unavailable")
            new_job.update(completed=step, resumedFrom=previous["id"])
        self.jobs.append(new_job)
        self.save()


@dataclass
class Active:
    process: subprocess.Popen
    deadline: float
    stop_reason: str | None = None
    force_at: float = 0

    def stop(self, reason: str) -> None:
        if self.stop_reason is None:
            self.stop_reason = reason
            self.force_at = time.monotonic() + 0.25
            if self.process.stdin is not None:
                self.process.stdin.close()


class Scheduler:
    """Dispatch FIFO jobs, monitor children and commit terminal states."""

    def __init__(self, ledger: Ledger, source: str) -> None:
        self.ledger = ledger
        self.source = source
        self.active: dict[int, Active] = {}

    def tick(self) -> None:
        now = time.monotonic()
        for job in self.ledger.jobs:
            active = self.active.get(job["id"])
            if active is None:
                continue
            directory = self.ledger.directory(job)
            step = checkpoint_step(directory, job)
            if step > job["completed"]:
                job["completed"] = step
                self.ledger.save()

            code = active.process.poll()
            if code is None:
                if now >= active.deadline:
                    active.stop("wall_limit")
                if active.stop_reason is not None and now >= active.force_at:
                    active.process.kill()
                continue
            if active.process.stdin is not None:
                active.process.stdin.close()
            del self.active[job["id"]]
            self.finalize(job, active.stop_reason, code)

        for job in self.ledger.jobs:
            if len(self.active) == SLOTS:
                break
            if job["state"] == "queued":
                self.launch(job)

    def launch(self, job: dict) -> None:
        directory = self.ledger.directory(job, create=True)
        job["state"] = "running"
        self.ledger.save()
        try:
            process = subprocess.Popen(
                [
                    sys.executable,
                    "-I",
                    "-B",
                    "-u",
                    "-c",
                    self.source,
                    str(directory),
                    str(job["id"]),
                    str(job["completed"]),
                    str(STEPS),
                    str(os.getpid()),
                    job["scenario"],
                ],
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                env={},
                close_fds=True,
            )
        except OSError:
            self.ledger.finish(job, "failed", "worker_start")
            return
        budget = 1.0 if job["scenario"] == "timeout" else 5.0
        self.active[job["id"]] = Active(process, time.monotonic() + budget)

    def finalize(self, job: dict, stop_reason: str | None, code: int) -> None:
        if stop_reason is not None:
            state = "cancelled" if stop_reason == "user_cancelled" else "failed"
            self.ledger.finish(job, state, stop_reason)
        elif code != 0:
            reason = "memory_limit" if code == 71 else "worker_crashed"
            self.ledger.finish(job, "failed", reason)
        else:
            directory = self.ledger.directory(job)
            try:
                pending = directory / "result.pending"
                artifact = artifact_info(pending)
                if checkpoint_step(directory, job) != STEPS:
                    raise ValueError("Final checkpoint is missing")
                os.replace(pending, directory / "result.bin")
                sync_directory(directory)
            except (OSError, ValueError):
                self.ledger.finish(job, "failed", "artifact_invalid")
            else:
                job.update(completed=STEPS, artifact=artifact)
                self.ledger.finish(job, "succeeded")

    def cancel(self, job: dict) -> None:
        if job["state"] == "queued":
            self.ledger.finish(job, "cancelled", "user_cancelled")
        elif job["state"] == "running":
            self.active[job["id"]].stop("user_cancelled")

    def snapshot(self) -> dict:
        return {
            "slots": SLOTS,
            "jobs": [
                dict(
                    job,
                    workerPid=self.active[job["id"]].process.pid
                    if job["id"] in self.active
                    else None,
                )
                for job in self.ledger.jobs
            ],
        }

    def close(self) -> None:
        for active in self.active.values():
            active.process.kill()
        for active in self.active.values():
            if active.process.stdin is not None:
                active.process.stdin.close()
            active.process.wait()
        self.active.clear()
        for job in self.ledger.jobs:
            if job["state"] in {"queued", "running"}:
                self.ledger.interrupt(job)


def handle(scheduler: Scheduler, command: object) -> dict:
    if not isinstance(command, dict):
        raise ValueError("invalid_command")
    op = command.get("op")
    if op == "list" and command.keys() == {"op"}:
        return scheduler.snapshot()
    if op == "submit" and command.keys() == {"op", "scenario"}:
        scenario = command["scenario"]
        if not isinstance(scenario, str) or scenario not in SCENARIOS:
            raise ValueError("unknown_scenario")
        scheduler.ledger.submit(scenario)
    elif op in ("cancel", "resume") and command.keys() == {"op", "job"}:
        job_id = command["job"]
        if not integer(job_id, 1, len(scheduler.ledger.jobs)):
            raise ValueError("unknown_job")
        job = scheduler.ledger.jobs[job_id - 1]
        if op == "cancel":
            scheduler.cancel(job)
        else:
            scheduler.ledger.submit(job["scenario"], job)
    else:
        raise ValueError("invalid_command")
    scheduler.tick()
    return scheduler.snapshot()


def serve(scheduler: Scheduler) -> None:
    source, sink = sys.stdin.buffer, sys.stdout.buffer
    last_id = 0
    negotiated = False
    while True:
        scheduler.tick()
        timeout = 0.025 if scheduler.active else None
        if not select.select([source], [], [], timeout)[0]:
            continue
        request = read_request(source)
        if request is None:
            break
        request_id = request["id"]
        if request_id <= last_id:
            raise InvalidFrame("Request ID is not increasing")
        last_id = request_id
        envelope = {"version": VERSION, "id": request_id}
        command = request["command"]
        if request["version"] != VERSION:
            raise InvalidFrame("Unsupported request version")
        if not negotiated and command == {"op": "hello", "versions": [VERSION]}:
            negotiated = True
            result = {
                "op": "hello",
                "version": VERSION,
                "capabilities": ["worker_queue"],
            }
        elif not negotiated:
            raise InvalidFrame("Negotiation required")
        else:
            try:
                result = {"op": "queue", "snapshot": handle(scheduler, command)}
            except ValueError as error:
                code = str(error)
                codes = {
                    "invalid_command",
                    "unknown_scenario",
                    "unknown_job",
                    "queue_full",
                    "checkpoint_unavailable",
                }
                if code not in codes:
                    raise
                write_frame(
                    sink,
                    dict(
                        envelope,
                        kind="error",
                        code=code,
                        message=code.replace("_", " "),
                    ),
                )
                continue
        write_frame(sink, dict(envelope, kind="reply", result=result))


def main() -> int:
    """Claim the store for this coordinator, recover it and serve host requests."""
    os.umask(0o077)
    ledger = Ledger(Path(sys.argv[1]))
    descriptor = private_file(ledger.root / "lock", os.O_CREAT | os.O_RDWR)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        ledger.load()
        scheduler = Scheduler(ledger, sys.argv[2])
        try:
            serve(scheduler)
        finally:
            scheduler.close()
    except (OSError, ValueError, InvalidFrame):
        return 60
    finally:
        os.close(descriptor)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
