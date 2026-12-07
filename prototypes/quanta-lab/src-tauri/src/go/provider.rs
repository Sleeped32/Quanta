use super::{Options, DEMO, MAX_PROMPT};
use reqwest::{header::CONTENT_TYPE, Client, Response, StatusCode};
use serde::Serialize;
use serde_json::{json, Value};
use std::{
    fs::OpenOptions,
    io::Read,
    os::unix::fs::{MetadataExt, OpenOptionsExt},
    path::PathBuf,
    time::Duration,
};

const LIVE: &str = "https://opencode.ai/inference/go";
const CATALOG_LIMIT: usize = 2 * 1024 * 1024;
const STREAM_LIMIT: usize = 512 * 1024;
const EVENT_LIMIT: usize = 64 * 1024;

#[derive(Clone, Serialize)]
pub struct Model {
    pub id: String,
    pub effort: Vec<String>,
    pub structured: bool,
}

pub struct Provider {
    base: String,
    client: Option<Client>,
    key_file: PathBuf,
    pub mock: bool,
}

impl Provider {
    pub fn new(key_file: PathBuf, mock_port: Option<u16>) -> Self {
        let mock = mock_port.is_some();
        let base = match mock_port {
            Some(port) => format!("http://127.0.0.1:{port}/inference/go"),
            None => LIVE.to_owned(),
        };
        let client = Client::builder()
            .user_agent(concat!("QuantaLab/", env!("CARGO_PKG_VERSION")))
            .redirect(reqwest::redirect::Policy::none())
            .no_proxy()
            .https_only(!mock)
            .connect_timeout(Duration::from_secs(7))
            .read_timeout(Duration::from_secs(15))
            .timeout(Duration::from_secs(75))
            .build()
            .ok();
        Self {
            base,
            client,
            key_file,
            mock,
        }
    }

    fn key(&self) -> Result<Option<String>, String> {
        if self.mock {
            return Ok(Some("quanta-local-mock".into()));
        }
        let file = match OpenOptions::new()
            .read(true)
            .custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK)
            .open(&self.key_file)
        {
            Ok(file) => file,
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => return Ok(None),
            Err(_) => return Err("Cannot open the Quanta Go key file.".into()),
        };
        let info = file
            .metadata()
            .map_err(|_| "Cannot inspect the Quanta Go key file.")?;
        if !info.is_file()
            || info.uid() != unsafe { libc::geteuid() }
            || info.mode() & 0o077 != 0
            || info.nlink() != 1
        {
            return Err(
                "The Go key file must be an owner-only regular file, without links.".into(),
            );
        }
        let mut key = String::new();
        file.take(513)
            .read_to_string(&mut key)
            .map_err(|_| "Invalid Go key file.")?;
        let clean = key.trim_end_matches(['\n', '\r']);
        if key.len() > 512 || clean.is_empty() || !clean.bytes().all(|b| b.is_ascii_graphic()) {
            return Err("Invalid Go key file.".into());
        }
        key.truncate(clean.len());
        Ok(Some(key))
    }

    pub fn configured(&self) -> bool {
        matches!(self.key(), Ok(Some(_)))
    }

    fn client(&self) -> Result<&Client, String> {
        self.client
            .as_ref()
            .ok_or_else(|| "Go network client is unavailable.".into())
    }

    pub async fn models(&self) -> Result<Vec<Model>, String> {
        let mut request = self
            .client()?
            .get(format!("{}/v1/models", self.base))
            .header("Accept", "application/json");
        if let Some(key) = self.key()? {
            request = request.bearer_auth(key);
        }
        let mut response = checked(request.send().await.map_err(network_error)?)?;
        let mut bytes = Vec::new();
        while let Some(chunk) = response.chunk().await.map_err(network_error)? {
            if bytes.len() + chunk.len() > CATALOG_LIMIT {
                return Err("Go model catalog exceeded its size limit.".into());
            }
            bytes.extend_from_slice(&chunk);
        }
        catalog(serde_json::from_slice(&bytes).map_err(|_| "Invalid Go model catalog.")?)
    }

    pub async fn stream(
        &self,
        routing_id: uuid::Uuid,
        options: &Options,
        messages: Vec<Value>,
        mut emit: impl FnMut(StreamEvent) -> Result<(), String>,
    ) -> Result<(), String> {
        let key = self
            .key()?
            .ok_or("Configure a Quanta OpenCode Go key file before sending.")?;
        let body = request_body(options, messages);
        let mut response = checked(
            self.client()?
                .post(format!("{}/openai/v1/chat/completions", self.base))
                .bearer_auth(key)
                .header("x-opencode-session", format!("ses_{}", routing_id.simple()))
                .header("Accept", "text/event-stream")
                .json(&body)
                .send()
                .await
                .map_err(network_error)?,
        )?;
        let media = response
            .headers()
            .get(CONTENT_TYPE)
            .and_then(|v| v.to_str().ok());
        if !media.is_some_and(|value| value.split(';').next() == Some("text/event-stream")) {
            return Err("Go returned an unexpected response format.".into());
        }
        let mut decoder = Decoder::default();
        let mut received = 0;
        while let Some(chunk) = response.chunk().await.map_err(network_error)? {
            received += chunk.len();
            if received > STREAM_LIMIT {
                return Err("Go stream exceeded its size limit.".into());
            }
            decoder.feed(&chunk, &mut emit)?;
            if decoder.done {
                return Ok(());
            }
        }
        Err("Go stream ended before completion. Retry the same turn.".into())
    }
}

