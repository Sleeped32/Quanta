use crate::{
    ipc::{python_ipc_command, wire::Wire, Request, VERSION},
    runtime::close_child,
};
use serde::{Deserialize, Serialize};
use std::{
    io,
    path::{Path, PathBuf},
    process::{Child, ExitStatus, Stdio},
    sync::{Arc, Mutex},
    time::{Duration, Instant},
};
use tauri::State;

#[cfg(test)]
mod tests;

const COORDINATOR: &str = include_str!("../../python/worker_queue.py");
const WORKER: &str = include_str!("../../python/worker_fixture.py");
const TIMEOUT: Duration = Duration::from_secs(2);

#[derive(Debug, Serialize, Deserialize)]
#[serde(tag = "op", rename_all = "snake_case", deny_unknown_fields)]
pub enum Command {
    List,
    Submit { scenario: Scenario },
    Cancel { job: u32 },
    Resume { job: u32 },
}

#[derive(Clone, Copy, Debug, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Scenario {
    Normal,
    Crash,
    MemoryLimit,
    Timeout,
}

#[derive(Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Status {
    Queued,
    Running,
    Succeeded,
    Failed,
    Cancelled,
    Interrupted,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Artifact {
    size: u64,
    sha256: String,
}

#[derive(Debug, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct Job {
    id: u32,
    state: Status,
    scenario: Scenario,
    completed: u32,
    total: u32,
    resumed_from: Option<u32>,
    worker_pid: Option<u32>,
    artifact: Option<Artifact>,
    reason: Option<String>,
}

#[derive(Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Snapshot {
    slots: u8,
    jobs: Vec<Job>,
}

#[derive(Deserialize)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
enum Incoming {
    Reply {
        version: u16,
        id: u32,
        result: Reply,
    },
    Error {
        version: u16,
        id: u32,
        code: String,
        message: String,
    },
}

#[derive(Deserialize)]
#[serde(tag = "op", rename_all = "snake_case", deny_unknown_fields)]
enum Reply {
    Hello {
        version: u16,
        capabilities: Vec<String>,
    },
    Queue {
        snapshot: Snapshot,
    },
}

struct Client {
    wire: Option<Wire>,
    child: Child,
    id: u32,
}

impl Client {
    fn launch(python: &Path, root: &Path) -> io::Result<Self> {
        if !python.is_absolute() {
            return Err(io::Error::new(
                io::ErrorKind::InvalidInput,
                "Set an absolute QUANTA_LAB_PYTHON path.",
            ));
        }
        let child = python_ipc_command(python, COORDINATOR)
            .arg(root)
            .arg(WORKER)
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::null())
            .spawn()?;
        let mut client = Self {
            child,
            wire: None,
            id: 0,
        };
        client.wire = Some(Wire::from_child(&mut client.child)?);
        match client.exchange(&serde_json::json!({"op": "hello", "versions": [VERSION]}))? {
            Reply::Hello {
                version: VERSION,
                capabilities,
            } if capabilities == ["worker_queue"] => Ok(client),
            _ => Err(io::Error::new(
                io::ErrorKind::InvalidData,
                "Worker coordinator negotiation failed.",
            )),
        }
    }

    fn call(&mut self, command: &Command) -> io::Result<Snapshot> {
        match self.exchange(command)? {
            Reply::Queue { snapshot } => Ok(snapshot),
            _ => Err(io::Error::new(
                io::ErrorKind::InvalidData,
                "Expected a worker queue snapshot.",
            )),
        }
    }

    fn exchange(&mut self, command: &impl Serialize) -> io::Result<Reply> {
        self.id = self
            .id
            .checked_add(1)
            .ok_or_else(|| io::Error::other("Worker request ID exhausted."))?;
        let wire = self
            .wire
            .as_mut()
            .ok_or_else(|| io::Error::other("Worker channel unavailable."))?;
        let deadline = Instant::now() + TIMEOUT;
        wire.send(
            &Request {
                kind: "request",
                version: VERSION,
                id: self.id,
                command,
            },
            deadline,
        )?;
        match wire
            .receive(deadline)?
            .ok_or(io::ErrorKind::UnexpectedEof)?
        {
            Incoming::Reply {
                version: VERSION,
                id,
                result,
            } if id == self.id => Ok(result),
            Incoming::Error {
                version: VERSION,
                id,
                code,
                message,
            } if id == self.id && !message.is_empty() && message.len() < 128 => {
                let message = match code.as_str() {
                    "queue_full" => "The prototype store holds up to 64 jobs.",
                    "checkpoint_unavailable" => "No valid resumable checkpoint.",
                    "unknown_job" => "The job is unknown.",
                    _ => "The coordinator rejected the request.",
                };
                Err(io::Error::new(io::ErrorKind::InvalidInput, message))
            }
            _ => Err(io::Error::new(
                io::ErrorKind::InvalidData,
                "Worker reply correlation failed.",
            )),
        }
    }

    fn disconnect(&mut self) -> io::Result<ExitStatus> {
        drop(self.wire.take());
        drop(self.child.stdin.take());
        close_child(&mut self.child)
    }
}

impl Drop for Client {
    fn drop(&mut self) {
        let _ = self.disconnect();
    }
}

pub struct Queue {
    python: Option<PathBuf>,
    root: PathBuf,
    state: Mutex<Connection>,
}

#[derive(Default)]
struct Connection {
    peer: Option<Client>,
    closed: bool,
}

impl Queue {
    pub fn new(python: Option<PathBuf>, root: PathBuf) -> Self {
        Self {
            python,
            root,
            state: Mutex::new(Connection::default()),
        }
    }

    fn call(&self, command: &Command) -> Result<Snapshot, String> {
        let python = self
            .python
            .as_deref()
            .ok_or("Set QUANTA_LAB_PYTHON and relaunch.")?;
        let mut state = self.state.lock().map_err(|_| "Worker queue unavailable.")?;
        if state.closed {
            return Err("Worker queue is closed.".into());
        }
        if state.peer.is_none() {
            if let Some(parent) = self.root.parent() {
                std::fs::create_dir_all(parent)
                    .map_err(|error| format!("Worker data directory is unavailable. {error}"))?;
            }
            state.peer = Some(
                Client::launch(python, &self.root)
                    .map_err(|error| format!("Could not start the worker coordinator. {error}"))?,
            );
        }
        let peer = state.peer.as_mut().expect("coordinator was started");
        let result = peer.call(command);
        match result {
            Ok(snapshot) => Ok(snapshot),
            Err(error) if error.kind() == io::ErrorKind::InvalidInput => Err(error.to_string()),
            Err(error) => {
                state.peer.take();
                Err(format!("Worker coordinator connection lost. {error}"))
            }
        }
    }

    pub fn close(&self) {
        if let Ok(mut state) = self.state.lock() {
            state.closed = true;
            state.peer.take();
        }
    }
}

#[tauri::command]
pub async fn worker_queue(
    state: State<'_, Arc<Queue>>,
    command: Command,
) -> Result<Snapshot, String> {
    let queue = Arc::clone(state.inner());
    tauri::async_runtime::spawn_blocking(move || queue.call(&command))
        .await
        .map_err(|error| error.to_string())?
}
