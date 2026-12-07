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
    os::fd::AsRawFd,
    path::{Path, PathBuf},
    process::Command,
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
    pub walk_forward: bool,
    pub component_ablation: bool,
    pub workflow: Option<String>,
    pub result_id: Option<String>,
    pub failure_reason: Option<String>,
    pub wall_seconds: u32,
    pub address_space_mib: u32,
    pub progress: Option<ExperimentProgress>,
    pub retry_of: Option<u32>,
    pub checkpoint_available: bool,
    pub recovery: Option<String>,
    pub dataset_id: Option<String>,
    pub batch_id: Option<u32>,
    pub batch_kind: Option<String>,
    pub search_seed: Option<u32>,
    pub search_trials: Option<u32>,
    pub search_value: Option<f64>,
    pub search_drawdown: Option<f64>,
    pub search_worst_window_return: Option<f64>,
    pub search_mode: Option<SearchMode>,
    pub trial_parameters: Option<BTreeMap<String, i64>>,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ExperimentTemplate {
    pub id: u32,
    pub name: String,
    pub source_job: u32,
    pub dataset_id: Option<String>,
    pub workflow: Option<String>,
    pub wall_seconds: u32,
    pub address_space_mib: u32,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ExperimentBatch {
    pub id: u32,
    pub job_ids: Vec<u32>,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ParetoStudy {
    pub id: u32,
    pub trial_budget: u32,
    pub trials: Vec<ParetoTrial>,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ParetoTrial {
    pub id: u32,
    pub state: ExperimentState,
    pub parameters: Option<BTreeMap<String, i64>>,
    pub result_id: Option<String>,
    pub net_return: Option<f64>,
    pub max_drawdown: Option<f64>,
    pub on_frontier: Option<bool>,
}

impl ParetoTrial {
    fn objectives(&self) -> Option<(f64, f64)> {
        if self.state == ExperimentState::Complete && self.result_id.is_some() {
            return Some((self.net_return?, self.max_drawdown?));
        }
        None
    }
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub struct SensitivitySource {
    id: u32,
    kind: String,
    trial_count: u32,
    trials: Vec<SensitivityTrial>,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct SensitivityTrial {
    trial: u32,
    parameters: BTreeMap<String, i64>,
    result_id: String,
}

#[derive(Deserialize)]
pub struct SearchTrial {
    pub config: serde_json::Value,
    pub parameters: BTreeMap<String, i64>,
}

#[derive(Clone, Copy, Default, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum SearchMode {
    #[default]
    NetReturn,
    ReturnDrawdown,
    WorstWindowReturn,
}

#[derive(Clone, Copy, Deserialize, Serialize)]
pub struct IntelligentSearchRequest {
    pub trials: u32,
    pub seed: u32,
    #[serde(default)]
    pub mode: SearchMode,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct SearchPlan {
    pub space_id: String,
    pub trials: Vec<SearchTrial>,
}

pub fn plan_intelligent(
    python: &Path,
    config: &str,
    source: &str,
    request: IntelligentSearchRequest,
    history: &str,
) -> Result<SearchPlan> {
    let output = Command::new(python)
        .env_clear()
        .env("OPENBLAS_NUM_THREADS", "1")
        .args(["-I", "-B", "-m", "quanta_research.intelligent_search"])
        .args([config, source, &serde_json::to_string(&request)?, history])
        .output()?;
    if !output.status.success() || output.stdout.len() > 131072 {
        return Err(io::Error::other("Could not run the Optuna planner.").into());
    }
    let report: serde_json::Value = serde_json::from_slice(&output.stdout)?;
    if report.get("valid").and_then(serde_json::Value::as_bool) != Some(true) {
        let reason = report
            .get("error")
            .and_then(serde_json::Value::as_str)
            .unwrap_or("Could not validate the Optuna plan.");
        return Err(io::Error::other(reason).into());
    }
    let plan: SearchPlan = serde_json::from_value(report)?;
    if !valid_id(&plan.space_id) || plan.trials.len() != 1 {
        return Err(io::Error::other("Invalid Optuna planner reply.").into());
    }
    Ok(plan)
}

struct SearchIdentity {
    id: String,
    source: String,
    seed: Option<u32>,
    intelligent: Option<IntelligentSearchRequest>,
}

struct GroupTrial {
    config: String,
    parameters: Option<String>,
}

pub struct ExperimentQueue {
    queue: Arc<Mutex<Queue>>,
    stop: Arc<AtomicBool>,
    thread: Option<JoinHandle<()>>,
    profile_lock: File,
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
    needs_plan: bool,
}

struct Planning {
    job: Claimed,
    result: JoinHandle<Result<SearchTrial>>,
}

struct Queue {
    catalog: Arc<Catalog>,
    python: PathBuf,
    root: PathBuf,
    active: Vec<Active>,
    planning: Option<Planning>,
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
            planning: None,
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
            profile_lock,
        })
    }

    pub fn enqueue(&self, config: String) -> Result<u32> {
        self.enqueue_with_budget(config, ResourceBudget::default())
    }

    pub fn enqueue_with_budget(&self, config: String, budget: ResourceBudget) -> Result<u32> {
        self.enqueue_config(config, budget, None)
    }

    fn enqueue_config(
        &self,
        config: String,
        budget: ResourceBudget,
        template_id: Option<u32>,
    ) -> Result<u32> {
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
            "INSERT INTO experiment_jobs (config, state, wall_seconds, address_space_mib, template_id)
             VALUES (?1, 'queued', ?2, ?3, ?4)",
            params![config, budget.wall_seconds, budget.address_space_mib, template_id],
        )?;
        let id = u32::try_from(db.last_insert_rowid())?;
        db.commit()?;
        self.wake();
        Ok(id)
    }

    pub fn save_template(&self, job: u32, name: &str) -> Result<u32> {
        let name = name.trim();
        if !(1..=80).contains(&name.chars().count()) || name.chars().any(char::is_control) {
            return Err(io::Error::other("Enter a template name of 1 to 80 characters.").into());
        }
        let queue = self.lock()?;
        let db = queue.catalog.connection()?;
        let source = db.query_row(
            "SELECT config, wall_seconds, address_space_mib FROM experiment_jobs job
             LEFT JOIN experiment_batches batch ON batch.id = job.batch_id
             WHERE job.id = ?1 AND (batch.kind IS NOT 'optuna' OR job.trial_parameters IS NOT NULL)",
            [job],
            |row| Ok((row.get::<_, String>(0)?, row.get::<_, u32>(1)?, row.get::<_, u32>(2)?)),
        ).optional()?.ok_or_else(|| io::Error::other("Choose an experiment with a saved replay configuration."))?;
        let id = db.query_row(
            "INSERT INTO experiment_templates (name, config, wall_seconds, address_space_mib, source_job)
             VALUES (?1, ?2, ?3, ?4, ?5) ON CONFLICT(name) DO NOTHING RETURNING id",
            params![name, source.0, source.1, source.2, job],
            |row| row.get(0),
        ).optional()?.ok_or_else(|| io::Error::other("That template name is already used."))?;
        Ok(id)
    }

    pub fn templates(&self, offset: u32) -> Result<Vec<ExperimentTemplate>> {
        let queue = self.lock()?;
        let db = queue.catalog.connection()?;
        let mut statement = db.prepare(
            "SELECT id, name, source_job,
                CAST(COALESCE(json_extract(config, '$.dataset_id'), json_extract(config, '$.base.dataset_id')) AS TEXT),
                CAST(json_extract(config, '$.workflow') AS TEXT), wall_seconds, address_space_mib
             FROM experiment_templates ORDER BY id DESC LIMIT 25 OFFSET ?1",
        )?;
        let rows = statement.query_map([offset], |row| {
            Ok(ExperimentTemplate {
                id: row.get(0)?,
                name: row.get(1)?,
                source_job: row.get(2)?,
                dataset_id: row.get(3)?,
                workflow: row.get(4)?,
                wall_seconds: row.get(5)?,
                address_space_mib: row.get(6)?,
            })
        })?;
        Ok(rows.collect::<rusqlite::Result<Vec<_>>>()?)
    }

    pub fn run_template(&self, id: u32, dataset: Option<String>) -> Result<u32> {
        let (mut config, budget) = {
            let queue = self.lock()?;
            queue.catalog.connection()?.query_row(
                "SELECT config, wall_seconds, address_space_mib FROM experiment_templates WHERE id = ?1",
                [id],
                |row| Ok((row.get::<_, String>(0)?, ResourceBudget {
                    wall_seconds: row.get(1)?, address_space_mib: row.get(2)?,
                })),
            ).optional()?.ok_or_else(|| io::Error::other("Saved experiment template unavailable."))?
        };
        if let Some(dataset) = dataset {
            if !valid_id(&dataset) {
                return Err(io::Error::other("Choose a valid pinned dataset.").into());
            }
            let mut request: serde_json::Value = serde_json::from_str(&config)?;
            let baseline = if request["workflow"].is_string() {
                request.get_mut("base")
            } else {
                Some(&mut request)
            };
            let fields = baseline
                .and_then(serde_json::Value::as_object_mut)
                .ok_or_else(|| io::Error::other("Template has an invalid replay configuration."))?;
            fields.insert("dataset_id".into(), dataset.into());
            config = serde_json::to_string(&request)?;
        }
        self.enqueue_config(config, budget, Some(id))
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
                intelligent: None,
            }),
        )
    }

    pub fn enqueue_intelligent(
        &self,
        plan: SearchPlan,
        source: String,
        config: String,
        request: IntelligentSearchRequest,
        budget: ResourceBudget,
    ) -> Result<ExperimentBatch> {
        if !valid_id(&plan.space_id)
            || source.len() > 16384
            || !(1..=MAX_PENDING as u32).contains(&request.trials)
            || plan.trials.len() != 1
        {
            return Err(io::Error::other("Invalid Optuna search admission.").into());
        }
        let mut trials = Vec::with_capacity(request.trials as usize);
        for trial in plan.trials {
            trials.push(GroupTrial {
                config: serde_json::to_string(&trial.config)?,
                parameters: Some(serde_json::to_string(&trial.parameters)?),
            });
        }
        trials.resize_with(request.trials as usize, || GroupTrial {
            config: config.clone(),
            parameters: None,
        });
        self.enqueue_group(
            trials,
            budget,
            Some(SearchIdentity {
                id: plan.space_id,
                source,
                seed: Some(request.seed),
                intelligent: Some(request),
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
            Some(identity) if identity.intelligent.is_some() => "optuna",
            Some(identity) if identity.seed.is_some() => "random",
            Some(_) => "grid",
        };
        let search_method = search
            .as_ref()
            .and_then(|identity| identity.intelligent)
            .map(|request| {
                let objectives = match request.mode {
                    SearchMode::NetReturn => serde_json::json!({"net_return": "maximize"}),
                    SearchMode::ReturnDrawdown => serde_json::json!({
                        "net_return": "maximize", "max_drawdown": "minimize",
                    }),
                    SearchMode::WorstWindowReturn => {
                        serde_json::json!({"worst_window_return": "maximize"})
                    }
                };
                let mut declaration = serde_json::json!({
                    "version": 1, "sampler": "optuna-tpe", "libraryVersion": "5.1.0",
                    "mode": request.mode, "objectives": objectives, "trials": request.trials,
                });
                if request.mode == SearchMode::WorstWindowReturn {
                    declaration["windowPolicy"] =
                        serde_json::json!("three_equal_mark_count_windows_v1");
                }
                declaration.to_string()
            });
        db.execute(
            "INSERT INTO experiment_batches (kind, space_id, search_source, search_seed, search_method)
             VALUES (?1, ?2, ?3, ?4, ?5)",
            params![
                kind,
                search.as_ref().map(|identity| &identity.id),
                search.as_ref().map(|identity| &identity.source),
                search.as_ref().and_then(|identity| identity.seed),
                search_method,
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
        self.restart(id, false)
    }

    pub fn recover(&self, id: u32) -> Result<u32> {
        self.restart(id, true)
    }

    fn restart(&self, id: u32, recovery: bool) -> Result<u32> {
        let queue = self.lock()?;
        let mut connection = queue.catalog.connection()?;
        let db = connection.transaction_with_behavior(TransactionBehavior::Immediate)?;
        ensure_capacity(&db, 1)?;
        let copied = db.execute(
            "INSERT INTO experiment_jobs (config, state, wall_seconds, address_space_mib, retry_of, batch_id, trial_parameters, template_id, recovery_mode)
             SELECT config, 'queued', wall_seconds, address_space_mib, id, batch_id, trial_parameters,
                 template_id, CASE WHEN ?2 THEN 'pending' END FROM experiment_jobs
             WHERE id = ?1 AND state IN ('cancelled','interrupted','failed')
               AND (NOT ?2 OR (state = 'interrupted' AND NOT EXISTS (
                   SELECT 1 FROM experiment_jobs recovery WHERE recovery.retry_of = ?1
                       AND recovery.recovery_mode IS NOT NULL AND recovery.state IN ('queued','running','cancelling')
               )))
             AND (trial_parameters IS NOT NULL OR batch_id IS NULL
                  OR (SELECT kind FROM experiment_batches WHERE id = batch_id) != 'optuna')",
            params![id, recovery],
        )?;
        if copied == 0 {
            let message = if recovery {
                "Choose an interrupted experiment to recover."
            } else {
                "That experiment cannot be retried."
            };
            return Err(io::Error::other(message).into());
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
                CASE WHEN engine IN ('reference','fast') THEN engine END,
                CASE WHEN strategy IN ('close-mean','buy-hold','structured','programmatic') THEN strategy END,
                result_id, failure_reason, wall_seconds, address_space_mib, retry_of, batch_id, dataset_id,
                (SELECT kind FROM experiment_batches WHERE experiment_batches.id = experiment_jobs.batch_id), trial_parameters,
                (SELECT search_seed FROM experiment_batches WHERE experiment_batches.id = experiment_jobs.batch_id),
                (SELECT json_extract(search_method, '$.trials') FROM experiment_batches WHERE experiment_batches.id = experiment_jobs.batch_id),
                search_value, search_drawdown,
                (SELECT search_method -> '$.mode' FROM experiment_batches WHERE experiment_batches.id = experiment_jobs.batch_id),
                search_worst_window_return, workflow, recovery_mode
             FROM (
                SELECT *,
                    CASE WHEN json_extract(config, '$.workflow') IN ('walk_forward','component_ablation','execution_cost')
                        THEN json_extract(config, '$.workflow') END AS workflow,
                    COALESCE(json_extract(config, '$.engine'), json_extract(config, '$.base.engine')) AS engine,
                    COALESCE(json_extract(config, '$.strategy'), json_extract(config, '$.base.strategy')) AS strategy,
                    CAST(COALESCE(json_extract(config, '$.dataset_id'), json_extract(config, '$.base.dataset_id')) AS TEXT) AS dataset_id
                FROM experiment_jobs ORDER BY id DESC LIMIT 50
             ) AS experiment_jobs ORDER BY id DESC",
        )?;
        let rows = statement.query_map([], |row| {
            let id = row.get(0)?;
            let batch_kind: Option<String> = row.get(11)?;
            let search_mode = if batch_kind.as_deref() == Some("optuna") {
                Some(decode_search_mode(row, 17)?)
            } else {
                None
            };
            let workflow: Option<String> = row.get(19)?;
            Ok(ExperimentJob {
                id,
                state: ExperimentState::parse(&row.get::<_, String>(1)?)?,
                engine: row.get(2)?,
                strategy: row.get(3)?,
                walk_forward: workflow.as_deref() == Some("walk_forward"),
                component_ablation: workflow.as_deref() == Some("component_ablation"),
                workflow,
                result_id: row.get(4)?,
                failure_reason: row.get(5)?,
                wall_seconds: row.get(6)?,
                address_space_mib: row.get(7)?,
                retry_of: row.get(8)?,
                batch_id: row.get(9)?,
                batch_kind,
                search_seed: row.get(13)?,
                search_trials: row.get(14)?,
                search_value: row.get(15)?,
                search_drawdown: row.get(16)?,
                search_mode,
                search_worst_window_return: row.get(18)?,
                recovery: row.get(20)?,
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

    pub fn sensitivity_source(&self, id: u32) -> Result<SensitivitySource> {
        let queue = self.lock()?;
        let db = queue.catalog.connection()?;
        let kind = db.query_row(
            "SELECT kind FROM experiment_batches WHERE id = ?1 AND kind IN ('grid','random','optuna')",
            [id],
            |row| row.get(0),
        ).optional()?.ok_or_else(|| io::Error::other("Choose a saved parameter search."))?;
        let trial_count: u32 = db.query_row(
            "SELECT count(*) FROM experiment_jobs WHERE batch_id = ?1 AND retry_of IS NULL",
            [id],
            |row| row.get(0),
        )?;
        if !(1..=MAX_PENDING as u32).contains(&trial_count) {
            return Err(
                io::Error::other("This parameter search has an invalid trial count.").into(),
            );
        }
        let mut statement = db.prepare(
            "SELECT trial_parameters, result_id, trial FROM (
                SELECT trial_parameters, result_id, state, row_number() OVER (ORDER BY id) AS trial
                FROM experiment_jobs WHERE batch_id = ?1 AND retry_of IS NULL
             ) WHERE state = 'complete' ORDER BY trial",
        )?;
        let trials = statement
            .query_map([id], |row| {
                Ok((
                    row.get::<_, String>(0)?,
                    row.get::<_, String>(1)?,
                    row.get::<_, u32>(2)?,
                ))
            })?
            .map(|pair| -> Result<SensitivityTrial> {
                let (parameters, result_id, trial) = pair?;
                if !valid_id(&result_id) {
                    return Err(
                        io::Error::other("A completed trial has an invalid result ID.").into(),
                    );
                }
                Ok(SensitivityTrial {
                    trial,
                    parameters: serde_json::from_str(&parameters)?,
                    result_id,
                })
            })
            .collect::<Result<Vec<_>>>()?;
        Ok(SensitivitySource {
            id,
            kind,
            trial_count,
            trials,
        })
    }

    pub fn pareto_study(&self, id: u32) -> Result<ParetoStudy> {
        let queue = self.lock()?;
        let db = queue.catalog.connection()?;
        let trial_budget = db.query_row(
            "SELECT json_extract(search_method, '$.trials') FROM experiment_batches
             WHERE id = ?1 AND kind = 'optuna' AND json_extract(search_method, '$.mode') = 'return_drawdown'",
            [id],
            |row| row.get(0),
        ).optional()?.ok_or_else(|| io::Error::other("Choose a saved return and drawdown study."))?;

        let mut statement = db.prepare(
            "SELECT id, state, trial_parameters, result_id, search_value, search_drawdown
             FROM experiment_jobs WHERE batch_id = ?1 AND retry_of IS NULL ORDER BY id",
        )?;
        let mut trials = statement
            .query_map([id], |row| {
                Ok(ParetoTrial {
                    id: row.get(0)?,
                    state: ExperimentState::parse(&row.get::<_, String>(1)?)?,
                    parameters: row
                        .get::<_, Option<String>>(2)?
                        .and_then(|value| serde_json::from_str(&value).ok()),
                    result_id: row.get::<_, Option<String>>(3)?.filter(|id| valid_id(id)),
                    net_return: row
                        .get::<_, Option<f64>>(4)?
                        .filter(|value| value.is_finite()),
                    max_drawdown: row
                        .get::<_, Option<f64>>(5)?
                        .filter(|value| value.is_finite()),
                    on_frontier: None,
                })
            })?
            .collect::<rusqlite::Result<Vec<_>>>()?;

        let eligible: Vec<_> = trials.iter().filter_map(ParetoTrial::objectives).collect();
        for trial in &mut trials {
            trial.on_frontier = trial.objectives().map(|(gain, drawdown)| {
                !eligible.iter().any(|&(other_gain, other_drawdown)| {
                    other_gain >= gain
                        && other_drawdown <= drawdown
                        && (other_gain > gain || other_drawdown < drawdown)
                })
            });
        }
        Ok(ParetoStudy {
            id,
            trial_budget,
            trials,
        })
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
                 WHERE id = ?1 AND (state = 'queued' OR (?2 AND state = 'running'))",
                params![
                    id,
                    queue
                        .planning
                        .as_ref()
                        .is_some_and(|plan| plan.job.id == id)
                ],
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
            if let Some(planning) = queue.planning.take() {
                let _ = planning.result.join();
            }
            let _ = interrupt_active(&queue.catalog);
        }
        // Release the flock after shutdown even if a concurrent fork still holds a copy
        // of its descriptor while preparing to exec.
        unsafe {
            libc::flock(self.profile_lock.as_raw_fd(), libc::LOCK_UN);
        }
    }
}

impl Queue {
    fn tick(&mut self) -> Result<()> {
        self.poll_active()?;
        self.poll_planning()?;
        while self.active.len() + usize::from(self.planning.is_some()) < self.worker_limit {
            let Some(job) = self.claim_next()? else { break };
            if !job.needs_plan {
                self.launch(job);
                continue;
            }
            let catalog = Arc::clone(&self.catalog);
            let python = self.python.clone();
            let config = job.config.clone();
            let id = job.id;
            match thread::Builder::new()
                .name("quanta-optuna".into())
                .spawn(move || prepare_trial(&catalog, &python, id, &config))
            {
                Ok(result) => self.planning = Some(Planning { job, result }),
                Err(_) => self.fail_planning(id)?,
            }
        }
        Ok(())
    }

    fn poll_planning(&mut self) -> Result<()> {
        if self
            .planning
            .as_ref()
            .is_none_or(|plan| !plan.result.is_finished())
        {
            return Ok(());
        }
        let Some(Planning { job, result }) = self.planning.take() else {
            return Ok(());
        };
        let Ok(Ok(trial)) = result.join() else {
            return self.fail_planning(job.id);
        };
        let config = serde_json::to_string(&trial.config)?;
        if config.len() > 65536 {
            return self.fail_planning(job.id);
        }
        let db = self.catalog.connection()?;
        db.execute(
            "UPDATE experiment_jobs SET config = ?2, trial_parameters = ?3, state = 'queued', started_at = NULL
             WHERE id = ?1 AND state = 'running'",
            params![job.id, config, serde_json::to_string(&trial.parameters)?],
        )?;
        Ok(())
    }

    fn fail_planning(&self, id: u32) -> Result<()> {
        self.catalog.connection()?.execute(
            "UPDATE experiment_jobs SET state = 'failed', failure_reason = 'search_planner',
             finished_at = unixepoch() WHERE id = ?1 AND state = 'running'",
            [id],
        )?;
        Ok(())
    }

    fn poll_active(&mut self) -> Result<()> {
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
            let objectives = active.worker.experiment_objectives();
            let recovery_mode = (state == "complete").then(|| {
                if active.worker.resumed_checkpoint() {
                    "checkpoint"
                } else {
                    "replay"
                }
            });
            self.catalog.connection()?.execute(
                "UPDATE experiment_jobs SET state = ?2, result_id = ?3, failure_reason = ?4,
                 search_value = CASE WHEN (SELECT kind FROM experiment_batches WHERE id = batch_id) = 'optuna' THEN ?5 END,
                 search_drawdown = CASE WHEN (SELECT json_extract(search_method, '$.mode') FROM experiment_batches WHERE id = batch_id)
                   = 'return_drawdown' THEN ?6 END,
                 search_worst_window_return = CASE WHEN (SELECT json_extract(search_method, '$.mode') FROM experiment_batches WHERE id = batch_id)
                   = 'worst_window_return' THEN ?7 END,
                 recovery_mode = CASE WHEN recovery_mode = 'pending' AND ?8 IS NOT NULL THEN ?8 ELSE recovery_mode END,
                 finished_at = unixepoch() WHERE id = ?1",
                params![active.id, state, result, active.failure_reason, objectives.net_return, objectives.max_drawdown, objectives.worst_window_return, recovery_mode],
            )?;
            self.active.remove(index);
        }
        Ok(())
    }

    fn launch(&mut self, job: Claimed) {
        let mut worker = Manager::default();
        let launch_failed = worker
            .backtest(
                &self.python,
                &self.root,
                &job.config,
                job.budget,
                job.id,
                job.retry_of,
            )
            .is_err();
        self.active.push(Active {
            id: job.id,
            worker,
            failure_reason: launch_failed.then_some("worker_start"),
            deadline: Instant::now() + Duration::from_secs(u64::from(job.budget.wall_seconds)),
            cancel_deadline: None,
        });
    }

    fn claim_next(&self) -> Result<Option<Claimed>> {
        Ok(self
            .catalog
            .connection()?
            .query_row(
                "UPDATE experiment_jobs SET state = 'running', started_at = unixepoch()
             WHERE id = (
                SELECT job.id FROM experiment_jobs job
                LEFT JOIN experiment_batches batch ON job.batch_id = batch.id
                WHERE job.state = 'queued'
                  AND (NOT ?1 OR batch.kind IS NOT 'optuna' OR job.trial_parameters IS NOT NULL)
                  AND (
                    batch.kind IS NOT 'optuna' OR job.retry_of IS NOT NULL OR NOT EXISTS (
                        SELECT 1 FROM experiment_jobs earlier
                        WHERE earlier.batch_id = job.batch_id AND earlier.id < job.id
                            AND earlier.retry_of IS NULL AND earlier.state IN ('queued','running','cancelling')
                    )
                ) ORDER BY job.id LIMIT 1)
             RETURNING id, config, wall_seconds, address_space_mib, retry_of,
                trial_parameters IS NULL AND COALESCE((SELECT kind FROM experiment_batches WHERE id = batch_id) = 'optuna', 0)",
                [self.planning.is_some()],
                |row| {
                    Ok(Claimed {
                        id: row.get(0)?,
                        config: row.get(1)?,
                        budget: ResourceBudget {
                            wall_seconds: row.get(2)?,
                            address_space_mib: row.get(3)?,
                        },
                        retry_of: row.get(4)?,
                        needs_plan: row.get(5)?,
                    })
                },
            )
            .optional()?)
    }
}

fn prepare_trial(catalog: &Catalog, python: &Path, id: u32, config: &str) -> Result<SearchTrial> {
    let db = catalog.connection()?;
    let study = db.query_row(
            "SELECT batch.id, batch.space_id, batch.search_source, batch.search_seed,
                    json_extract(batch.search_method, '$.trials'), json_extract(batch.search_method, '$.version'),
                    batch.search_method -> '$.mode'
             FROM experiment_jobs job JOIN experiment_batches batch ON job.batch_id = batch.id
             WHERE job.id = ?1 AND batch.kind = 'optuna' AND job.trial_parameters IS NULL
            ",
            [id],
            |row| Ok((row.get::<_, u32>(0)?, row.get::<_, String>(1)?, row.get::<_, String>(2)?,
                IntelligentSearchRequest { seed: row.get(3)?, trials: row.get(4)?, mode: decode_search_mode(row, 6)? }, row.get::<_, u32>(5)?)),
        ).optional()?;
    let (batch, space_id, source, request, version) =
        study.ok_or_else(|| io::Error::other("Missing Optuna study."))?;
    if version != 1 {
        return Err(io::Error::other("Unsupported Optuna study version.").into());
    }
    let mut statement = db.prepare(
        "SELECT trial_parameters, search_value, search_drawdown, search_worst_window_return FROM experiment_jobs
             WHERE batch_id = ?1 AND id < ?2 AND retry_of IS NULL AND trial_parameters IS NOT NULL
             ORDER BY id",
    )?;
    let history = statement
        .query_map(params![batch, id], |row| {
            Ok((
                row.get::<_, String>(0)?,
                row.get::<_, Option<f64>>(1)?,
                row.get::<_, Option<f64>>(2)?,
                row.get::<_, Option<f64>>(3)?,
            ))
        })?
        .map(|row| -> Result<_> {
            let (parameters, gain, drawdown, worst_window_return) = row?;
            let observation = match request.mode {
                SearchMode::NetReturn => serde_json::json!(gain),
                SearchMode::ReturnDrawdown => serde_json::json!([gain, drawdown]),
                SearchMode::WorstWindowReturn => serde_json::json!(worst_window_return),
            };
            Ok((
                serde_json::from_str::<BTreeMap<String, i64>>(&parameters)?,
                observation,
            ))
        })
        .collect::<Result<Vec<_>>>()?;
    let plan = plan_intelligent(
        python,
        config,
        &source,
        request,
        &serde_json::to_string(&history)?,
    )?;
    if plan.space_id != space_id {
        return Err(io::Error::other("Optuna search space has changed.").into());
    }
    plan.trials
        .into_iter()
        .next()
        .ok_or_else(|| io::Error::other("Missing Optuna candidate.").into())
}

fn decode_search_mode(row: &rusqlite::Row<'_>, column: usize) -> rusqlite::Result<SearchMode> {
    row.get::<_, Option<String>>(column)?
        .map(|encoded| {
            serde_json::from_str(&encoded).map_err(|error| {
                rusqlite::Error::FromSqlConversionFailure(column, Type::Text, Box::new(error))
            })
        })
        .transpose()
        .map(Option::unwrap_or_default)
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
    let mut db = catalog.connection()?;
    let transaction = db.transaction_with_behavior(TransactionBehavior::Immediate)?;
    transaction.execute(
        "UPDATE experiment_jobs SET state = 'queued', started_at = NULL
         WHERE state = 'running' AND trial_parameters IS NULL AND retry_of IS NULL
            AND (SELECT kind FROM experiment_batches WHERE id = batch_id) = 'optuna'",
        [],
    )?;
    transaction.execute(
        "UPDATE experiment_jobs SET state = 'interrupted', finished_at = unixepoch()
         WHERE state IN ('running','cancelling')",
        [],
    )?;
    transaction.commit()?;
    Ok(())
}
