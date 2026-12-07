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
case "$7" in
    *ignore-cancel*) while :; do sleep .02; done ;;
    *memory-fixture*)
        [ "$(ulimit -v)" = "262144" ] || exit 1
        echo aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
        exit 0 ;;
esac
echo '{"version":1,"phase":"replaying","total":20,"processed":10,"fills":3,"mark_ms":600000,"equity":"1.25","quote_asset":"USDT"}' > "$6/progress.json"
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
fn starts_two_fifo_workers_and_keeps_independent_terminal_records() {
    let profile = tempfile::tempdir().unwrap();
    let catalog = Arc::new(Catalog::open(&profile.path().join("private")).unwrap());
    let python = interpreter(profile.path());
    let queue = ExperimentQueue::start(Arc::clone(&catalog), python.clone(), profile.path().into())
        .unwrap();
    assert!(ExperimentQueue::start(Arc::clone(&catalog), python, profile.path().into()).is_err());
    let config = json!({"engine":"reference","strategy":"buy-hold"}).to_string();
    let first = queue.enqueue(config.clone()).unwrap();
    let failed = queue
        .enqueue(json!({"strategy":"fail-fixture"}).to_string())
        .unwrap();
    let cancelled = queue.enqueue(config.clone()).unwrap();
    let complete = queue.enqueue(config).unwrap();
    eventually(|| {
        let rows = queue.recent().unwrap();
        let active: Vec<_> = rows
            .iter()
            .filter(|row| row.state == ExperimentState::Running)
            .map(|row| row.id)
            .collect();
        active == [failed, first]
            && rows.iter().filter(|row| row.progress.is_some()).count() == 2
            && rows
                .iter()
                .any(|row| row.id == cancelled && row.state == ExperimentState::Queued)
    });
    queue.cancel(cancelled).unwrap();
    queue.cancel(first).unwrap();
    eventually(|| {
        let jobs = queue.recent().unwrap();
        jobs.iter()
            .any(|row| row.id == first && row.state == ExperimentState::Cancelled)
            && jobs
                .iter()
                .any(|row| row.id == failed && row.state == ExperimentState::Running)
            && jobs
                .iter()
                .any(|row| row.id == complete && row.state == ExperimentState::Running)
    });
    fs::write(profile.path().join("release"), []).unwrap();
    eventually(|| {
        let jobs = queue.recent().unwrap();
        jobs.iter()
            .any(|row| row.id == complete && row.state == ExperimentState::Complete)
            && jobs
                .iter()
                .any(|row| row.id == failed && row.state == ExperimentState::Failed)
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
            (cancelled, ExperimentState::Cancelled),
            (failed, ExperimentState::Failed),
            (first, ExperimentState::Cancelled),
        ]
    );
    assert_eq!(
        queue.recent().unwrap()[0].result_id.as_deref(),
        Some("a".repeat(64).as_str())
    );
    assert!(queue.retry(complete).is_err());
    let repeated = queue.retry(cancelled).unwrap();
    eventually(|| {
        queue.recent().unwrap().iter().any(|job| {
            job.id == repeated
                && job.retry_of == Some(cancelled)
                && job.state == ExperimentState::Complete
        })
    });
    assert!(
        queue
            .recent()
            .unwrap()
            .iter()
            .any(|job| job.id == cancelled && job.state == ExperimentState::Cancelled)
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
    assert!(
        queue
            .enqueue_batch(
                json!({"strategy": "close-mean"}),
                vec!["a".repeat(64), "b".repeat(64)],
                Default::default()
            )
            .is_err()
    );
    assert_eq!(queue.recent().unwrap().len(), ids.len());
    eventually(|| {
        queue
            .recent()
            .unwrap()
            .iter()
            .filter(|row| {
                row.state == ExperimentState::Running && (row.id == ids[0] || row.id == ids[1])
            })
            .count()
            == 2
    });
    drop(queue);

    let resumed = ExperimentQueue::start(catalog, worker, profile.path().into()).unwrap();
    eventually(|| {
        let jobs = resumed.recent().unwrap();
        jobs.iter()
            .any(|row| row.id == ids[0] && row.state == ExperimentState::Interrupted)
            && jobs
                .iter()
                .any(|row| row.id == ids[2] && row.state == ExperimentState::Running)
            && jobs
                .iter()
                .any(|row| row.id == ids[4] && row.state == ExperimentState::Queued)
    });
}

#[test]
fn worker_budgets_limit_parallelism_address_space_and_wall_time() {
    use quanta_desktop_host::download::ResourceBudget;
    let profile = tempfile::tempdir().unwrap();
    let catalog = Arc::new(Catalog::open(&profile.path().join("private")).unwrap());
    let worker = interpreter(profile.path());
    let queue = ExperimentQueue::start(Arc::clone(&catalog), worker.clone(), profile.path().into())
        .unwrap();
    queue.set_worker_limit(1).unwrap();
    assert!(queue.set_worker_limit(3).is_err());
    let first = queue
        .enqueue_with_budget(
            r#"{"strategy":"buy-hold"}"#.into(),
            ResourceBudget {
                wall_seconds: 1,
                address_space_mib: 256,
            },
        )
        .unwrap();
    let second = queue
        .enqueue_with_budget(
            r#"{"strategy":"memory-fixture"}"#.into(),
            ResourceBudget {
                wall_seconds: 8,
                address_space_mib: 256,
            },
        )
        .unwrap();
    eventually(|| {
        let jobs = queue.recent().unwrap();
        jobs.iter()
            .any(|job| job.id == first && job.state == ExperimentState::Running)
            && jobs
                .iter()
                .any(|job| job.id == second && job.state == ExperimentState::Queued)
    });
    eventually(|| {
        let jobs = queue.recent().unwrap();
        jobs.iter().any(|job| {
            job.id == first
                && job.state == ExperimentState::Failed
                && job.failure_reason.as_deref() == Some("wall_time")
        }) && jobs
            .iter()
            .any(|job| job.id == second && job.state == ExperimentState::Complete)
    });
    drop(queue);
    let reopened = ExperimentQueue::start(catalog, worker, profile.path().into()).unwrap();
    assert_eq!(reopened.worker_limit().unwrap(), 1);
}

#[test]
fn stops_a_worker_that_does_not_acknowledge_cancellation() {
    let profile = tempfile::tempdir().unwrap();
    let catalog = Arc::new(Catalog::open(&profile.path().join("private")).unwrap());
    let queue = ExperimentQueue::start(catalog, interpreter(profile.path()), profile.path().into())
        .unwrap();
    let id = queue
        .enqueue(r#"{"strategy":"ignore-cancel"}"#.into())
        .unwrap();
    eventually(|| {
        queue
            .recent()
            .unwrap()
            .iter()
            .any(|job| job.id == id && job.state == ExperimentState::Running)
    });
    queue.cancel(id).unwrap();
    eventually(|| {
        queue.recent().unwrap().iter().any(|job| {
            job.id == id
                && job.state == ExperimentState::Cancelled
                && job.failure_reason.as_deref() == Some("cancelled_after_grace")
        })
    });
}

#[test]
fn batch_admission_is_atomic_and_keeps_dataset_order_and_results() {
    let profile = tempfile::tempdir().unwrap();
    let catalog = Arc::new(Catalog::open(&profile.path().join("private")).unwrap());
    let queue = ExperimentQueue::start(
        Arc::clone(&catalog),
        interpreter(profile.path()),
        profile.path().into(),
    )
    .unwrap();
    let config = json!({"strategy":"buy-hold","engine":"reference","initial_cash":"100"});
    let first = "a".repeat(64);
    let second = "b".repeat(64);
    assert!(
        queue
            .enqueue_batch(
                config.clone(),
                vec![first.clone(), "invalid".into()],
                Default::default()
            )
            .is_err()
    );
    assert!(
        queue
            .enqueue_batch(
                config.clone(),
                vec![first.clone(), first.clone()],
                Default::default()
            )
            .is_err()
    );
    assert!(queue.recent().unwrap().is_empty());

    let batch = queue
        .enqueue_batch(config, vec![first, second], Default::default())
        .unwrap();
    assert_eq!(batch.job_ids.len(), 2);
    let jobs = queue.recent().unwrap();
    assert_eq!(jobs[0].batch_id, Some(batch.id));
    assert_eq!(jobs[1].batch_id, Some(batch.id));
    assert_eq!(jobs[0].dataset_id.as_deref(), Some("b".repeat(64).as_str()));
    assert_eq!(jobs[1].dataset_id.as_deref(), Some("a".repeat(64).as_str()));
    fs::write(profile.path().join("release"), []).unwrap();
    eventually(|| {
        queue
            .recent()
            .unwrap()
            .iter()
            .all(|job| job.state == ExperimentState::Complete)
    });
}

#[test]
fn search_trials_keep_parameters_and_share_one_search_identity() {
    use quanta_desktop_host::experiment_queue::SearchTrial;
    let profile = tempfile::tempdir().unwrap();
    let catalog = Arc::new(Catalog::open(&profile.path().join("private")).unwrap());
    let queue = ExperimentQueue::start(catalog, interpreter(profile.path()), profile.path().into())
        .unwrap();
    let dataset = "d".repeat(64);
    let random = queue
        .enqueue_search(
            "c".repeat(64),
            r#"{"version":1,"parameters":{"period":{"values":[2,5]}}}"#.into(),
            Some(7),
            [2, 5]
                .into_iter()
                .map(|period| SearchTrial {
                    config: json!({"strategy":"close-mean","dataset_id":dataset,"period":period}),
                    parameters: [("period".into(), period)].into(),
                })
                .collect(),
            Default::default(),
        )
        .unwrap();
    let jobs = queue.recent().unwrap();
    assert_eq!(jobs.len(), 2);
    assert!(
        jobs.iter()
            .all(|job| job.batch_kind.as_deref() == Some("random")
                && job.batch_id == Some(random.id)
                && job.search_seed == Some(7))
    );
    assert_eq!(jobs[0].trial_parameters.as_ref().unwrap()["period"], 5);
    assert_eq!(jobs[1].trial_parameters.as_ref().unwrap()["period"], 2);
}