pub(super) fn request_body(options: &Options, messages: Vec<Value>) -> Value {
    let mut request = json!({
        "model": options.model, "messages": messages, "stream": true, "max_tokens": 384,
    });
    if let Some(effort) = &options.effort {
        request["reasoning_effort"] = json!(effort);
    }
    if options.structured {
        request["response_format"] = json!({
            "type":"json_schema","json_schema":{"name":"quanta_demo_summary","strict":true,
            "schema":{"type":"object","properties":{"summary":{"type":"string"}},
                "required":["summary"],"additionalProperties":false}}
        });
    }
    request
}

fn network_error(error: reqwest::Error) -> String {
    if error.is_timeout() {
        "Go request timed out. Retry the same turn.".into()
    } else {
        "Cannot reach Go. Check the network and retry.".into()
    }
}

pub(super) fn status_message(status: StatusCode) -> String {
    match status.as_u16() {
        401 => "Go rejected the key. Check the Quanta key file.".into(),
        403 => "Go access denied. Check subscription and workspace permissions.".into(),
        402 => "Go quota or billing limit reached. Check the workspace allowance.".into(),
        404 => "Go model unavailable. Refresh the model list.".into(),
        429 => "Go rate limit or allowance reached. Wait and check your Go usage.".into(),
        400 | 422 => "Go rejected the selected model options.".into(),
        _ => format!("Go returned HTTP {}.", status.as_u16()),
    }
}

fn checked(response: Response) -> Result<Response, String> {
    if response.status().is_success() {
        return Ok(response);
    }
    Err(status_message(response.status()))
}

pub(super) fn catalog(value: Value) -> Result<Vec<Model>, String> {
    let entries = value["data"]
        .as_array()
        .ok_or("Invalid Go model catalog.")?;
    let mut models = Vec::new();
    for row in entries {
        let Some(id) = row["id"].as_str() else {
            continue;
        };
        let text = |direction: &str| {
            row["modalities"][direction]
                .as_array()
                .is_some_and(|items| items.iter().any(|item| item.as_str() == Some("text")))
        };
        if row["type"] != "chat"
            || !row["api"]["chat-completions"].is_object()
            || !text("input")
            || !text("output")
            || id.len() > 128
            || id.is_empty()
            || !id
                .bytes()
                .all(|b| b.is_ascii_alphanumeric() || b"-._".contains(&b))
            || models.iter().any(|model: &Model| model.id == id)
        {
            continue;
        }
        let reasoning = &row["capabilities"]["reasoning"];
        let allowed = ["none", "low", "medium", "high", "xhigh", "max"];
        let effort = allowed
            .into_iter()
            .filter(|effort| {
                reasoning["supported"] == true
                    && reasoning["effort"].as_array().is_some_and(|items| {
                        items.iter().any(|item| item.as_str() == Some(*effort))
                    })
            })
            .map(str::to_owned)
            .collect();
        models.push(Model {
            id: id.to_owned(),
            effort,
            structured: row["capabilities"]["structured_output"] == true,
        });
        if models.len() >= 128 {
            break;
        }
    }
    if models.is_empty() {
        return Err("Go returned no compatible text chat models.".into());
    }
    Ok(models)
}

