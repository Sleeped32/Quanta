//! Read-only desktop projections of the research-owned dataset catalog.

use rusqlite::{Connection, OpenFlags, OptionalExtension};
use serde::Serialize;
use sha2::{Digest, Sha256};
use std::{fs::File, io::Read, path::Path};

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Dataset {
    pub id: String,
    pub instrument: String,
    pub venue: String,
    pub timeframe_ms: i64,
    pub rows: i64,
    pub source: String,
    pub partition_role: Option<PartitionRole>,
}

#[derive(Clone, Copy, PartialEq, Eq, Serialize)]
#[serde(rename_all = "lowercase")]
pub enum PartitionRole {
    Train,
    Validation,
    Test,
}

impl PartitionRole {
    fn parse(value: &str) -> Option<Self> {
        match value {
            "train" => Some(Self::Train),
            "validation" => Some(Self::Validation),
            "test" => Some(Self::Test),
            _ => None,
        }
    }
}

fn database(root: &Path) -> Result<Option<Connection>, String> {
    let path = root.join("datasets-v1.sqlite3");
    if !path.try_exists().map_err(|e| e.to_string())? {
        return Ok(None);
    }
    Connection::open_with_flags(path, OpenFlags::SQLITE_OPEN_READ_ONLY)
        .map(Some)
        .map_err(|_| "Dataset catalog could not be opened.".into())
}

