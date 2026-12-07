//! Durable FIFO scheduling for production experiment worker processes.

use crate::{
    catalog::{Catalog, lock_private_file},
    download::{ExperimentProgress, Manager, ResourceBudget, Status},
};
use rusqlite::{Connection, OptionalExtension, TransactionBehavior, params, types::Type};
use serde::{Deserialize, Serialize};
use std::{
    collections::{BTreeMap, HashSet},
    error::Error,
    fs::File,
    io,
    path::PathBuf,
    sync::{
        Arc, Mutex, MutexGuard,
        atomic::{AtomicBool, Ordering},
    },
    thread::{self, JoinHandle},
    time::{Duration, Instant},
};

type Result<T> = std::result::Result<T, Box<dyn Error + Send + Sync>>;
const MAX_PENDING: i64 = 16;
const WORKER_SLOTS: usize = 2;
const CANCEL_GRACE: Duration = Duration::from_secs(5);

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

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ExperimentJob {
    pub id: u32,
    pub state: ExperimentState,
    pub engine: Option<String>,
    pub strategy: Option<String>,
    pub result_id: Option<String>,
    pub failure_reason: Option<String>,
    pub wall_seconds: u32,
    pub address_space_mib: u32,
    pub progress: Option<ExperimentProgress>,
    pub retry_of: Option<u32>,
    pub checkpoint_available: bool,
    pub dataset_id: Option<String>,
    pub batch_id: Option<u32>,
    pub batch_kind: Option<String>,
    pub search_seed: Option<u32>,
    pub trial_parameters: Option<BTreeMap<String, i64>>,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ExperimentBatch {
    pub id: u32,
    pub job_ids: Vec<u32>,
}

#[derive(Deserialize)]
pub struct SearchTrial {
    pub config: serde_json::Value,
    pub parameters: BTreeMap<String, i64>,
}

struct SearchIdentity {
    id: String,
    source: String,
    seed: Option<u32>,
}

struct GroupTrial {
    config: String,
    parameters: Option<String>,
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
    failure_reason: Option<&'static str>,
    deadline: Instant,
    cancel_deadline: Option<Instant>,
}

struct Claimed {
    id: u32,
    config: String,
    budget: ResourceBudget,
    retry_of: Option<u32>,
}

struct Queue {
    catalog: Arc<Catalog>,
    python: PathBuf,
    root: PathBuf,
    active: Vec<Active>,
    worker_limit: usize,
}

impl ExperimentQueue {
    pub fn start(catalog: Arc<Catalog>, python: PathBuf, root: PathBuf) -> Result<Self> {
        if !python.is_absolute() {
            return Err(io::Error::other("Configure an absolute research interpreter.").into());
        }
        let profile_lock = lock_private_file(&catalog.directory().join("experiment-jobs.lock"))?;
        interrupt_active(&catalog)?;
        let worker_limit = catalog.connection()?.query_row(
            "SELECT CAST(value AS INTEGER) FROM catalog_metadata WHERE key = 'experiment_worker_limit'",
            [], |row| row.get::<_, u16>(0),
        ).optional()?.map(usize::from).filter(|value| (1..=WORKER_SLOTS).contains(value)).unwrap_or(WORKER_SLOTS);
        let queue = Arc::new(Mutex::new(Queue {
            catalog,
            python,
            root,
            active: Vec::new(),
            worker_limit,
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
        self.enqueue_with_budget(config, ResourceBudget::default())
    }

    pub fn enqueue_with_budget(&self, config: String, budget: ResourceBudget) -> Result<u32> {
        let budget = budget.validate().map_err(io::Error::other)?;
        if config.len() > 65536 || !serde_json::from_str::<serde_json::Value>(&config)?.is_object()
        {
            return Err(io::Error::other("Invalid experiment configuration.").into());
        }
        let queue = self.lock()?;
        let mut connection = queue.catalog.connection()?;
        let db = connection.transaction_with_behavior(TransactionBehavior::Immediate)?;
        ensure_capacity(&db, 1)?;
        db.execute(
            "INSERT INTO experiment_jobs (config, state, wall_seconds, address_space_mib) VALUES (?1, 'queued', ?2, ?3)",
            params![config, budget.wall_seconds, budget.address_space_mib],
        )?;
        let id = u32::try_from(db.last_insert_rowid())?;
        db.commit()?;
        self.wake();
        Ok(id)
    }

    pub fn enqueue_batch(
        &self,
        config: serde_json::Value,
        datasets: Vec<String>,
        budget: ResourceBudget,
    ) -> Result<ExperimentBatch> {
        let count = i64::try_from(datasets.len())?;
        if !(2..=MAX_PENDING).contains(&count) {
            return Err(
                io::Error::other("Choose between two and sixteen dataset versions.").into(),
            );
        }
        let datasets: Vec<_> = datasets
            .into_iter()
            .map(|id| id.to_ascii_lowercase())
            .collect();
        let mut unique = HashSet::new();
        if datasets
            .iter()
            .any(|id| !valid_id(id) || !unique.insert(id.as_str()))
        {
            return Err(
                io::Error::other("Batch dataset versions must be valid and distinct.").into(),
            );
        }
        let mut config = config
            .as_object()
            .cloned()
            .ok_or_else(|| io::Error::other("Invalid batch configuration."))?;
        let trials = datasets
            .into_iter()
            .map(|dataset| {
                config.insert("dataset_id".into(), dataset.into());
                Ok(GroupTrial {
                    config: serde_json::to_string(&config)?,
                    parameters: None,
                })
            })
            .collect::<Result<Vec<_>>>()?;
        self.enqueue_group(trials, budget, None)
    }

    pub fn enqueue_search(
        &self,
        space_id: String,
        source: String,
        seed: Option<u32>,
        trials: Vec<SearchTrial>,
        budget: ResourceBudget,
    ) -> Result<ExperimentBatch> {
        if !valid_id(&space_id) || source.len() > 16384 {
            return Err(io::Error::other("Invalid experiment search space.").into());
        }
        let trials = trials
            .into_iter()
            .map(|trial| {
                Ok(GroupTrial {
                    config: serde_json::to_string(&trial.config)?,
                    parameters: Some(serde_json::to_string(&trial.parameters)?),
                })
            })
            .collect::<Result<Vec<_>>>()?;
        self.enqueue_group(
            trials,
            budget,
            Some(SearchIdentity {
                id: space_id,
                source,
                seed,
            }),
        )
    }

    fn enqueue_group(
        &self,
        trials: Vec<GroupTrial>,
        budget: ResourceBudget,
        search: Option<SearchIdentity>,
    ) -> Result<ExperimentBatch> {
        let budget = budget.validate().map_err(io::Error::other)?;
        let count = i64::try_from(trials.len())?;
        if !(1..=MAX_PENDING).contains(&count)
            || trials.iter().any(|trial| trial.config.len() > 65536)
        {
            return Err(io::Error::other(
                "Invalid grouped experiment configuration or trial count.",
            )
            .into());
        }
        let queue = self.lock()?;
        let mut connection = queue.catalog.connection()?;
        let db = connection.transaction_with_behavior(TransactionBehavior::Immediate)?;
        ensure_capacity(&db, count)?;
        let kind = match &search {
            None => "dataset",
            Some(identity) if identity.seed.is_some() => "random",
            Some(_) => "grid",
        };
        db.execute(
            "INSERT INTO experiment_batches (kind, space_id, search_source, search_seed)
             VALUES (?1, ?2, ?3, ?4)",
            params![
                kind,
                search.as_ref().map(|identity| &identity.id),
                search.as_ref().map(|identity| &identity.source),
                search.as_ref().and_then(|identity| identity.seed),
            ],
        )?;
        let id = u32::try_from(db.last_insert_rowid())?;
        let mut job_ids = Vec::new();
        for trial in trials {
            db.execute(
                "INSERT INTO experiment_jobs (config, state, wall_seconds, address_space_mib, batch_id, trial_parameters)
                 VALUES (?1, 'queued', ?2, ?3, ?4, ?5)",
                params![trial.config, budget.wall_seconds, budget.address_space_mib, id, trial.parameters],
            )?;
            job_ids.push(u32::try_from(db.last_insert_rowid())?);
        }
        db.commit()?;
        self.wake();
        Ok(ExperimentBatch { id, job_ids })
    }

    pub fn retry(&self, id: u32) -> Result<u32> {
        let queue = self.lock()?;
        let mut connection = queue.catalog.connection()?;
        let db = connection.transaction_with_behavior(TransactionBehavior::Immediate)?;
        ensure_capacity(&db, 1)?;
        let copied = db.execute(
            "INSERT INTO experiment_jobs (config, state, wall_seconds, address_space_mib, retry_of, batch_id, trial_parameters)
             SELECT config, 'queued', wall_seconds, address_space_mib, id, batch_id, trial_parameters FROM experiment_jobs
             WHERE id = ?1 AND state IN ('cancelled','interrupted','failed')",
            [id],
        )?;
        if copied == 0 {
            return Err(io::Error::other("That experiment cannot be retried.").into());
        }
        let retry_id = u32::try_from(db.last_insert_rowid())?;
        db.commit()?;
        self.wake();
        Ok(retry_id)
    }

    pub fn worker_limit(&self) -> Result<usize> {
        Ok(self.lock()?.worker_limit)
    }

    pub fn set_worker_limit(&self, limit: usize) -> Result<()> {
        if !(1..=WORKER_SLOTS).contains(&limit) {
            return Err(io::Error::other("Use one or two worker slots.").into());
        }
        let mut queue = self.lock()?;
        queue.catalog.connection()?.execute(
            "INSERT INTO catalog_metadata (key, value) VALUES ('experiment_worker_limit', ?1)
             ON CONFLICT (key) DO UPDATE SET value = excluded.value",
            [limit.to_string()],
        )?;
        queue.worker_limit = limit;
        self.wake();
        Ok(())
    }

    pub fn recent(&self) -> Result<Vec<ExperimentJob>> {
        let queue = self.lock()?;
        let db = queue.catalog.connection()?;
        let mut statement = db.prepare(
            "SELECT id, state,
                CASE WHEN json_extract(config, '$.engine') IN ('reference','fast')
                    THEN json_extract(config, '$.engine') END,
                CASE WHEN json_extract(config, '$.strategy') IN ('close-mean','buy-hold','structured','programmatic')
                    THEN json_extract(config, '$.strategy') END, result_id, failure_reason, wall_seconds, address_space_mib,
                retry_of, batch_id, CAST(json_extract(config, '$.dataset_id') AS TEXT),
                (SELECT kind FROM experiment_batches WHERE experiment_batches.id = experiment_jobs.batch_id), trial_parameters,
                (SELECT search_seed FROM experiment_batches WHERE experiment_batches.id = experiment_jobs.batch_id)
             FROM experiment_jobs ORDER BY id DESC LIMIT 50",
        )?;
        let rows = statement.query_map([], |row| {
            let id = row.get(0)?;
            Ok(ExperimentJob {
                id,
                state: ExperimentState::parse(&row.get::<_, String>(1)?)?,
                engine: row.get(2)?,
                strategy: row.get(3)?,
                result_id: row.get(4)?,
                failure_reason: row.get(5)?,
                wall_seconds: row.get(6)?,
                address_space_mib: row.get(7)?,
                retry_of: row.get(8)?,
                batch_id: row.get(9)?,
                batch_kind: row.get(11)?,
                search_seed: row.get(13)?,
                trial_parameters: row
                    .get::<_, Option<String>>(12)?
                    .and_then(|value| serde_json::from_str(&value).ok()),
                dataset_id: row.get::<_, Option<String>>(10)?.filter(|id| valid_id(id)),
                checkpoint_available: queue
                    .root
                    .join("checkpoints")
                    .join(id.to_string())
                    .join("ready")
                    .is_file(),
                progress: queue
                    .active
                    .iter()
                    .find(|worker| worker.id == id)
                    .and_then(|worker| worker.worker.experiment_progress()),
            })
        })?;
        Ok(rows.collect::<rusqlite::Result<_>>()?)
    }

    pub fn cancel(&self, id: u32) -> Result<()> {
        let mut queue = self.lock()?;
        if let Some(active) = queue.active.iter_mut().find(|worker| worker.id == id) {
            active.worker.cancel().map_err(io::Error::other)?;
            active
                .cancel_deadline
                .get_or_insert_with(|| Instant::now() + CANCEL_GRACE);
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
            let state = if active.failure_reason == Some("cancelled_after_grace") {
                Status::Cancelled
            } else if active.failure_reason.is_some() {
                Status::Failed
            } else {
                active.worker.status().unwrap_or(Status::Failed)
            };
            let (state, result) = match state {
                Status::Complete { id } => ("complete", Some(id)),
                Status::Cancelled => ("cancelled", None),
                Status::Failed | Status::Idle => ("failed", None),
                Status::Running | Status::Cancelling => {
                    let now = Instant::now();
                    if active
                        .cancel_deadline
                        .is_some_and(|deadline| deadline <= now && deadline <= active.deadline)
                    {
                        active.worker = Manager::default();
                        active.failure_reason = Some("cancelled_after_grace");
                        ("cancelled", None)
                    } else if now >= active.deadline {
                        active.failure_reason = Some("wall_time");
                        active.worker = Manager::default();
                        ("failed", None)
                    } else {
                        index += 1;
                        continue;
                    }
                }
            };
            self.catalog.connection()?.execute(
                "UPDATE experiment_jobs SET state = ?2, result_id = ?3, failure_reason = ?4, finished_at = unixepoch() WHERE id = ?1",
                params![active.id, state, result, active.failure_reason],
            )?;
            self.active.remove(index);
        }
        while self.active.len() < self.worker_limit {
            let Some(Claimed {
                id,
                config,
                budget,
                retry_of,
            }) = self.claim_next()?
            else {
                break;
            };
            let mut worker = Manager::default();
            let launch_failed = worker
                .backtest(&self.python, &self.root, &config, budget, id, retry_of)
                .is_err();
            self.active.push(Active {
                id,
                worker,
                failure_reason: launch_failed.then_some("worker_start"),
                deadline: Instant::now() + Duration::from_secs(u64::from(budget.wall_seconds)),
                cancel_deadline: None,
            });
        }
        Ok(())
    }

    fn claim_next(&self) -> Result<Option<Claimed>> {
        Ok(self
            .catalog
            .connection()?
            .query_row(
                "UPDATE experiment_jobs SET state = 'running', started_at = unixepoch()
             WHERE id = (SELECT id FROM experiment_jobs WHERE state = 'queued' ORDER BY id LIMIT 1)
             RETURNING id, config, wall_seconds, address_space_mib, retry_of",
                [],
                |row| {
                    Ok(Claimed {
                        id: row.get(0)?,
                        config: row.get(1)?,
                        budget: ResourceBudget {
                            wall_seconds: row.get(2)?,
                            address_space_mib: row.get(3)?,
                        },
                        retry_of: row.get(4)?,
                    })
                },
            )
            .optional()?)
    }
}

fn valid_id(id: &str) -> bool {
    id.len() == 64 && id.bytes().all(|character| character.is_ascii_hexdigit())
}

fn ensure_capacity(connection: &Connection, count: i64) -> Result<()> {
    let pending: i64 = connection.query_row(
        "SELECT count(*) FROM experiment_jobs WHERE state IN ('queued','running','cancelling')",
        [],
        |row| row.get(0),
    )?;
    if pending + count > MAX_PENDING {
        return Err(io::Error::other(format!(
            "The experiment queue has room for {} requests.",
            (MAX_PENDING - pending).max(0),
        ))
        .into());
    }
    Ok(())
}

fn interrupt_active(catalog: &Catalog) -> Result<()> {
    catalog.connection()?.execute(
        "UPDATE experiment_jobs SET state = 'interrupted', finished_at = unixepoch()
         WHERE state IN ('running','cancelling')",
        [],
    )?;
    Ok(())
}
