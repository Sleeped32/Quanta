use crate::runtime::nonblocking;
use serde::{Serialize, de::DeserializeOwned};
use std::{
    fs::File,
    io::{self, Read, Write},
    os::fd::{AsRawFd, OwnedFd, RawFd},
    process::Child,
    time::Instant,
};

const MAX_FRAME: usize = 65_536;

pub(crate) struct Wire {
    reader: File,
    writer: File,
}

impl Wire {
    fn new(reader: OwnedFd, writer: OwnedFd) -> io::Result<Self> {
        nonblocking(reader.as_raw_fd())?;
        nonblocking(writer.as_raw_fd())?;
        Ok(Self {
            reader: reader.into(),
            writer: writer.into(),
        })
    }

    pub fn from_child(child: &mut Child) -> io::Result<Self> {
        let reader = child
            .stdout
            .take()
            .ok_or_else(|| invalid_data("Python stdout unavailable."))?;
        let writer = child
            .stdin
            .take()
            .ok_or_else(|| invalid_data("Python stdin unavailable."))?;
        Self::new(reader.into(), writer.into())
    }

    pub fn send(&mut self, message: &impl Serialize, deadline: Instant) -> io::Result<()> {
        let body = serde_json::to_vec(message).map_err(io::Error::other)?;
        validate_size(body.len())?;
        let mut frame = Vec::with_capacity(4 + body.len());
        frame.extend((body.len() as u32).to_be_bytes());
        frame.extend(body);
        self.write(&frame, deadline)
    }

    pub fn receive<T: DeserializeOwned>(&mut self, deadline: Instant) -> io::Result<Option<T>> {
        let mut header = [0; 4];
        if !self.read(&mut header, deadline, true)? {
            return Ok(None);
        }
        let len = u32::from_be_bytes(header) as usize;
        validate_size(len)?;
        let mut body = vec![0; len];
        self.read(&mut body, deadline, false)?;
        serde_json::from_slice(&body)
            .map(Some)
            .map_err(|_| invalid_data("Invalid IPC message."))
    }

    fn write(&mut self, mut bytes: &[u8], deadline: Instant) -> io::Result<()> {
        while !bytes.is_empty() {
            time_left(deadline)?;
            match self.writer.write(bytes) {
                Ok(0) => return Err(io::ErrorKind::WriteZero.into()),
                Ok(count) => bytes = &bytes[count..],
                Err(error) if error.kind() == io::ErrorKind::WouldBlock => {
                    wait_fd(self.writer.as_raw_fd(), libc::POLLOUT, deadline)?;
                }
                Err(error) if error.kind() == io::ErrorKind::Interrupted => {}
                Err(error) => return Err(error),
            }
        }
        Ok(())
    }

    fn read(&mut self, buffer: &mut [u8], deadline: Instant, allow_eof: bool) -> io::Result<bool> {
        let mut read = 0;
        while read < buffer.len() {
            time_left(deadline)?;
            match self.reader.read(&mut buffer[read..]) {
                Ok(0) if allow_eof && read == 0 => return Ok(false),
                Ok(0) => return Err(io::ErrorKind::UnexpectedEof.into()),
                Ok(count) => read += count,
                Err(error) if error.kind() == io::ErrorKind::WouldBlock => {
                    wait_fd(self.reader.as_raw_fd(), libc::POLLIN, deadline)?;
                }
                Err(error) if error.kind() == io::ErrorKind::Interrupted => {}
                Err(error) => return Err(error),
            }
        }
        Ok(true)
    }
}

fn validate_size(len: usize) -> io::Result<()> {
    if !(1..=MAX_FRAME).contains(&len) {
        return Err(invalid_data("IPC frame length exceeds its bounds."));
    }
    Ok(())
}

fn invalid_data(message: &'static str) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, message)
}

fn time_left(deadline: Instant) -> io::Result<std::time::Duration> {
    deadline
        .checked_duration_since(Instant::now())
        .filter(|duration| !duration.is_zero())
        .ok_or_else(|| io::ErrorKind::TimedOut.into())
}

fn wait_fd(fd: RawFd, events: libc::c_short, deadline: Instant) -> io::Result<()> {
    let mut descriptor = libc::pollfd {
        fd,
        events,
        revents: 0,
    };
    loop {
        let remaining = time_left(deadline)?;
        let timeout_ms = remaining
            .as_millis()
            .saturating_add(1)
            .min(i32::MAX as u128) as i32;
        // The caller retains the live descriptor and poll writes only into this local value.
        match unsafe { libc::poll(&mut descriptor, 1, timeout_ms) } {
            result if result > 0 => return Ok(()),
            0 => return Err(io::ErrorKind::TimedOut.into()),
            _ => {
                let error = io::Error::last_os_error();
                if error.kind() != io::ErrorKind::Interrupted {
                    return Err(error);
                }
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::ipc::Message;
    use std::{os::unix::net::UnixStream, time::Duration};

    fn pair() -> (Wire, UnixStream) {
        let (local, peer) = UnixStream::pair().unwrap();
        (
            Wire::new(local.try_clone().unwrap().into(), local.into()).unwrap(),
            peer,
        )
    }

    #[test]
    fn leaves_partial_headers_and_bodies_subject_to_one_deadline() {
        for prefix in [&[0, 0][..], &[0, 0, 0, 5, b'{'][..]] {
            let (mut wire, mut peer) = pair();
            peer.write_all(prefix).unwrap();
            let result = wire.receive::<Message>(Instant::now() + Duration::from_millis(40));
            assert_eq!(result.unwrap_err().kind(), io::ErrorKind::TimedOut);
        }
    }

    #[test]
    fn rejects_oversized_and_malformed_frames() {
        for frame in [&[0, 1, 0, 1][..], &[0, 0, 0, 2, b'{', b'}'][..]] {
            let (mut wire, mut peer) = pair();
            peer.write_all(frame).unwrap();
            let result = wire.receive::<Message>(Instant::now() + Duration::from_secs(1));
            assert_eq!(result.unwrap_err().kind(), io::ErrorKind::InvalidData);
        }
    }
}
