use super::provider::{catalog, Decoder, StreamEvent};
use serde_json::json;

#[test]
fn catalog_filters_api_family_and_modalities() {
    let result = catalog(json!({"data":[
        {"id":"valid","type":"chat","modalities":{"input":["text"],"output":["text"]},
         "api":{"chat-completions":{}},
         "capabilities":{"reasoning":{"supported":true,"effort":["low","odd"]},"structured_output":true}},
        {"id":"responses","type":"chat","modalities":{"input":["text"],"output":["text"]},
         "api":{"responses":{}}},
        {"id":"decisions","type":"decision","api":{"chat-completions":{}}}
    ]})).unwrap();
    assert_eq!(result.len(), 1);
    assert_eq!(result[0].id, "valid");
    assert_eq!(result[0].effort, ["low"]);
    assert!(result[0].structured);
}

#[test]
fn sse_survives_fragmentation_crlf_utf8_and_reasoning_redaction() {
    let bytes = "data: {\"choices\":[{\"index\":0,\"delta\":{\"content\":\"café\",\"reasoning_content\":\"private\"}}]}\r\n\r\ndata: {\"choices\":[{\"index\":0,\"delta\":{},\"finish_reason\":\"stop\"}]}\n\ndata: [DONE]\n\n";
    let mut decoder = Decoder::default();
    let mut seen = Vec::new();
    for part in bytes.as_bytes().chunks(1) {
        decoder
            .feed(part, |event| {
                seen.push(event);
                Ok(())
            })
            .unwrap();
    }
    assert_eq!(
        seen,
        [
            StreamEvent::Reasoning,
            StreamEvent::Text("café".into()),
            StreamEvent::Done,
        ]
    );
}

#[test]
fn malformed_events_and_tool_requests_are_rejected() {
    for bad in [
        "data: bad\n\n",
        "data: {\"choices\":[{\"index\":0,\"delta\":{\"tool_calls\":[{}]}}]}\n\n",
        "data: [DONE]\n\n",
    ] {
        assert!(Decoder::default().feed(bad.as_bytes(), |_| Ok(())).is_err());
    }
}

use super::{messages, ChatRequest, Delivery, GoRuntime, Options, Turn, DEMO};
use std::{
    fs,
    io::{BufRead, BufReader, Read, Write},
    net::{TcpListener, TcpStream},
    os::unix::fs::PermissionsExt,
    path::Path,
    thread,
    time::Duration,
};

fn mock_server(handler: impl FnOnce(TcpStream) + Send + 'static) -> (u16, thread::JoinHandle<()>) {
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let port = listener.local_addr().unwrap().port();
    let task = thread::spawn(move || {
        let (socket, _) = listener.accept().unwrap();
        socket
            .set_read_timeout(Some(Duration::from_secs(5)))
            .unwrap();
        handler(socket);
    });
    (port, task)
}

fn read_request(socket: &mut TcpStream) -> (String, serde_json::Value) {
    let mut reader = BufReader::new(socket);
    let mut headers = String::new();
    loop {
        let mut line = String::new();
        assert_ne!(reader.read_line(&mut line).unwrap(), 0);
        headers.push_str(&line);
        if line == "\r\n" {
            break;
        }
    }
    let length = headers
        .lines()
        .find_map(|line| {
            line.to_ascii_lowercase()
                .strip_prefix("content-length:")
                .map(|length| length.trim().parse::<usize>().unwrap())
        })
        .unwrap_or(0);
    let mut bytes = vec![0; length];
    reader.read_exact(&mut bytes).unwrap();
    let body = if bytes.is_empty() {
        serde_json::Value::Null
    } else {
        serde_json::from_slice(&bytes).unwrap()
    };
    (headers, body)
}

fn reply(socket: &mut TcpStream, status: &str, content_type: &str, content: &str) {
    write!(
        socket,
        "HTTP/1.1 {status}\r\nContent-Type: {content_type}\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{content}",
        content.len()
    ).unwrap();
    socket.flush().unwrap();
}

fn options(demo: bool) -> Options {
    Options {
        model: "mock-text".into(),
        effort: None,
        demo,
        structured: false,
    }
}

fn enable_model(app: &GoRuntime) {
    app.lock().unwrap().models = vec![super::provider::Model {
        id: "mock-text".into(),
        effort: vec!["low".into()],
        structured: true,
    }];
}

fn request(prompt: &str) -> ChatRequest {
    ChatRequest::Send {
        prompt: prompt.to_owned(),
        options: options(false),
    }
}

