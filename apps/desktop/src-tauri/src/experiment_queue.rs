//! Durable FIFO scheduling for production experiment worker processes.

use crate::{
    catalog::{Catalog, lock_private_file},
    download::{Manager, Status},
};
use rusqlite::{OptionalExtension, TransactionBehavior, params, types::Type};
use serde::Serialize;
use std::{
    error::Error,
    fs::File,
    io,
    path::PathBuf,
    sync::{
        Arc, Mutex, MutexGuard,
        atomic::{AtomicBool, Ordering},
    },
    thread::{self, JoinHandle},
    time::Duration,
};

type Result<T> = std::result::Result<T, Box<dyn Error + Send + Sync>>;
const MAX_PENDING: i64 = 16;
const WORKER_SLOTS: usize = 2;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
pub enum ExperimentState {
    Queued,
    Running,
    Cancelling,
    Complete,
    Failed,
    Cancelled,
    Interrupted,
}

impl ExperimentState {
    fn parse(value: &str) -> rusqlite::Result<Self> {
        Ok(match value {
            "queued" => Self::Queued,
            "running" => Self::Running,
            "cancelling" => Self::Cancelling,
            "complete" => Self::Complete,
            "failed" => Self::Failed,
            "cancelled" => Self::Cancelled,
            "interrupted" => Self::Interrupted,
            _ => {
                return Err(rusqlite::Error::FromSqlConversionFailure(
                    1,
                    Type::Text,
                    io::Error::other("Invalid saved experiment state.").into(),
                ));
            }
        })
    }
}

#[derive(Clone, Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ExperimentJob {
    pub id: u32,
    pub state: ExperimentState,
    pub engine: Option<String>,
    pub strategy: Option<String>,
    pub result_id: Option<String>,
}

pub struct ExperimentQueue {
    queue: Arc<Mutex<Queue>>,
    stop: Arc<AtomicBool>,
    thread: Option<JoinHandle<()>>,
    _profile_lock: File,
}

struct Active {
    id: u32,
    worker: Manager,
    launch_failed: bool,
}

struct Queue {
    catalog: Arc<Catalog>,
    python: PathBuf,
    root: PathBuf,
    active: Vec<Active>,
}

impl ExperimentQueue {
    pub fn start(catalog: Arc<Catalog>, python: PathBuf, root: PathBuf) -> Result<Self> {
        if !python.is_absolute() {
            return Err(io::Error::other("Configure an absolute research interpreter.").into());
        }
        let profile_lock = lock_private_file(&catalog.directory().join("experiment-jobs.lock"))?;
        interrupt_active(&catalog)?;
        let queue = Arc::new(Mutex::new(Queue {
            catalog,
            python,
            root,
            active: Vec::new(),
        }));
        let stop = Arc::new(AtomicBool::new(false));
        let state = Arc::clone(&queue);
        let stopped = Arc::clone(&stop);
        let thread = thread::Builder::new()
            .name("quanta-experiments".into())
            .spawn(move || {
                while !stopped.load(Ordering::Acquire) {
                    let Ok(mut queue) = state.lock() else { break };
                    let _ = queue.tick();
                    drop(queue);
                    thread::park_timeout(Duration::from_millis(60));
                }
            })?;
        Ok(Self {
            queue,
            stop,
            thread: Some(thread),
            _profile_lock: profile_lock,
        })
    }

    pub fn enqueue(&self, config: String) -> Result<u32> {
        if config.len() > 65536 || !serde_json::from_str::<serde_json::Value>(&config)?.is_object()
        {
            return Err(io::Error::other("Invalid experiment configuration.").into());
        }
        let queue = self.lock()?;
        let mut connection = queue.catalog.connection()?;
        let db = connection.transaction_with_behavior(TransactionBehavior::Immediate)?;
        let pending: i64 = db.query_row(
            "SELECT count(*) FROM experiment_jobs WHERE state IN ('queued','running','cancelling')",
            [],
            |row| row.get(0),
        )?;
        if pending >= MAX_PENDING {
            return Err(io::Error::other("The experiment queue is full.").into());
        }
        db.execute(
            "INSERT INTO experiment_jobs (config, state) VALUES (?1, 'queued')",
            [config],
        )?;
        let id = u32::try_from(db.last_insert_rowid())?;
        db.commit()?;
        self.wake();
        Ok(id)
    }

