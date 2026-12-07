//! Optional OpenCode Go networking with explicit model discovery and one active stream.

mod provider;

pub use provider::Model;
use provider::Provider;
use serde::{Deserialize, Serialize};
use std::{num::NonZeroU16, path::PathBuf, sync::Mutex};
use tokio::sync::oneshot;
use uuid::Uuid;

const MAX_MESSAGES: usize = 33;
const MAX_MESSAGE: usize = 8192;
const MAX_INPUT: usize = 64 * 1024;

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum Role {
    System,
    User,
    Assistant,
}

#[derive(Clone, Debug, Deserialize, Serialize)]
pub struct Message {
    pub role: Role,
    pub content: String,
}

#[derive(Debug)]
pub enum ChatError {
    UnknownModel,
    InvalidInput,
    Busy,
    Cancelled,
    Provider(String),
}

impl ChatError {
    pub fn message(&self) -> &str {
        match self {
            Self::UnknownModel => "Load the Go models and choose an available model.",
            Self::InvalidInput => {
                "The conversation exceeds its request limits. Shorten the question or clear the context."
            }
            Self::Busy => "A Go request is already active. Stop it or wait for it to finish.",
            Self::Cancelled => "Stopped.",
            Self::Provider(message) => message,
        }
    }
}

pub enum StreamUpdate<'a> {
    Started,
    Text(&'a str),
}

#[derive(Default)]
struct Active(Option<oneshot::Sender<()>>);

pub struct Go {
    provider: Provider,
    models: Mutex<Vec<Model>>,
    active: Mutex<Option<Active>>,
}

impl Go {
    pub fn new(key_file: Option<PathBuf>, mock: Option<NonZeroU16>) -> Result<Self, String> {
        Ok(Self {
            provider: Provider::new(key_file, mock)?,
            models: Mutex::default(),
            active: Mutex::default(),
        })
    }

    pub fn configured(&self) -> bool {
        self.provider.configured()
    }

    pub async fn discover(&self) -> Result<Vec<Model>, String> {
        let models = self.provider.models().await?;
        *self
            .models
            .lock()
            .map_err(|_| "The Go model catalog is unavailable.")? = models.clone();
        Ok(models)
    }

    pub async fn chat(
        &self,
        model: &str,
        conversation: Uuid,
        messages: Vec<Message>,
        mut show: impl FnMut(StreamUpdate<'_>) -> bool,
    ) -> Result<String, ChatError> {
        self.check_input(model, &messages)?;
        let (send, stop) = oneshot::channel();
        {
            let mut active = self.active.lock().map_err(|_| ChatError::Busy)?;
            if active.is_some() {
                return Err(ChatError::Busy);
            }
            *active = Some(Active(Some(send)));
        }
        let _release = ActiveRequest(&self.active);
        if !show(StreamUpdate::Started) {
            return Err(ChatError::Cancelled);
        }
        let mut answer = String::new();
        let response = self.provider.stream(conversation, model, messages, |text| {
            if answer.len() + text.len() > MAX_MESSAGE {
                return Err(
                    "Go exceeded the answer size limit. Try a more focused question.".into(),
                );
            }
            if !show(StreamUpdate::Text(&text)) {
                return Err("The conversation view closed. Retry the last question.".into());
            }
            answer.push_str(&text);
            Ok(())
        });
        tokio::select! {
            biased;
            _ = stop => return Err(ChatError::Cancelled),
            result = response => result.map_err(ChatError::Provider)?,
        }
        if answer.trim().is_empty() {
            return Err(ChatError::Provider(
                "Go returned an empty answer. Retry the question.".into(),
            ));
        }
        Ok(answer)
    }

    pub fn stop(&self) {
        if let Ok(mut link) = self.active.lock()
            && let Some(active) = link.as_mut()
            && let Some(send) = active.0.take()
        {
            let _ = send.send(());
        }
    }

    pub fn has_model(&self, model: &str) -> bool {
        self.models
            .lock()
            .is_ok_and(|models| models.iter().any(|available| available.id == model))
    }

    fn check_input(&self, model: &str, messages: &[Message]) -> Result<(), ChatError> {
        if !self.has_model(model) {
            return Err(ChatError::UnknownModel);
        }
        if messages.is_empty()
            || messages.len() > MAX_MESSAGES
            || messages.iter().any(|message| {
                message.content.trim().is_empty() || message.content.len() > MAX_MESSAGE
            })
            || messages
                .iter()
                .map(|message| message.content.len())
                .sum::<usize>()
                > MAX_INPUT
        {
            return Err(ChatError::InvalidInput);
        }
        Ok(())
    }
}

struct ActiveRequest<'a>(&'a Mutex<Option<Active>>);

impl Drop for ActiveRequest<'_> {
    fn drop(&mut self) {
        if let Ok(mut active) = self.0.lock() {
            *active = None;
        }
    }
}
