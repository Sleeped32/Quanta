//! One cancellable, isolated public-market acquisition at a time per desktop.

use serde::{Deserialize, Serialize};
use std::{
    fs::File,
    io::{self, Read},
    os::unix::process::CommandExt,
    path::Path,
    process::{Child, Command, Stdio},
};
use tempfile::TempDir;

#[derive(Clone, Serialize)]
#[serde(tag = "state", rename_all = "camelCase")]
pub enum Status {
    Idle,
    Running,
    Cancelling,
    Complete { id: String },
    Cancelled,
    Failed,
}

#[derive(Clone, Copy, Deserialize, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ResourceBudget {
    pub wall_seconds: u32,
    pub address_space_mib: u32,
}

#[derive(Clone, Copy, Deserialize, Serialize)]
#[serde(rename_all = "camelCase")]
pub enum ExperimentPhase {
    Preparing,
    Replaying,
    Analyzing,
    Saving,
}

#[derive(Deserialize, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ExperimentProgress {
    version: u8,
    phase: ExperimentPhase,
    total: u32,
    processed: u32,
    fills: u32,
    #[serde(rename(deserialize = "mark_ms"))]
    mark_ms: Option<u64>,
    equity: Option<String>,
    #[serde(rename(deserialize = "quote_asset"))]
    quote_asset: Option<String>,
}

impl ExperimentProgress {
    fn valid(&self) -> bool {
        self.version == 1
            && self.processed <= self.total
            && self.fills <= self.processed
            && self
                .mark_ms
                .is_none_or(|mark| mark <= 9_007_199_254_740_991)
            && self.equity.as_ref().is_none_or(|value| {
                !value.is_empty()
                    && value.len() <= 160
                    && value
                        .bytes()
                        .all(|c| c.is_ascii_digit() || c == b'.' || c == b'-')
            })
            && self.quote_asset.as_ref().is_none_or(|value| {
                !value.is_empty()
                    && value.len() <= 32
                    && value
                        .bytes()
                        .all(|c| c.is_ascii_alphanumeric() || matches!(c, b'-' | b'.' | b'_'))
            })
    }
}

impl Default for ResourceBudget {
    fn default() -> Self {
        Self {
            wall_seconds: 900,
            address_space_mib: 4096,
        }
    }
}

impl ResourceBudget {
    pub fn validate(self) -> Result<Self, String> {
        if !(1..=3600).contains(&self.wall_seconds)
            || !(256..=16384).contains(&self.address_space_mib)
        {
            return Err("Use 1–3600 seconds and 256–16384 MiB for an experiment budget.".into());
        }
        Ok(self)
    }
}

#[derive(Clone, Copy, Default, Deserialize)]
pub struct ExperimentObjectives {
    pub net_return: Option<f64>,
    pub max_drawdown: Option<f64>,
    pub worst_window_return: Option<f64>,
}

pub struct Manager {
    active: Option<(Child, TempDir)>,
    state: Status,
    experiment_objectives: ExperimentObjectives,
    resumed_checkpoint: bool,
}

impl Default for Manager {
    fn default() -> Self {
        Self {
            active: None,
            state: Status::Idle,
            experiment_objectives: ExperimentObjectives::default(),
            resumed_checkpoint: false,
        }
    }
}

impl Manager {
    pub fn experiment_progress(&self) -> Option<ExperimentProgress> {
        let (_, control) = self.active.as_ref()?;
        let mut bytes = Vec::new();
        File::open(control.path().join("progress.json"))
            .ok()?
            .take(1025)
            .read_to_end(&mut bytes)
            .ok()?;
        if bytes.len() > 1024 {
            return None;
        }
        let progress: ExperimentProgress = serde_json::from_slice(&bytes).ok()?;
        progress.valid().then_some(progress)
    }

    pub fn experiment_objectives(&self) -> ExperimentObjectives {
        self.experiment_objectives
    }

    pub fn resumed_checkpoint(&self) -> bool {
        self.resumed_checkpoint
    }

