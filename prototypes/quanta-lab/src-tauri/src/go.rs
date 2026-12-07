mod provider;
#[cfg(test)]
mod tests;

use provider::{Model, Provider, StreamEvent};
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use std::{
    fs::{DirBuilder, File, OpenOptions},
    io::{Read, Write},
    os::unix::{
        fs::{DirBuilderExt, MetadataExt, OpenOptionsExt},
        io::AsRawFd,
    },
    path::{Path, PathBuf},
    sync::{Arc, Mutex, MutexGuard},
    time::{Duration, Instant},
};
use tauri::{ipc::Channel, State};
use tokio::sync::oneshot;
use uuid::Uuid;

const MAX_PROMPT: usize = 2048;
const MAX_ANSWER: usize = 8192;
const MAX_TURNS: usize = 16;
const MAX_TRANSCRIPT: u64 = 1024 * 1024;
const DEMO: &str = "Quanta demo catalog (synthetic): BTC/USDT, 10 completed one-minute candles; the demo has no orders or live positions.";

#[derive(Clone, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Options {
    model: String,
    effort: Option<String>,
    demo: bool,
    structured: bool,
}

#[derive(Clone, Copy, Deserialize, Serialize, PartialEq, Debug)]
#[serde(rename_all = "snake_case")]
enum Delivery {
    Streaming,
    Complete,
    Failed,
    Cancelled,
    Interrupted,
}

#[derive(Clone, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Turn {
    id: u32,
    prompt: String,
    options: Options,
    answer: String,
    delivery: Delivery,
    reasoning_seen: bool,
    error: Option<String>,
}

#[derive(Deserialize)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
pub enum ChatRequest {
    Send { prompt: String, options: Options },
    Retry,
}

#[derive(Serialize)]
pub struct Snapshot {
    mock: bool,
    configured: bool,
    turns: Vec<Turn>,
    demo: &'static str,
    storage_error: Option<String>,
}

struct Active {
    id: u32,
    cancel: Option<oneshot::Sender<()>>,
}

struct Session {
    turns: Vec<Turn>,
    models: Vec<Model>,
    active: Option<Active>,
    storage_error: Option<String>,
}

#[derive(Deserialize)]
#[serde(untagged)]
enum SavedTranscript {
    Routed { routing_id: Uuid, turns: Vec<Turn> },
    Legacy(Vec<Turn>),
}

#[derive(Serialize)]
struct TranscriptView<'a> {
    routing_id: Uuid,
    turns: &'a [Turn],
}

pub struct GoRuntime {
    provider: Provider,
    routing_id: Uuid,
    path: PathBuf,
    session: Mutex<Session>,
    _transcript_lock: Option<File>,
}

fn private_directory(root: &Path, create: bool) -> Result<(), String> {
    if create {
        match DirBuilder::new().recursive(true).mode(0o700).create(root) {
            Ok(()) => (),
            Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => (),
            Err(_) => return Err("Cannot create the private Go transcript directory.".into()),
        }
    }
    let info = root
        .symlink_metadata()
        .map_err(|_| "Cannot read the Go transcript directory.")?;
    if !info.is_dir() || info.uid() != unsafe { libc::geteuid() } || info.mode() & 0o077 != 0 {
        return Err("Go transcript directory must be owner-only.".into());
    }
    Ok(())
}

fn lock_transcript(path: &Path) -> Result<File, String> {
    let root = path.parent().ok_or("Invalid Go transcript location.")?;
    private_directory(root, true)?;
    let file = OpenOptions::new()
        .read(true)
        .write(true)
        .create(true)
        .truncate(false)
        .mode(0o600)
        .custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK)
        .open(path.with_extension("lock"))
        .map_err(|_| "Cannot open the Go transcript lock.")?;
    let info = file
        .metadata()
        .map_err(|_| "Cannot inspect the Go transcript lock.")?;
    if !info.is_file()
        || info.uid() != unsafe { libc::geteuid() }
        || info.mode() & 0o077 != 0
        || info.nlink() != 1
    {
        return Err("Go transcript lock must be an owner-only regular file.".into());
    }
    if unsafe { libc::flock(file.as_raw_fd(), libc::LOCK_EX | libc::LOCK_NB) } != 0 {
        return Err("This Go transcript is already open in another Quanta Lab process.".into());
    }
    Ok(file)
}

