mod scenario;
pub(crate) mod wire;

#[cfg(test)]
mod tests;

pub use scenario::Report;

use crate::runtime::{close_child, python_command};
use scenario::compare;
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::{
    fmt::Write as _,
    fs::{OpenOptions, Permissions},
    io::{self, Read},
    os::{
        fd::AsRawFd,
        unix::{
            fs::{MetadataExt, OpenOptionsExt, PermissionsExt},
            net::{UnixListener, UnixStream},
        },
    },
    path::{Path, PathBuf},
    process::{Child, ExitStatus, Stdio},
    sync::{
        atomic::{AtomicBool, Ordering},
        Arc, Condvar, Mutex,
    },
    time::{Duration, Instant},
};
use tauri::State;
use tempfile::TempDir;
use wire::{invalid_data, wait_fd, Wire};

const PROBE: &str = include_str!("../../python/ipc_probe.py");
const WIRE_SOURCE: &str = include_str!("../../python/ipc_wire.py");
const PYTHON_ENTRY: &str = r#"
import sys
import types
wire = types.ModuleType("ipc_wire")
exec(sys.argv.pop(1), wire.__dict__)
sys.modules[wire.__name__] = wire
exec(sys.argv.pop(1), {"__name__": "__main__"})
"#;

pub(crate) fn python_ipc_command(python: &Path, source: &str) -> std::process::Command {
    let mut command = python_command(python, PYTHON_ENTRY);
    command.args([WIRE_SOURCE, source]);
    command
}
pub(crate) const VERSION: u16 = 1;
const TIMEOUT: Duration = Duration::from_secs(2);
const SESSION_TIMEOUT: Duration = Duration::from_secs(6);
const ARTIFACT_SIZE: u64 = 8 * 1024 * 1024;

#[derive(Clone, Copy)]
enum Transport {
    Streams,
    Socket,
}

#[derive(Serialize)]
#[serde(tag = "op", rename_all = "snake_case")]
enum Command {
    Hello { versions: Vec<u16> },
    Echo { value: u32 },
    Start { steps: u8 },
    Step { job: u32 },
    Cancel { job: u32 },
    Stream { pages: u8 },
    Artifact,
}

#[derive(Serialize)]
pub(crate) struct Request<T> {
    pub kind: &'static str,
    pub version: u16,
    pub id: u32,
    pub command: T,
}

#[derive(Debug, Deserialize, PartialEq)]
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
        code: ErrorCode,
        message: String,
    },
    Event {
        version: u16,
        id: u32,
        event: Event,
    },
}

#[derive(Debug, Deserialize, PartialEq)]
#[serde(tag = "op", rename_all = "snake_case", deny_unknown_fields)]
enum Reply {
    Hello {
        version: u16,
        capabilities: Vec<Capability>,
    },
    Echo {
        value: u32,
    },
    Job {
        job: u32,
        status: JobStatus,
    },
    Stream {
        pages: u8,
    },
    Artifact {
        reference: Artifact,
    },
}

#[derive(Debug, Deserialize, PartialEq)]
#[serde(rename_all = "snake_case")]
enum Capability {
    Echo,
    Jobs,
    Stream,
    Artifact,
}

#[derive(Debug, Deserialize, PartialEq)]
#[serde(rename_all = "snake_case")]
enum JobStatus {
    Running,
    Cancelled,
    Complete,
}

#[derive(Debug, Deserialize, PartialEq)]
#[serde(rename_all = "snake_case")]
enum ErrorCode {
    UnsupportedVersion,
    HandshakeRequired,
    InvalidPayload,
    UnknownOperation,
    UnknownJob,
    Busy,
    ArtifactUnavailable,
}

#[derive(Debug, Deserialize, PartialEq)]
#[serde(tag = "type", rename_all = "snake_case", deny_unknown_fields)]
enum Event {
    Progress { job: u32, sequence: u8, total: u8 },
    Page { sequence: u8, values: Vec<u32> },
}

#[derive(Clone, Debug, Deserialize, PartialEq)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct Artifact {
    artifact_id: String,
    size: u64,
    sha256: String,
}

