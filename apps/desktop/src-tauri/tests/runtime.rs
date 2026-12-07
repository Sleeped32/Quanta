use quanta_desktop_host::ipc::{ErrorCode, Message, PositiveInteger};
use quanta_desktop_host::runtime::{Phase, Runtime};
use std::{
    path::{Path, PathBuf},
    thread,
    time::{Duration, Instant},
};

fn await_phase(runtime: &Runtime, phase: Phase, generation: u32) -> Option<u32> {
    let deadline = Instant::now() + Duration::from_secs(4);
    loop {
        let snapshot = runtime.snapshot();
        if snapshot.phase == phase && snapshot.generation == generation {
            return snapshot.pid;
        }
        assert!(
            Instant::now() < deadline,
            "unexpected runtime state: {snapshot:?}"
        );
        thread::sleep(Duration::from_millis(15));
    }
}

#[test]
fn missing_configuration_and_executable_are_distinct() {
    await_phase(&Runtime::start(None).unwrap(), Phase::Unconfigured, 1);
    let missing = PathBuf::from("/nonexistent/quanta-test-python");
    let runtime = Runtime::start(Some(missing)).unwrap();
    await_phase(&runtime, Phase::Unavailable, 1);
    runtime.restart().unwrap();
    await_phase(&runtime, Phase::Unavailable, 2);
}

#[test]
fn runtime_reports_crash_restarts_and_reaps_owned_children() {
    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../..");
    let python = std::env::var_os("QUANTA_TEST_PYTHON")
        .map(PathBuf::from)
        .unwrap_or_else(|| root.join("research/.venv/bin/python"));
    assert!(
        python.is_file(),
        "provision the pinned research runtime first"
    );
    let runtime = Runtime::start(Some(python)).unwrap();
    let first = await_phase(&runtime, Phase::Ready, 1).unwrap();
    let job = PositiveInteger::new(std::num::NonZeroU32::MIN);
    for request_id in [2, 3] {
        assert!(matches!(
            runtime.cancel(job).unwrap(),
            Message::Error { id, code: ErrorCode::UnknownJob, .. } if id.get() == request_id
        ));
    }
    assert_eq!(unsafe { libc::kill(first as i32, libc::SIGKILL) }, 0);
    await_phase(&runtime, Phase::Crashed, 1);
    assert!(!Path::new(&format!("/proc/{first}")).exists());

    runtime.restart().unwrap();
    let second = await_phase(&runtime, Phase::Ready, 2).unwrap();
    assert_ne!(first, second);
    drop(runtime);
    assert!(!Path::new(&format!("/proc/{second}")).exists());
}
