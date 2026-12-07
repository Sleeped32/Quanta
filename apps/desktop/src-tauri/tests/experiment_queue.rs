use quanta_desktop_host::{
    catalog::Catalog,
    experiment_queue::{ExperimentQueue, ExperimentState},
};
use serde_json::json;
use std::{
    fs,
    os::unix::fs::PermissionsExt,
    path::Path,
    sync::Arc,
    thread,
    time::{Duration, Instant},
};

fn eventually(mut check: impl FnMut() -> bool) {
    let deadline = Instant::now() + Duration::from_secs(6);
    while !check() {
        assert!(
            Instant::now() < deadline,
            "experiment queue failed to reach the expected state"
        );
        thread::sleep(Duration::from_millis(15));
    }
}

fn interpreter(root: &Path) -> std::path::PathBuf {
    let script = root.join("test-python");
    fs::write(
        &script,
        r#"#!/bin/sh
while [ ! -f "$5/release" ]; do
    if [ -f "$6/cancel" ]; then exit 2; fi
    sleep 0.02
done
case "$7" in
    *fail-fixture*) exit 1 ;;
esac
echo aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
"#,
    )
    .unwrap();
    fs::set_permissions(&script, fs::Permissions::from_mode(0o700)).unwrap();
    script
}

#[test]
fn queues_fifo_and_keeps_independent_terminal_records() {
    let profile = tempfile::tempdir().unwrap();
    let catalog = Arc::new(Catalog::open(&profile.path().join("private")).unwrap());
    let python = interpreter(profile.path());
    let queue = ExperimentQueue::start(Arc::clone(&catalog), python.clone(), profile.path().into())
        .unwrap();
    assert!(ExperimentQueue::start(Arc::clone(&catalog), python, profile.path().into()).is_err());
    let config = json!({"engine":"reference","strategy":"buy-hold"}).to_string();
    let first = queue.enqueue(config.clone()).unwrap();
    let cancelled = queue.enqueue(config.clone()).unwrap();
    let failed = queue
        .enqueue(json!({"strategy":"fail-fixture"}).to_string())
        .unwrap();
    let complete = queue.enqueue(config).unwrap();
    eventually(|| {
        let rows = queue.recent().unwrap();
        rows.iter()
            .any(|row| row.id == first && row.state == ExperimentState::Running)
            && rows
                .iter()
                .filter(|row| row.state == ExperimentState::Running)
                .count()
                == 1
    });
    queue.cancel(cancelled).unwrap();
    queue.cancel(first).unwrap();
    eventually(|| {
        queue
            .recent()
            .unwrap()
            .iter()
            .any(|row| row.id == failed && row.state == ExperimentState::Running)
    });
    fs::write(profile.path().join("release"), []).unwrap();
    eventually(|| {
        queue
            .recent()
            .unwrap()
            .iter()
            .any(|row| row.id == complete && row.state == ExperimentState::Complete)
    });
    drop(queue);

    let reopened = Catalog::open(&profile.path().join("private")).unwrap();
    let queue = ExperimentQueue::start(
        Arc::new(reopened),
        interpreter(profile.path()),
        profile.path().into(),
    )
    .unwrap();
    let states: Vec<_> = queue
        .recent()
        .unwrap()
        .iter()
        .map(|row| (row.id, row.state))
        .collect();
    assert_eq!(
        states,
        [
            (complete, ExperimentState::Complete),
            (failed, ExperimentState::Failed),
            (cancelled, ExperimentState::Cancelled),
            (first, ExperimentState::Cancelled),
        ]
    );
    assert_eq!(
        queue.recent().unwrap()[0].result_id.as_deref(),
        Some("a".repeat(64).as_str())
    );
}

#[test]
fn keeps_waiting_jobs_on_shutdown_and_enforces_the_queue_bound() {
    let profile = tempfile::tempdir().unwrap();
    let data = profile.path().join("private");
    let catalog = Arc::new(Catalog::open(&data).unwrap());
    let worker = interpreter(profile.path());
    let queue = ExperimentQueue::start(Arc::clone(&catalog), worker.clone(), profile.path().into())
        .unwrap();
    let config = json!({"engine":"fast","strategy":"close-mean"}).to_string();
    let ids: Vec<_> = (0..16)
        .map(|_| queue.enqueue(config.clone()).unwrap())
        .collect();
    assert!(queue.enqueue(config).is_err());
    eventually(|| {
        queue
            .recent()
            .unwrap()
            .iter()
            .any(|row| row.id == ids[0] && row.state == ExperimentState::Running)
    });
    drop(queue);

    let resumed = ExperimentQueue::start(catalog, worker, profile.path().into()).unwrap();
    eventually(|| {
        let jobs = resumed.recent().unwrap();
        jobs.iter()
            .any(|row| row.id == ids[0] && row.state == ExperimentState::Interrupted)
            && jobs
                .iter()
                .any(|row| row.id == ids[1] && row.state == ExperimentState::Running)
            && jobs
                .iter()
                .any(|row| row.id == ids[2] && row.state == ExperimentState::Queued)
    });
}
