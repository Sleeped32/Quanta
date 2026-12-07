use quanta_desktop_host::go::{ChatError, Go, Message, Role, StreamUpdate};
use std::{
    io::{BufRead, BufReader, Read, Write},
    net::{TcpListener, TcpStream},
    num::NonZeroU16,
    sync::Arc,
    thread,
    time::Duration,
};
use uuid::Uuid;

const CATALOG: &str = r#"{"data":[{"id":"fixture-chat","type":"chat","api":{"chat-completions":{}},"modalities":{"input":["text"],"output":["text"]}},{"id":"embedding","type":"embedding"}]}"#;
const FIRST: &str = "data: {\"choices\":[{\"index\":0,\"delta\":{\"content\":\"A∑\"},\"finish_reason\":null}]}\r\n\r\n";
const FINISH: &str = "data: {\"choices\":[{\"index\":0,\"delta\":{},\"finish_reason\":\"stop\"}]}\n\ndata: [DONE]\n\n";

fn request(socket: &mut TcpStream) -> (String, serde_json::Value) {
    socket
        .set_read_timeout(Some(Duration::from_secs(4)))
        .unwrap();
    let mut reader = BufReader::new(socket);
    let mut headers = String::new();
    loop {
        let mut line = String::new();
        assert_ne!(reader.read_line(&mut line).unwrap(), 0);
        if line == "\r\n" {
            break;
        }
        headers.push_str(&line.to_ascii_lowercase());
    }
    let length = headers
        .lines()
        .find_map(|line| line.strip_prefix("content-length: "))
        .map_or(0, |size| size.parse::<usize>().unwrap());
    let mut body = vec![0; length];
    reader.read_exact(&mut body).unwrap();
    let json = if length == 0 {
        serde_json::Value::Null
    } else {
        serde_json::from_slice(&body).unwrap()
    };
    (headers, json)
}

fn fixture(hold: bool) -> (NonZeroU16, thread::JoinHandle<()>) {
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let port = NonZeroU16::new(listener.local_addr().unwrap().port()).unwrap();
    let worker = thread::spawn(move || {
        let mut models = listener.accept().unwrap().0;
        let (headers, _) = request(&mut models);
        assert!(headers.starts_with("get /inference/go/v1/models "));
        write!(models, "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{CATALOG}", CATALOG.len()).unwrap();
        drop(models);

        let mut stream = listener.accept().unwrap().0;
        let (headers, body) = request(&mut stream);
        assert!(headers.starts_with("post /inference/go/openai/v1/chat/completions "));
        assert!(headers.contains("authorization: bearer quanta-local-mock"));
        assert!(headers.contains("x-opencode-session: ses_"));
        assert_eq!(body["model"], "fixture-chat");
        assert_eq!(body["stream"], true);
        assert_eq!(body["messages"][0]["content"], "Fixture coding question");
        assert!(body.get("tools").is_none());
        write!(
            stream,
            "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nConnection: close\r\n\r\n"
        )
        .unwrap();
        for part in FIRST.as_bytes().chunks(6) {
            stream.write_all(part).unwrap();
        }
        if hold {
            let mut byte = [0];
            assert_eq!(stream.read(&mut byte).unwrap(), 0);
        } else {
            stream.write_all(FINISH.as_bytes()).unwrap();
        }
    });
    (port, worker)
}

fn input() -> Vec<Message> {
    vec![Message {
        role: Role::User,
        content: "Fixture coding question".into(),
    }]
}

#[tokio::test]
async fn explicit_discovery_limits_models_and_streams_only_text() {
    let (port, server) = fixture(false);
    let go = Go::new(None, Some(port)).unwrap();
    let session = Uuid::new_v4();
    assert!(matches!(
        go.chat("fixture-chat", session, input(), |_| true).await,
        Err(ChatError::UnknownModel)
    ));
    assert_eq!(go.discover().await.unwrap()[0].id, "fixture-chat");
    let mut seen = Vec::new();
    let answer = go
        .chat("fixture-chat", session, input(), |text| {
            if let StreamUpdate::Text(text) = text {
                seen.push(text.to_owned());
            }
            true
        })
        .await
        .unwrap();
    assert_eq!(answer, "A∑");
    assert_eq!(seen, ["A∑"]);
    tokio::task::spawn_blocking(move || server.join().unwrap())
        .await
        .unwrap();
}

#[tokio::test]
async fn stopping_an_active_response_closes_the_loopback_connection() {
    let (port, server) = fixture(true);
    let go = Arc::new(Go::new(None, Some(port)).unwrap());
    go.discover().await.unwrap();
    let signal = Arc::clone(&go);
    let answer = go
        .chat("fixture-chat", Uuid::new_v4(), input(), |update| {
            if matches!(update, StreamUpdate::Text(_)) {
                signal.stop();
            }
            true
        })
        .await;
    assert!(matches!(answer, Err(ChatError::Cancelled)));
    tokio::task::spawn_blocking(move || server.join().unwrap())
        .await
        .unwrap();
}

#[test]
fn the_backend_refuses_exposed_and_linked_key_files() {
    use std::{
        fs,
        os::unix::fs::{PermissionsExt, symlink},
    };

    let temp = tempfile::tempdir().unwrap();
    let key = temp.path().join("provider.key");
    fs::write(&key, "synthetic-fixture-token\n").unwrap();
    fs::set_permissions(&key, fs::Permissions::from_mode(0o644)).unwrap();
    assert!(!Go::new(Some(key.clone()), None).unwrap().configured());
    fs::set_permissions(&key, fs::Permissions::from_mode(0o600)).unwrap();
    assert!(Go::new(Some(key.clone()), None).unwrap().configured());
    let link = temp.path().join("link.key");
    symlink(&key, &link).unwrap();
    assert!(!Go::new(Some(link), None).unwrap().configured());
}

#[tokio::test]
#[ignore = "contacts the public OpenCode Go catalog without a credential"]
async fn public_go_discovery() {
    let models = Go::new(None, None).unwrap().discover().await.unwrap();
    assert!(models.iter().any(|model| model.id == "glm-5.3"));
    println!("discovered {} compatible Go text models", models.len());
}