fn runtime(path: &Path, port: u16) -> GoRuntime {
    let app = GoRuntime::new(path.to_owned(), path.join("unused.key"), Some(port));
    enable_model(&app);
    app
}

#[test]
fn public_shape_discovery_routes_to_catalog_and_never_sends_live_key_to_mock() {
    let (port, server) = mock_server(|mut socket| {
        let (headers, body) = read_request(&mut socket);
        assert!(headers.starts_with("GET /inference/go/v1/models HTTP/1.1"));
        assert!(headers
            .to_ascii_lowercase()
            .contains("authorization: bearer quanta-local-mock"));
        assert!(body.is_null());
        reply(
            &mut socket,
            "200 OK",
            "application/json",
            r#"{"data":[{"id":"mock-text","type":"chat","modalities":{"input":["text"],"output":["text"]},"api":{"chat-completions":{}}}]}"#,
        );
    });
    let scratch = tempfile::tempdir().unwrap();
    let key = scratch.path().join("unused.key");
    fs::write(&key, "distinct-test-key").unwrap();
    fs::set_permissions(&key, fs::Permissions::from_mode(0o600)).unwrap();
    let app = runtime(scratch.path(), port);
    let models = tauri::async_runtime::block_on(app.provider.models()).unwrap();
    assert_eq!(models[0].id, "mock-text");
    server.join().unwrap();
}