#[derive(Debug, PartialEq)]
enum Outcome {
    Reply(Reply),
    Error(ErrorCode),
}

struct Exchange {
    outcome: Outcome,
    events: Vec<Event>,
}

impl Exchange {
    fn check(self, outcome: Outcome, events: &[Event]) -> io::Result<()> {
        if self.outcome != outcome || self.events != events {
            return Err(invalid_data("Unexpected IPC contract response."));
        }
        Ok(())
    }
}

struct Peer {
    wire: Option<Wire>,
    child: Child,
    root: TempDir,
    last_id: u32,
    deadline: Instant,
}

impl Peer {
    fn launch(python: &Path, transport: Transport) -> io::Result<Self> {
        let root = tempfile::Builder::new()
            .prefix("quanta-ipc-")
            .permissions(Permissions::from_mode(0o700))
            .tempdir()?;
        let mut command = python_ipc_command(python, PROBE);
        command.arg(root.path()).stderr(Stdio::null());
        let listener = match transport {
            Transport::Streams => {
                command.stdin(Stdio::piped()).stdout(Stdio::piped());
                None
            }
            Transport::Socket => {
                let path = root.path().join("ipc.sock");
                let listener = UnixListener::bind(&path)?;
                listener.set_nonblocking(true)?;
                command.arg(path).stdin(Stdio::null()).stdout(Stdio::null());
                Some(listener)
            }
        };

        let mut peer = Self {
            wire: None,
            child: command.spawn()?,
            root,
            last_id: 0,
            deadline: Instant::now() + SESSION_TIMEOUT,
        };
        peer.wire = Some(if let Some(listener) = listener {
            let stream = connect_from_child(listener, peer.child.id(), Instant::now() + TIMEOUT)?;
            Wire::socket(stream)?
        } else {
            Wire::from_child(&mut peer.child)?
        });
        Ok(peer)
    }

    fn wire(&mut self) -> &mut Wire {
        self.wire
            .as_mut()
            .expect("peer returned only after connecting")
    }

    fn request(&mut self, command: Command) -> io::Result<Exchange> {
        self.send_request(VERSION, command)
    }

    fn send_request(&mut self, version: u16, command: impl Serialize) -> io::Result<Exchange> {
        self.last_id += 1;
        let id = self.last_id;
        let deadline = self.deadline.min(Instant::now() + TIMEOUT);
        self.wire().send(
            &Request {
                kind: "request",
                version,
                id,
                command,
            },
            deadline,
        )?;
        let mut events = Vec::new();
        loop {
            let frame = self
                .wire()
                .receive(deadline)?
                .ok_or(io::ErrorKind::UnexpectedEof)?;
            match frame {
                Incoming::Reply {
                    version: VERSION,
                    id: reply_id,
                    result,
                } if reply_id == id => {
                    return Ok(Exchange {
                        outcome: Outcome::Reply(result),
                        events,
                    });
                }
                Incoming::Error {
                    version: VERSION,
                    id: reply_id,
                    code,
                    message,
                } if reply_id == id && !message.is_empty() && message.len() <= 256 => {
                    return Ok(Exchange {
                        outcome: Outcome::Error(code),
                        events,
                    });
                }
                Incoming::Event {
                    version: VERSION,
                    id: reply_id,
                    event,
                } if reply_id == id && events.len() < 16 => {
                    events.push(event);
                }
                _ => {
                    return Err(invalid_data(
                        "Invalid IPC reply correlation or event count.",
                    ))
                }
            }
        }
    }

    fn disconnect(mut self) -> io::Result<ExitStatus> {
        drop(self.wire.take());
        close_child(&mut self.child)
    }
}

impl Drop for Peer {
    fn drop(&mut self) {
        drop(self.wire.take());
        drop(self.child.stdin.take());
        let _ = close_child(&mut self.child);
    }
}

