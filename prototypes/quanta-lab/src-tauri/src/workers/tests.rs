use super::*;
use std::{fs, thread};
use tempfile::tempdir;

fn python() -> PathBuf {
    std::env::var_os("QUANTA_LAB_TEST_PYTHON").unwrap().into()
}

fn wait(client: &mut Client, mut predicate: impl FnMut(&Snapshot) -> bool) -> Snapshot {
    let deadline = Instant::now() + Duration::from_secs(12);
    loop {
        let snapshot = client.call(&Command::List).unwrap();
        if predicate(&snapshot) {
            return snapshot;
        }
        assert!(Instant::now() < deadline, "last snapshot: {snapshot:?}");
        thread::sleep(Duration::from_millis(30));
    }
}

fn job(snapshot: &Snapshot, id: u32) -> &Job {
    snapshot.jobs.iter().find(|job| job.id == id).unwrap()
}

fn submit(client: &mut Client, scenario: Scenario) -> u32 {
    client
        .call(&Command::Submit { scenario })
        .unwrap()
        .jobs
        .last()
        .unwrap()
        .id
}

fn live(pid: u32) -> bool {
    fs::read_to_string(format!("/proc/{pid}/stat"))
        .ok()
        .and_then(|stat| stat.rsplit_once(") ").map(|(_, end)| !end.starts_with('Z')))
        .unwrap_or(false)
}

#[test]
#[ignore = "requires the pinned Python; set QUANTA_LAB_TEST_PYTHON"]
fn fifo_cancellation_failure_and_resource_limits() {
    let directory = tempdir().unwrap();
    let root = directory.path().join("queue");
    let mut client = Client::launch(&python(), &root).unwrap();
    assert!(
        Client::launch(&python(), &root).is_err(),
        "second coordinator opened the ledger"
    );

    let started = Instant::now();
    let first = submit(&mut client, Scenario::Normal);
    let sibling = submit(&mut client, Scenario::Normal);
    let queued = submit(&mut client, Scenario::Normal);
    let snapshot = wait(&mut client, |state| {
        job(state, first).completed >= 1 && job(state, sibling).completed >= 1
    });
    println!(
        "firstProgressMs={:.1}",
        started.elapsed().as_secs_f64() * 1000.0
    );
    assert_eq!(snapshot.slots, 2);
    assert_eq!(job(&snapshot, queued).state, Status::Queued);
    let first_pid = job(&snapshot, first).worker_pid.unwrap();
    let sibling_pid = job(&snapshot, sibling).worker_pid.unwrap();

    let dropped = submit(&mut client, Scenario::Normal);
    for _ in 0..2 {
        let snapshot = client.call(&Command::Cancel { job: dropped }).unwrap();
        assert_eq!(job(&snapshot, dropped).state, Status::Cancelled);
    }
    let start = Instant::now();
    client.call(&Command::Cancel { job: first }).unwrap();
    let snapshot = wait(&mut client, |state| {
        job(state, first).state == Status::Cancelled && job(state, queued).state == Status::Running
    });
    println!(
        "cooperativeCancelMs={:.1}",
        start.elapsed().as_secs_f64() * 1000.0
    );
    assert!(start.elapsed() < Duration::from_secs(2));
    assert!(!live(first_pid));
    assert!(live(sibling_pid));
    assert!(job(&snapshot, first).artifact.is_none());
    assert!(!root.join(format!("job-{first}/result.bin")).exists());

    wait(&mut client, |state| {
        job(state, sibling).state == Status::Succeeded
            && job(state, queued).state == Status::Succeeded
    });
    let crash = submit(&mut client, Scenario::Crash);
    let survivor = submit(&mut client, Scenario::Normal);
    let snapshot = wait(&mut client, |state| {
        job(state, crash).state == Status::Failed
    });
    assert_eq!(job(&snapshot, survivor).state, Status::Running);
    let survivor_pid = job(&snapshot, survivor).worker_pid.unwrap();
    assert!(live(survivor_pid));

    let stalled = submit(&mut client, Scenario::Timeout);
    wait(&mut client, |state| {
        job(state, stalled).worker_pid.is_some()
    });
    let start = Instant::now();
    client.call(&Command::Cancel { job: stalled }).unwrap();
    wait(&mut client, |state| {
        job(state, stalled).state == Status::Cancelled
    });
    println!(
        "forcedCancelMs={:.1}",
        start.elapsed().as_secs_f64() * 1000.0
    );
    assert!(start.elapsed() < Duration::from_secs(2));

    let memory = submit(&mut client, Scenario::MemoryLimit);
    let timeout = submit(&mut client, Scenario::Timeout);
    let snapshot = wait(&mut client, |state| {
        [crash, memory, timeout]
            .iter()
            .all(|id| job(state, *id).state == Status::Failed)
    });
    assert_eq!(job(&snapshot, sibling).state, Status::Succeeded);
    assert_eq!(job(&snapshot, queued).state, Status::Succeeded);
    for (id, reason) in [
        (crash, "worker_crashed"),
        (memory, "memory_limit"),
        (timeout, "wall_limit"),
    ] {
        assert_eq!(job(&snapshot, id).reason.as_deref(), Some(reason));
        assert!(job(&snapshot, id).artifact.is_none());
        assert!(!root.join(format!("job-{id}/result.bin")).exists());
    }
    wait(&mut client, |state| {
        job(state, survivor).state == Status::Succeeded
    });
    let late = client.call(&Command::Cancel { job: sibling }).unwrap();
    assert_eq!(job(&late, sibling).state, Status::Succeeded);
}

