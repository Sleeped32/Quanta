use quanta_desktop_host::diagnostics::{Code, Journal};
use std::{fs, os::unix::fs::PermissionsExt};

#[test]
fn diagnostics_are_structured_private_and_bounded_across_reopen() {
    let dir = tempfile::tempdir().unwrap();
    let path = dir.path().join("diagnostics");
    let journal = Journal::open(&path).unwrap();
    for _ in 0..140 {
        journal.record(Code::PythonUnavailable).unwrap();
    }
    let reopened = Journal::open(&path).unwrap();
    let entries = reopened.recent().unwrap();
    assert_eq!(entries.len(), 128);
    assert_eq!(entries.first().unwrap().id, 140);
    assert_eq!(entries.last().unwrap().id, 13);
    let file = path.join("events.json");
    assert_eq!(
        fs::metadata(&file).unwrap().permissions().mode() & 0o777,
        0o600
    );
    let raw = fs::read_to_string(file).unwrap();
    assert!(raw.contains("pythonUnavailable"));
    assert!(!raw.contains("Check the configured interpreter"));
}

#[test]
fn arbitrary_fields_or_secrets_from_an_invalid_record_are_never_returned() {
    let dir = tempfile::tempdir().unwrap();
    let path = dir.path().join("diagnostics");
    let journal = Journal::open(&path).unwrap();
    journal.record(Code::DesktopOpened).unwrap();
    fs::write(
        path.join("events.json"),
        r#"[{"id":1,"at":1,"code":"desktopOpened","prompt":"fixture-private-credential"}]"#,
    )
    .unwrap();
    assert!(journal.recent().is_err());
    let error = journal.recent().unwrap_err().to_string();
    assert!(!error.contains("fixture-private-credential"));
}