    pub fn recent(&self) -> Result<Vec<ExperimentJob>> {
        let queue = self.lock()?;
        let db = queue.catalog.connection()?;
        let mut statement = db.prepare(
            "SELECT id, state,
                CASE WHEN json_extract(config, '$.engine') IN ('reference','fast')
                    THEN json_extract(config, '$.engine') END,
                CASE WHEN json_extract(config, '$.strategy') IN ('close-mean','buy-hold','structured','programmatic')
                    THEN json_extract(config, '$.strategy') END, result_id
             FROM experiment_jobs ORDER BY id DESC LIMIT 50",
        )?;
        let rows = statement.query_map([], |row| {
            Ok(ExperimentJob {
                id: row.get(0)?,
                state: ExperimentState::parse(&row.get::<_, String>(1)?)?,
                engine: row.get(2)?,
                strategy: row.get(3)?,
                result_id: row.get(4)?,
            })
        })?;
        Ok(rows.collect::<rusqlite::Result<_>>()?)
    }

    pub fn cancel(&self, id: u32) -> Result<()> {
        let mut queue = self.lock()?;
        if let Some(active) = queue.active.iter_mut().find(|worker| worker.id == id) {
            active.worker.cancel().map_err(io::Error::other)?;
            queue.catalog.connection()?.execute(
                "UPDATE experiment_jobs SET state = 'cancelling' WHERE id = ?1 AND state = 'running'", [id],
            )?;
        } else {
            queue.catalog.connection()?.execute(
                "UPDATE experiment_jobs SET state = 'cancelled', finished_at = unixepoch()
                 WHERE id = ?1 AND state = 'queued'",
                [id],
            )?;
        }
        self.wake();
        Ok(())
    }

    fn lock(&self) -> Result<MutexGuard<'_, Queue>> {
        self.queue
            .lock()
            .map_err(|_| io::Error::other("The experiment queue is unavailable.").into())
    }

    fn wake(&self) {
        if let Some(thread) = &self.thread {
            thread.thread().unpark();
        }
    }
}

impl Drop for ExperimentQueue {
    fn drop(&mut self) {
        self.stop.store(true, Ordering::Release);
        self.wake();
        if let Some(thread) = self.thread.take() {
            let _ = thread.join();
        }
        if let Ok(mut queue) = self.queue.lock() {
            queue.active.clear();
            let _ = interrupt_active(&queue.catalog);
        }
    }
}

impl Queue {
    fn tick(&mut self) -> Result<()> {
        let mut index = 0;
        while let Some(active) = self.active.get_mut(index) {
            let state = if active.launch_failed {
                Status::Failed
            } else {
                active.worker.status().unwrap_or(Status::Failed)
            };
            let (state, result) = match state {
                Status::Complete { id } => ("complete", Some(id)),
                Status::Cancelled => ("cancelled", None),
                Status::Failed | Status::Idle => ("failed", None),
                Status::Running | Status::Cancelling => {
                    index += 1;
                    continue;
                }
            };
            self.catalog.connection()?.execute(
                "UPDATE experiment_jobs SET state = ?2, result_id = ?3, finished_at = unixepoch() WHERE id = ?1",
                params![active.id, state, result],
            )?;
            self.active.remove(index);
        }
        while self.active.len() < WORKER_SLOTS {
            let Some((id, config)) = self.claim_next()? else {
                break;
            };
            let mut worker = Manager::default();
            let launch_failed = worker.backtest(&self.python, &self.root, &config).is_err();
            self.active.push(Active {
                id,
                worker,
                launch_failed,
            });
        }
        Ok(())
    }

    fn claim_next(&self) -> Result<Option<(u32, String)>> {
        Ok(self
            .catalog
            .connection()?
            .query_row(
                "UPDATE experiment_jobs SET state = 'running', started_at = unixepoch()
             WHERE id = (SELECT id FROM experiment_jobs WHERE state = 'queued' ORDER BY id LIMIT 1)
             RETURNING id, config",
                [],
                |row| Ok((row.get(0)?, row.get(1)?)),
            )
            .optional()?)
    }
}

fn interrupt_active(catalog: &Catalog) -> Result<()> {
    catalog.connection()?.execute(
        "UPDATE experiment_jobs SET state = 'interrupted', finished_at = unixepoch()
         WHERE state IN ('running','cancelling')",
        [],
    )?;
    Ok(())
}
