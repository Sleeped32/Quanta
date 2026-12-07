"""Local approval snapshots and the fail-closed Linux Python worker."""

import argparse
from dataclasses import dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import stat
import subprocess
from tempfile import NamedTemporaryFile, TemporaryFile

from quanta_research.python_components import is_sha256

STDLIB_SHA256 = sha256(b"quanta:python-3.14.10:stdlib-only:v1\n").hexdigest()
SOURCE_LIMIT = 64 * 1024
REQUEST_LIMIT = 512 * 1024
RESPONSE_LIMIT = 8192
RUNTIME_FILES = (
    "/usr/bin/python3.14",
    "/usr/lib/python3.14",
    "/usr/lib/ld-linux-x86-64.so.2",
    "/usr/lib/libpython3.14.so.1.0",
    "/usr/lib/libc.so.6",
    "/usr/lib/libm.so.6",
    "/usr/lib/libffi.so.8",
    "/usr/lib/libseccomp.so.2",
)


def _read_source(path: str | Path, *, directory: int | None = None) -> bytes:
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size > SOURCE_LIMIT:
            raise ValueError("Expected a bounded regular Python source file.")
        if directory is not None and (info.st_uid != os.getuid() or info.st_mode & 0o077):
            raise ValueError("Python approval file must be private.")
        source = stream.read(SOURCE_LIMIT + 1)
        if not source or len(source) > SOURCE_LIMIT:
            raise ValueError("Expected a bounded non-empty Python source file.")
        return source


@dataclass(frozen=True, slots=True)
class ApprovedSource:
    """An immutable approved source snapshot for the current experiment."""

    text: str


class ApprovedPython:
    """Use only reviewed source bytes with the pinned runtime dependency set."""

    def __init__(self, root: Path):
        self.directory = root / "python-approvals"

    def _approval_directory(self) -> int:
        fd = os.open(self.directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        info = os.fstat(fd)
        if info.st_uid != os.getuid() or info.st_mode & 0o077:
            os.close(fd)
            raise ValueError("Python approval directory must be private.")
        return fd

    def approve(self, source: Path, expected_sha256: str) -> str:
        """Snapshot explicitly reviewed UTF-8 source without importing it."""
        data = _read_source(source)
        data.decode("utf-8")
        digest = sha256(data).hexdigest()
        if digest != expected_sha256:
            raise ValueError("Python source no longer matches the reviewed identity.")
        self.directory.mkdir(parents=True, mode=0o700, exist_ok=True)
        fd = self._approval_directory()
        try:
            with NamedTemporaryFile(dir=self.directory, delete=False) as stage:
                try:
                    stage.write(data)
                    stage.flush()
                    os.fsync(stage.fileno())
                    os.replace(Path(stage.name).name, digest, src_dir_fd=fd, dst_dir_fd=fd)
                    os.fsync(fd)
                finally:
                    Path(stage.name).unlink(missing_ok=True)
        finally:
            os.close(fd)
        return digest

    def revoke(self, digest: str) -> None:
        """Remove an approval for subsequent experiments."""
        if not is_sha256(digest):
            raise ValueError("Invalid Python source identity.")
        fd = self._approval_directory()
        try:
            os.unlink(digest, dir_fd=fd)
            os.fsync(fd)
        finally:
            os.close(fd)

    def bind(self, source_sha256: str, dependencies_sha256: str) -> ApprovedSource:
        """Verify the exact approval and read its private bytes before market access."""
        if dependencies_sha256 != STDLIB_SHA256:
            raise ValueError("Unsupported Python dependency identity.")
        if not is_sha256(source_sha256):
            raise ValueError("Invalid Python source identity.")
        try:
            fd = self._approval_directory()
            try:
                source = _read_source(source_sha256, directory=fd)
            finally:
                os.close(fd)
        except OSError as error:
            raise ValueError("Python source approval is missing or unavailable.") from error
        if sha256(source).hexdigest() != source_sha256:
            raise ValueError("Approved Python source identity changed.")
        return ApprovedSource(source.decode("utf-8"))

    def probe(self) -> None:
        """Verify that the isolated interpreter and its controls can start."""
        if _execute({"op": "probe"}) is not True:
            raise ValueError("Python isolation is unavailable.")

    def invoke(self, source: ApprovedSource, operation: str, grant: dict) -> object:
        """Send bounded data to a fresh sandbox and return an untrusted JSON value."""
        if operation not in ("evaluate", "on_close"):
            raise ValueError("Unknown Python runtime entry point.")
        return _execute({"op": operation, "source": source.text, "grant": grant})


def _execute(request: dict) -> object:
    body = json.dumps(request, allow_nan=False, separators=(",", ":")).encode()
    if len(body) > REQUEST_LIMIT:
        raise ValueError("Python isolation request exceeds the input budget.")
    if os.getuid() == 0:
        raise ValueError("Python isolation requires an unprivileged account.")
    command = [
        "/usr/bin/bwrap", "--unshare-all", "--unshare-user", "--disable-userns",
        "--cap-drop", "ALL", "--clearenv", "--new-session", "--die-with-parent",
        "--hostname", "quanta-python",
    ]
    for path in RUNTIME_FILES:
        command.extend(("--ro-bind", path, path))
    command.extend((
        "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib", "/lib64",
        "--tmpfs", "/usr/lib/python3.14/site-packages",
        "--remount-ro", "/usr/lib/python3.14/site-packages", "--remount-ro", "/",
        "--chdir", "/", "--", "/usr/bin/python3.14", "-I", "-S", "-B",
        "-c", Path(__file__).with_name("_isolated_entry.py").read_text(),
    ))
    try:
        with TemporaryFile() as stdin, TemporaryFile() as stdout:
            stdin.write(body)
            stdin.seek(0)
            subprocess.run(
                command, env={}, stdin=stdin, stdout=stdout, stderr=subprocess.DEVNULL,
                check=True, timeout=3,
            )
            stdout.seek(0)
            output = stdout.read(RESPONSE_LIMIT + 1)
    except (OSError, subprocess.SubprocessError) as error:
        raise ValueError("Python isolation unavailable or worker failed within its limits.") from error
    if len(output) > RESPONSE_LIMIT:
        raise ValueError("Python worker exceeded its output budget.")
    try:
        result = json.loads(output)
        if isinstance(result, dict) and result.keys() == {"value"}:
            return result["value"]
    except (ValueError, RecursionError) as error:
        raise ValueError("Invalid Python worker response.") from error
    raise ValueError("Invalid Python worker response.")


def main() -> None:
    """Dispatch owner-operated approval and revocation commands."""
    parser = argparse.ArgumentParser(description="Manage reviewed Quanta Python source.")
    parser.add_argument("root", type=Path, help="Quanta market data root")
    commands = parser.add_subparsers(dest="operation", required=True)
    approval = commands.add_parser("approve")
    approval.add_argument("source", type=Path)
    approval.add_argument("--sha256", required=True)
    commands.add_parser("revoke").add_argument("source_sha256")
    args = parser.parse_args()
    worker = ApprovedPython(args.root)
    try:
        if args.operation == "approve":
            digest = worker.approve(args.source, args.sha256)
            print(json.dumps({"source_sha256": digest, "dependencies_sha256": STDLIB_SHA256}))
        else:
            worker.revoke(args.source_sha256)
    except (ValueError, OSError):
        parser.exit(1, "Could not update Python approval. Check the source and private market root.\n")


if __name__ == "__main__":
    main()
