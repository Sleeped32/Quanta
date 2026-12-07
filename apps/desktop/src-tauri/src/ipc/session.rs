//! One bounded request in flight on the owned coordinator pipes.

use super::{Command, Message, PositiveInteger, Reply, Version, VersionOffer, wire::Wire};
use std::{
    io,
    num::NonZeroU32,
    process::Child,
    time::{Duration, Instant},
};

const REQUEST_TIMEOUT: Duration = Duration::from_secs(1);

pub(crate) struct Session {
    wire: Wire,
    next_id: u32,
}

impl Session {
    pub(crate) fn negotiate(child: &mut Child) -> io::Result<Self> {
        let mut session = Self {
            wire: Wire::from_child(child)?,
            next_id: 1,
        };
        let versions = VersionOffer::try_from(vec![Version::V1.into()]).expect("v1 version offer");
        match session.exchange(Command::Hello { versions })? {
            Message::Reply {
                result:
                    Reply::Hello {
                        version: Version::V1,
                        capabilities,
                    },
                ..
            } if capabilities
                .iter()
                .any(|value| value.as_str() == "job-cancel") =>
            {
                Ok(session)
            }
            _ => Err(io::ErrorKind::InvalidData.into()),
        }
    }

    pub(crate) fn exchange(&mut self, command: Command) -> io::Result<Message> {
        let id = NonZeroU32::new(self.next_id)
            .map(PositiveInteger::new)
            .ok_or(io::ErrorKind::InvalidData)?;
        self.next_id = self.next_id.checked_add(1).unwrap_or_default();
        let deadline = Instant::now() + REQUEST_TIMEOUT;
        let request = Message::Request {
            version: Version::V1,
            id,
            command,
        };
        self.wire.send(&request, deadline)?;
        let reply = self
            .wire
            .receive::<Message>(deadline)?
            .ok_or(io::ErrorKind::UnexpectedEof)?;
        let valid = match (&request, &reply) {
            (_, Message::Error { id: received, .. }) => *received == id,
            (
                Message::Request {
                    command: Command::Hello { .. },
                    ..
                },
                Message::Reply {
                    id: received,
                    result: Reply::Hello { .. },
                    ..
                },
            ) => *received == id,
            (
                Message::Request {
                    command: Command::Cancel { job: sent },
                    ..
                },
                Message::Reply {
                    id: received,
                    result: Reply::Cancel { job, .. },
                    ..
                },
            ) => *received == id && sent == job,
            _ => false,
        };
        if valid {
            Ok(reply)
        } else {
            Err(io::ErrorKind::InvalidData.into())
        }
    }
}
