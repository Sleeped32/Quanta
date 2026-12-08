//! Private SQLite metadata shared by the native application's features.

use rusqlite::{
    Connection, OpenFlags, TransactionBehavior,
    backup::{Backup, StepResult},
};
use std::{
    error::Error,
    fs::{self, DirBuilder, OpenOptions},
    io,
    os::{
        fd::AsRawFd,
        unix::fs::{DirBuilderExt, MetadataExt, OpenOptionsExt},
    },
    path::{Path, PathBuf},
    sync::{Mutex, MutexGuard},
    time::Duration,
};

pub const VERSION: u32 = 17;
const NAME: &str = "catalog.sqlite3";
type Result<T> = std::result::Result<T, Box<dyn Error + Send + Sync>>;

pub struct Catalog(Mutex<Connection>, PathBuf);

impl Catalog {
    pub fn open(directory: &Path) -> Result<Self> {
        let path = catalog_path(directory)?;
        match create_file(&path) {
            Ok(()) => {}
            Err(error) if error.kind() == io::ErrorKind::AlreadyExists => {}
            Err(error) => return Err(error.into()),
        }
        let mut connection = connect(&path)?;
        connection.pragma_update(None, "foreign_keys", true)?;
        migrate(&mut connection)?;
        Ok(Self(Mutex::new(connection), directory.into()))
    }

    pub(crate) fn directory(&self) -> &Path {
        &self.1
    }

    pub fn version(&self) -> Result<u32> {
        Ok(self
            .connection()?
            .pragma_query_value(None, "user_version", |row| row.get(0))?)
    }

    pub fn backup_to(&self, destination: &Path) -> Result<()> {
        let path = catalog_path(destination)?;
        let staged = tempfile::NamedTempFile::new_in(destination)?;
        {
            let mut destination = connect(staged.path())?;
            let source = self.connection()?;
            let backup = Backup::new(&source, &mut destination)?;
            if !matches!(backup.step(-1)?, StepResult::Done) {
                return Err(io::Error::other("The catalog backup could not complete.").into());
            }
        }
        staged.as_file().sync_all()?;
        staged.persist_noclobber(path)?;
        fs::File::open(destination)?.sync_all()?;
        Ok(())
    }

    pub(crate) fn connection(&self) -> Result<MutexGuard<'_, Connection>> {
        self.0
            .lock()
            .map_err(|_| io::Error::other("The catalog is unavailable.").into())
    }
}

pub(crate) fn owner_only(metadata: &fs::Metadata) -> bool {
    // geteuid takes no pointers or arguments and reports this process's identity.
    metadata.uid() == unsafe { libc::geteuid() } && metadata.mode() & 0o077 == 0
}

pub(crate) fn private_directory(directory: &Path) -> io::Result<()> {
    match DirBuilder::new().mode(0o700).create(directory) {
        Ok(()) => {}
        Err(error) if error.kind() == io::ErrorKind::AlreadyExists => {}
        Err(error) => return Err(error),
    }
    let metadata = fs::symlink_metadata(directory)?;
    if !metadata.is_dir() || !owner_only(&metadata) {
        return Err(io::Error::new(
            io::ErrorKind::PermissionDenied,
            "The application directory must be private.",
        ));
    }
    Ok(())
}

fn catalog_path(directory: &Path) -> Result<PathBuf> {
    private_directory(directory)?;
    Ok(directory.join(NAME))
}

pub(crate) fn lock_private_file(path: &Path) -> io::Result<fs::File> {
    let file = OpenOptions::new()
        .read(true)
        .write(true)
        .create(true)
        .truncate(false)
        .mode(0o600)
        .custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK)
        .open(path)?;
    let metadata = file.metadata()?;
    if !metadata.is_file() || metadata.nlink() != 1 || !owner_only(&metadata) {
        return Err(io::Error::other("The application lock file is invalid."));
    }
    // The lock stays held for the lifetime of this owned descriptor.
    if unsafe { libc::flock(file.as_raw_fd(), libc::LOCK_EX | libc::LOCK_NB) } != 0 {
        return Err(io::Error::last_os_error());
    }
    Ok(file)
}