#[derive(Debug, PartialEq)]
pub(super) enum StreamEvent {
    Text(String),
    Reasoning,
    Done,
}

#[derive(Default)]
pub(super) struct Decoder {
    line: Vec<u8>,
    data: Vec<u8>,
    stopped: bool,
    done: bool,
}

impl Decoder {
    pub fn feed(
        &mut self,
        fragment: &[u8],
        mut emit: impl FnMut(StreamEvent) -> Result<(), String>,
    ) -> Result<(), String> {
        for byte in fragment {
            if *byte != b'\n' {
                if self.line.len() == EVENT_LIMIT {
                    return Err("Go stream line exceeded its size limit.".into());
                }
                self.line.push(*byte);
                continue;
            }
            let line = self.line.strip_suffix(b"\r").unwrap_or(&self.line);
            if let Some(field) = line.strip_prefix(b"data:") {
                let field = field.strip_prefix(b" ").unwrap_or(field);
                if self.data.len() + field.len() + 1 > EVENT_LIMIT {
                    return Err("Go stream event exceeded its size limit.".into());
                }
                if !self.data.is_empty() {
                    self.data.push(b'\n');
                }
                self.data.extend(field);
            } else if line.is_empty() && !self.data.is_empty() {
                let event = std::mem::take(&mut self.data);
                self.event(&event, &mut emit)?;
                if self.done {
                    return Ok(());
                }
            }
            self.line.clear();
        }
        Ok(())
    }

    fn event(
        &mut self,
        event: &[u8],
        emit: &mut impl FnMut(StreamEvent) -> Result<(), String>,
    ) -> Result<(), String> {
        if event == b"[DONE]" {
            if !self.stopped {
                return Err("Go ended without a complete answer.".into());
            }
            self.done = true;
            return emit(StreamEvent::Done);
        }
        let value: Value =
            serde_json::from_slice(event).map_err(|_| "Malformed Go stream event.")?;
        if !value["error"].is_null() {
            return Err("Go reported a streaming error.".into());
        }
        let choices = value["choices"]
            .as_array()
            .ok_or("Malformed Go stream choices.")?;
        if choices.is_empty() && value["usage"].is_object() {
            return Ok(());
        }
        if self.stopped || choices.len() != 1 || choices[0]["index"] != 0 {
            return Err("Invalid Go stream choice.".into());
        }
        let choice = &choices[0];
        let delta = choice["delta"]
            .as_object()
            .ok_or("Invalid Go stream delta.")?;
        // Some providers include empty tool fields even for text-only streams.
        let has_tool_calls = delta
            .get("tool_calls")
            .is_some_and(|value| !value.is_null() && !value.as_array().is_some_and(Vec::is_empty));
        let has_function_call = delta
            .get("function_call")
            .is_some_and(|value| !value.is_null());
        if has_tool_calls || has_function_call {
            return Err("Go requested an unsupported tool call.".into());
        }
        if delta
            .get("reasoning_content")
            .or_else(|| delta.get("reasoning"))
            .and_then(Value::as_str)
            .is_some_and(|value| !value.is_empty())
        {
            emit(StreamEvent::Reasoning)?;
        }
        match delta.get("content") {
            Some(Value::String(text)) if !text.is_empty() => emit(StreamEvent::Text(text.clone()))?,
            Some(Value::Null | Value::String(_)) | None => (),
            _ => return Err("Invalid Go content delta.".into()),
        }
        match choice["finish_reason"].as_str() {
            Some("stop") => self.stopped = true,
            None if choice["finish_reason"].is_null() => (),
            _ => return Err("Go stopped before finishing its answer.".into()),
        }
        Ok(())
    }
}

pub(super) fn summary(answer: &str) -> Result<String, String> {
    #[derive(serde::Deserialize)]
    #[serde(deny_unknown_fields)]
    struct Summary {
        summary: String,
    }
    let parsed: Summary =
        serde_json::from_str(answer).map_err(|_| "Invalid Go structured summary.")?;
    if parsed.summary.trim().is_empty() || parsed.summary.len() > MAX_PROMPT {
        return Err("Invalid Go structured summary.".into());
    }
    Ok(parsed.summary)
}

pub(super) fn demo_message() -> Value {
    json!({"role":"system","content": DEMO})
}