#[test]
fn structured_request_shares_only_selected_demo_and_persists_complete_turn() {
    let (port, server) = mock_server(|mut socket| {
        let (headers, body) = read_request(&mut socket);
        assert!(headers.starts_with("POST /inference/go/openai/v1/chat/completions HTTP/1.1"));
        assert_eq!(body["model"], "mock-text");
        assert_eq!(body["reasoning_effort"], "low");
        assert_eq!(body["response_format"]["type"], "json_schema");
        assert!(body["tools"].is_null());
        assert_eq!(
            body["messages"],
            json!([
                {"role":"system","content":DEMO},{"role":"user","content":"Summarize fixture"}
            ])
        );
        reply(&mut socket, "200 OK", "text/event-stream",
            "data: {\"choices\":[{\"index\":0,\"delta\":{\"content\":\"{\\\"summary\\\":\\\"10 candles\\\"}\",\"reasoning_content\":\"not persisted\"}}]}\n\ndata: {\"choices\":[{\"index\":0,\"delta\":{},\"finish_reason\":\"stop\"}]}\n\ndata: [DONE]\n\n");
    });
    let scratch = tempfile::tempdir().unwrap();
    let app = runtime(scratch.path(), port);
    let mut selected = options(true);
    selected.effort = Some("low".into());
    selected.structured = true;
    let result = tauri::async_runtime::block_on(app.chat(
        ChatRequest::Send {
            prompt: "Summarize fixture".into(),
            options: selected,
        },
        |_| Ok(()),
    ))
    .unwrap();
    assert_eq!(result.delivery, Delivery::Complete);
    assert!(result.reasoning_seen);
    assert_eq!(result.answer, r#"{"summary":"10 candles"}"#);
    drop(app);
    let restored = runtime(scratch.path(), port);
    let session = restored.lock().unwrap();
    assert_eq!(session.turns[0].answer, result.answer);
    let file = restored.path.clone();
    assert_eq!(
        fs::metadata(&file).unwrap().permissions().mode() & 0o777,
        0o600
    );
    let disk = fs::read_to_string(file).unwrap();
    assert!(!disk.contains("not persisted") && !disk.contains("quanta-local-mock"));
    server.join().unwrap();
}

fn routing_header(headers: &str) -> Option<&str> {
    headers.lines().find_map(|line| {
        let (name, value) = line.split_once(':')?;
        name.eq_ignore_ascii_case("x-opencode-session")
            .then(|| value.trim())
    })
}

#[test]
fn retry_preserves_selection_and_does_not_duplicate_a_turn() {
    let (first_session, received_session) = std::sync::mpsc::channel();
    let (port, server) = mock_server(move |mut socket| {
        let (headers, body) = read_request(&mut socket);
        let session = routing_header(&headers).expect("documented Go routing header");
        assert!(session.strip_prefix("ses_").is_some_and(|id| {
            id.len() == 32 && id.bytes().all(|byte| byte.is_ascii_hexdigit())
        }));
        first_session.send(session.to_owned()).unwrap();
        assert_eq!(body["messages"][0]["content"], DEMO);
        reply(
            &mut socket,
            "429 Too Many Requests",
            "application/json",
            "private provider body",
        );
    });
    let scratch = tempfile::tempdir().unwrap();
    let app = runtime(scratch.path(), port);
    let original = tauri::async_runtime::block_on(app.chat(
        ChatRequest::Send {
            prompt: "same scope".into(),
            options: options(true),
        },
        |_| Ok(()),
    ))
    .unwrap();
    assert_eq!(original.delivery, Delivery::Failed);
    assert!(original.error.as_deref().unwrap().contains("rate limit"));
    assert!(!original.error.unwrap().contains("private provider body"));
    server.join().unwrap();
    let original_session = received_session.recv().unwrap();
    let (port, retry_server) = mock_server(move |mut socket| {
        let (headers, body) = read_request(&mut socket);
        assert_eq!(routing_header(&headers), Some(original_session.as_str()));
        assert_eq!(
            body["messages"],
            json!([
                {"role":"system","content":DEMO},{"role":"user","content":"same scope"}
            ])
        );
        reply(&mut socket, "200 OK", "text/event-stream",
            "data: {\"choices\":[{\"index\":0,\"delta\":{\"content\":\"done\"},\"finish_reason\":\"stop\"}]}\n\ndata: [DONE]\n\n");
    });
    drop(app);
    let restarted = runtime(scratch.path(), port);
    let result =
        tauri::async_runtime::block_on(restarted.chat(ChatRequest::Retry, |_| Ok(()))).unwrap();
    assert_eq!(result.delivery, Delivery::Complete);
    assert_eq!(result.id, original.id);
    assert_eq!(restarted.lock().unwrap().turns.len(), 1);
    assert!(
        matches!(restarted.start(ChatRequest::Retry), Err(error) if error.contains("unsuccessful"))
    );
    retry_server.join().unwrap();
}

#[test]
fn cancel_drops_stream_and_persists_the_visible_partial() {
    let (port, server) = mock_server(|mut socket| {
        let (_, body) = read_request(&mut socket);
        assert_eq!(
            body["messages"],
            json!([{"role":"user","content":"stop example"}])
        );
        write!(socket,
            "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nConnection: close\r\n\r\ndata: {{\"choices\":[{{\"index\":0,\"delta\":{{\"content\":\"partial\"}}}}]}}\n\n"
        ).unwrap();
        socket.flush().unwrap();
        let mut byte = [0];
        assert_eq!(socket.read(&mut byte).unwrap(), 0);
    });
    let scratch = tempfile::tempdir().unwrap();
    let app = runtime(scratch.path(), port);
    let result = tauri::async_runtime::block_on(app.chat(request("stop example"), |turn| {
        if !turn.answer.is_empty() {
            app.cancel(Some(turn.id)).unwrap();
        }
        Ok(())
    }))
    .unwrap();
    assert_eq!(result.delivery, Delivery::Cancelled);
    assert_eq!(result.answer, "partial");
    drop(app);
    let restored = runtime(scratch.path(), port);
    assert_eq!(restored.lock().unwrap().turns[0].answer, "partial");
    server.join().unwrap();
}

#[test]
fn completed_context_only_and_interrupted_recovery() {
    let scratch = tempfile::tempdir().unwrap();
    let app = runtime(scratch.path(), 9);
    let (turn, _, _receiver) = app.start(request("in progress")).unwrap();
    drop(app);
    let restarted = runtime(scratch.path(), 9);
    assert_eq!(
        restarted.lock().unwrap().turns[0].delivery,
        Delivery::Interrupted
    );
    let prior = [
        Turn {
            delivery: Delivery::Complete,
            prompt: "first question".into(),
            answer: "first answer".into(),
            ..turn.clone()
        },
        Turn {
            delivery: Delivery::Failed,
            answer: "private partial".into(),
            ..turn
        },
    ];
    assert_eq!(
        messages(&prior, "follow-up", &options(false)),
        json!([
            {"role":"user","content":"first question"},
            {"role":"assistant","content":"first answer"},
            {"role":"user","content":"follow-up"}
        ])
        .as_array()
        .unwrap()
        .clone()
    );
}

#[test]
fn status_mapping_and_structured_rejection_are_redacted() {
    for (code, term) in [
        (401, "key"),
        (403, "subscription"),
        (402, "quota"),
        (404, "Refresh"),
        (429, "rate limit"),
    ] {
        assert!(
            super::provider::status_message(reqwest::StatusCode::from_u16(code).unwrap())
                .contains(term)
        );
    }
    for invalid in [
        "not JSON",
        r#"{"summary":""}"#,
        r#"{"summary":"x","action":"write"}"#,
        r#"{"summary":"x","summary":"y"}"#,
    ] {
        assert!(super::provider::summary(invalid).is_err());
    }
}

#[test]
fn credential_file_permissions_and_missing_config_block_send() {
    let scratch = tempfile::tempdir().unwrap();
    let key = scratch.path().join("key");
    let app = GoRuntime::new(scratch.path().to_owned(), key.clone(), None);
    enable_model(&app);
    assert!(matches!(app.start(request("no key")), Err(error) if error.contains("key file")));
    fs::write(&key, "fixture-key").unwrap();
    fs::set_permissions(&key, fs::Permissions::from_mode(0o644)).unwrap();
    assert!(!app.provider.configured());
    fs::set_permissions(&key, fs::Permissions::from_mode(0o600)).unwrap();
    assert!(app.provider.configured());
    assert!(!app.path.exists());
}

#[test]
fn partial_eof_is_failed_and_refusal_body_is_never_displayed() {
    let (port, server) = mock_server(|mut socket| {
        let _ = read_request(&mut socket);
        reply(
            &mut socket,
            "200 OK",
            "text/event-stream",
            "data: {\"choices\":[{\"index\":0,\"delta\":{\"content\":\"unfinished\"}}]}\n\n",
        );
    });
    let scratch = tempfile::tempdir().unwrap();
    let app = runtime(scratch.path(), port);
    let result =
        tauri::async_runtime::block_on(app.chat(request("partial check"), |_| Ok(()))).unwrap();
    assert_eq!(result.delivery, Delivery::Failed);
    assert_eq!(result.answer, "unfinished");
    assert!(result.error.unwrap().contains("before completion"));
    server.join().unwrap();
}

#[test]
fn a_second_app_cannot_overwrite_the_active_transcript() {
    let scratch = tempfile::tempdir().unwrap();
    let active = runtime(scratch.path(), 9);
    let _first = active.start(request("first app")).unwrap();
    let other = runtime(scratch.path(), 9);
    assert!(
        matches!(other.start(request("second app")), Err(ref error) if error.contains("already open"))
    );
}

#[test]
fn legacy_transcript_keeps_the_original_turn_and_gains_one_private_routing_id() {
    let scratch = tempfile::tempdir().unwrap();
    let first = runtime(scratch.path(), 9);
    let (mut turn, _, _) = first.start(request("legacy prompt")).unwrap();
    turn.answer = "partial from the previous build".into();
    turn.delivery = Delivery::Failed;
    let path = first.path.clone();
    fs::write(&path, serde_json::to_vec(&vec![turn]).unwrap()).unwrap();
    drop(first);

    let migrated = runtime(scratch.path(), 9);
    let (retry, messages, _) = migrated.start(ChatRequest::Retry).unwrap();
    assert_eq!(retry.id, 1);
    assert_eq!(
        messages,
        vec![json!({"role":"user","content":"legacy prompt"})]
    );
    let assigned = migrated.routing_id;
    drop(migrated);

    let reopened = runtime(scratch.path(), 9);
    assert_eq!(reopened.routing_id, assigned);
    assert_eq!(
        reopened.lock().unwrap().turns[0].delivery,
        Delivery::Interrupted
    );
    let other = tempfile::tempdir().unwrap();
    assert_ne!(runtime(other.path(), 9).routing_id, assigned);
}

#[test]
fn empty_tool_fields_do_not_block_live_text() {
    let mut decoder = Decoder::default();
    let mut seen = Vec::new();
    let wire = concat!(
        "data: {\"choices\":[{\"index\":0,\"delta\":{\"content\":null,\"tool_calls\":null,\"function_call\":null}}]}\n\n",
        "data: {\"choices\":[{\"index\":0,\"delta\":{\"content\":\"answer\",\"tool_calls\":[]},\"finish_reason\":\"stop\"}]}\n\n",
        "data: [DONE]\n\n",
    );
    decoder
        .feed(wire.as_bytes(), |event| {
            seen.push(event);
            Ok(())
        })
        .unwrap();
    assert_eq!(
        seen,
        [StreamEvent::Text("answer".into()), StreamEvent::Done]
    );
}
