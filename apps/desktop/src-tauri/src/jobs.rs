//! The desktop owns a bounded FIFO queue of trusted Python fixture jobs.

use crate::{
    catalog::{Catalog, owner_only},
    ipc::JobState,
};
use rusqlite::{OptionalExtension, params, types::Type};
use serde::Serialize;
use std::{
    error::Error,
    fs::{File, OpenOptions},
    io::{self, Read},
    os::{
        fd::AsRawFd,
        unix::{
            fs::{MetadataExt, OpenOptionsExt},
            process::CommandExt,
        },
    },
    path::{Path, PathBuf},
    process::{Child, Command, Stdio},
    sync::{
        Arc, Mutex, MutexGuard,
        atomic::{AtomicBool, Ordering},
    },
    thread::{self, JoinHandle},
    time::{Duration, Instant},
};

const SOURCE: &str = include_str!("../../../../research/src/quanta_research/job_fixture.py");
const SLOTS: usize = 2;
const MAX_PENDING: i64 = 16;
const DEADLINE: Duration = Duration::from_secs(5);
const EXPECTED: i64 = 85_344;

type Result<T> = std::result::Result<T, Box<dyn Error + Send + Sync>>;

#[derive(Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Job {
    pub id: u32,
    pub state: JobState,
    pub result: Option<i64>,
}

pub struct Scheduler {
    queue: Arc<Mutex<Queue>>,
    stopped: Arc<AtomicBool>,
    worker: Option<JoinHandle<()>>,
    _profile_lock: File,
}

struct Queue {
    catalog: Arc<Catalog>,
    python: PathBuf,
    active: Vec<(u32, Worker)>,
}

impl Scheduler {
    pub fn start(catalog: Arc<Catalog>, python: PathBuf) -> Result<Self> {
        if !python.is_absolute() {
            return Err(io::Error::other("Configure an absolute Python interpreter path.").into());
        }
        let profile_lock = acquire(catalog.directory())?;
        interrupt(&catalog)?;
        let queue = Arc::new(Mutex::new(Queue {
            catalog,
            python,
            active: Vec::new(),
        }));
        let stopped = Arc::new(AtomicBool::new(false));
        let background = Arc::clone(&queue);
        let stop = Arc::clone(&stopped);
        let worker = thread::Builder::new()
            .name("quanta-jobs".into())
            .spawn(move || {
                while !stop.load(Ordering::Acquire) {
                    let Ok(mut queue) = background.lock() else {
                        break;
                    };
                    // Active outcomes remain in their slots until their catalog writes succeed.
                    let _ = queue.tick();
                    drop(queue);
                    thread::park_timeout(Duration::from_millis(30));
                }
            })?;
        Ok(Self {
            queue,
            stopped,
            worker: Some(worker),
            _profile_lock: profile_lock,
        })
    }

    pub fn recent(catalog: &Catalog) -> Result<Vec<Job>> {
        let connection = catalog.connection()?;
        let mut statement = connection.prepare(
            "SELECT id, state, CAST(result AS INTEGER) FROM jobs ORDER BY id DESC LIMIT 50",
        )?;
        let rows = statement.query_map([], |row| {
            Ok(Job {
                id: row.get(0)?,
                state: parse_state(row.get::<_, String>(1)?.as_str())?,
                result: row.get(2)?,
            })
        })?;
        Ok(rows.collect::<rusqlite::Result<_>>()?)
    }

    pub fn enqueue(&self) -> Result<u32> {
        let queue = self.lock()?;
        let mut connection = queue.catalog.connection()?;
        let transaction =
            connection.transaction_with_behavior(rusqlite::TransactionBehavior::Immediate)?;
        let pending: i64 = transaction.query_row(
            "SELECT count(*) FROM jobs WHERE state IN ('queued', 'running')",
            [],
            |row| row.get(0),
        )?;
        if pending >= MAX_PENDING {
            return Err(io::Error::other(
                "The job queue is full. Wait for a slot or cancel a job.",
            )
            .into());
        }
        transaction.execute("INSERT INTO jobs (state) VALUES ('queued')", [])?;
        let id = u32::try_from(transaction.last_insert_rowid())?;
        transaction.commit()?;
        self.wake();
        Ok(id)
    }

    pub fn cancel(&self, id: u32) -> Result<JobState> {
        let mut queue = self.lock()?;
        let state = {
            let connection = queue.catalog.connection()?;
            let raw: Option<String> = connection
                .query_row("SELECT state FROM jobs WHERE id = ?1", [id], |row| {
                    row.get(0)
                })
                .optional()?;
            let state =
                parse_state(&raw.ok_or_else(|| io::Error::other("The job could not be found."))?)?;
            if !matches!(state, JobState::Queued | JobState::Running) {
                return Ok(state);
            }
            connection.execute(
                "UPDATE jobs SET state = 'cancelled', finished_at = unixepoch() WHERE id = ?1",
                [id],
            )?;
            JobState::Cancelled
        };
        queue.active.retain(|(active_id, _)| *active_id != id);
        self.wake();
        Ok(state)
    }

    fn lock(&self) -> Result<MutexGuard<'_, Queue>> {
        self.queue
            .lock()
            .map_err(|_| io::Error::other("The job scheduler is unavailable.").into())
    }

    fn wake(&self) {
        if let Some(worker) = &self.worker {
            worker.thread().unpark();
        }
    }
}

