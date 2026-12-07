//! Owns the production research coordinator and publishes its lifecycle.

use serde::Serialize;
use std::{
    io::{self, Read},
    os::fd::AsRawFd,
    path::{Path, PathBuf},
    process::{Child, Command, Stdio},
    sync::{
        Arc, Mutex,
        mpsc::{self, RecvTimeoutError, SyncSender, TrySendError},
    },
    thread::{self, JoinHandle},
    time::{Duration, Instant},
};

const SOURCE: &str = include_str!("../../../../research/src/quanta_research/coordinator.py");
const TICK: Duration = Duration::from_millis(30);
const STARTUP: Duration = Duration::from_secs(2);
const SHUTDOWN: Duration = Duration::from_millis(350);

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
pub enum Phase {
    Starting,
    Ready,
    Unconfigured,
    Unavailable,
    Incompatible,
    StartupFailed,
    TimedOut,
    Crashed,
}

#[derive(Clone, Copy, Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Snapshot {
    pub phase: Phase,
    pub generation: u32,
    pub pid: Option<u32>,
}

pub struct Runtime {
    snapshot: Arc<Mutex<Snapshot>>,
    requests: Option<SyncSender<()>>,
    supervisor: Option<JoinHandle<()>>,
}

impl Runtime {
    pub fn start(python: Option<PathBuf>) -> io::Result<Self> {
        let snapshot = Arc::new(Mutex::new(Snapshot {
            phase: Phase::Starting,
            generation: 0,
            pid: None,
        }));
        let (send, receive) = mpsc::sync_channel(1);
        let status = Arc::clone(&snapshot);
        let supervisor = thread::Builder::new()
            .name("quanta-python".into())
            .spawn(move || {
                let mut generation = 1;
                let publish = |phase, generation, pid| {
                    *status.lock().unwrap_or_else(|error| error.into_inner()) = Snapshot {
                        phase,
                        generation,
                        pid,
                    };
                };
                let launch = |generation| {
                    publish(Phase::Starting, generation, None);
                    match Coordinator::spawn(python.as_deref()) {
                        Ok(child) => Some(child),
                        Err(phase) => {
                            publish(phase, generation, None);
                            None
                        }
                    }
                };
                let mut process = launch(generation);
                loop {
                    match receive.recv_timeout(TICK) {
                        Ok(()) => {
                            drop(process.take());
                            generation += 1;
                            process = launch(generation);
                        }
                        Err(RecvTimeoutError::Disconnected) => break,
                        Err(RecvTimeoutError::Timeout) => {
                            if let Some(child) = process.as_mut()
                                && let Some(phase) = child.check()
                            {
                                let pid = (phase == Phase::Ready).then_some(child.process.id());
                                if pid.is_none() {
                                    drop(process.take());
                                }
                                publish(phase, generation, pid);
                            }
                        }
                    }
                }
            })?;
        Ok(Self {
            snapshot,
            requests: Some(send),
            supervisor: Some(supervisor),
        })
    }

    pub fn snapshot(&self) -> Snapshot {
        *self
            .snapshot
            .lock()
            .unwrap_or_else(|error| error.into_inner())
    }

    pub fn restart(&self) -> Result<(), &'static str> {
        let sender = self
            .requests
            .as_ref()
            .ok_or("The Python supervisor has stopped.")?;
        match sender.try_send(()) {
            Ok(()) | Err(TrySendError::Full(())) => Ok(()),
            Err(TrySendError::Disconnected(())) => Err("The Python supervisor has stopped."),
        }
    }
}

impl Drop for Runtime {
    fn drop(&mut self) {
        drop(self.requests.take());
        if let Some(supervisor) = self.supervisor.take() {
            let _ = supervisor.join();
        }
    }
}

struct Coordinator {
    process: Child,
    started: Instant,
    ready: bool,
}

impl Coordinator {
    fn spawn(path: Option<&Path>) -> Result<Self, Phase> {
        let path = path.ok_or(Phase::Unconfigured)?;
        if !path.is_absolute() {
            return Err(Phase::Unavailable);
        }
        let process = Command::new(path)
            .args(["-I", "-B", "-u", "-c", SOURCE])
            .env_clear()
            .current_dir("/")
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::null())
            .spawn()
            .map_err(|_| Phase::Unavailable)?;
        let child = Self {
            process,
            started: Instant::now(),
            ready: false,
        };
        let fd = child
            .process
            .stdout
            .as_ref()
            .expect("piped stdout")
            .as_raw_fd();
        nonblocking(fd).map_err(|_| Phase::StartupFailed)?;
        Ok(child)
    }

    fn check(&mut self) -> Option<Phase> {
        match self.process.try_wait() {
            Ok(None) => {}
            Ok(Some(_)) if self.ready => return Some(Phase::Crashed),
            Ok(Some(status)) if status.code() == Some(42) => return Some(Phase::Incompatible),
            _ => return Some(Phase::StartupFailed),
        }
        if self.ready {
            return None;
        }
        let mut marker = [0];
        match self.process.stdout.as_mut()?.read(&mut marker) {
            Ok(1) if marker == *b"Q" => {
                self.ready = true;
                return Some(Phase::Ready);
            }
            Ok(1) => return Some(Phase::StartupFailed),
            Ok(_) => {}
            Err(error)
                if matches!(
                    error.kind(),
                    io::ErrorKind::WouldBlock | io::ErrorKind::Interrupted
                ) => {}
            Err(_) => return Some(Phase::StartupFailed),
        }
        (self.started.elapsed() >= STARTUP).then_some(Phase::TimedOut)
    }
}

impl Drop for Coordinator {
    fn drop(&mut self) {
        drop(self.process.stdin.take());
        let deadline = Instant::now() + SHUTDOWN;
        loop {
            match self.process.try_wait() {
                Ok(Some(_)) => return,
                Ok(None) if Instant::now() < deadline => thread::sleep(Duration::from_millis(10)),
                _ => break,
            }
        }
        let _ = self.process.kill();
        let _ = self.process.wait();
    }
}

fn nonblocking(fd: std::os::fd::RawFd) -> io::Result<()> {
    // The caller owns the descriptor for both calls.
    let flags = unsafe { libc::fcntl(fd, libc::F_GETFL) };
    if flags < 0 || unsafe { libc::fcntl(fd, libc::F_SETFL, flags | libc::O_NONBLOCK) } < 0 {
        return Err(io::Error::last_os_error());
    }
    Ok(())
}
