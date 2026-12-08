//! Named, private replay checkpoints. Market and strategy data are reopened by identity.

use super::{Cursor, HistoricalReplay, ReplayEvent, ReplaySnapshot, ReplayTimeline, Submission};
use crate::catalog::Catalog;
use rusqlite::{OptionalExtension, Row, params, types::Type};
use serde::Serialize;
use std::{num::TryFromIntError, path::PathBuf};

const PAGE_SIZE: u32 = 16;
const MAX_NAME_LENGTH: usize = 80;
const MAX_SUBMISSIONS_BYTES: usize = 64 * 1024;

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub struct SavedReplay {
    pub id: u32,
    pub name: String,
    pub dataset_id: String,
    pub start_ms: u64,
    pub strategy_id: Option<String>,
    pub position: usize,
    pub saved_at: u64,
    pub parent_id: Option<u32>,
}

pub struct ReplayCheckpoint {
    id: u32,
    pub dataset_id: String,
    pub start_ms: u64,
    pub strategy_id: Option<String>,
    position: usize,
    clock_ms: Option<u64>,
    orders: Vec<Submission>,
}

fn catalog_error(_: impl std::fmt::Display) -> String {
    "The saved replay catalog is unavailable.".into()
}

fn unsigned<T: TryFrom<i64, Error = TryFromIntError>>(
    value: i64,
    column: usize,
) -> rusqlite::Result<T> {
    T::try_from(value).map_err(|error| {
        rusqlite::Error::FromSqlConversionFailure(column, Type::Integer, Box::new(error))
    })
}

fn unsigned_column<T: TryFrom<i64, Error = TryFromIntError>>(
    row: &Row<'_>,
    column: usize,
) -> rusqlite::Result<T> {
    unsigned(row.get(column)?, column)
}

fn metadata(row: &Row<'_>) -> rusqlite::Result<SavedReplay> {
    Ok(SavedReplay {
        id: row.get(0)?,
        name: row.get(1)?,
        dataset_id: row.get(2)?,
        start_ms: unsigned_column(row, 3)?,
        strategy_id: row.get(4)?,
        position: unsigned_column(row, 5)?,
        saved_at: unsigned_column(row, 6)?,
        parent_id: row.get(7)?,
    })
}

fn session_name(name: &str) -> Result<&str, String> {
    let name = name.trim();
    if name.is_empty()
        || name.chars().count() > MAX_NAME_LENGTH
        || name.chars().any(char::is_control)
    {
        return Err("Enter a replay session name of 1–80 characters.".into());
    }
    Ok(name)
}

pub fn list(catalog: &Catalog, before: Option<u32>) -> Result<Vec<SavedReplay>, String> {
    let connection = catalog.connection().map_err(catalog_error)?;
    let mut statement = connection
        .prepare(
            "SELECT id, name, dataset_id, start_ms, strategy_id, position, saved_at, parent_id
             FROM historical_replay_sessions WHERE (?1 IS NULL OR id < ?1)
             ORDER BY id DESC LIMIT ?2",
        )
        .map_err(catalog_error)?;
    let rows = statement
        .query_map(params![before, PAGE_SIZE], metadata)
        .map_err(catalog_error)?;
    rows.collect::<rusqlite::Result<_>>().map_err(catalog_error)
}

pub fn read(catalog: &Catalog, id: u32) -> Result<ReplayCheckpoint, String> {
    let connection = catalog.connection().map_err(catalog_error)?;
    connection
        .query_row(
            "SELECT dataset_id, start_ms, strategy_id, position, clock_ms, submissions
             FROM historical_replay_sessions WHERE id = ?",
            [id],
            |row| {
                let submissions = row.get_ref(5)?.as_str()?;
                if submissions.len() > MAX_SUBMISSIONS_BYTES {
                    return Err(rusqlite::Error::InvalidQuery);
                }
                let orders = serde_json::from_str(submissions).map_err(|error| {
                    rusqlite::Error::FromSqlConversionFailure(
                        5,
                        rusqlite::types::Type::Text,
                        Box::new(error),
                    )
                })?;
                Ok(ReplayCheckpoint {
                    id,
                    dataset_id: row.get(0)?,
                    start_ms: unsigned_column(row, 1)?,
                    strategy_id: row.get(2)?,
                    position: unsigned_column(row, 3)?,
                    clock_ms: row
                        .get::<_, Option<i64>>(4)?
                        .map(|value| unsigned(value, 4))
                        .transpose()?,
                    orders,
                })
            },
        )
        .optional()
        .map_err(|_| "Could not read the saved replay session.".to_owned())?
        .ok_or_else(|| "The saved replay session was not found.".into())
}

pub struct ReplayPair {
    pub manual: ReplayCheckpoint,
    pub strategy: ReplayCheckpoint,
}

#[derive(Serialize)]
pub struct ReplayComparison {
    pub manual: ReplaySnapshot,
    pub strategy: ReplaySnapshot,
}

