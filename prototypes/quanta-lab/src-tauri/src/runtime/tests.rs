use super::{Phase, RuntimeSupervisor, Snapshot};
use std::{
    fs,
    os::unix::fs::PermissionsExt,
    path::PathBuf,
    thread,
    time::{Duration, Instant},
};
use tempfile::TempDir;

fn executable(script: &str) -> (TempDir, PathBuf) {
    let directory = tempfile::tempdir().unwrap();
    let path = directory.path().join("runtime");
    fs::write(&path, format!("#!/bin/sh\n{script}\n")).unwrap();
    fs::set_permissions(&path, fs::Permissions::from_mode(0o700)).unwrap();
    (directory, path)
}

fn wait_for(supervisor: &RuntimeSupervisor, generation: u32, phase: Phase) -> Snapshot {
    let deadline = Instant::now() + Duration::from_secs(5);
    loop {
        let snapshot = supervisor.snapshot();
        if snapshot.phase == phase && snapshot.generation == generation {
            return snapshot;
        }
        assert!(
            Instant::now() < deadline,
            "expected {phase:?}, got {snapshot:?}"
        );
        thread::sleep(Duration::from_millis(15));
    }
}

fn assert_reaped(pid: u32) {
    assert!(
        !PathBuf::from(format!("/proc/{pid}")).exists(),
        "PID {pid} survived"
    );
}

#[test]
fn distinguishes_unconfigured_missing_and_missing_dependency() {
    let unavailable = RuntimeSupervisor::spawn(None).unwrap();
    assert_eq!(wait_for(&unavailable, 1, Phase::Unconfigured).pid, None);

    let (directory, path) = executable("exit 41");
    let missing = RuntimeSupervisor::spawn(Some(directory.path().join("missing"))).unwrap();
    assert_eq!(wait_for(&missing, 1, Phase::MissingRuntime).pid, None);

    let incomplete = RuntimeSupervisor::spawn(Some(path)).unwrap();
    assert_eq!(
        wait_for(&incomplete, 1, Phase::MissingDependency).exit_code,
        Some(41)
    );
}

#[test]
fn crash_stays_visible_until_restart_and_shutdown_reaps_the_replacement() {
    let (_directory, path) = executable("printf 'QUANTA_PYTHON_READY\\n'; read -r _ || exit 0");
    let supervisor = RuntimeSupervisor::spawn(Some(path)).unwrap();
    let old_pid = wait_for(&supervisor, 1, Phase::Ready).pid.unwrap();
    // The test signals only the child it just started.
    assert_eq!(unsafe { libc::kill(old_pid as i32, libc::SIGKILL) }, 0);
    let crash = wait_for(&supervisor, 1, Phase::Crashed);
    assert_eq!(crash.signal, Some(libc::SIGKILL));
    assert_eq!(crash.pid, None);
    assert_reaped(old_pid);

    supervisor.restart().unwrap();
    let next_pid = wait_for(&supervisor, 2, Phase::Ready).pid.unwrap();
    assert_ne!(next_pid, old_pid);
    drop(supervisor);
    assert_reaped(next_pid);
}

#[test]
fn ready_restart_closes_stdin_and_reaps_the_original_before_replacing_it() {
    let (directory, path) =
        executable("printf 'QUANTA_PYTHON_READY\\n'; read -r _ || printf 'EOF' > \"$0.eof\"");
    let supervisor = RuntimeSupervisor::spawn(Some(path)).unwrap();
    let old = wait_for(&supervisor, 1, Phase::Ready).pid.unwrap();
    supervisor.restart().unwrap();
    let new = wait_for(&supervisor, 2, Phase::Ready).pid.unwrap();
    assert_reaped(old);
    assert_ne!(new, old);
    assert_eq!(
        fs::read_to_string(directory.path().join("runtime.eof")).unwrap(),
        "EOF"
    );
}

#[test]
fn malformed_startup_output_and_silent_startup_fail_without_a_live_pid() {
    let (_malformed, path) = executable("printf 'unexpected\\n'; exec /usr/bin/sleep 30");
    let malformed = RuntimeSupervisor::spawn(Some(path)).unwrap();
    assert_eq!(wait_for(&malformed, 1, Phase::StartupFailed).pid, None);

    let (_silent, path) = executable("exec /usr/bin/sleep 30");
    let silent = RuntimeSupervisor::spawn(Some(path)).unwrap();
    let pid = wait_for(&silent, 1, Phase::Starting).pid.unwrap();
    let timeout = wait_for(&silent, 1, Phase::StartupTimedOut);
    assert_eq!(timeout.pid, None);
    assert_reaped(pid);
}

#[test]
fn app_shutdown_forces_a_child_that_ignores_eof_to_exit() {
    let (_directory, path) = executable("printf 'QUANTA_PYTHON_READY\\n'; exec /usr/bin/sleep 30");
    let owner = RuntimeSupervisor::spawn(Some(path)).unwrap();
    let pid = wait_for(&owner, 1, Phase::Ready).pid.unwrap();
    let started = Instant::now();
    drop(owner);
    assert_reaped(pid);
    assert!(started.elapsed() < Duration::from_secs(2));
}