    pub fn status(&mut self) -> Result<Status, String> {
        if let Some((child, control)) = &mut self.active
            && let Some(exit) = child.try_wait().map_err(|e| e.to_string())?
        {
            self.state = match exit.code() {
                Some(0) => {
                    let mut output = String::new();
                    child
                        .stdout
                        .take()
                        .ok_or("Missing worker output.")?
                        .take(66)
                        .read_to_string(&mut output)
                        .map_err(|e| e.to_string())?;
                    let id = output.trim();
                    if id.len() == 64 && id.bytes().all(|b| b.is_ascii_hexdigit()) {
                        self.resumed_checkpoint =
                            control.path().join("resumed-checkpoint").is_file();
                        self.experiment_objectives =
                            File::open(control.path().join("objectives.json"))
                                .ok()
                                .and_then(|file| serde_json::from_reader(file.take(256)).ok())
                                .unwrap_or_default();
                        Status::Complete { id: id.into() }
                    } else {
                        Status::Failed
                    }
                }
                Some(2) => Status::Cancelled,
                _ => Status::Failed,
            };
            self.active = None;
        }
        Ok(self.state.clone())
    }

    pub fn start(
        &mut self,
        python: &Path,
        root: &Path,
        first: &str,
        last: &str,
        parent: &str,
    ) -> Result<(), String> {
        if !python.is_absolute()
            || first.len() != 10
            || last.len() != 10
            || (!parent.is_empty()
                && (parent.len() != 64 || !parent.bytes().all(|b| b.is_ascii_hexdigit())))
        {
            return Err("Invalid download configuration.".into());
        }
        self.launch(
            python,
            root,
            "quanta_research.download_worker",
            &[first, last, parent],
            None,
        )
    }

    pub fn backtest(
        &mut self,
        python: &Path,
        root: &Path,
        config: &str,
        budget: ResourceBudget,
        id: u32,
        retry_of: Option<u32>,
    ) -> Result<(), String> {
        if !python.is_absolute() || config.len() > 65536 {
            return Err("Invalid experiment configuration.".into());
        }
        let request: serde_json::Value =
            serde_json::from_str(config).map_err(|_| "Invalid experiment configuration.")?;
        let module = match request["workflow"].as_str() {
            Some("walk_forward") => "quanta_research.walk_forward",
            Some("component_ablation") => "quanta_research.component_ablation",
            Some("execution_cost") => "quanta_research.execution_cost_sensitivity",
            _ => "quanta_research.backtest_worker",
        };
        let id = id.to_string();
        let previous = retry_of.map(|value| value.to_string());
        let mut arguments = vec![config, &id];
        arguments.extend(previous.as_deref());
        self.launch(python, root, module, &arguments, Some(budget.validate()?))
    }

    fn launch(
        &mut self,
        python: &Path,
        root: &Path,
        module: &str,
        args: &[&str],
        budget: Option<ResourceBudget>,
    ) -> Result<(), String> {
        self.status()?;
        if self.active.is_some() {
            return Err("A worker is already running.".into());
        }
        let control = tempfile::tempdir().map_err(|e| e.to_string())?;
        let mut command = Command::new(python);
        command
            .env_clear()
            .args(["-I", "-B", "-m", module])
            .arg(root)
            .arg(control.path())
            .args(args)
            .stdin(Stdio::null())
            .stdout(Stdio::piped())
            .stderr(Stdio::null());
        if let Some(budget) = budget {
            let bytes = libc::rlim_t::from(budget.address_space_mib) * 1024 * 1024;
            let limit = libc::rlimit {
                rlim_cur: bytes,
                rlim_max: bytes,
            };
            // The forked child only calls libc and constructs OS errors before exec.
            unsafe {
                let parent = libc::getpid();
                command.pre_exec(move || {
                    if libc::prctl(libc::PR_SET_PDEATHSIG, libc::SIGKILL) != 0
                        || libc::setrlimit(libc::RLIMIT_AS, &limit) != 0
                    {
                        return Err(io::Error::last_os_error());
                    }
                    if libc::getppid() != parent {
                        return Err(io::Error::from_raw_os_error(libc::ESRCH));
                    }
                    Ok(())
                });
            }
        }
        let child = command
            .spawn()
            .map_err(|_| "Could not launch the configured research interpreter.")?;
        self.experiment_objectives = ExperimentObjectives::default();
        self.resumed_checkpoint = false;
        self.active = Some((child, control));
        self.state = Status::Running;
        Ok(())
    }

    pub fn cancel(&mut self) -> Result<(), String> {
        self.status()?;
        if let Some((_, control)) = &self.active {
            std::fs::write(control.path().join("cancel"), []).map_err(|e| e.to_string())?;
            self.state = Status::Cancelling;
        }
        Ok(())
    }
}

impl Drop for Manager {
    fn drop(&mut self) {
        if let Some((child, _)) = &mut self.active {
            let _ = child.kill();
            let _ = child.wait();
        }
    }
}
