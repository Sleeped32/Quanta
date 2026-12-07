#!/usr/bin/env bash
set -euo pipefail

if (( $# > 1 )) || { (( $# == 1 )) && [[ $1 != --native ]]; }; then
  echo "Usage: $0 [--native]" >&2
  exit 2
fi

root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
cd "$root"
manifest="$root/apps/desktop/src-tauri/Cargo.toml"
research_python="$root/research/.venv/bin/python"
cargo_target=$(realpath -m "${CARGO_TARGET_DIR:-$root/apps/desktop/src-tauri/target}")

pnpm install --frozen-lockfile --offline
uv sync --project research --locked --offline --no-python-downloads

pnpm --filter @quanta/contracts run typecheck
pnpm --filter @quanta/contracts test
pnpm --filter @quanta/desktop test
pnpm --filter @quanta/desktop build

PYTHONPATH="$root/research/src" "$research_python" -B -m unittest discover -s research/tests
cargo +stable fmt --manifest-path "$manifest" --check
cargo +stable clippy --manifest-path "$manifest" --target-dir "$cargo_target" --locked --offline --all-targets -- -D warnings
QUANTA_TEST_PYTHON="$research_python" cargo +stable test --manifest-path "$manifest" --target-dir "$cargo_target" --locked --offline

if [[ ${1:-} == --native ]]; then
  cargo +stable build --manifest-path "$manifest" --target-dir "$cargo_target" --locked --offline --features desktop
  "$root/scripts/check-foundation-sway.sh" "$cargo_target/debug/quanta" "$research_python"
fi