fn create_file(path: &Path) -> io::Result<()> {
    OpenOptions::new()
        .write(true)
        .create_new(true)
        .mode(0o600)
        .open(path)?;
    Ok(())
}

fn connect(path: &Path) -> Result<Connection> {
    let metadata = fs::symlink_metadata(path)?;
    if !metadata.is_file() || metadata.nlink() != 1 || !owner_only(&metadata) {
        return Err(io::Error::new(
            io::ErrorKind::PermissionDenied,
            "The catalog file must be private.",
        )
        .into());
    }
    let flags = OpenFlags::SQLITE_OPEN_READ_WRITE | OpenFlags::SQLITE_OPEN_NOFOLLOW;
    let connection = Connection::open_with_flags(path, flags)?;
    connection.busy_timeout(Duration::from_millis(750))?;
    Ok(connection)
}

fn migrate(connection: &mut Connection) -> Result<()> {
    let transaction = connection.transaction_with_behavior(TransactionBehavior::Immediate)?;
    let version =
        transaction.pragma_query_value(None, "user_version", |row| row.get::<_, u32>(0))?;
    if version > VERSION {
        return Err(io::Error::new(
            io::ErrorKind::InvalidData,
            "The catalog requires a newer Quanta version.",
        )
        .into());
    }
    if version < 1 {
        transaction.execute_batch(
            "CREATE TABLE catalog_metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);",
        )?;
    }
    if version < 2 {
        transaction.execute_batch(
            "CREATE TABLE jobs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                state TEXT NOT NULL CHECK (state IN ('queued', 'running', 'succeeded', 'failed', 'cancelled', 'interrupted')),
                created_at INTEGER NOT NULL DEFAULT (unixepoch()),
                finished_at INTEGER,
                result TEXT
            );
            CREATE INDEX jobs_by_state ON jobs (state, id);",
        )?;
    }
    if version < 3 {
        transaction.execute_batch(
            "CREATE TABLE mentor_sessions (
                scope TEXT PRIMARY KEY CHECK (scope IN ('live', 'loopback')),
                routing_id TEXT NOT NULL UNIQUE
            );
            CREATE TABLE mentor_turns (
                scope TEXT NOT NULL REFERENCES mentor_sessions(scope),
                id INTEGER NOT NULL CHECK (id BETWEEN 1 AND 4294967295),
                model TEXT NOT NULL DEFAULT 'glm-5.3',
                prompt TEXT NOT NULL CHECK (length(CAST(prompt AS BLOB)) BETWEEN 1 AND 2048),
                answer TEXT NOT NULL CHECK (length(CAST(answer AS BLOB)) <= 8192),
                delivery TEXT NOT NULL CHECK (delivery IN ('streaming', 'complete', 'failed', 'cancelled', 'interrupted')),
                fixture INTEGER NOT NULL CHECK (fixture IN (0, 1)),
                error TEXT CHECK (length(CAST(error AS BLOB)) <= 512),
                PRIMARY KEY (scope, id)
            );",
        )?;
    }
    if version < 4 {
        transaction.execute_batch(
            "CREATE TABLE experiment_jobs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                config TEXT NOT NULL CHECK (length(CAST(config AS BLOB)) <= 65536),
                state TEXT NOT NULL CHECK (state IN
                    ('queued', 'running', 'cancelling', 'complete', 'failed', 'cancelled', 'interrupted')),
                created_at INTEGER NOT NULL DEFAULT (unixepoch()),
                started_at INTEGER,
                finished_at INTEGER,
                result_id TEXT
            );
            CREATE INDEX experiment_jobs_by_state ON experiment_jobs (state, id);",
        )?;
    }
    if version < 5 {
        transaction.execute_batch(
            "ALTER TABLE experiment_jobs ADD COLUMN wall_seconds INTEGER NOT NULL DEFAULT 900;
             ALTER TABLE experiment_jobs ADD COLUMN address_space_mib INTEGER NOT NULL DEFAULT 4096;
             ALTER TABLE experiment_jobs ADD COLUMN failure_reason TEXT;",
        )?;
    }
    if version < 6 {
        transaction.execute_batch(
            "ALTER TABLE experiment_jobs ADD COLUMN retry_of INTEGER REFERENCES experiment_jobs(id);",
        )?;
    }
    if version < 7 {
        transaction.execute_batch(
            "CREATE TABLE experiment_batches (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at INTEGER NOT NULL DEFAULT (unixepoch())
            );
            ALTER TABLE experiment_jobs ADD COLUMN batch_id INTEGER REFERENCES experiment_batches(id);",
        )?;
    }
    if version < 8 {
        transaction.execute_batch(
            "ALTER TABLE experiment_batches ADD COLUMN kind TEXT NOT NULL DEFAULT 'dataset';
             ALTER TABLE experiment_batches ADD COLUMN space_id TEXT;
             ALTER TABLE experiment_jobs ADD COLUMN trial_parameters TEXT;",
        )?;
    }
    if version < 9 {
        transaction.execute_batch(
            "ALTER TABLE experiment_batches ADD COLUMN search_source TEXT;
             ALTER TABLE experiment_batches ADD COLUMN search_seed INTEGER;",
        )?;
    }
    if version < 10 {
        transaction.execute_batch(
            "ALTER TABLE experiment_batches ADD COLUMN search_method TEXT;
             ALTER TABLE experiment_jobs ADD COLUMN search_value REAL;",
        )?;
    }
    if version < 11 {
        transaction.execute(
            "ALTER TABLE experiment_jobs ADD COLUMN search_drawdown REAL",
            [],
        )?;
    }
    if version < 12 {
        transaction.execute(
            "CREATE INDEX experiment_jobs_by_batch ON experiment_jobs (batch_id, id)",
            [],
        )?;
    }
    if version < 13 {
        transaction.execute(
            "ALTER TABLE experiment_jobs ADD COLUMN search_worst_window_return REAL",
            [],
        )?;
    }
    if version < 14 {
        transaction.execute_batch(
            "CREATE TABLE experiment_templates (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE COLLATE NOCASE,
                config TEXT NOT NULL CHECK(length(CAST(config AS BLOB)) <= 65536),
                wall_seconds INTEGER NOT NULL,
                address_space_mib INTEGER NOT NULL,
                source_job INTEGER NOT NULL REFERENCES experiment_jobs(id),
                created_at INTEGER NOT NULL DEFAULT (unixepoch())
             );
             ALTER TABLE experiment_jobs ADD COLUMN template_id INTEGER REFERENCES experiment_templates(id);",
        )?;
    }
    if version < 15 {
        transaction.execute(
            "ALTER TABLE experiment_jobs ADD COLUMN recovery_mode TEXT
             CHECK (recovery_mode IN ('pending','checkpoint','replay'))",
            [],
        )?;
    }
    if version < 16 {
        transaction.execute_batch(
            "CREATE TABLE historical_replay_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL CHECK(length(name) BETWEEN 1 AND 80),
                dataset_id TEXT NOT NULL CHECK(length(dataset_id) = 64),
                start_ms INTEGER NOT NULL CHECK(start_ms BETWEEN 0 AND 9007199254740991),
                strategy_id TEXT CHECK(strategy_id = 'buy-hold' OR length(strategy_id) = 64),
                position INTEGER NOT NULL CHECK(position BETWEEN 0 AND 20000),
                clock_ms INTEGER CHECK(clock_ms BETWEEN 0 AND 9007199254740991),
                submissions TEXT NOT NULL CHECK(length(CAST(submissions AS BLOB)) <= 65536),
                saved_at INTEGER NOT NULL DEFAULT (unixepoch()) CHECK(saved_at BETWEEN 0 AND 253402300799)
            );",
        )?;
    }
    if version < 17 {
        transaction.execute(
            "ALTER TABLE historical_replay_sessions ADD COLUMN parent_id INTEGER
             REFERENCES historical_replay_sessions(id)",
            [],
        )?;
    }
    transaction.pragma_update(None, "user_version", VERSION)?;
    transaction.commit()?;
    Ok(())
}