fn read_transcript(path: &Path) -> Result<(Uuid, Vec<Turn>), String> {
    let root = path.parent().ok_or("Invalid Go transcript location.")?;
    match root.symlink_metadata() {
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => {
            return Ok((Uuid::new_v4(), vec![]))
        }
        _ => private_directory(root, false)?,
    }
    let file = match OpenOptions::new()
        .read(true)
        .custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK)
        .open(path)
    {
        Ok(file) => file,
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => {
            return Ok((Uuid::new_v4(), vec![]))
        }
        Err(_) => return Err("Cannot open the Go transcript.".into()),
    };
    let info = file
        .metadata()
        .map_err(|_| "Cannot inspect the Go transcript.")?;
    if !info.is_file()
        || info.uid() != unsafe { libc::geteuid() }
        || info.mode() & 0o077 != 0
        || info.nlink() != 1
        || info.len() > MAX_TRANSCRIPT
    {
        return Err(
            "Go transcript must be an owner-only regular file within the size limit.".into(),
        );
    }
    let mut content = Vec::new();
    file.take(MAX_TRANSCRIPT + 1)
        .read_to_end(&mut content)
        .map_err(|_| "Cannot read the Go transcript.")?;
    let saved = serde_json::from_slice(&content).map_err(|_| "Go transcript is invalid.")?;
    let (routing_id, mut turns) = match saved {
        SavedTranscript::Routed { routing_id, turns } => (routing_id, turns),
        SavedTranscript::Legacy(turns) => (Uuid::new_v4(), turns),
    };
    if routing_id.get_version_num() != 4
        || content.len() as u64 > MAX_TRANSCRIPT
        || turns.len() > MAX_TURNS
        || turns.iter().enumerate().any(|(i, turn)| {
            turn.id != i as u32 + 1
                || turn.answer.len() > MAX_ANSWER
                || turn.prompt.trim().is_empty()
                || turn.prompt.len() > MAX_PROMPT
                || turn.options.model.len() > 128
        })
    {
        return Err("Go transcript is invalid.".into());
    }
    for turn in &mut turns {
        if turn.delivery == Delivery::Streaming {
            turn.delivery = Delivery::Interrupted;
            turn.error = Some("The app closed before Go finished. Retry the same turn.".into());
        }
    }
    Ok((routing_id, turns))
}

fn persist(path: &Path, routing_id: Uuid, turns: &[Turn]) -> Result<(), String> {
    let root = path.parent().ok_or("Invalid Go transcript location.")?;
    private_directory(root, true)?;
    let save = || {
        let mut temporary = tempfile::NamedTempFile::new_in(root)?;
        serde_json::to_writer(
            temporary.as_file_mut(),
            &TranscriptView { routing_id, turns },
        )?;
        temporary.as_file_mut().flush()?;
        temporary.as_file().sync_all()?;
        temporary.persist(path)?;
        File::open(root)?.sync_all()
    };
    save().map_err(|_| "Cannot save the private Go transcript.".into())
}

fn messages(prior: &[Turn], prompt: &str, options: &Options) -> Vec<Value> {
    let mut messages = Vec::new();
    if options.demo {
        messages.push(provider::demo_message());
    }
    for message in prior.iter().filter(|m| m.delivery == Delivery::Complete) {
        messages.push(json!({"role":"user","content":message.prompt}));
        messages.push(json!({"role":"assistant","content":message.answer}));
    }
    messages.push(json!({"role":"user","content":prompt}));
    messages
}

impl GoRuntime {
    pub fn new(data_root: PathBuf, key_file: PathBuf, mock_port: Option<u16>) -> Self {
        let provider = Provider::new(key_file, mock_port);
        let path = data_root.join("go-lab").join(if provider.mock {
            "mock.json"
        } else {
            "conversation.json"
        });
        let (transcript_lock, routing_id, turns, storage_error) = match lock_transcript(&path) {
            Ok(lock) => match read_transcript(&path) {
                Ok((routing_id, turns)) => (Some(lock), routing_id, turns, None),
                Err(error) => (Some(lock), Uuid::new_v4(), vec![], Some(error)),
            },
            Err(error) => (None, Uuid::new_v4(), vec![], Some(error)),
        };
        Self {
            provider,
            routing_id,
            path,
            _transcript_lock: transcript_lock,
            session: Mutex::new(Session {
                turns,
                models: vec![],
                active: None,
                storage_error,
            }),
        }
    }

