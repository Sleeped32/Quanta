use crate::runtime::{close_child, python_command};
use serde_json::Value;
use std::{
    io::{Read, Seek},
    path::PathBuf,
    process::Stdio,
    sync::{Arc, Mutex},
    thread,
    time::{Duration, Instant},
};
use tauri::State;

const STORAGE: &str = include_str!("../../python/storage_probe.py");
const MARKET: &str = include_str!("../../python/market_data.py");
const ENTRY: &str = r#"
import sys, types
for name, source in zip(("storage_probe", "market_data"), sys.argv[1:3]):
    module = types.ModuleType(name)
    sys.modules[name] = module
    exec(compile(source, name, "exec"), module.__dict__)
import json, market_data
from pathlib import Path
print(json.dumps(market_data.market_window(
    Path(sys.argv[3]), int(sys.argv[4]), dataset_id=sys.argv[5] or None
), allow_nan=False))
"#;
const RESPONSE_LIMIT: u64 = 512 * 1024;

pub struct Market {
    pub python: Option<PathBuf>,
    pub root: PathBuf,
    pub gate: Mutex<()>,
}

impl Market {
    fn window(&self, until: u32, dataset_id: Option<String>) -> Result<Value, String> {
        let _gate = self
            .gate
            .lock()
            .map_err(|_| "Historical reader unavailable.")?;
        let available = self
            .root
            .join("catalog.sqlite")
            .try_exists()
            .map_err(|_| "Historical catalog is inaccessible.")?;
        if !available {
            return if dataset_id.is_none() {
                Ok(Value::Null)
            } else {
                Err("Historical catalog is missing.".into())
            };
        }
        if until > 20_160
            || dataset_id.as_ref().is_some_and(|id| {
                id.len() != 64
                    || !id
                        .bytes()
                        .all(|byte| matches!(byte, b'0'..=b'9' | b'a'..=b'f'))
            })
        {
            return Err("Invalid historical window request.".into());
        }
        let python = self
            .python
            .as_ref()
            .filter(|path| path.is_absolute())
            .ok_or(
            "Set QUANTA_LAB_PYTHON to the absolute interpreter path with the storage dependencies.",
        )?;
        let capture =
            tempfile::tempfile().map_err(|_| "Cannot open historical response buffer.")?;
        let stdout = capture
            .try_clone()
            .map_err(|_| "Cannot prepare historical response buffer.")?;
        let mut child = python_command(python, ENTRY)
            .args([STORAGE, MARKET])
            .arg(&self.root)
            .arg(until.to_string())
            .arg(dataset_id.unwrap_or_default())
            .stdin(Stdio::null())
            .stdout(stdout)
            .stderr(Stdio::null())
            .spawn()
            .map_err(|_| "Cannot launch the historical reader.")?;
        let deadline = Instant::now() + Duration::from_secs(5);
        let status = loop {
            match child.try_wait() {
                Ok(Some(status)) => break status,
                Ok(None) if Instant::now() < deadline => thread::sleep(Duration::from_millis(10)),
                _ => {
                    let _ = close_child(&mut child);
                    return Err("The historical reader failed to finish.".into());
                }
            }
        };
        if !status.success() {
            return Err("Cannot verify the historical catalog. Check the storage dependencies and imported files.".into());
        }
        let mut capture = capture;
        capture
            .rewind()
            .map_err(|_| "Cannot read historical response.")?;
        let mut bytes = Vec::new();
        capture
            .take(RESPONSE_LIMIT + 1)
            .read_to_end(&mut bytes)
            .map_err(|_| "Cannot read historical response.")?;
        if bytes.len() as u64 > RESPONSE_LIMIT {
            return Err("Historical response exceeded its size limit.".into());
        }
        serde_json::from_slice(&bytes).map_err(|_| "Invalid historical response.".into())
    }
}

#[tauri::command]
pub async fn read_market_window(
    state: State<'_, Arc<Market>>,
    until: u32,
    dataset_id: Option<String>,
) -> Result<Value, String> {
    let market = Arc::clone(state.inner());
    tauri::async_runtime::spawn_blocking(move || market.window(until, dataset_id))
        .await
        .map_err(|_| "Historical reader unavailable.")?
}