fn connect_from_child(
    listener: UnixListener,
    child: u32,
    deadline: Instant,
) -> io::Result<UnixStream> {
    loop {
        wait_fd(listener.as_raw_fd(), libc::POLLIN, deadline)?;
        match listener.accept() {
            Ok((stream, _)) if is_child(&stream, child)? => return Ok(stream),
            Ok(_) => {}
            Err(error)
                if matches!(
                    error.kind(),
                    io::ErrorKind::WouldBlock | io::ErrorKind::Interrupted
                ) => {}
            Err(error) => return Err(error),
        }
    }
}

fn is_child(stream: &UnixStream, child: u32) -> io::Result<bool> {
    let mut credentials = libc::ucred {
        pid: 0,
        uid: 0,
        gid: 0,
    };
    let mut size = std::mem::size_of_val(&credentials) as libc::socklen_t;
    // The live socket and local credential buffer remain valid throughout getsockopt.
    let result = unsafe {
        libc::getsockopt(
            stream.as_raw_fd(),
            libc::SOL_SOCKET,
            libc::SO_PEERCRED,
            (&mut credentials as *mut libc::ucred).cast(),
            &mut size,
        )
    };
    if result < 0 {
        return Err(io::Error::last_os_error());
    }
    // geteuid has no arguments or memory requirements.
    Ok(size as usize == std::mem::size_of_val(&credentials)
        && credentials.pid as u32 == child
        && credentials.uid == unsafe { libc::geteuid() })
}

fn verify_artifact(root: &Path, reference: &Artifact) -> io::Result<()> {
    if reference.artifact_id != "fixture-v1" || !(1..=ARTIFACT_SIZE).contains(&reference.size) {
        return Err(invalid_data("Unexpected artifact identity or size."));
    }
    let file = OpenOptions::new()
        .read(true)
        .custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK)
        .open(root.join("fixture.bin"))?;
    let metadata = file.metadata()?;
    if !metadata.is_file() || metadata.nlink() != 1 || metadata.len() != reference.size {
        return Err(invalid_data(
            "Artifact must be a single-link regular file of the declared size.",
        ));
    }
    let mut reader = file.take(reference.size + 1);
    let mut hash = Sha256::new();
    let mut buffer = [0; 32 * 1024];
    let mut size = 0;
    loop {
        let count = reader.read(&mut buffer)?;
        if count == 0 {
            break;
        }
        size += count as u64;
        hash.update(&buffer[..count]);
    }
    let mut digest = String::with_capacity(64);
    for byte in hash.finalize() {
        write!(digest, "{byte:02x}").expect("writing to a string cannot fail");
    }
    if size != reference.size || digest != reference.sha256 {
        return Err(invalid_data("Artifact length or checksum did not match."));
    }
    Ok(())
}

#[derive(Default)]
pub struct Comparison {
    running: Mutex<bool>,
    finished: Condvar,
    stopping: AtomicBool,
}

impl Comparison {
    pub fn close(&self) {
        let running = self
            .running
            .lock()
            .unwrap_or_else(|error| error.into_inner());
        self.stopping.store(true, Ordering::Release);
        drop(self.finished.wait_while(running, |active| *active));
    }

    fn start(self: &Arc<Self>) -> Result<Run, &'static str> {
        let mut running = self
            .running
            .lock()
            .map_err(|_| "IPC comparison unavailable.")?;
        if *running || self.stopping.load(Ordering::Acquire) {
            return Err("IPC comparison is busy or closing.");
        }
        *running = true;
        Ok(Run(Arc::clone(self)))
    }
}

struct Run(Arc<Comparison>);

impl Drop for Run {
    fn drop(&mut self) {
        *self
            .0
            .running
            .lock()
            .unwrap_or_else(|error| error.into_inner()) = false;
        self.0.finished.notify_all();
    }
}

#[tauri::command]
pub async fn compare_python_ipc(state: State<'_, Arc<Comparison>>) -> Result<Report, String> {
    let python = std::env::var_os("QUANTA_LAB_PYTHON")
        .map(PathBuf::from)
        .ok_or("Set QUANTA_LAB_PYTHON before launching Quanta Lab.")?;
    let run = state.start()?;
    tauri::async_runtime::spawn_blocking(move || {
        compare(&python, false, &run.0.stopping).map_err(|error| error.to_string())
    })
    .await
    .map_err(|error| error.to_string())?
}
