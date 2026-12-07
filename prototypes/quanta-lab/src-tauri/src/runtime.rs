use serde::Serialize;
use std::{
    io::{self, Read},
    os::{
        fd::{AsRawFd, RawFd},
        unix::process::ExitStatusExt,
    },
    path::{Path, PathBuf},
    process::{Child, Command, ExitStatus, Stdio},
    sync::{
        atomic::{AtomicBool, Ordering},
        mpsc::{self, RecvTimeoutError, SyncSender, TrySendError},
        Arc, Mutex,
    },
    thread::{self, JoinHandle},
    time::{Duration, Instant},
};
use tauri::State;

#[cfg(test)]
mod tests;

const PROBE: &str = include_str!("../../python/lifecycle_probe.py");
const READY: &[u8] = b"QUANTA_PYTHON_READY\n";
const POLL_INTERVAL: Duration = Duration::from_millis(40);
const STARTUP_TIMEOUT: Duration = Duration::from_secs(2);
const SHUTDOWN_GRACE: Duration = Duration::from_millis(350);

pub type RuntimeState = Mutex<Option<RuntimeSupervisor>>;

#[derive(Clone, Copy, Debug, PartialEq, Serialize)]
#[serde(rename_all = "camelCase")]
enum Phase {
    Starting,
    Ready,
    Unconfigured,
    InvalidPath,
    MissingRuntime,
    RuntimeUnavailable,
    MissingDependency,
    IncompatibleRuntime,
    IncompatibleDependency,
    StartupFailed,
    StartupTimedOut,
    Crashed,
}

#[derive(Clone, Copy, Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Snapshot {
    generation: u32,
    phase: Phase,
    pid: Option<u32>,
    startup_ms: Option<u64>,
    exit_code: Option<i32>,
    signal: Option<i32>,
}

impl Snapshot {
    fn new(generation: u32, phase: Phase) -> Self {
        Self {
            generation,
            phase,
            pid: None,
            startup_ms: None,
            exit_code: None,
            signal: None,
        }
    }
}

pub struct RuntimeSupervisor {
    snapshot: Arc<Mutex<Snapshot>>,
    stopping: Arc<AtomicBool>,
    restart: Option<SyncSender<()>>,
    worker: Option<JoinHandle<()>>,
}

impl RuntimeSupervisor {
    pub fn spawn(python: Option<PathBuf>) -> io::Result<Self> {
        let snapshot = Arc::new(Mutex::new(Snapshot::new(0, Phase::Starting)));
        let stopping = Arc::new(AtomicBool::new(false));
        let (restart, requests) = mpsc::sync_channel(1);
        let worker_snapshot = Arc::clone(&snapshot);
        let worker_stopping = Arc::clone(&stopping);
        let worker = thread::Builder::new()
            .name("quanta-python-supervisor".into())
            .spawn(move || {
                let publish = |value| {
                    *worker_snapshot
                        .lock()
                        .unwrap_or_else(|error| error.into_inner()) = value;
                };
                let mut generation = 1;
                let mut process = launch(python.as_deref(), generation, &publish);
                while !worker_stopping.load(Ordering::Acquire) {
                    match requests.recv_timeout(POLL_INTERVAL) {
                        Ok(()) => {
                            drop(process.take());
                            if worker_stopping.load(Ordering::Acquire) {
                                break;
                            }
                            generation += 1;
                            process = launch(python.as_deref(), generation, &publish);
                        }
                        Err(RecvTimeoutError::Disconnected) => break,
                        Err(RecvTimeoutError::Timeout) => {
                            if let Some(update) =
                                process.as_mut().and_then(|child| child.poll(generation))
                            {
                                if update.phase != Phase::Ready {
                                    drop(process.take());
                                }
                                publish(update);
                            }
                        }
                    }
                }
            })?;
        Ok(Self {
            snapshot,
            stopping,
            restart: Some(restart),
            worker: Some(worker),
        })
    }

    fn snapshot(&self) -> Snapshot {
        *self
            .snapshot
            .lock()
            .unwrap_or_else(|error| error.into_inner())
    }

    fn restart(&self) -> Result<(), &'static str> {
        let sender = self
            .restart
            .as_ref()
            .ok_or("Python supervisor is closed.")?;
        match sender.try_send(()) {
            Ok(()) | Err(TrySendError::Full(())) => Ok(()),
            Err(TrySendError::Disconnected(())) => Err("Python supervisor is closed."),
        }
    }
}

impl Drop for RuntimeSupervisor {
    fn drop(&mut self) {
        self.stopping.store(true, Ordering::Release);
        drop(self.restart.take());
        if let Some(worker) = self.worker.take() {
            let _ = worker.join();
        }
    }
}

fn launch(path: Option<&Path>, generation: u32, publish: &impl Fn(Snapshot)) -> Option<Process> {
    let result = match path {
        None => Err(Phase::Unconfigured),
        Some(path) if !path.is_absolute() => Err(Phase::InvalidPath),
        Some(path) => Process::spawn(path),
    };
    match result {
        Ok(process) => {
            publish(Snapshot {
                pid: Some(process.child.id()),
                ..Snapshot::new(generation, Phase::Starting)
            });
            Some(process)
        }
        Err(phase) => {
            publish(Snapshot::new(generation, phase));
            None
        }
    }
}

