//! Owns the production research coordinator and publishes its lifecycle.

use crate::ipc::{Command as Request, Message, PositiveInteger, session::Session};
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

const CONTRACT: &str = include_str!("../../../../research/src/quanta_research/ipc.py");
const BOOTSTRAP: &str = r#"
import sys
import types
module = types.ModuleType('quanta_research.ipc')
sys.modules[module.__name__] = module
exec(compile(sys.argv[1], '<quanta ipc>', 'exec'), module.__dict__)
exec(compile(sys.argv[2], '<quanta coordinator>', 'exec'))
"#;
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
    ProtocolFailed,
    Crashed,
}

#[derive(Clone, Copy, Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Snapshot {
    pub phase: Phase,
    pub generation: u32,
    pub pid: Option<u32>,
}

enum Instruction {
    Restart,
    Cancel(PositiveInteger, SyncSender<Result<Message, &'static str>>),
}

pub struct Runtime {
    snapshot: Arc<Mutex<Snapshot>>,
    requests: Option<SyncSender<Instruction>>,
    supervisor: Option<JoinHandle<()>>,
}

impl Runtime {
    pub fn start(python: Option<PathBuf>) -> io::Result<Self> {
        Self::observe(python, |_| {})
    }

    pub fn observe(
        python: Option<PathBuf>,
        on_change: impl Fn(Snapshot) + Send + 'static,
    ) -> io::Result<Self> {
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
                    let change = Snapshot { phase, generation, pid };
                    *status.lock().unwrap_or_else(|error| error.into_inner()) = change;
                    on_change(change);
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
                        Ok(Instruction::Restart) => {
                            drop(process.take());
                            generation += 1;
                            process = launch(generation);
                        }
                        Ok(Instruction::Cancel(job, reply)) => {
                        let result = match process.as_mut().and_then(|child| child.session.as_mut()) {
                            Some(session) => session.exchange(Request::Cancel { job }).map_err(|_| {
                                "The local bridge lost its session. Restart Python to try again."
                            }),
                            None => {
                                let _ = reply.send(Err("The local research runtime is not ready."));
                                continue;
                            }
                        };
                        if result.is_err() {
                            drop(process.take());
                            publish(Phase::ProtocolFailed, generation, None);
                        }
                        let _ = reply.send(result);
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

    pub fn cancel(&self, job: PositiveInteger) -> Result<Message, &'static str> {
        let requests = self
            .requests
            .as_ref()
            .ok_or("The Python supervisor has stopped.")?;
        let (send, receive) = mpsc::sync_channel(1);
        requests
            .try_send(Instruction::Cancel(job, send))
            .map_err(|_| "The Python supervisor is busy or has stopped.")?;
        receive
            .recv_timeout(Duration::from_secs(3))
            .map_err(|_| "The local bridge did not reply in time.")?
    }

    pub fn restart(&self) -> Result<(), &'static str> {
        let sender = self
            .requests
            .as_ref()
            .ok_or("The Python supervisor has stopped.")?;
        match sender.try_send(Instruction::Restart) {
            Ok(()) => Ok(()),
            Err(TrySendError::Full(_)) => Err("The Python supervisor is busy. Try again shortly."),
            Err(TrySendError::Disconnected(_)) => Err("The Python supervisor has stopped."),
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
    session: Option<Session>,
}

impl Coordinator {
    fn spawn(path: Option<&Path>) -> Result<Self, Phase> {
        let path = path.ok_or(Phase::Unconfigured)?;
        if !path.is_absolute() {
            return Err(Phase::Unavailable);
        }
        let process = Command::new(path)
            .args(["-I", "-B", "-u", "-c", BOOTSTRAP, CONTRACT, SOURCE])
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
            session: None,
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
            Ok(Some(_)) if self.session.is_some() => return Some(Phase::Crashed),
            Ok(Some(status)) if status.code() == Some(42) => return Some(Phase::Incompatible),
            _ => return Some(Phase::StartupFailed),
        }
        if self.session.is_some() {
            return None;
        }
        let mut marker = [0];
        match self.process.stdout.as_mut()?.read(&mut marker) {
            Ok(1) if marker == *b"Q" => {
                return Some(match Session::negotiate(&mut self.process) {
                    Ok(session) => {
                        self.session = Some(session);
                        Phase::Ready
                    }
                    Err(error) if error.kind() == io::ErrorKind::TimedOut => Phase::TimedOut,
                    Err(_) => Phase::ProtocolFailed,
                });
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
        drop(self.session.take());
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

pub(crate) fn nonblocking(fd: std::os::fd::RawFd) -> io::Result<()> {
    // The caller owns the descriptor for both calls.
    let flags = unsafe { libc::fcntl(fd, libc::F_GETFL) };
    if flags < 0 || unsafe { libc::fcntl(fd, libc::F_SETFL, flags | libc::O_NONBLOCK) } < 0 {
        return Err(io::Error::last_os_error());
    }
    Ok(())
}
