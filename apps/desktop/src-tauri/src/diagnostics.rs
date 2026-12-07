//! A bounded record of application events, using an allowlist of event codes.

use crate::catalog::{owner_only, private_directory};
use serde::{Deserialize, Serialize};
use std::{
    fs::{File, OpenOptions},
    io::{self, Read, Write},
    os::{
        fd::AsRawFd,
        unix::fs::{MetadataExt, OpenOptionsExt},
    },
    path::{Path, PathBuf},
    time::{SystemTime, UNIX_EPOCH},
};

const CAPACITY: usize = 128;
const MAX_BYTES: u64 = 16 * 1024;

#[derive(Debug, Clone, Copy, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub enum Code {
    DesktopOpened,
    UiRenderFailed,
    UiOperationFailed,
    CatalogReady,
    CatalogUnavailable,
    PythonReady,
    PythonUnconfigured,
    PythonUnavailable,
    PythonIncompatible,
    PythonStartupFailed,
    PythonTimedOut,
    PythonProtocolFailed,
    PythonCrashed,
}

#[derive(Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Entry {
    pub id: u64,
    pub at: u64,
    pub code: Code,
}

pub struct Journal {
    directory: PathBuf,
}

impl Journal {
    pub fn open(directory: &Path) -> io::Result<Self> {
        private_directory(directory)?;
        Ok(Self {
            directory: directory.into(),
        })
    }

    pub fn record(&self, code: Code) -> io::Result<u64> {
        let _lock = self.lock()?;
        let mut entries = self.read()?;
        let id = entries.last().map_or(1, |entry| entry.id.saturating_add(1));
        let at = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap_or_default()
            .as_secs();
        if entries.len() == CAPACITY {
            entries.remove(0);
        }
        entries.push(Entry { id, at, code });
        let mut staged = tempfile::NamedTempFile::new_in(&self.directory)?;
        serde_json::to_writer(&mut staged, &entries).map_err(|_| journal_error())?;
        staged.flush()?;
        staged.as_file().sync_all()?;
        staged.persist(self.directory.join("events.json"))?;
        Ok(id)
    }

    pub fn recent(&self) -> io::Result<Vec<Entry>> {
        let mut entries = self.read()?;
        entries.reverse();
        Ok(entries)
    }

    fn lock(&self) -> io::Result<File> {
        let file = OpenOptions::new()
            .read(true)
            .write(true)
            .create(true)
            .truncate(false)
            .mode(0o600)
            .custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK)
            .open(self.directory.join("events.lock"))?;
        verify(&file)?;
        // The lock is released when this owned descriptor is closed.
        if unsafe { libc::flock(file.as_raw_fd(), libc::LOCK_EX | libc::LOCK_NB) } != 0 {
            return Err(io::Error::last_os_error());
        }
        Ok(file)
    }

    fn read(&self) -> io::Result<Vec<Entry>> {
        let file = match OpenOptions::new()
            .read(true)
            .custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK)
            .open(self.directory.join("events.json"))
        {
            Ok(file) => file,
            Err(error) if error.kind() == io::ErrorKind::NotFound => return Ok(Vec::new()),
            Err(error) => return Err(error),
        };
        verify(&file)?;
        let mut bytes = Vec::new();
        file.take(MAX_BYTES + 1).read_to_end(&mut bytes)?;
        if bytes.len() as u64 > MAX_BYTES {
            return Err(journal_error());
        }
        let entries: Vec<Entry> = serde_json::from_slice(&bytes).map_err(|_| journal_error())?;
        if entries.len() > CAPACITY
            || entries.iter().any(|entry| {
                entry.id == 0 || entry.id > u64::from(u32::MAX) || entry.at > 253_402_300_799
            })
            || entries.windows(2).any(|pair| pair[0].id >= pair[1].id)
        {
            return Err(journal_error());
        }
        Ok(entries)
    }
}

fn verify(file: &File) -> io::Result<()> {
    let metadata = file.metadata()?;
    if !metadata.is_file() || metadata.nlink() != 1 || !owner_only(&metadata) {
        return Err(journal_error());
    }
    Ok(())
}

fn journal_error() -> io::Error {
    io::Error::new(
        io::ErrorKind::InvalidData,
        "The local diagnostics journal is invalid.",
    )
}