struct Process {
    child: Child,
    started: Instant,
    received: usize,
}

impl Process {
    fn spawn(python: &Path) -> Result<Self, Phase> {
        let started = Instant::now();
        let child = python_command(python, PROBE)
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::null())
            .spawn()
            .map_err(|error| match error.kind() {
                io::ErrorKind::NotFound => Phase::MissingRuntime,
                _ => Phase::RuntimeUnavailable,
            })?;
        let process = Self {
            child,
            started,
            received: 0,
        };
        let stdout = process
            .child
            .stdout
            .as_ref()
            .ok_or(Phase::RuntimeUnavailable)?;
        nonblocking(stdout.as_raw_fd()).map_err(|_| Phase::RuntimeUnavailable)?;
        Ok(process)
    }

    fn poll(&mut self, generation: u32) -> Option<Snapshot> {
        let ready = self.received == READY.len();
        match self.child.try_wait() {
            Ok(Some(exit)) => return Some(exit_snapshot(generation, exit, ready)),
            Err(_) => {
                let phase = if ready {
                    Phase::Crashed
                } else {
                    Phase::StartupFailed
                };
                return Some(Snapshot::new(generation, phase));
            }
            Ok(None) => {}
        }

        let stdout = self.child.stdout.as_mut()?;
        let mut buffer = [0; READY.len() + 1];
        match stdout.read(&mut buffer) {
            Ok(bytes) => {
                if !READY[self.received..].starts_with(&buffer[..bytes]) {
                    return Some(Snapshot::new(generation, Phase::StartupFailed));
                }
                self.received += bytes;
                if self.received == READY.len() {
                    drop(self.child.stdout.take());
                    return Some(Snapshot {
                        pid: Some(self.child.id()),
                        startup_ms: Some(self.started.elapsed().as_millis() as u64),
                        ..Snapshot::new(generation, Phase::Ready)
                    });
                }
            }
            Err(error)
                if matches!(
                    error.kind(),
                    io::ErrorKind::WouldBlock | io::ErrorKind::Interrupted
                ) => {}
            Err(_) => return Some(Snapshot::new(generation, Phase::StartupFailed)),
        }

        (self.started.elapsed() >= STARTUP_TIMEOUT)
            .then(|| Snapshot::new(generation, Phase::StartupTimedOut))
    }
}

impl Drop for Process {
    fn drop(&mut self) {
        drop(self.child.stdin.take());
        let _ = close_child(&mut self.child);
    }
}

pub(crate) fn python_command(python: &Path, source: &str) -> Command {
    let mut command = Command::new(python);
    command
        .args(["-I", "-B", "-u", "-c", source])
        .env_clear()
        .current_dir("/");
    command
}

pub(crate) fn nonblocking(fd: RawFd) -> io::Result<()> {
    // Callers retain ownership of the live descriptor for both fcntl calls.
    let flags = unsafe { libc::fcntl(fd, libc::F_GETFL) };
    if flags < 0 || unsafe { libc::fcntl(fd, libc::F_SETFL, flags | libc::O_NONBLOCK) } < 0 {
        return Err(io::Error::last_os_error());
    }
    Ok(())
}

pub(crate) fn close_child(child: &mut Child) -> io::Result<ExitStatus> {
    let deadline = Instant::now() + SHUTDOWN_GRACE;
    loop {
        match child.try_wait() {
            Ok(Some(status)) => return Ok(status),
            Ok(None) if Instant::now() < deadline => thread::sleep(Duration::from_millis(10)),
            _ => break,
        }
    }
    let _ = child.kill();
    child.wait()
}

fn exit_snapshot(generation: u32, exit: ExitStatus, ready: bool) -> Snapshot {
    let phase = if ready {
        Phase::Crashed
    } else {
        match exit.code() {
            Some(41) => Phase::MissingDependency,
            Some(42) => Phase::IncompatibleRuntime,
            Some(43) => Phase::IncompatibleDependency,
            _ => Phase::StartupFailed,
        }
    };
    Snapshot {
        exit_code: exit.code(),
        signal: exit.signal(),
        ..Snapshot::new(generation, phase)
    }
}

#[tauri::command]
pub fn read_python_runtime(state: State<'_, RuntimeState>) -> Result<Snapshot, &'static str> {
    state
        .lock()
        .map_err(|_| "Python supervisor is unavailable.")?
        .as_ref()
        .map(RuntimeSupervisor::snapshot)
        .ok_or("Python supervisor is closed.")
}

#[tauri::command]
pub fn restart_python_runtime(state: State<'_, RuntimeState>) -> Result<(), &'static str> {
    state
        .lock()
        .map_err(|_| "Python supervisor is unavailable.")?
        .as_ref()
        .ok_or("Python supervisor is closed.")?
        .restart()
}
