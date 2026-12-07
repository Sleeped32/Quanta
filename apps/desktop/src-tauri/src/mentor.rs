//! Trading Mentor conversation and explicit context scope.

mod store;

use crate::catalog::Catalog;
use crate::go::{ChatError, Go, Message, Role, StreamUpdate};
use serde::{Deserialize, Serialize};
use std::{
    sync::{Arc, Mutex, MutexGuard},
    time::{Duration, Instant},
};
use store::Store;
use uuid::Uuid;

pub const MODEL: &str = "glm-5.3";
pub const MODEL_NAME: &str = "GLM-5.3";
pub const FIXTURE_CONTEXT: &str = "Quanta sample job: synthetic inputs are integers 0 through 63. The checked sum of squares is 85,344.";
const MAX_PROMPT: usize = 2048;
const RECENT_HISTORY: usize = 4;
const VISIBLE_LIMIT: usize = 24;
const SYSTEM: &str = "You are Quanta's Trading Mentor. Help with quantitative research code, backtest logic, formulas, and how to verify simulated results. Explain assumptions and use simple examples. Do not present results as advice to place live orders.";

#[derive(Clone, Copy, Debug, Deserialize, PartialEq, Eq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum Delivery {
    Streaming,
    Complete,
    Failed,
    Cancelled,
    Interrupted,
}

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Turn {
    pub id: u32,
    pub prompt: String,
    pub answer: String,
    pub delivery: Delivery,
    pub included_fixture: bool,
    pub error: Option<String>,
}

