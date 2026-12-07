use quanta_desktop_host::{catalog::Catalog, ipc::JobState, jobs::Scheduler};
use rusqlite::Connection;
use std::{
    path::{Path, PathBuf},
    sync::Arc,
    thread,
    time::{Duration, Instant},
};

fn python() -> PathBuf {
    std::env::var_os("QUANTA_TEST_PYTHON")
        .map(PathBuf::from)
        .unwrap_or_else(|| {
            Path::new(env!("CARGO_MANIFEST_DIR")).join("../../../research/.venv/bin/python")
        })
}

fn eventually(mut check: impl FnMut() -> bool) {
    let deadline = Instant::now() + Duration::from_secs(8);
    while !check() {
        assert!(Instant::now() < deadline);
        thread::sleep(Duration::from_millis(20));
    }
}

#[test]
fn queue_bounds_fifo_slots_can_cancel_and_reopens_completed_results() {
    let profile = tempfile::tempdir().unwrap();
    let data = profile.path().join("private");
    let catalog = Arc::new(Catalog::open(&data).unwrap());
    let scheduler = Scheduler::start(Arc::clone(&catalog), python()).unwrap();
    assert!(Scheduler::start(Arc::clone(&catalog), python()).is_err());
    let ids: Vec<_> = (0..16).map(|_| scheduler.enqueue().unwrap()).collect();
    assert!(scheduler.enqueue().is_err());

    eventually(|| {
        let jobs = Scheduler::recent(&catalog).unwrap();
        let running: Vec<_> = jobs
            .iter()
            .filter(|job| job.state == JobState::Running)
            .map(|job| job.id)
            .collect();
        running == [ids[1], ids[0]]
    });
    assert_eq!(scheduler.cancel(ids[0]).unwrap(), JobState::Cancelled);
    assert_eq!(scheduler.cancel(ids[0]).unwrap(), JobState::Cancelled);
    assert_eq!(scheduler.cancel(ids[15]).unwrap(), JobState::Cancelled);
    eventually(|| {
        Scheduler::recent(&catalog).unwrap().iter().any(|job| {
            job.id == ids[1] && job.state == JobState::Succeeded && job.result == Some(85_344)
        })
    });
    drop(scheduler);

    let reopened = Catalog::open(&data).unwrap();
    let rows = Scheduler::recent(&reopened).unwrap();
    assert_eq!(
        rows.iter().find(|job| job.id == ids[1]).unwrap().result,
        Some(85_344)
    );
    assert!(rows.iter().any(|job| job.state == JobState::Interrupted));
    assert!(
        !rows
            .iter()
            .any(|job| matches!(job.state, JobState::Queued | JobState::Running))
    );
}

#[test]
fn reopening_recovers_unfinished_rows_after_interruption() {
    let profile = tempfile::tempdir().unwrap();
    let data = profile.path().join("private");
    let catalog = Arc::new(Catalog::open(&data).unwrap());
    let db = Connection::open(data.join("catalog.sqlite3")).unwrap();
    db.execute_batch("INSERT INTO jobs (state) VALUES ('queued'), ('running'), ('failed');")
        .unwrap();
    let _scheduler = Scheduler::start(Arc::clone(&catalog), python()).unwrap();
    let states: Vec<_> = Scheduler::recent(&catalog)
        .unwrap()
        .into_iter()
        .map(|job| job.state)
        .collect();
    assert_eq!(
        states,
        [
            JobState::Failed,
            JobState::Interrupted,
            JobState::Interrupted
        ]
    );
}
