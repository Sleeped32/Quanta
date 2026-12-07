//! One cancellable, isolated public-market acquisition at a time per desktop.

use serde::{Deserialize, Serialize};
use std::{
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

pub struct Manager {
    active: Option<(Child, TempDir)>,
    state: Status,
}

impl Default for Manager {
    fn default() -> Self {
        Self {
            active: None,
            state: Status::Idle,
        }
    }
}

impl Manager {
    pub fn status(&mut self) -> Result<Status, String> {
        if let Some((child, _)) = &mut self.active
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
    ) -> Result<(), String> {
        if !python.is_absolute() || config.len() > 65536 {
            return Err("Invalid experiment configuration.".into());
        }
        self.launch(
            python,
            root,
            "quanta_research.backtest_worker",
            &[config],
            Some(budget.validate()?),
        )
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
