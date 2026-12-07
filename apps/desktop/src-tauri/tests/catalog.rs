use quanta_desktop_host::catalog::{Catalog, VERSION};
use rusqlite::Connection;
use std::{fs, os::unix::fs::PermissionsExt};

#[test]
fn fresh_catalog_migrates_and_a_backup_restores_into_a_separate_profile() {
    let base = tempfile::tempdir().unwrap();
    let source = base.path().join("source");
    let backup = base.path().join("backup");
    let restore = base.path().join("restore");
    let catalog = Catalog::open(&source).unwrap();
    assert_eq!(catalog.version().unwrap(), VERSION);
    let db = Connection::open(source.join("catalog.sqlite3")).unwrap();
    db.execute(
        "INSERT INTO catalog_metadata VALUES ('fixture', 'before')",
        [],
    )
    .unwrap();

    catalog.backup_to(&backup).unwrap();
    assert!(catalog.backup_to(&backup).is_err());
    db.execute("UPDATE catalog_metadata SET value = 'after'", [])
        .unwrap();
    Catalog::open(&backup).unwrap().backup_to(&restore).unwrap();

    let restored = Connection::open(restore.join("catalog.sqlite3")).unwrap();
    let value: String = restored
        .query_row(
            "SELECT value FROM catalog_metadata WHERE key = 'fixture'",
            [],
            |row| row.get(0),
        )
        .unwrap();
    assert_eq!(value, "before");
    assert_eq!(Catalog::open(&restore).unwrap().version().unwrap(), VERSION);
    assert_eq!(
        fs::metadata(restore.join("catalog.sqlite3"))
            .unwrap()
            .permissions()
            .mode()
            & 0o777,
        0o600
    );
}

#[test]
fn upgrades_v1_preserving_records_and_refuses_newer_or_unsafe_catalogs() {
    let base = tempfile::tempdir().unwrap();
    let data = base.path().join("catalog");
    fs::create_dir(&data).unwrap();
    fs::set_permissions(&data, fs::Permissions::from_mode(0o700)).unwrap();
    let file = data.join("catalog.sqlite3");
    let old = Connection::open(&file).unwrap();
    fs::set_permissions(&file, fs::Permissions::from_mode(0o600)).unwrap();
    old.execute_batch(
        "CREATE TABLE catalog_metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
        INSERT INTO catalog_metadata VALUES ('legacy', 'preserved');
        PRAGMA user_version = 1;",
    )
    .unwrap();

    assert_eq!(Catalog::open(&data).unwrap().version().unwrap(), VERSION);
    let value: String = old
        .query_row(
            "SELECT value FROM catalog_metadata WHERE key='legacy'",
            [],
            |row| row.get(0),
        )
        .unwrap();
    assert_eq!(value, "preserved");
    old.pragma_update(None, "user_version", 999).unwrap();
    assert!(Catalog::open(&data).is_err());
    assert_eq!(
        old.pragma_query_value(None, "user_version", |row| row.get::<_, u32>(0))
            .unwrap(),
        999
    );

    let link = base.path().join("linked");
    std::os::unix::fs::symlink(&data, &link).unwrap();
    assert!(Catalog::open(&link).is_err());
}

#[test]
fn a_failed_upgrade_rolls_back_without_changing_existing_metadata() {
    let base = tempfile::tempdir().unwrap();
    let data = base.path().join("catalog");
    fs::create_dir(&data).unwrap();
    fs::set_permissions(&data, fs::Permissions::from_mode(0o700)).unwrap();
    let file = data.join("catalog.sqlite3");
    let db = Connection::open(&file).unwrap();
    fs::set_permissions(&file, fs::Permissions::from_mode(0o600)).unwrap();
    db.execute_batch(
        "CREATE TABLE catalog_metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
        CREATE TABLE jobs_by_state (note TEXT);
        INSERT INTO jobs_by_state VALUES ('legacy');
        PRAGMA user_version = 1;",
    )
    .unwrap();

    assert!(Catalog::open(&data).is_err());
    assert_eq!(
        db.pragma_query_value(None, "user_version", |row| row.get::<_, u32>(0))
            .unwrap(),
        1
    );
    let objects: i64 = db
        .query_row(
            "SELECT count(*) FROM sqlite_schema WHERE name = 'jobs'",
            [],
            |row| row.get(0),
        )
        .unwrap();
    assert_eq!(objects, 0);
    let value: String = db
        .query_row("SELECT note FROM jobs_by_state", [], |row| row.get(0))
        .unwrap();
    assert_eq!(value, "legacy");
}
