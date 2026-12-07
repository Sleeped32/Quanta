# Python runtime delivery

P0-06 uses a small trusted coordinator fixture to establish how Quanta Lab launches Python, detects failures and shuts down. The fixture checks CPython 3.14.10 and the locked `packaging==25.0` dependency before reporting readiness. The host supplies the fixture source and an absolute interpreter path. It starts the interpreter in isolated mode with a cleared environment and fixed arguments. A failure leaves the desktop available, with the status and a restart control under **Diagnostics → Python runtime**. [Native checks](validation/RESULTS.md#p0-06--python-runtime-lifecycle)

## Production desktop

Run the [locked production setup](../README.md#production-dependency-setup) and pass the absolute `research/.venv/bin/python` path via `QUANTA_PYTHON` when launching [Quanta](../README.md#build-and-launch-quanta). Open **Diagnostics → Python runtime** to view readiness and restart the coordinator. A wrong or missing interpreter leaves the rest of the workspace usable. Relaunch Quanta to change the configured path.

The Rust host runs its embedded coordinator under pinned CPython in isolated mode with a cleared environment. It closes stdin on normal app exit or restart, and kills and reaps the child if it exceeds the shutdown grace period. [Production validation](validation/PHASE-1.md#p1-11--python-process-management)

## Development

From the repository root, build Quanta Lab as described in the [handoff](../HANDOFF.md). Provision the environment with uv and give the application the virtual environment’s interpreter path.

```sh
lab="$PWD/prototypes/quanta-lab"
uv python install --no-bin 3.14.10
uv sync --project "$lab/python" --locked --managed-python --no-python-downloads
QUANTA_LAB_PYTHON="$lab/python/.venv/bin/python" "$lab/src-tauri/target/debug/quanta-lab"
```

Keep the `.venv/bin/python` spelling even when it is a symlink. Resolving the symlink to the base interpreter would bypass the virtual environment’s dependencies. After warming uv’s cache, use `--offline` for a locked sync. To change the interpreter path, relaunch Quanta Lab with the new value. Restarting from Diagnostics retries the configured path and replaces a running child only after reaping it. [uv Python management](https://docs.astral.sh/uv/guides/install-python/) · [uv locking and syncing](https://docs.astral.sh/uv/concepts/projects/sync/)

## Controlled Linux delivery

For the first Linux package, stage an app-owned `core-runtime` directory containing a versioned, upstream Python Build Standalone `install_only` build and the target’s locked wheels. Validate the upstream archive digest and the wheel hashes during release assembly. Use the x86-64 GNU build for the current Arch target and record its archive identity, minimum glibc version, and third-party licenses alongside the shipped binary. Install each release into its own directory so the desktop and Python runtime can be upgraded and rolled back together.

The validation staged a copy of the pinned uv-managed interpreter, installed the wheel offline from the exported lock and moved the complete prefix. The Quanta Lab binary then launched that interpreter directly with an empty executable search path. The following recreates the staged runtime from an already provisioned interpreter and a warm uv cache.

```sh
lab="$PWD/prototypes/quanta-lab"
stage=$(mktemp -d)
base=$(uv python find --managed-python --no-python-downloads 3.14.10)
cp -a "$(dirname "$(dirname "$base")")" "$stage/core-runtime"
uv export --project "$lab/python" --locked --offline --no-emit-project \
  --no-annotate --format requirements-txt --output-file "$stage/requirements.txt"
uv pip install --offline --require-hashes --only-binary :all: --link-mode copy \
  --python "$stage/core-runtime/bin/python3.14" \
  --target "$stage/core-runtime/lib/python3.14/site-packages" \
  -r "$stage/requirements.txt"
QUANTA_LAB_PYTHON="$stage/core-runtime/bin/python3.14" \
  "$lab/src-tauri/target/debug/quanta-lab"
```

A production launcher should derive that absolute path from its installed resources. The desktop launches the interpreter directly and requires no package manager or dependency download at startup. Release verification still needs the production coordinator and its native wheels, install and rollback tests on the minimum supported Linux target, and the measured package size. [Python Build Standalone](https://docs.astral.sh/python-build-standalone/)

## Ownership and limits

Rust owns one coordinator, continuously observes its exit, and leaves a crash visible until an explicit restart. A startup deadline bounds the readiness wait. The host closes the coordinator’s stdin and gives it 350 ms for graceful shutdown before killing and reaping it. The probe emits one readiness marker, and typed commands and artifact transport are P0-07 work. Descendant ownership, worker failure isolation and job recovery are P0-08 work. Custom code stays outside this probe and requires the controls in the [security design](SECURITY.md).