pub fn list(root: &Path, offset: u32) -> Result<Vec<Dataset>, String> {
    let Some(db) = database(root)? else {
        return Ok(vec![]);
    };
    // The catalog stores canonical UTF-8 JSON in a BLOB.
    let mut query = db.prepare("SELECT id, json_extract(CAST(manifest AS TEXT),'$.instrument.instrumentId'),
        json_extract(CAST(manifest AS TEXT),'$.instrument.venue'), json_extract(CAST(manifest AS TEXT),'$.timeframeMs'),
        json_extract(CAST(manifest AS TEXT),'$.rowCount'), json_extract(CAST(manifest AS TEXT),'$.acquisition.kind'),
        json_extract(CAST(manifest AS TEXT),'$.acquisition.role')
        FROM datasets ORDER BY rowid DESC LIMIT 25 OFFSET ?").map_err(|e| e.to_string())?;
    query
        .query_map([offset], |r| {
            let source = r.get::<_, Option<String>>(5)?.unwrap_or_default();
            let partition_role = if source == "chronological-partition" {
                r.get::<_, Option<String>>(6)?
                    .as_deref()
                    .and_then(PartitionRole::parse)
            } else {
                None
            };
            Ok(Dataset {
                id: r.get(0)?,
                instrument: r.get(1)?,
                venue: r.get(2)?,
                timeframe_ms: r.get(3)?,
                rows: r.get(4)?,
                source,
                partition_role,
            })
        })
        .map_err(|e| e.to_string())?
        .collect::<Result<_, _>>()
        .map_err(|e| e.to_string())
}

fn hash_id(value: &str) -> bool {
    value.len() == 64
        && value
            .bytes()
            .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
}

pub fn verify(root: &Path, id: &str) -> Result<(), String> {
    if !hash_id(id) {
        return Err("Invalid dataset ID.".into());
    }
    let db = database(root)?.ok_or("No dataset catalog.")?;
    let (manifest, artifact): (Vec<u8>, String) = db
        .query_row(
            "SELECT manifest,artifact FROM datasets WHERE id=?",
            [id],
            |r| Ok((r.get(0)?, r.get(1)?)),
        )
        .optional()
        .map_err(|e| e.to_string())?
        .ok_or("Dataset version unavailable.")?;
    if hex::encode(Sha256::digest(manifest)) != id || !hash_id(&artifact) {
        return Err("Dataset manifest failed verification.".into());
    }
    let mut file = File::open(root.join("objects").join(format!("{artifact}.parquet")))
        .map_err(|_| "Dataset artifact is unavailable.")?;
    let mut digest = Sha256::new();
    let mut buffer = [0; 65536];
    loop {
        let count = file.read(&mut buffer).map_err(|_| "Dataset read failed.")?;
        if count == 0 {
            break;
        }
        digest.update(&buffer[..count]);
    }
    if hex::encode(digest.finalize()) != artifact {
        return Err("Dataset checksum mismatch.".into());
    }
    Ok(())
}

pub fn require_search_dataset(root: &Path, id: &str) -> Result<(), String> {
    if !hash_id(id) {
        return Err("Invalid dataset ID.".into());
    }
    let manifest = read_manifest(root, id)?;
    let acquisition = &manifest["acquisition"];
    if acquisition["kind"] == "chronological-partition"
        && acquisition["role"].as_str().and_then(PartitionRole::parse) != Some(PartitionRole::Train)
    {
        return Err("Use the training partition for parameter search.".into());
    }
    Ok(())
}

fn read_manifest(root: &Path, id: &str) -> Result<serde_json::Value, String> {
    let db = database(root)?.ok_or("No dataset catalog.")?;
    let manifest: Vec<u8> = db
        .query_row("SELECT manifest FROM datasets WHERE id=?", [id], |r| {
            r.get(0)
        })
        .map_err(|_| "Dataset unavailable.")?;
    if hex::encode(Sha256::digest(&manifest)) != id {
        return Err("Invalid manifest.".into());
    }
    serde_json::from_slice(&manifest).map_err(|_| "Invalid manifest.".into())
}

pub fn quality(root: &Path, id: &str, offset: usize) -> Result<serde_json::Value, String> {
    let record = read_manifest(root, id)?;
    let q = &record["quality"];
    let issues = q["issues"].as_array().ok_or("Missing issue report.")?;
    let gaps = q["gaps"].as_array().ok_or("Missing gap report.")?;
    Ok(
        serde_json::json!({"rows":q["rows"], "opens":q["unique_opens"],
        "issues":issues.iter().skip(offset).take(25).collect::<Vec<_>>(),
        "gaps":gaps.iter().skip(offset).take(25).collect::<Vec<_>>(),
        "issueCount":issues.len(),"gapCount":gaps.len()}),
    )
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn only_a_verified_training_partition_can_feed_parameter_search() {
        let dir = tempfile::tempdir().unwrap();
        let db = Connection::open(dir.path().join("datasets-v1.sqlite3")).unwrap();
        db.execute_batch("CREATE TABLE datasets(id TEXT, manifest BLOB, artifact TEXT)")
            .unwrap();
        for (role, allowed) in [("train", true), ("validation", false), ("test", false)] {
            let manifest = serde_json::to_vec(&serde_json::json!({
                "acquisition": {"kind": "chronological-partition", "role": role},
            }))
            .unwrap();
            let id = hex::encode(Sha256::digest(&manifest));
            db.execute(
                "INSERT INTO datasets VALUES(?,?,?)",
                rusqlite::params![id, manifest, "fixture"],
            )
            .unwrap();
            assert_eq!(require_search_dataset(dir.path(), &id).is_ok(), allowed);
            db.execute("UPDATE datasets SET manifest = X'7B7D' WHERE id = ?", [&id])
                .unwrap();
            assert!(require_search_dataset(dir.path(), &id).is_err());
        }
    }

    #[test]
    fn empty_library_and_verified_open() {
        let dir = tempfile::tempdir().unwrap();
        let root = dir.path();
        assert!(list(root, 0).unwrap().is_empty());
        let manifest = br#"{"instrument":{"instrumentId":"BTCUSDT","venue":"binance"},"rowCount":2,"timeframeMs":60000,"acquisition":{"kind":"fixture"}}"#;
        let id = hex::encode(Sha256::digest(manifest));
        let data = b"synthetic artifact";
        let artifact = hex::encode(Sha256::digest(data));
        let db = Connection::open(root.join("datasets-v1.sqlite3")).unwrap();
        db.execute_batch("CREATE TABLE datasets(id TEXT, manifest BLOB, artifact TEXT)")
            .unwrap();
        db.execute(
            "INSERT INTO datasets VALUES(?,?,?)",
            rusqlite::params![id, manifest, artifact],
        )
        .unwrap();
        std::fs::create_dir(root.join("objects")).unwrap();
        let path = root.join("objects").join(format!("{artifact}.parquet"));
        std::fs::write(&path, data).unwrap();
        let rows = list(root, 0).unwrap();
        assert_eq!(rows[0].instrument, "BTCUSDT");
        assert_eq!(rows[0].rows, 2);
        assert!(list(root, 25).unwrap().is_empty());
        verify(root, &id).unwrap();
        std::fs::write(path, "damaged").unwrap();
        assert!(verify(root, &id).is_err());
        assert!(verify(root, "../x").is_err());
    }
}
