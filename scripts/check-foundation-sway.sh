#!/usr/bin/env bash
set -euo pipefail
umask 077

if (( $# != 2 )); then
  echo "Usage: $0 /absolute/path/to/quanta /absolute/path/to/python" >&2
  exit 2
fi

binary=$1
python=$2
for dependency in sway swaymsg wtype grim jq sqlite3; do
  command -v "$dependency" >/dev/null || { echo "Native checks need $dependency." >&2; exit 1; }
done

root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
evidence=$(mktemp -d "${TMPDIR:-/tmp}/quanta-foundation-check.XXXXXXXX")
echo "Native smoke evidence is in $evidence"

export XDG_CONFIG_HOME="$evidence/config" XDG_DATA_HOME="$evidence/data"
export XDG_CACHE_HOME="$evidence/cache" XDG_RUNTIME_DIR="$evidence/runtime"
mkdir -m 700 "$XDG_CONFIG_HOME" "$XDG_DATA_HOME" "$XDG_CACHE_HOME" "$XDG_RUNTIME_DIR"
unset DISPLAY WAYLAND_DISPLAY SWAYSOCK QUANTA_GO_KEY_FILE
export WLR_BACKENDS=headless WLR_RENDERER=pixman WLR_LIBINPUT_NO_DEVICES=1 WLR_HEADLESS_OUTPUTS=1
export GDK_BACKEND=wayland WEBKIT_DISABLE_DMABUF_RENDERER=1 QUANTA_PYTHON="$python"

app_pid=
sway_pid=
mock_pid=
cleanup() {
  for pid in "$app_pid" "$sway_pid" "$mock_pid"; do
    if [[ -n $pid ]]; then
      kill "$pid" 2>/dev/null || true
      wait "$pid" 2>/dev/null || true
    fi
  done
}
trap cleanup EXIT

wait_for() {
  local explanation=$1
  shift
  for ((attempt=0; attempt < 80; attempt++)); do
    if "$@"; then return; fi
    sleep .1
  done
  echo "Timed out waiting for $explanation. See $evidence." >&2
  return 1
}

"$python" -B "$root/apps/desktop/tests/fixtures/go_mock.py" "$evidence/requests.jsonl" \
  > "$evidence/mock.port" 2> "$evidence/mock.log" &
mock_pid=$!
wait_for "a loopback provider port" test -s "$evidence/mock.port"
QUANTA_GO_MOCK_PORT=$(cat "$evidence/mock.port")
export QUANTA_GO_MOCK_PORT

cat > "$evidence/sway.conf" <<'CONFIG'
xwayland disable
output HEADLESS-1 mode 1100x760
focus_follows_mouse no
default_border pixel 1
CONFIG
sway -c "$evidence/sway.conf" > "$evidence/sway.log" 2>&1 &
sway_pid=$!
shopt -s nullglob
compositor_ready() {
  local displays=("$XDG_RUNTIME_DIR"/wayland-*)
  local sockets=("$XDG_RUNTIME_DIR"/sway-ipc.*.sock)
  if (( ${#displays[@]} == 0 || ${#sockets[@]} == 0 )); then return 1; fi
  if [[ ! -S ${displays[0]} || ! -S ${sockets[0]} ]]; then return 1; fi
  WAYLAND_DISPLAY=${displays[0]##*/}
  SWAYSOCK=${sockets[0]}
  export WAYLAND_DISPLAY SWAYSOCK
}
wait_for "the isolated compositor" compositor_ready
swaymsg -t get_version -r > "$evidence/sway-version.json"

shown() {
  swaymsg -t get_tree -r | jq -e --argjson pid "$app_pid" \
    '.. | objects | select(.pid? == $pid and .shell? == "xdg_shell")' > "$evidence/window.json"
}

launch() {
  "$binary" > "$evidence/quanta-$1.log" 2>&1 &
  app_pid=$!
  wait_for "the native Quanta window" shown
  wait_for "the embedded webview document" rg -q 'quanta: desktop document loaded' "$evidence/quanta-$1.log"
  swaymsg '[app_id="quanta"] focus' >/dev/null
  sleep .8
}

command_palette() {
  wtype -M ctrl -s 100 -k k -s 100 -m ctrl -s 250 -d 30 "$1" -s 180 -k Return -s 350
}

stop_quanta() {
  swaymsg '[app_id="quanta"] kill' >/dev/null
  wait_for "Quanta to exit normally" app_exited
  wait "$app_pid"
  app_pid=
}

app_exited() {
  ! kill -0 "$app_pid" 2>/dev/null
}

send_question() {
  local question=$1
  local context=$2
  local keys=(-k Tab -s 100 -k Tab -s 100 -d 32 "$question" -s 150 -k Tab -s 100)
  if [[ $context == yes ]]; then keys+=(-k space -s 100); fi
  wtype -s 100 "${keys[@]}" -k Tab -s 150 -k Return -s 600
}

observed_job() {
  [[ $(sqlite3 -readonly "$catalog" "SELECT result FROM jobs WHERE state = 'succeeded';" 2>/dev/null) == 85344 ]]
}

observed_turns() {
  [[ $(sqlite3 -readonly "$catalog" "SELECT count(*) FROM mentor_turns WHERE scope = 'loopback' AND delivery = 'complete';" 2>/dev/null) == "$1" ]]
}

saved_review() {
  "$python" -B - "$XDG_DATA_HOME/org.quanta.desktop" <<'PY'
import json
import sqlite3
import sys
from pathlib import Path

folder = Path(sys.argv[1]) / "localstorage"
for file in folder.glob("*.localstorage"):
    with sqlite3.connect(f"{file.as_uri()}?mode=ro", uri=True) as db:
        item = db.execute(
            "SELECT value FROM ItemTable WHERE key = 'quanta.workspace.navigation'"
        ).fetchone()
    if item is not None:
        data = json.loads(item[0].decode("utf-16-le"))
        if data["workspace"] == "review" and data["workspaces"]["review"]["active"] == "results":
            break
else:
    raise SystemExit("Review and Results were not restored in WebKit local storage.")
PY
}

catalog="$XDG_DATA_HOME/org.quanta.desktop/private/catalog.sqlite3"
launch 1
command_palette "open results"
command_palette "open jobs"
wtype -s 100 -k Tab -s 100 -k Return -s 300
wait_for "the verified Python job result" observed_job
grim "$evidence/jobs.png"

command_palette "open trading mentor"
wtype -s 100 -k Tab -s 100 -k Return -s 450
command_palette "open trading mentor"
send_question "Explain the fixture code" no
wait_for "the first mentor reply" observed_turns 1
command_palette "open trading mentor"
send_question "Explain the expected result" yes
wait_for "the follow-up mentor reply" observed_turns 2
stop_quanta
saved_review

launch 2
command_palette "open trading mentor"
grim "$evidence/restored-mentor.png"
test "$(wc -l < "$evidence/requests.jsonl")" -eq 2
wtype -s 100 -k Tab -s 100 -k Return -s 450
command_palette "open trading mentor"
send_question "Explain how to test it" no
wait_for "the resumed mentor reply" observed_turns 3
stop_quanta
saved_review

observed_job
test "$(sqlite3 -readonly "$catalog" 'PRAGMA integrity_check;')" = ok
test "$(stat -c %a "$catalog")" = 600
jq -e 'any(.[]; .code == "pythonReady")' "$XDG_DATA_HOME/org.quanta.desktop/diagnostics/events.json" >/dev/null
jq -e -s 'length == 3
  and ([.[].session] | unique | length == 1)
  and all(.[]; .model == "glm-5.3" and .tools == false)
  and [.[].fixture] == [false,true,false]
  and .[2].roles == ["system","user","assistant","user","assistant","user"]' \
  "$evidence/requests.jsonl" >/dev/null
echo "Native Sway checks passed for workspace restore, Python job result, and GLM-5.3 mentor continuity."
