use super::{
    invalid_data, verify_artifact, Capability, Command, ErrorCode, Event, JobStatus, Outcome, Peer,
    Reply, Transport, ARTIFACT_SIZE, VERSION,
};
use serde::Serialize;
use serde_json::json;
use std::{
    io,
    path::Path,
    sync::atomic::{AtomicBool, Ordering},
    time::Instant,
};

const ECHO_SAMPLES: u32 = 1000;
const ARTIFACT_SHA256: &str = "7d212b9c884f5c77896de960ae17cc341cda43b14d6a971f34ca29ebd4badf7f";

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Report {
    streams: Measurements,
    socket: Measurements,
    artifact_bytes: u64,
    echo_samples: u32,
    artifact_sha256: &'static str,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct Measurements {
    handshake_ms: f64,
    echo_p50_us: f64,
    echo_p95_us: f64,
    echo_max_us: f64,
    artifact_ms: f64,
}

pub(super) fn compare(
    python: &Path,
    socket_first: bool,
    stopping: &AtomicBool,
) -> io::Result<Report> {
    if !python.is_absolute() {
        return Err(io::Error::new(
            io::ErrorKind::InvalidInput,
            "Set an absolute QUANTA_LAB_PYTHON path.",
        ));
    }
    let run = |transport| measure(python, transport, stopping);
    let (streams, socket) = if socket_first {
        let socket = run(Transport::Socket)?;
        (run(Transport::Streams)?, socket)
    } else {
        (run(Transport::Streams)?, run(Transport::Socket)?)
    };
    Ok(Report {
        streams,
        socket,
        artifact_bytes: ARTIFACT_SIZE,
        echo_samples: ECHO_SAMPLES,
        artifact_sha256: ARTIFACT_SHA256,
    })
}

fn measure(python: &Path, transport: Transport, stopping: &AtomicBool) -> io::Result<Measurements> {
    if stopping.load(Ordering::Relaxed) {
        return Err(io::Error::other(
            "IPC comparison cancelled during app exit.",
        ));
    }
    let started = Instant::now();
    let mut peer = Peer::launch(python, transport)?;
    peer.request(Command::Hello {
        versions: vec![99, VERSION],
    })?
    .check(
        Outcome::Reply(Reply::Hello {
            version: VERSION,
            capabilities: vec![
                Capability::Echo,
                Capability::Jobs,
                Capability::Stream,
                Capability::Artifact,
            ],
        }),
        &[],
    )?;
    let handshake_ms = started.elapsed().as_secs_f64() * 1000.0;
    let mut echoes = Vec::with_capacity(ECHO_SAMPLES as usize);
    for value in 0..ECHO_SAMPLES {
        if stopping.load(Ordering::Relaxed) {
            return Err(io::Error::other(
                "IPC comparison cancelled during app exit.",
            ));
        }
        let start = Instant::now();
        peer.request(Command::Echo { value })?
            .check(Outcome::Reply(Reply::Echo { value }), &[])?;
        echoes.push(start.elapsed().as_secs_f64() * 1_000_000.0);
    }
    echoes.sort_by(f64::total_cmp);

    check_jobs_and_stream(&mut peer)?;
    let started = Instant::now();
    let artifact = peer.request(Command::Artifact)?;
    let Outcome::Reply(Reply::Artifact { reference }) = artifact.outcome else {
        return Err(invalid_data("Expected a typed artifact reference."));
    };
    if !artifact.events.is_empty()
        || reference.size != ARTIFACT_SIZE
        || reference.sha256 != ARTIFACT_SHA256
    {
        return Err(invalid_data("Wrong synthetic artifact identity."));
    }
    verify_artifact(peer.root.path(), &reference)?;
    let artifact_ms = started.elapsed().as_secs_f64() * 1000.0;
    if !peer.disconnect()?.success() {
        return Err(io::Error::other("Python IPC peer did not exit cleanly."));
    }
    Ok(Measurements {
        handshake_ms,
        echo_p50_us: (echoes[499] + echoes[500]) / 2.0,
        echo_p95_us: echoes[949],
        echo_max_us: echoes[999],
        artifact_ms,
    })
}

fn check_jobs_and_stream(peer: &mut Peer) -> io::Result<()> {
    peer.send_request(99, json!({"op": "echo", "value": 0}))?
        .check(Outcome::Error(ErrorCode::UnsupportedVersion), &[])?;
    peer.send_request(VERSION, json!({"op": "not_supported"}))?
        .check(Outcome::Error(ErrorCode::UnknownOperation), &[])?;
    peer.send_request(VERSION, json!({"op": "echo", "value": true}))?
        .check(Outcome::Error(ErrorCode::InvalidPayload), &[])?;

    let job = peer.last_id + 1;
    peer.request(Command::Start { steps: 3 })?.check(
        Outcome::Reply(Reply::Job {
            job,
            status: JobStatus::Running,
        }),
        &[],
    )?;
    for sequence in 1..=2 {
        peer.request(Command::Step { job })?.check(
            Outcome::Reply(Reply::Job {
                job,
                status: JobStatus::Running,
            }),
            &[Event::Progress {
                job,
                sequence,
                total: 3,
            }],
        )?;
    }
    for command in [
        Command::Cancel { job },
        Command::Cancel { job },
        Command::Step { job },
    ] {
        peer.request(command)?.check(
            Outcome::Reply(Reply::Job {
                job,
                status: JobStatus::Cancelled,
            }),
            &[],
        )?;
    }
    let job = peer.last_id + 1;
    peer.request(Command::Start { steps: 1 })?.check(
        Outcome::Reply(Reply::Job {
            job,
            status: JobStatus::Running,
        }),
        &[],
    )?;
    peer.request(Command::Step { job })?.check(
        Outcome::Reply(Reply::Job {
            job,
            status: JobStatus::Complete,
        }),
        &[Event::Progress {
            job,
            sequence: 1,
            total: 1,
        }],
    )?;
    peer.request(Command::Cancel { job })?.check(
        Outcome::Reply(Reply::Job {
            job,
            status: JobStatus::Complete,
        }),
        &[],
    )?;

    let pages = 4;
    let events: Vec<_> = (0..pages)
        .map(|page| Event::Page {
            sequence: page + 1,
            values: (u32::from(page) * 3..u32::from(page + 1) * 3).collect(),
        })
        .collect();
    peer.request(Command::Stream { pages })?
        .check(Outcome::Reply(Reply::Stream { pages }), &events)
}