pub fn read_comparison(
    catalog: &Catalog,
    manual_id: u32,
    strategy_id: u32,
) -> Result<ReplayPair, String> {
    let manual = read(catalog, manual_id)?;
    let strategy = read(catalog, strategy_id)?;
    if manual.strategy_id.is_some() || strategy.strategy_id.is_none() {
        return Err("Choose one manual replay and one strategy replay.".into());
    }
    if manual.dataset_id != strategy.dataset_id || manual.start_ms != strategy.start_ms {
        return Err("Save both replays on the same pinned dataset and window start.".into());
    }
    if manual.position != strategy.position {
        return Err("Save both replays at the same observed event.".into());
    }
    Ok(ReplayPair { manual, strategy })
}

impl ReplayPair {
    pub fn restore(
        self,
        manual_timeline: ReplayTimeline,
        strategy_timeline: ReplayTimeline,
        python: PathBuf,
    ) -> Result<ReplayComparison, String> {
        let mut replay = HistoricalReplay::default();
        let generation = replay.reserve();
        let manual = replay.restore(generation, manual_timeline, python.clone(), self.manual)?;
        let generation = replay.reserve();
        let strategy = replay.restore(generation, strategy_timeline, python, self.strategy)?;
        Ok(ReplayComparison { manual, strategy })
    }
}

pub fn branch(catalog: &Catalog, source: u32, name: &str) -> Result<SavedReplay, String> {
    let name = session_name(name)?;
    let mut connection = catalog.connection().map_err(catalog_error)?;
    let transaction = connection.transaction().map_err(catalog_error)?;
    let branch = transaction
        .query_row(
            "INSERT INTO historical_replay_sessions
             (name, dataset_id, start_ms, strategy_id, position, clock_ms, submissions, parent_id)
             SELECT ?1, dataset_id, start_ms, strategy_id, position, clock_ms, submissions, id
             FROM historical_replay_sessions WHERE id = ?2
             RETURNING id, name, dataset_id, start_ms, strategy_id, position, saved_at, parent_id",
            params![name, source],
            metadata,
        )
        .optional()
        .map_err(|_| "Could not create the replay branch.")?
        .ok_or("The source replay session was not found.")?;
    transaction
        .commit()
        .map_err(|_| "Could not commit the replay branch.")?;
    Ok(branch)
}

impl HistoricalReplay {
    pub fn save_session(
        &mut self,
        catalog: &Catalog,
        generation: u32,
        name: &str,
    ) -> Result<SavedReplay, String> {
        let name = session_name(name)?;
        let session = self.session(generation)?;
        if session.cursor.playback.is_some() {
            return Err("Pause playback before saving the session.".into());
        }
        let submissions = serde_json::to_string(&session.orders)
            .map_err(|_| "Could not encode saved replay orders.")?;
        if submissions.len() > MAX_SUBMISSIONS_BYTES {
            return Err("The saved replay orders exceed the storage limit.".into());
        }
        let timeline = &session.timeline;
        let mut connection = catalog.connection().map_err(catalog_error)?;
        let transaction = connection.transaction().map_err(catalog_error)?;
        let saved = transaction
            .query_row(
                "INSERT INTO historical_replay_sessions
                 (name, dataset_id, start_ms, strategy_id, position, clock_ms, submissions, parent_id)
                 VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                 RETURNING id, name, dataset_id, start_ms, strategy_id, position, saved_at, parent_id",
                params![
                    name,
                    timeline.dataset_id,
                    timeline.start_ms as i64,
                    timeline.strategy_id(),
                    session.cursor.position as u32,
                    session.cursor.clock_ms.map(|ms| ms as i64),
                    submissions,
                    session.source_checkpoint,
                ],
                metadata,
            )
            .map_err(|_| "Could not save the replay session.")?;
        transaction
            .commit()
            .map_err(|_| "Could not commit the saved replay session.")?;
        Ok(saved)
    }

    pub fn restore(
        &mut self,
        generation: u32,
        timeline: ReplayTimeline,
        python: PathBuf,
        checkpoint: ReplayCheckpoint,
    ) -> Result<ReplaySnapshot, String> {
        if timeline.dataset_id != checkpoint.dataset_id
            || timeline.start_ms != checkpoint.start_ms
            || timeline.strategy_id() != checkpoint.strategy_id.as_deref()
        {
            return Err("The saved replay's pinned inputs do not match.".into());
        }
        let mut session = self.prepare_session(generation, timeline, python)?;
        let events = &session.timeline.events;
        let position = checkpoint.position;
        let valid_clock = match (position, checkpoint.clock_ms) {
            (0, None) => checkpoint.orders.is_empty(),
            (position, Some(clock)) if position > 0 && position <= events.len() => {
                let earliest = events[position - 1].at_ms();
                let latest = events.get(position).map_or(earliest, ReplayEvent::at_ms);
                (earliest..=latest).contains(&clock)
            }
            _ => false,
        };
        if !valid_clock || (session.timeline.strategy.is_some() && !checkpoint.orders.is_empty()) {
            return Err("The saved replay cursor is invalid.".into());
        }
        session.source_checkpoint = Some(checkpoint.id);
        session.orders = checkpoint.orders;
        let snapshot = session.commit_cursor(Cursor {
            position,
            clock_ms: checkpoint.clock_ms,
            ..Cursor::default()
        })?;
        self.session = Some(session);
        Ok(snapshot)
    }
}
