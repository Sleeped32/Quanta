use super::*;
use std::{
    fs,
    io::Write,
    os::unix::{fs::symlink, net::UnixStream},
    thread,
};

#[test]
fn partial_and_oversized_frames_are_distinguished_from_clean_eof() {
    for (bytes, expected) in [
        (vec![], None),
        (vec![0, 0], Some(io::ErrorKind::UnexpectedEof)),
        (vec![0, 0, 0, 3, b'{'], Some(io::ErrorKind::UnexpectedEof)),
        (vec![0, 0, 0, 0], Some(io::ErrorKind::InvalidData)),
        (
            (65_537_u32).to_be_bytes().to_vec(),
            Some(io::ErrorKind::InvalidData),
        ),
        (vec![0, 0, 0, 1, 0xff], Some(io::ErrorKind::InvalidData)),
    ] {
        let (test, mut peer) = UnixStream::pair().unwrap();
        let mut wire = Wire::socket(test).unwrap();
        peer.write_all(&bytes).unwrap();
        drop(peer);
        let result = wire.receive::<serde_json::Value>(Instant::now() + TIMEOUT);
        match expected {
            Some(kind) => assert_eq!(result.unwrap_err().kind(), kind),
            None => assert_eq!(result.unwrap(), None),
        }
    }
}

#[test]
fn a_fragmented_valid_frame_is_reassembled() {
    let (test, mut peer) = UnixStream::pair().unwrap();
    let mut wire = Wire::socket(test).unwrap();
    let writer = thread::spawn(move || {
        let body = br#"{"value":7}"#;
        peer.write_all(&(body.len() as u32).to_be_bytes()[..2])
            .unwrap();
        thread::sleep(Duration::from_millis(10));
        peer.write_all(&(body.len() as u32).to_be_bytes()[2..])
            .unwrap();
        for part in body.chunks(3) {
            peer.write_all(part).unwrap();
            thread::sleep(Duration::from_millis(3));
        }
    });
    let result = wire
        .receive::<serde_json::Value>(Instant::now() + TIMEOUT)
        .unwrap();
    assert_eq!(result, Some(serde_json::json!({"value": 7})));
    writer.join().unwrap();
}

#[test]
fn a_blocked_write_respects_its_deadline() {
    let (test, _unread) = UnixStream::pair().unwrap();
    let mut wire = Wire::socket(test).unwrap();
    let error = wire
        .write(
            &vec![0; 1024 * 1024],
            Instant::now() + Duration::from_millis(80),
        )
        .unwrap_err();
    assert_eq!(error.kind(), io::ErrorKind::TimedOut);
}

#[test]
fn unfinished_frame_times_out_even_while_bytes_trickle_in() {
    let (test, mut peer) = UnixStream::pair().unwrap();
    let mut wire = Wire::socket(test).unwrap();
    let writer = thread::spawn(move || {
        peer.write_all(&128_u32.to_be_bytes()).unwrap();
        for _ in 0..50 {
            if peer.write_all(b"x").is_err() {
                break;
            }
            thread::sleep(Duration::from_millis(5));
        }
    });
    let start = Instant::now();
    let error = wire
        .receive::<serde_json::Value>(start + Duration::from_millis(80))
        .unwrap_err();
    assert_eq!(error.kind(), io::ErrorKind::TimedOut);
    assert!(start.elapsed() < Duration::from_millis(235));
    drop(wire);
    writer.join().unwrap();
}

#[test]
fn socket_credentials_include_the_expected_child_identity() {
    let (host, _peer) = UnixStream::pair().unwrap();
    let own_pid = std::process::id();
    assert!(is_child(&host, own_pid).unwrap());
    assert!(!is_child(&host, own_pid + 1).unwrap());
}

#[test]
fn artifact_reference_rejects_bad_identity_size_hash_and_links() {
    let directory = tempfile::tempdir().unwrap();
    let path = directory.path().join("fixture.bin");
    let data = b"test";
    let valid = Artifact {
        artifact_id: "fixture-v1".into(),
        size: 4,
        sha256: "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08".into(),
    };
    fs::write(&path, data).unwrap();
    assert!(verify_artifact(directory.path(), &valid).is_ok());
    for invalid in [
        Artifact {
            artifact_id: "../local-file".into(),
            ..valid.clone()
        },
        Artifact {
            size: 7,
            ..valid.clone()
        },
        Artifact {
            sha256: "0".repeat(64),
            ..valid.clone()
        },
    ] {
        assert!(verify_artifact(directory.path(), &invalid).is_err());
    }
    fs::rename(&path, directory.path().join("original")).unwrap();
    symlink("original", &path).unwrap();
    assert!(verify_artifact(directory.path(), &valid).is_err());
    fs::remove_file(&path).unwrap();
    fs::hard_link(directory.path().join("original"), &path).unwrap();
    assert!(verify_artifact(directory.path(), &valid).is_err());
}

#[test]
#[ignore = "requires the pinned Quanta Lab Python, set QUANTA_LAB_TEST_PYTHON"]
fn native_python_contract_and_transport_measurements() {
    let python = PathBuf::from(std::env::var_os("QUANTA_LAB_TEST_PYTHON").unwrap());
    for run in 0..3 {
        let result = compare(&python, run % 2 != 0, &AtomicBool::new(false)).unwrap();
        println!("{}", serde_json::to_string(&result).unwrap());
    }
    for transport in [Transport::Streams, Transport::Socket] {
        for (bytes, expected) in [
            (vec![0, 0, 0, 0], 60),
            ((65_537_u32).to_be_bytes().to_vec(), 60),
            (vec![0, 0, 0, 1, 0xff], 60),
            (vec![0, 0, 0, 1, b'{'], 60),
            (vec![0, 0, 0, 2, b'{', b'}'], 60),
            (vec![0, 0, 0, 8, b'{'], 60),
            (vec![0, 0], 60),
            (vec![], 0),
        ] {
            let mut peer = Peer::launch(&python, transport).unwrap();
            assert_eq!(
                fs::metadata(peer.root.path()).unwrap().mode() & 0o777,
                0o700
            );
            peer.wire().write(&bytes, Instant::now() + TIMEOUT).unwrap();
            assert_eq!(peer.disconnect().unwrap().code(), Some(expected));
        }

        let mut peer = Peer::launch(&python, transport).unwrap();
        peer.request(Command::Echo { value: 7 })
            .unwrap()
            .check(Outcome::Error(ErrorCode::HandshakeRequired), &[])
            .unwrap();
        peer.request(Command::Hello { versions: vec![99] })
            .unwrap()
            .check(Outcome::Error(ErrorCode::UnsupportedVersion), &[])
            .unwrap();
        peer.request(Command::Hello { versions: vec![1] }).unwrap();
        peer.child.kill().unwrap();
        assert!(peer
            .wire()
            .receive::<Incoming>(Instant::now() + TIMEOUT)
            .unwrap()
            .is_none());
        assert!(!peer.disconnect().unwrap().success());
    }
}