    fn lock(&self) -> Result<MutexGuard<'_, Session>, String> {
        self.session
            .lock()
            .map_err(|_| "Go conversation is unavailable.".into())
    }

    fn start(
        &self,
        request: ChatRequest,
    ) -> Result<(Turn, Vec<Value>, oneshot::Receiver<()>), String> {
        let mut session = self.lock()?;
        if session.active.is_some() {
            return Err("A Go turn is already streaming.".into());
        }
        if let Some(error) = &session.storage_error {
            return Err(error.clone());
        }
        if !self.provider.configured() {
            return Err(
                "Configure a readable owner-only Quanta OpenCode Go key file before sending."
                    .into(),
            );
        }
        let (prompt, options, index) = match request {
            ChatRequest::Send { prompt, options } => {
                if session.turns.len() == MAX_TURNS {
                    return Err("This prototype conversation has reached its 16-turn limit.".into());
                }
                (prompt, options, session.turns.len())
            }
            ChatRequest::Retry => {
                let prior = session
                    .turns
                    .last()
                    .filter(|turn| {
                        matches!(
                            turn.delivery,
                            Delivery::Failed | Delivery::Cancelled | Delivery::Interrupted
                        )
                    })
                    .ok_or("Only the most recent unsuccessful turn can be retried.")?;
                (
                    prior.prompt.clone(),
                    prior.options.clone(),
                    session.turns.len() - 1,
                )
            }
        };
        if prompt.trim().is_empty() || prompt.len() > MAX_PROMPT {
            return Err("Enter a prompt of 1–2048 bytes.".into());
        }
        let model = session
            .models
            .iter()
            .find(|model| model.id == options.model)
            .ok_or("Discover compatible Go models and select one first.")?;
        if options
            .effort
            .as_ref()
            .is_some_and(|effort| !model.effort.contains(effort))
            || options.structured && (!model.structured || !options.demo)
        {
            return Err("The selected Go model or context does not support these options.".into());
        }
        let request_messages = messages(&session.turns[..index], &prompt, &options);
        let turn = Turn {
            id: index as u32 + 1,
            prompt,
            options,
            answer: String::new(),
            delivery: Delivery::Streaming,
            reasoning_seen: false,
            error: None,
        };
        let mut turns = session.turns.clone();
        turns.truncate(index);
        turns.push(turn.clone());
        persist(&self.path, self.routing_id, &turns)?;
        let (cancel, receiver) = oneshot::channel();
        session.turns = turns;
        session.active = Some(Active {
            id: turn.id,
            cancel: Some(cancel),
        });
        Ok((turn, request_messages, receiver))
    }

    fn update(&self, turn: &Turn, save: bool) -> Result<(), String> {
        let mut session = self.lock()?;
        if session.active.as_ref().map(|active| active.id) != Some(turn.id) {
            return Err("The Go turn is no longer active.".into());
        }
        *session.turns.last_mut().ok_or("Go turn is missing.")? = turn.clone();
        if turn.delivery != Delivery::Streaming {
            session.active = None;
        }
        if save {
            if let Err(error) = persist(&self.path, self.routing_id, &session.turns) {
                session.storage_error = Some(error.clone());
                return Err(error);
            }
        }
        Ok(())
    }

    fn cancel(&self, id: Option<u32>) -> Result<(), String> {
        let mut session = self.lock()?;
        if let Some(active) = session
            .active
            .as_mut()
            .filter(|active| id.is_none_or(|n| n == active.id))
        {
            if let Some(sender) = active.cancel.take() {
                let _ = sender.send(());
            }
        }
        Ok(())
    }

    pub fn close(&self) {
        let _ = self.cancel(None);
    }
}

#[tauri::command]
pub fn go_snapshot(state: State<'_, Arc<GoRuntime>>) -> Result<Snapshot, String> {
    let session = state.lock()?;
    Ok(Snapshot {
        mock: state.provider.mock,
        configured: state.provider.configured(),
        turns: session.turns.clone(),
        demo: DEMO,
        storage_error: session.storage_error.clone(),
    })
}

#[tauri::command]
pub async fn go_discover(state: State<'_, Arc<GoRuntime>>) -> Result<Vec<Model>, String> {
    let models = state.provider.models().await?;
    state.lock()?.models = models.clone();
    Ok(models)
}

#[tauri::command]
pub fn go_cancel(state: State<'_, Arc<GoRuntime>>, id: u32) -> Result<(), String> {
    state.cancel(Some(id))
}

#[tauri::command]
pub async fn go_chat(
    state: State<'_, Arc<GoRuntime>>,
    request: ChatRequest,
    progress: Channel<Turn>,
) -> Result<Turn, String> {
    state
        .chat(request, |turn| {
            progress
                .send(turn)
                .map_err(|_| "Go conversation view closed.".into())
        })
        .await
}

impl GoRuntime {
    async fn chat(
        &self,
        request: ChatRequest,
        mut notify: impl FnMut(Turn) -> Result<(), String>,
    ) -> Result<Turn, String> {
        let (mut turn, messages, mut cancel) = self.start(request)?;
        let options = turn.options.clone();
        let mut last = None;
        let outcome = if notify(turn.clone()).is_err() {
            None
        } else {
            tokio::select! {
                biased;
                _ = &mut cancel => None,
                result = self.provider.stream(self.routing_id, &options, messages, |event| {
                    match event {
                        StreamEvent::Text(text) => {
                            if turn.answer.len() + text.len() > MAX_ANSWER {
                                return Err("Go answer exceeded its size limit.".into());
                            }
                            turn.answer.push_str(&text);
                        }
                        StreamEvent::Reasoning => turn.reasoning_seen = true,
                        StreamEvent::Done => return Ok(()),
                    }
                    if last.is_none_or(|tick: Instant| tick.elapsed() >= Duration::from_millis(200)) {
                        self.update(&turn, true)?;
                        notify(turn.clone()).map_err(|_| "Go conversation view closed.")?;
                        last = Some(Instant::now());
                    }
                    Ok(())
                }) => Some(result.and_then(|()| {
                    if options.structured {
                        provider::summary(&turn.answer).map(|_| ())
                    } else if turn.answer.trim().is_empty() {
                        Err("Go returned an empty response.".into())
                    } else {
                        Ok(())
                    }
                })),
            }
        };
        match outcome {
            Some(Ok(())) => turn.delivery = Delivery::Complete,
            Some(Err(error)) => {
                turn.delivery = Delivery::Failed;
                turn.error = Some(error);
            }
            None => turn.delivery = Delivery::Cancelled,
        }
        self.update(&turn, true)?;
        Ok(turn)
    }
}
