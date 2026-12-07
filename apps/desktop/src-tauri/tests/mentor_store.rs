use quanta_desktop_host::{
    catalog::Catalog,
    mentor::{Delivery, Mentor},
};
use rusqlite::Connection;
use std::{fs, os::unix::fs::PermissionsExt, sync::Arc};

#[test]
fn opens_separate_live_and_loopback_histories_and_recovers_interrupted_output() {
    let base = tempfile::tempdir().unwrap();
    let directory = base.path().join("private");
    let catalog = Arc::new(Catalog::open(&directory).unwrap());
    let live = Mentor::open(Arc::clone(&catalog), false).unwrap();
    let mock = Mentor::open(Arc::clone(&catalog), true).unwrap();
    assert!(Mentor::open(Arc::clone(&catalog), true).is_err());
    assert!(live.snapshot().unwrap().is_empty());
    assert!(mock.snapshot().unwrap().is_empty());
    let db = Connection::open(directory.join("catalog.sqlite3")).unwrap();
    db.execute_batch(
        "INSERT INTO mentor_turns (scope, id, prompt, answer, delivery, fixture)
         VALUES ('loopback', 1, 'First question', 'First reply', 'complete', 0),
                ('loopback', 2, 'Second question', 'Partial reply', 'streaming', 1),
                ('live', 1, 'Live integration fixture', 'Live test reply', 'complete', 0);",
    )
    .unwrap();
    let session = |scope: &str| {
        db.query_row(
            "SELECT routing_id FROM mentor_sessions WHERE scope = ?1",
            [scope],
            |row| row.get::<_, String>(0),
        )
        .unwrap()
    };
    let first_id = session("loopback");
    assert_ne!(first_id, session("live"));
    drop(mock);
    drop(live);
    let reopened = Mentor::open(Arc::clone(&catalog), true).unwrap();
    let turns = reopened.snapshot().unwrap();
    assert_eq!(turns.len(), 2);
    assert_eq!(turns[0].delivery, Delivery::Complete);
    assert_eq!(turns[1].delivery, Delivery::Interrupted);
    assert!(turns[1].included_fixture);
    assert_eq!(turns[1].answer, "Partial reply");
    assert_eq!(session("loopback"), first_id);
    assert_eq!(
        Mentor::open(catalog, false).unwrap().snapshot().unwrap()[0].prompt,
        "Live integration fixture"
    );
    assert_eq!(
        fs::metadata(directory.join("catalog.sqlite3"))
            .unwrap()
            .permissions()
            .mode()
            & 0o777,
        0o600
    );
}
