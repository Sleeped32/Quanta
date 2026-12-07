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

fn eventually(check: impl FnMut() -> bool) {
    eventually_within(Duration::from_secs(6), check);
}

fn eventually_within(timeout: Duration, mut check: impl FnMut() -> bool) {
    let deadline = Instant::now() + timeout;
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

#[test]
fn optuna_study_consumes_completed_replays_in_order_and_reopens_results() {
    use quanta_desktop_host::experiment_queue::{
        IntelligentSearchRequest, SearchMode, plan_intelligent,
    };
    use sha2::{Digest, Sha256};
    use std::{path::PathBuf, process::Command};

    let Some(python) = std::env::var_os("QUANTA_TEST_PYTHON").map(PathBuf::from) else {
        return;
    };
    let profile = tempfile::tempdir().unwrap();
    let root = profile.path();
    let output = Command::new(&python)
        .args([
            "-I",
            "-B",
            "-c",
            r#"
from pathlib import Path
import sys
from quanta_research.market_catalog import DatasetCatalog
from quanta_research.market_normalize import normalize_history
identity = {"version": 1, "instrumentId": "BTCUSDT", "venue": "binance"}
instrument = dict(identity, kind="instrument", marketType="spot", baseAsset="BTC", quoteAsset="USDT",
                  priceTick="0.01", quantityStep="0.00001")
rows = [dict(identity, kind="candle", provider="fixture", sourceSnapshotId="sample", timeframeMs=60000,
             openTimeMs=i * 60000, closeTimeMs=(i + 1) * 60000, availableTimeMs=(i + 1) * 60000,
             complete=True, open=str(price), high=str(price), low=str(price), close=str(price), volume="100")
        for i, price in enumerate((100, 115, 103, 140, 111, 155, 130, 160))]
print(DatasetCatalog(Path(sys.argv[1])).publish(normalize_history(instrument, 60000, rows), {}))
"#,
        ])
        .arg(root)
        .output()
        .unwrap();
    assert!(
        output.status.success(),
        "{}",
        String::from_utf8_lossy(&output.stderr)
    );
    let dataset = String::from_utf8(output.stdout).unwrap();
    let base = json!({"strategy":"close-mean","dataset_id":dataset.trim(),"initial_cash":"100"})
        .to_string();
    let source = r#"{"version":1,"parameters":{"period":{"values":[2,3,4,5]}}}"#;
    let request = IntelligentSearchRequest {
        trials: 4,
        seed: 42,
        mode: SearchMode::NetReturn,
    };
    let catalog = Arc::new(Catalog::open(&root.join("private")).unwrap());
    let queue = ExperimentQueue::start(Arc::clone(&catalog), python.clone(), root.into()).unwrap();
    let db = rusqlite::Connection::open(root.join("private/catalog.sqlite3")).unwrap();
    db.execute_batch(
        r#"INSERT INTO experiment_batches (kind, search_seed, search_method)
         VALUES ('optuna', 42, '{"version":1,"objective":"net_return","direction":"maximize","trials":3}');
         INSERT INTO experiment_jobs (config, state, batch_id, search_value)
         VALUES ('{}', 'complete', last_insert_rowid(), 0.25);"#,
    )
    .unwrap();
    let legacy = queue.recent().unwrap().pop().unwrap();
    assert!(legacy.search_mode == Some(SearchMode::NetReturn));
    assert_eq!(legacy.search_value, Some(0.25));
    assert_eq!(legacy.search_drawdown, None);

    let run = |request: IntelligentSearchRequest| {
        let plan = plan_intelligent(&python, &base, source, request, "[]").unwrap();
        let batch = queue
            .enqueue_intelligent(
                plan,
                source.into(),
                base.clone(),
                request,
                Default::default(),
            )
            .unwrap();
        eventually_within(Duration::from_secs(30), || {
            let rows = queue.recent().unwrap();
            let mut saw_active = false;
            for job in rows
                .iter()
                .rev()
                .filter(|job| job.batch_id == Some(batch.id))
            {
                match job.state {
                    ExperimentState::Complete => assert!(!saw_active),
                    ExperimentState::Running => {
                        assert!(!saw_active);
                        saw_active = true;
                    }
                    ExperimentState::Queued => {}
                    state => panic!(
                        "unexpected Optuna job state {state:?} ({:?})",
                        job.failure_reason
                    ),
                }
            }
            rows.iter()
                .filter(|job| job.batch_id == Some(batch.id))
                .all(|job| job.state == ExperimentState::Complete)
        });
        let mut history = Vec::new();
        let mut results = Vec::new();
        for job in queue
            .recent()
            .unwrap()
            .into_iter()
            .rev()
            .filter(|job| job.batch_id == Some(batch.id))
        {
            let next = plan_intelligent(
                &python,
                &base,
                source,
                request,
                &serde_json::to_string(&history).unwrap(),
            )
            .unwrap();
            let parameters = job.trial_parameters.unwrap();
            assert_eq!(next.trials[0].parameters, parameters);
            assert_eq!(job.search_trials, Some(4));
            assert_eq!(job.search_seed, Some(42));
            assert!(job.search_mode == Some(request.mode));
            let id = job.result_id.unwrap();
            let body = fs::read(root.join("experiments").join(format!("{id}.json"))).unwrap();
            assert_eq!(hex::encode(Sha256::digest(&body)), id);
            let result: serde_json::Value = serde_json::from_slice(&body).unwrap();
            assert_eq!(result["config"]["period"], parameters["period"]);
            let ratio = &result["metrics"]["net_return"];
            let expected = ratio[0].as_f64().unwrap() / ratio[1].as_f64().unwrap();
            let observed = job.search_value.unwrap();
            assert!((expected - observed).abs() <= f64::EPSILON);
            let objective = match request.mode {
                SearchMode::NetReturn => {
                    assert_eq!(job.search_drawdown, None);
                    assert_eq!(job.search_worst_window_return, None);
                    json!(observed)
                }
                SearchMode::ReturnDrawdown => {
                    let ratio = &result["metrics"]["max_drawdown"];
                    let expected = ratio[0].as_f64().unwrap() / ratio[1].as_f64().unwrap();
                    let drawdown = job.search_drawdown.unwrap();
                    assert!((expected - drawdown).abs() <= f64::EPSILON);
                    json!([observed, drawdown])
                }
                SearchMode::WorstWindowReturn => {
                    let marks = result["marks"].as_array().unwrap();
                    let fills = result["fills"].as_array().unwrap();
                    let value = if marks.len() >= 3 && !fills.is_empty() {
                        let equity = |index: usize| {
                            marks[index]["equity"]
                                .as_str()
                                .unwrap()
                                .parse::<f64>()
                                .unwrap()
                        };
                        let first = equity(marks.len() / 3 - 1);
                        let second = equity(marks.len() * 2 / 3 - 1);
                        let last = equity(marks.len() - 1);
                        Some(
                            (first / 100.0 - 1.0)
                                .min(second / first - 1.0)
                                .min(last / second - 1.0),
                        )
                    } else {
                        None
                    };
                    match (job.search_worst_window_return, value) {
                        (Some(stored), Some(expected)) => {
                            assert!((stored - expected).abs() <= f64::EPSILON)
                        }
                        (observed, expected) => assert_eq!(observed, expected),
                    }
                    json!(job.search_worst_window_return)
                }
            };
            history.push((parameters, objective));
            results.push(id);
        }
        results
    };

    assert_eq!(run(request), run(request));
    let multi = IntelligentSearchRequest {
        mode: SearchMode::ReturnDrawdown,
        ..request
    };
    assert_eq!(run(multi).len(), 4);
    let robust = IntelligentSearchRequest {
        mode: SearchMode::WorstWindowReturn,
        ..request
    };
    assert_eq!(run(robust).len(), 4);
}

#[test]
fn pareto_frontier_keeps_ties_and_tradeoffs_across_a_complete_saved_study() {
    let profile = tempfile::tempdir().unwrap();
    let private = profile.path().join("private");
    let catalog = Arc::new(Catalog::open(&private).unwrap());
    let db = rusqlite::Connection::open(private.join("catalog.sqlite3")).unwrap();
    db.execute_batch(
        r#"INSERT INTO experiment_batches (id, kind, search_method)
           VALUES (1, 'optuna', '{"mode":"return_drawdown","trials":7}'),
                  (2, 'optuna', '{"mode":"net_return","trials":1}'),
                  (3, 'grid', NULL);
           INSERT INTO experiment_jobs
               (id, batch_id, config, state, search_value, search_drawdown, retry_of, result_id)
           VALUES
               (1, 1, '{}', 'complete', 0.20, 0.25, NULL, printf('%064x',1)),
               (2, 1, '{}', 'complete', 0.15, 0.10, NULL, printf('%064x',2)),
               (3, 1, '{}', 'complete', 0.14, 0.10, NULL, printf('%064x',3)),
               (4, 1, '{}', 'complete', 0.20, 0.25, NULL, printf('%064x',4)),
               (5, 1, '{}', 'complete', 0.40, NULL, NULL, printf('%064x',5)),
               (6, 1, '{}', 'cancelled', NULL, NULL, NULL, NULL),
               (7, 1, '{}', 'complete', -0.05, 0.00, NULL, printf('%064x',7)),
               (8, 1, '{}', 'complete', 0.90, 0.01, 6, printf('%064x',8)),
               (9, 2, '{}', 'complete', 0.80, 0.00, NULL, printf('%064x',9));
           WITH RECURSIVE new_jobs(id) AS (
              SELECT 10 UNION ALL SELECT id + 1 FROM new_jobs WHERE id < 60
           )
           INSERT INTO experiment_jobs (id, batch_id, config, state)
           SELECT id, 3, '{}', 'complete' FROM new_jobs;"#,
    )
    .unwrap();
    let queue = ExperimentQueue::start(catalog, interpreter(profile.path()), profile.path().into())
        .unwrap();
    assert!(queue.pareto_study(2).is_err());
    let study = queue.pareto_study(1).unwrap();
    assert_eq!(study.id, 1);
    assert_eq!(study.trial_budget, 7);
    let outcome = study
        .trials
        .iter()
        .map(|trial| (trial.id, trial.on_frontier))
        .collect::<Vec<_>>();
    assert_eq!(
        outcome,
        [
            (1, Some(true)),
            (2, Some(true)),
            (3, Some(false)),
            (4, Some(true)),
            (5, None),
            (6, None),
            (7, Some(true)),
        ]
    );
    assert_eq!(study.trials[5].state, ExperimentState::Cancelled);
    assert_eq!(study.trials[1].result_id, Some(format!("{:064x}", 2)));
}

#[test]
fn sensitivity_source_exposes_only_completed_original_search_trials() {
    let profile = tempfile::tempdir().unwrap();
    let private = profile.path().join("private");
    let catalog = Arc::new(Catalog::open(&private).unwrap());
    let db = rusqlite::Connection::open(private.join("catalog.sqlite3")).unwrap();
    db.execute_batch(
        r#"INSERT INTO experiment_batches (id, kind) VALUES (1, 'grid'), (2, 'dataset');
           INSERT INTO experiment_jobs
               (id, batch_id, config, state, trial_parameters, retry_of, result_id)
           VALUES (1, 1, '{}', 'complete', '{"period":3}', NULL, printf('%064x',1)),
                  (2, 1, '{}', 'cancelled', '{"period":4}', NULL, NULL),
                  (3, 1, '{}', 'complete', '{"period":4}', 2, printf('%064x',3));"#,
    )
    .unwrap();
    let queue = ExperimentQueue::start(catalog, interpreter(profile.path()), profile.path().into())
        .unwrap();
    assert!(queue.sensitivity_source(2).is_err());
    let source = serde_json::to_value(queue.sensitivity_source(1).unwrap()).unwrap();
    assert_eq!(
        source,
        json!({
            "id": 1, "kind": "grid", "trialCount": 2,
            "trials": [{"trial": 1, "parameters": {"period": 3}, "resultId": format!("{:064x}", 1)}],
        })
    );
}

#[test]
fn saved_templates_reopen_and_keep_exact_config_budget_and_source() {
    use quanta_desktop_host::download::ResourceBudget;
    let profile = tempfile::tempdir().unwrap();
    let private = profile.path().join("private");
    let catalog = Arc::new(Catalog::open(&private).unwrap());
    let python = interpreter(profile.path());
    let queue = ExperimentQueue::start(Arc::clone(&catalog), python.clone(), profile.path().into())
        .unwrap();
    let dataset = "a".repeat(64);
    let config =
        json!({"strategy":"buy-hold","dataset_id":dataset,"initial_cash":"100","fee_bps":12});
    let source = queue
        .enqueue_with_budget(
            config.to_string(),
            ResourceBudget {
                wall_seconds: 60,
                address_space_mib: 1024,
            },
        )
        .unwrap();
    let template = queue.save_template(source, "  Fee baseline  ").unwrap();
    assert!(queue.save_template(source, "Fee baseline").is_err());
    assert!(queue.save_template(source, "  ").is_err());
    drop(queue);

    let reopened = ExperimentQueue::start(catalog, python, profile.path().into()).unwrap();
    let collection = reopened.templates(0).unwrap();
    assert_eq!(collection.len(), 1);
    assert_eq!(collection[0].id, template);
    assert_eq!(collection[0].name, "Fee baseline");
    assert_eq!(collection[0].source_job, source);
    let exact = reopened.run_template(template, None).unwrap();
    let replacement = "b".repeat(64);
    let changed = reopened
        .run_template(template, Some(replacement.clone()))
        .unwrap();
    let db = rusqlite::Connection::open(private.join("catalog.sqlite3")).unwrap();
    for (id, expected) in [
        (exact, config.clone()),
        (
            changed,
            json!({
                "strategy":"buy-hold","dataset_id":replacement,"initial_cash":"100","fee_bps":12,
            }),
        ),
    ] {
        let saved: (String, u32, u32, u32) = db.query_row(
            "SELECT config, wall_seconds, address_space_mib, template_id FROM experiment_jobs WHERE id=?",
            [id], |row| Ok((row.get(0)?, row.get(1)?, row.get(2)?, row.get(3)?)),
        ).unwrap();
        assert_eq!(
            serde_json::from_str::<serde_json::Value>(&saved.0).unwrap(),
            expected
        );
        assert_eq!((saved.1, saved.2, saved.3), (60, 1024, template));
    }
    assert!(
        reopened
            .run_template(template, Some("invalid".into()))
            .is_err()
    );
}

#[test]
fn reopens_interrupted_jobs_and_recovers_replays_with_durable_lineage() {
    let profile = tempfile::tempdir().unwrap();
    let private = profile.path().join("private");
    let catalog = Arc::new(Catalog::open(&private).unwrap());
    let db = rusqlite::Connection::open(private.join("catalog.sqlite3")).unwrap();
    db.execute_batch(
        r#"INSERT INTO catalog_metadata VALUES ('experiment_worker_limit','1');
           INSERT INTO experiment_batches (id,kind) VALUES (1,'optuna');
           INSERT INTO experiment_jobs (id,config,state,wall_seconds,address_space_mib,batch_id)
           VALUES (1,'{"strategy":"buy-hold"}','running',60,256,NULL),
                  (2,'{"strategy":"buy-hold"}','queued',60,4096,NULL),
                  (3,'{"strategy":"close-mean"}','running',60,4096,1);"#,
    )
    .unwrap();
    let queue = ExperimentQueue::start(catalog, interpreter(profile.path()), profile.path().into())
        .unwrap();
    let rows = queue.recent().unwrap();
    assert!(
        rows.iter()
            .any(|job| job.id == 1 && job.state == ExperimentState::Interrupted)
    );
    assert!(
        rows.iter()
            .any(|job| job.id == 3 && job.state == ExperimentState::Queued)
    );
    assert!(queue.recover(2).is_err());
    let recovered = queue.recover(1).unwrap();
    let started = queue.recent().unwrap();
    let copy = started.iter().find(|job| job.id == recovered).unwrap();
    assert_eq!(copy.retry_of, Some(1));
    assert_eq!((copy.wall_seconds, copy.address_space_mib), (60, 256));
    assert_eq!(copy.recovery.as_deref(), Some("pending"));
    assert!(queue.recover(1).is_err());
    queue.cancel(3).unwrap();
    fs::write(profile.path().join("release"), []).unwrap();
    eventually(|| {
        queue.recent().unwrap().iter().any(|job| {
            job.id == recovered
                && job.state == ExperimentState::Complete
                && job.recovery.as_deref() == Some("replay")
        })
    });
}