impl Drop for Scheduler {
    fn drop(&mut self) {
        self.stopped.store(true, Ordering::Release);
        self.wake();
        if let Some(worker) = self.worker.take() {
            let _ = worker.join();
        }
        if let Ok(mut queue) = self.queue.lock() {
            queue.active.clear();
            let _ = interrupt(&queue.catalog);
        }
    }
}

impl Queue {
    fn tick(&mut self) -> Result<()> {
        let db = self.catalog.connection()?;
        let mut index = 0;
        while let Some((id, worker)) = self.active.get_mut(index) {
            if let Some(result) = worker.poll() {
                let state = if result.is_some() {
                    "succeeded"
                } else {
                    "failed"
                };
                db.execute(
                    "UPDATE jobs SET state = ?1, result = ?2, finished_at = unixepoch() WHERE id = ?3 AND state = 'running'",
                    params![state, result.map(|value| value.to_string()), *id],
                )?;
                self.active.swap_remove(index);
            } else {
                index += 1;
            }
        }

        while self.active.len() < SLOTS {
            let id = db
                .query_row(
                    "SELECT id FROM jobs WHERE state = 'queued' ORDER BY id LIMIT 1",
                    [],
                    |row| row.get(0),
                )
                .optional()?;
            let Some(id) = id else { break };
            db.execute(
                "UPDATE jobs SET state = 'running' WHERE id = ?1 AND state = 'queued'",
                [id],
            )?;
            self.active.push((id, Worker::spawn(&self.python)));
        }
        Ok(())
    }
}

fn interrupt(catalog: &Catalog) -> Result<()> {
    catalog.connection()?.execute(
        "UPDATE jobs SET state = 'interrupted', finished_at = unixepoch() WHERE state IN ('queued', 'running')", [],
    )?;
    Ok(())
}

fn acquire(directory: &Path) -> io::Result<File> {
    let file = OpenOptions::new()
        .read(true)
        .write(true)
        .create(true)
        .truncate(false)
        .mode(0o600)
        .custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK)
        .open(directory.join("jobs.lock"))?;
    let metadata = file.metadata()?;
    if !metadata.is_file() || metadata.nlink() != 1 || !owner_only(&metadata) {
        return Err(io::Error::other("The job scheduler lock is invalid."));
    }
    // This descriptor keeps exclusive profile ownership for the scheduler's lifetime.
    if unsafe { libc::flock(file.as_raw_fd(), libc::LOCK_EX | libc::LOCK_NB) } != 0 {
        return Err(io::Error::last_os_error());
    }
    Ok(file)
}

fn parse_state(state: &str) -> rusqlite::Result<JobState> {
    match state {
        "queued" => Ok(JobState::Queued),
        "running" => Ok(JobState::Running),
        "succeeded" => Ok(JobState::Succeeded),
        "failed" => Ok(JobState::Failed),
        "cancelled" => Ok(JobState::Cancelled),
        "interrupted" => Ok(JobState::Interrupted),
        _ => Err(rusqlite::Error::InvalidColumnType(
            1,
            "state".into(),
            Type::Text,
        )),
    }
}

struct Worker {
    child: Option<Child>,
    deadline: Instant,
    outcome: Option<Option<i64>>,
}

impl Worker {
    fn spawn(python: &Path) -> Self {
        let mut command = Command::new(python);
        command
            .args(["-I", "-B", "-u", "-c", SOURCE])
            .env_clear()
            .current_dir("/")
            .stdin(Stdio::null())
            .stderr(Stdio::null())
            .stdout(Stdio::piped());
        // The forked child uses only async-signal-safe libc calls here.
        unsafe {
            let parent = libc::getpid();
            command.pre_exec(move || {
                if libc::prctl(libc::PR_SET_PDEATHSIG, libc::SIGKILL) != 0 {
                    return Err(io::Error::last_os_error());
                }
                if libc::getppid() != parent {
                    return Err(io::Error::from_raw_os_error(libc::ESRCH));
                }
                Ok(())
            });
        }
        let child = command.spawn().ok();
        let outcome = child.is_none().then_some(None);
        Self {
            child,
            deadline: Instant::now() + DEADLINE,
            outcome,
        }
    }

    fn poll(&mut self) -> Option<Option<i64>> {
        if let Some(outcome) = self.outcome {
            return Some(outcome);
        }
        let child = self.child.as_mut()?;
        let result = match child.try_wait() {
            Ok(None) if Instant::now() < self.deadline => return None,
            Ok(Some(status)) if status.success() => {
                let mut bytes = Vec::new();
                child.stdout.take().and_then(|stdout| {
                    crate::runtime::nonblocking(stdout.as_raw_fd()).ok()?;
                    stdout.take(129).read_to_end(&mut bytes).ok()?;
                    if bytes.len() > 128 {
                        return None;
                    }
                    std::str::from_utf8(&bytes)
                        .ok()?
                        .trim()
                        .parse::<i64>()
                        .ok()
                        .filter(|value| *value == EXPECTED)
                })
            }
            _ => None,
        };
        self.stop();
        self.outcome = Some(result);
        self.outcome
    }

    fn stop(&mut self) {
        if let Some(mut child) = self.child.take() {
            let _ = child.kill();
            let _ = child.wait();
        }
    }
}

impl Drop for Worker {
    fn drop(&mut self) {
        self.stop();
    }
}
