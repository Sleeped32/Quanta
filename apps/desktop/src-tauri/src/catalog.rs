//! Private SQLite metadata shared by the native application's features.

use rusqlite::{
    Connection, OpenFlags, TransactionBehavior,
    backup::{Backup, StepResult},
};
use std::{
    error::Error,
    fs::{self, DirBuilder, OpenOptions},
    io,
    os::unix::fs::{DirBuilderExt, MetadataExt, OpenOptionsExt},
    path::{Path, PathBuf},
    sync::{Mutex, MutexGuard},
    time::Duration,
};

pub const VERSION: u32 = 2;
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
    transaction.pragma_update(None, "user_version", VERSION)?;
    transaction.commit()?;
    Ok(())
}