#[derive(Serialize)]
#[serde(tag = "kind", rename_all = "snake_case")]
pub enum Update<'a> {
    Started { turn: &'a Turn },
    Text { id: u32, text: &'a str },
}

#[derive(Default)]
pub struct Mentor {
    state: Mutex<Conversation>,
    store: Option<Store>,
}

struct Conversation {
    session: Uuid,
    turns: Vec<Turn>,
}

impl Default for Conversation {
    fn default() -> Self {
        Self {
            session: Uuid::new_v4(),
            turns: Vec::new(),
        }
    }
}

impl Mentor {
    pub fn open(catalog: Arc<Catalog>, mock: bool) -> Result<Self, String> {
        let (store, state) = Store::open(catalog, mock)
            .map_err(|_| "The local transcript is unavailable. Check the catalog or close the other Quanta instance.")?;
        Ok(Self {
            state: Mutex::new(state),
            store: Some(store),
        })
    }

    pub fn snapshot(&self) -> Result<Vec<Turn>, String> {
        Ok(self.lock()?.turns.clone())
    }

    pub async fn send(
        &self,
        go: &Go,
        prompt: String,
        include_fixture: bool,
        mut emit: impl FnMut(Update<'_>) -> bool,
    ) -> Result<Turn, String> {
        let prompt = prompt.trim();
        if prompt.is_empty() || prompt.len() > MAX_PROMPT {
            return Err("Enter a research coding question of up to 2,048 UTF-8 bytes.".into());
        }
        if !go.configured() {
            return Err("Configure a Quanta OpenCode Go key before sending.".into());
        }
        if !go.has_model(MODEL) {
            return Err(format!(
                "Load models and verify {MODEL_NAME} is available to your account."
            ));
        }
        let (session, turn, messages) = {
            let mut state = self.lock()?;
            if state
                .turns
                .last()
                .is_some_and(|turn| turn.delivery == Delivery::Streaming)
            {
                return Err("The mentor has a request in progress.".into());
            }
            let messages = build_messages(&state.turns, prompt, include_fixture);
            let id = state
                .turns
                .last()
                .map_or(Some(1), |turn| turn.id.checked_add(1))
                .ok_or("The conversation reached its turn limit.")?;
            let turn = Turn {
                id,
                prompt: prompt.into(),
                answer: String::new(),
                delivery: Delivery::Streaming,
                included_fixture: include_fixture,
                error: None,
            };
            if let Some(store) = &self.store {
                store
                    .insert(&turn)
                    .map_err(|_| "Quanta could not save the question. No request was sent.")?;
            }
            if state.turns.len() == VISIBLE_LIMIT {
                state.turns.remove(0);
            }
            state.turns.push(turn.clone());
            (state.session, turn, messages)
        };
        let id = turn.id;
        let mut interruption = ActiveTurn {
            mentor: self,
            id,
            armed: true,
        };
        let mut checkpoint: Option<Instant> = None;
        let mut checkpoint_failed = false;
        let response = go
            .chat(MODEL, session, messages, |update| match update {
                StreamUpdate::Started => emit(Update::Started { turn: &turn }),
                StreamUpdate::Text(text) => {
                    let persist =
                        checkpoint.is_none_or(|last| last.elapsed() >= Duration::from_millis(250));
                    if persist {
                        checkpoint = Some(Instant::now());
                    }
                    if self
                        .change(id, persist, |current| current.answer.push_str(text))
                        .is_err()
                    {
                        checkpoint_failed = true;
                        return false;
                    }
                    emit(Update::Text { id, text })
                }
            })
            .await;
        let final_turn = self.change(id, true, |current| {
            if checkpoint_failed {
                current.delivery = Delivery::Failed;
                current.error =
                    Some("Quanta lost access to the transcript while receiving the reply.".into());
                return;
            }
            match response {
                Ok(answer) => {
                    current.answer = answer;
                    current.delivery = Delivery::Complete;
                }
                Err(ChatError::Cancelled) => current.delivery = Delivery::Cancelled,
                Err(error) => {
                    current.delivery = Delivery::Failed;
                    current.error = Some(error.message().into());
                }
            }
        });
        interruption.armed = false;
        final_turn
    }

    fn lock(&self) -> Result<MutexGuard<'_, Conversation>, String> {
        self.state
            .lock()
            .map_err(|_| "The local conversation is unavailable.".into())
    }

    fn change(
        &self,
        id: u32,
        persist: bool,
        update: impl FnOnce(&mut Turn),
    ) -> Result<Turn, String> {
        let mut state = self.lock()?;
        let turn = state
            .turns
            .last_mut()
            .filter(|turn| turn.id == id)
            .ok_or("The active conversation turn is unavailable.")?;
        update(turn);
        if persist
            && let Some(store) = &self.store
            && store.save(turn).is_err()
        {
            turn.error = Some(
                "Quanta could not save the latest reply. Check the local catalog in Diagnostics."
                    .into(),
            );
            return Err("The local transcript could not be updated.".into());
        }
        Ok(turn.clone())
    }
}

struct ActiveTurn<'a> {
    mentor: &'a Mentor,
    id: u32,
    armed: bool,
}

impl Drop for ActiveTurn<'_> {
    fn drop(&mut self) {
        if self.armed {
            let _ = self.mentor.change(self.id, true, |turn| {
                if turn.delivery == Delivery::Streaming {
                    turn.delivery = Delivery::Interrupted;
                }
            });
        }
    }
}

pub fn build_messages(turns: &[Turn], prompt: &str, include_fixture: bool) -> Vec<Message> {
    let system = if include_fixture {
        format!("{SYSTEM}\nSynthetic context: {FIXTURE_CONTEXT}")
    } else {
        SYSTEM.into()
    };
    let mut messages = vec![Message {
        role: Role::System,
        content: system,
    }];
    let prior: Vec<_> = turns
        .iter()
        .rev()
        .filter(|turn| turn.delivery == Delivery::Complete)
        .take(RECENT_HISTORY)
        .collect();
    for turn in prior.into_iter().rev() {
        messages.push(Message {
            role: Role::User,
            content: turn.prompt.clone(),
        });
        messages.push(Message {
            role: Role::Assistant,
            content: turn.answer.clone(),
        });
    }
    messages.push(Message {
        role: Role::User,
        content: prompt.into(),
    });
    messages
}
