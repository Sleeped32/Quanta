//! Disposable native editing for the Strategy Studio Python draft.

use serde::Serialize;
use std::{
    fs::OpenOptions,
    io::{self, Read, Write},
    os::unix::fs::{MetadataExt, OpenOptionsExt},
    path::Path,
    process::{Child, Command, Stdio},
};
use tempfile::TempDir;
use uuid::Uuid;

const MAX_SOURCE_BYTES: usize = 64 * 1024;
const SCRATCH_NAME: &str = "strategy.py";

#[derive(Default)]
pub struct ExternalEditor {
    active: Option<Session>,
}

struct Session {
    id: String,
    directory: TempDir,
    child: Child,
    last_source: String,
}

impl Drop for Session {
    fn drop(&mut self) {
        let _ = self.child.kill();
        let _ = self.child.wait();
    }
}

#[derive(Serialize)]
pub struct EditorUpdate {
    pub open: bool,
    pub source: Option<String>,
    pub error: Option<&'static str>,
}

fn write_scratch(path: &Path, source: &str) -> io::Result<()> {
    OpenOptions::new()
        .write(true)
        .create_new(true)
        .mode(0o600)
        .open(path)?
        .write_all(source.as_bytes())
}

fn read_scratch(path: &Path) -> io::Result<String> {
    let file = OpenOptions::new()
        .read(true)
        .custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK)
        .open(path)?;
    let metadata = file.metadata()?;
    if !metadata.is_file() || metadata.nlink() != 1 || metadata.len() > MAX_SOURCE_BYTES as u64 {
        return Err(io::Error::new(
            io::ErrorKind::InvalidData,
            "Invalid scratch file.",
        ));
    }
    let mut data = Vec::new();
    file.take((MAX_SOURCE_BYTES + 1) as u64)
        .read_to_end(&mut data)?;
    if data.len() > MAX_SOURCE_BYTES {
        return Err(io::Error::new(
            io::ErrorKind::InvalidData,
            "Scratch file is too large.",
        ));
    }
    String::from_utf8(data).map_err(|error| io::Error::new(io::ErrorKind::InvalidData, error))
}

impl ExternalEditor {
    /// Open a newly written scratch file in the supported local terminal and editor.
    pub fn start(&mut self, source: String) -> Result<String, &'static str> {
        if source.len() > MAX_SOURCE_BYTES {
            return Err("Python source exceeds the 64 KiB limit.");
        }
        if let Some(session) = self.active.as_mut()
            && session
                .child
                .try_wait()
                .map_err(|_| "Could not inspect the external editor.")?
                .is_none()
        {
            return Err("An external editor is already open.");
        }
        self.active = None;
        let directory = tempfile::Builder::new()
            .prefix("quanta-python-editor-")
            .tempdir()
            .map_err(|_| "Could not create a private Python scratch directory.")?;
        let path = directory.path().join(SCRATCH_NAME);
        write_scratch(&path, &source).map_err(|_| "Could not create the Python scratch file.")?;
        let mut launch = Command::new("/usr/bin/foot");
        launch
            .env_clear()
            .args([
                "--config=/dev/null",
                "--app-id=quanta-python-editor",
                "--title=Quanta Python Editor",
                "/usr/bin/nvim",
                "-u",
                "NONE",
                "-i",
                "NONE",
                "-n",
                "--noplugin",
                "--cmd",
                "set nomodeline nobackup nowritebackup noundofile",
                "--",
            ])
            .arg(path)
            .current_dir(directory.path())
            .stdin(Stdio::null())
            .stdout(Stdio::null())
            .stderr(Stdio::null());
        for name in ["WAYLAND_DISPLAY", "XDG_RUNTIME_DIR", "LANG", "LC_CTYPE"] {
            if let Some(value) = std::env::var_os(name) {
                launch.env(name, value);
            }
        }
        let child = launch
            .spawn()
            .map_err(|_| "Could not open Foot and Neovim.")?;
        let id = Uuid::new_v4().simple().to_string();
        self.active = Some(Session {
            id: id.clone(),
            directory,
            child,
            last_source: source,
        });
        Ok(id)
    }

    /// Poll for a changed save and capture the final save before closing.
    pub fn update(&mut self, id: &str) -> Result<EditorUpdate, &'static str> {
        let session = self
            .active
            .as_mut()
            .filter(|session| session.id == id)
            .ok_or("The external editor session has ended.")?;
        let status = session
            .child
            .try_wait()
            .map_err(|_| "Could not inspect the external editor.")?;
        let mut reply = EditorUpdate {
            open: status.is_none(),
            source: None,
            error: None,
        };
        match read_scratch(&session.directory.path().join(SCRATCH_NAME)) {
            Ok(source) if source != session.last_source => {
                session.last_source.clone_from(&source);
                reply.source = Some(source);
            }
            Ok(_) => {}
            Err(error) if error.kind() == io::ErrorKind::NotFound && reply.open => {}
            Err(_) => reply.error = Some("Could not read a valid external Python save."),
        }
        if !reply.open {
            if status.is_some_and(|value| !value.success()) {
                reply.error = Some("Foot or Neovim exited before the editing session completed.");
            }
            self.active = None;
        }
        Ok(reply)
    }

    /// End an owned session and remove its scratch file.
    pub fn stop(&mut self, id: &str) {
        if self.active.as_ref().is_some_and(|session| session.id == id) {
            self.active = None;
        }
    }
}

#[cfg(test)]
mod tests {
    use super::{MAX_SOURCE_BYTES, read_scratch, write_scratch};
    use std::{
        fs,
        os::unix::fs::{PermissionsExt, symlink},
    };

    #[test]
    fn scratch_file_is_private_and_accepts_atomic_utf8_replacement() {
        let directory = tempfile::tempdir().unwrap();
        let path = directory.path().join("strategy.py");
        write_scratch(&path, "# draft\n").unwrap();
        assert_eq!(
            fs::metadata(&path).unwrap().permissions().mode() & 0o777,
            0o600
        );
        assert_eq!(read_scratch(&path).unwrap(), "# draft\n");
        let replacement = directory.path().join("replacement");
        fs::write(&replacement, "# Δ\n").unwrap();
        fs::rename(&replacement, &path).unwrap();
        assert_eq!(read_scratch(&path).unwrap(), "# Δ\n");
    }

    #[test]
    fn scratch_reader_rejects_links_invalid_utf8_and_oversized_files() {
        let directory = tempfile::tempdir().unwrap();
        let path = directory.path().join("strategy.py");
        let outside = directory.path().join("other.py");
        fs::write(&outside, "sensitive fixture").unwrap();
        symlink(&outside, &path).unwrap();
        assert!(read_scratch(&path).is_err());
        fs::remove_file(&path).unwrap();
        fs::hard_link(&outside, &path).unwrap();
        assert!(read_scratch(&path).is_err());
        fs::remove_file(&path).unwrap();
        fs::write(&path, [0xff]).unwrap();
        assert!(read_scratch(&path).is_err());
        fs::write(&path, vec![b'0'; MAX_SOURCE_BYTES + 1]).unwrap();
        assert!(read_scratch(&path).is_err());
        assert!(read_scratch(directory.path()).is_err());
    }
}
