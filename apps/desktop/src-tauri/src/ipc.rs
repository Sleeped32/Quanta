//! Typed version 1 messages for Quanta's local IPC boundary.

pub(crate) mod session;
pub(crate) mod wire;

use serde::{Deserialize, Serialize, de};
use std::num::NonZeroU32;

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(try_from = "PositiveInteger", into = "PositiveInteger")]
pub enum Version {
    V1,
}

impl TryFrom<PositiveInteger> for Version {
    type Error = &'static str;

    fn try_from(value: PositiveInteger) -> Result<Self, Self::Error> {
        match value.get() {
            1 => Ok(Self::V1),
            _ => Err("unsupported IPC version"),
        }
    }
}

impl From<Version> for PositiveInteger {
    fn from(_: Version) -> Self {
        Self(NonZeroU32::MIN)
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize)]
#[serde(transparent)]
pub struct PositiveInteger(NonZeroU32);

impl PositiveInteger {
    pub fn new(value: NonZeroU32) -> Self {
        Self(value)
    }

    pub fn get(self) -> u32 {
        self.0.get()
    }
}

impl<'de> Deserialize<'de> for PositiveInteger {
    fn deserialize<D: serde::Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
        let number = f64::deserialize(deserializer)?;
        // The whole u32 range is exactly representable as a JSON number in all clients.
        if number.fract() == 0.0 && (1.0..=f64::from(u32::MAX)).contains(&number) {
            return NonZeroU32::new(number as u32)
                .map(Self)
                .ok_or_else(|| de::Error::custom("expected a positive u32"));
        }
        Err(de::Error::custom("expected a positive u32"))
    }
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(try_from = "Vec<PositiveInteger>")]
pub struct VersionOffer(Vec<PositiveInteger>);

impl VersionOffer {
    pub fn versions(&self) -> &[PositiveInteger] {
        &self.0
    }
}

impl TryFrom<Vec<PositiveInteger>> for VersionOffer {
    type Error = &'static str;

    fn try_from(versions: Vec<PositiveInteger>) -> Result<Self, Self::Error> {
        if (1..=8).contains(&versions.len()) {
            Ok(Self(versions))
        } else {
            Err("expected one to eight offered versions")
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(try_from = "String")]
pub struct Text(String);

impl Text {
    pub fn as_str(&self) -> &str {
        &self.0
    }
}

impl TryFrom<String> for Text {
    type Error = &'static str;

    fn try_from(value: String) -> Result<Self, Self::Error> {
        if value.is_empty() {
            Err("expected nonempty text")
        } else {
            Ok(Self(value))
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum JobState {
    Queued,
    Running,
    Succeeded,
    Failed,
    Cancelled,
    Interrupted,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ErrorCode {
    UnsupportedVersion,
    InvalidPayload,
    UnknownOperation,
    UnknownJob,
    HandshakeRequired,
    InternalError,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "op", rename_all = "snake_case", deny_unknown_fields)]
pub enum Command {
    Hello { versions: VersionOffer },
    Cancel { job: PositiveInteger },
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "op", rename_all = "snake_case", deny_unknown_fields)]
pub enum Reply {
    Hello {
        version: Version,
        capabilities: Vec<Text>,
    },
    Cancel {
        job: PositiveInteger,
        state: JobState,
    },
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "type", rename_all = "snake_case", deny_unknown_fields)]
pub enum Event {
    Progress {
        job: PositiveInteger,
        sequence: PositiveInteger,
        state: JobState,
    },
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
pub enum Message {
    Request {
        version: Version,
        id: PositiveInteger,
        command: Command,
    },
    Reply {
        version: Version,
        id: PositiveInteger,
        result: Reply,
    },
    Error {
        version: Version,
        id: PositiveInteger,
        code: ErrorCode,
        message: Text,
    },
    Event {
        version: Version,
        id: PositiveInteger,
        event: Event,
    },
}