#[test]
#[ignore = "requires the pinned Python; set QUANTA_LAB_TEST_PYTHON"]
fn abrupt_coordinator_loss_reconciles_and_resume_preserves_identity() {
    let directory = tempdir().unwrap();
    let root = directory.path().join("queue");
    let mut client = Client::launch(&python(), &root).unwrap();
    let complete = submit(&mut client, Scenario::Normal);
    let completed = wait(&mut client, |state| {
        job(state, complete).state == Status::Succeeded
    });
    let expected = job(&completed, complete).artifact.clone().unwrap();
    let active = submit(&mut client, Scenario::Normal);
    let second = submit(&mut client, Scenario::Timeout);
    let waiting = submit(&mut client, Scenario::Normal);
    let checkpoint = wait(&mut client, |state| {
        job(state, active).completed >= 2 && job(state, second).worker_pid.is_some()
    });
    let worker_pids = [active, second].map(|id| job(&checkpoint, id).worker_pid.unwrap());
    fs::write(
        root.join(format!("job-{active}/result.bin")),
        b"uncommitted",
    )
    .unwrap();
    client.child.kill().unwrap();
    client.child.wait().unwrap();
    drop(client);

    let deadline = Instant::now() + Duration::from_secs(2);
    while worker_pids.iter().any(|pid| live(*pid)) && Instant::now() < deadline {
        thread::sleep(Duration::from_millis(15));
    }
    assert!(!worker_pids.iter().any(|pid| live(*pid)));
    let mut client = Client::launch(&python(), &root).unwrap();
    let snapshot = client.call(&Command::List).unwrap();
    for id in [active, second, waiting] {
        assert_eq!(job(&snapshot, id).state, Status::Interrupted);
        assert!(job(&snapshot, id).worker_pid.is_none());
    }
    assert_eq!(job(&snapshot, complete).artifact, Some(expected.clone()));
    assert!(!root.join(format!("job-{active}/result.bin")).exists());
    let progress = job(&snapshot, active).completed;
    assert!(progress >= 2);
    let snapshot = client.call(&Command::Resume { job: active }).unwrap();
    let resumed = snapshot.jobs.last().unwrap();
    let id = resumed.id;
    assert_eq!(resumed.resumed_from, Some(active));
    assert!(resumed.completed >= progress);
    let snapshot = wait(&mut client, |state| {
        job(state, id).state == Status::Succeeded
    });
    assert_eq!(job(&snapshot, id).artifact, Some(expected));
    assert_eq!(job(&snapshot, active).state, Status::Interrupted);

    let next = submit(&mut client, Scenario::Normal);
    let snapshot = wait(&mut client, |state| job(state, next).worker_pid.is_some());
    let pid = job(&snapshot, next).worker_pid.unwrap();
    assert!(client.disconnect().unwrap().success());
    assert!(!live(pid));
    fs::write(
        root.join(format!("job-{complete}/result.bin")),
        b"corrupt result",
    )
    .unwrap();
    let mut reopened = Client::launch(&python(), &root).unwrap();
    let snapshot = reopened.call(&Command::List).unwrap();
    assert_eq!(job(&snapshot, next).state, Status::Interrupted);
    assert_eq!(
        job(&snapshot, complete).reason.as_deref(),
        Some("artifact_invalid")
    );
    assert!(job(&snapshot, complete).artifact.is_none());
    assert_eq!(job(&snapshot, id).state, Status::Succeeded);
}
