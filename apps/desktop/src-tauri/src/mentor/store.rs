//! Private transcript storage for the two provider environments.

use super::{Conversation, Delivery, MODEL, Turn, VISIBLE_LIMIT};
use crate::catalog::{Catalog, lock_private_file};
use rusqlite::{TransactionBehavior, params};
use std::{error::Error, fs::File, io, sync::Arc};
use uuid::Uuid;

type Result<T> = std::result::Result<T, Box<dyn Error + Send + Sync>>;

pub(super) struct Store {
    catalog: Arc<Catalog>,
    scope: &'static str,
    _lock: File,
}

impl Store {
    pub(super) fn open(catalog: Arc<Catalog>, mock: bool) -> Result<(Self, Conversation)> {
        let (scope, lock) = if mock {
            ("loopback", "mentor-loopback.lock")
        } else {
            ("live", "mentor-live.lock")
        };
        let lock = lock_private_file(&catalog.directory().join(lock))?;
        let mut db = catalog.connection()?;
        let transaction = db.transaction_with_behavior(TransactionBehavior::Immediate)?;
        transaction.execute(
            "INSERT INTO mentor_sessions (scope, routing_id) VALUES (?1, ?2) ON CONFLICT(scope) DO NOTHING",
            params![scope, Uuid::new_v4().to_string()],
        )?;
        let routing: String = transaction.query_row(
            "SELECT routing_id FROM mentor_sessions WHERE scope = ?1",
            [scope],
            |row| row.get(0),
        )?;
        let session = Uuid::parse_str(&routing)?;
        transaction.execute(
            "UPDATE mentor_turns SET delivery = 'interrupted' WHERE scope = ?1 AND delivery = 'streaming'",
            [scope],
        )?;
        let mut turns = {
            let mut query = transaction.prepare(
                "SELECT id, prompt, answer, delivery, fixture, error FROM mentor_turns
                 WHERE scope = ?1 ORDER BY id DESC LIMIT ?2",
            )?;
            let rows = query.query_map(params![scope, VISIBLE_LIMIT as u32], |row| {
                Ok(Turn {
                    id: row.get(0)?,
                    prompt: row.get(1)?,
                    answer: row.get(2)?,
                    delivery: delivery(&row.get::<_, String>(3)?)?,
                    included_fixture: row.get(4)?,
                    error: row.get(5)?,
                })
            })?;
            rows.collect::<rusqlite::Result<Vec<_>>>()?
        };
        turns.reverse();
        transaction.commit()?;
        drop(db);
        Ok((
            Self {
                catalog,
                scope,
                _lock: lock,
            },
            Conversation { session, turns },
        ))
    }

    pub(super) fn insert(&self, turn: &Turn) -> Result<()> {
        self.catalog.connection()?.execute(
            "INSERT INTO mentor_turns (scope, id, model, prompt, answer, delivery, fixture)
             VALUES (?1, ?2, ?3, ?4, '', 'streaming', ?5)",
            params![
                self.scope,
                turn.id,
                MODEL,
                turn.prompt,
                turn.included_fixture
            ],
        )?;
        Ok(())
    }

    pub(super) fn save(&self, turn: &Turn) -> Result<()> {
        let count = self.catalog.connection()?.execute(
            "UPDATE mentor_turns SET answer = ?1, delivery = ?2, error = ?3 WHERE scope = ?4 AND id = ?5",
            params![turn.answer, status(turn.delivery), turn.error, self.scope, turn.id],
        )?;
        if count == 1 {
            Ok(())
        } else {
            Err(io::Error::other("The conversation turn could not be saved.").into())
        }
    }
}

fn status(delivery: Delivery) -> &'static str {
    match delivery {
        Delivery::Streaming => "streaming",
        Delivery::Complete => "complete",
        Delivery::Failed => "failed",
        Delivery::Cancelled => "cancelled",
        Delivery::Interrupted => "interrupted",
    }
}

fn delivery(status: &str) -> rusqlite::Result<Delivery> {
    match status {
        "streaming" => Ok(Delivery::Streaming),
        "complete" => Ok(Delivery::Complete),
        "failed" => Ok(Delivery::Failed),
        "cancelled" => Ok(Delivery::Cancelled),
        "interrupted" => Ok(Delivery::Interrupted),
        _ => Err(rusqlite::Error::InvalidQuery),
    }
}
