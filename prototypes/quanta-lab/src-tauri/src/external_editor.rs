use serde::Serialize;
use std::{
    fs::{self, OpenOptions},
    io::{self, Read},
    os::unix::fs::{MetadataExt, OpenOptionsExt},
    path::Path,
    process::{Command, Stdio},
    sync::{
        atomic::{AtomicBool, Ordering},
        Arc, Mutex,
    },
    thread::{self, JoinHandle},
    time::Duration,
};
use tauri::{Emitter, State, WebviewWindow};

const MAX_SOURCE_BYTES: usize = 64 * 1024;
const EXTERNAL_EVENT: &str = "quanta://external-python";
pub type ExternalEditor = Mutex<Option<Monitor>>;

pub struct Monitor {
    stop: Arc<AtomicBool>,
    worker: Option<JoinHandle<()>>,
}

impl Drop for Monitor {
    fn drop(&mut self) {
        self.stop.store(true, Ordering::Relaxed);
        if let Some(worker) = self.worker.take() {
            worker.thread().unpark();
            let _ = worker.join();
        }
    }
}

#[derive(Clone, Serialize)]
#[serde(tag = "kind", rename_all = "lowercase")]
enum ExternalEvent {
    Changed { source: String },
    Error { message: String },
    Closed,
}

fn read_source(path: &Path) -> io::Result<String> {
    let file = OpenOptions::new()
        .read(true)
        .custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK)
        .open(path)?;
    let metadata = file.metadata()?;
    if !metadata.is_file() || metadata.nlink() != 1 {
        return Err(io::Error::other(
            "Scratch file must be a regular file with one link.",
        ));
    }
    let mut contents = Vec::new();
    file.take((MAX_SOURCE_BYTES + 1) as u64)
        .read_to_end(&mut contents)?;
    if contents.len() > MAX_SOURCE_BYTES {
        return Err(io::Error::other("Scratch file exceeds 64 KiB."));
    }
    String::from_utf8(contents).map_err(|_| io::Error::other("Scratch file is not UTF-8."))
}

#[tauri::command]
pub fn start_external_editor(
    window: WebviewWindow,
    state: State<'_, ExternalEditor>,
    source: String,
) -> Result<(), String> {
    if window.label() != "main" || source.len() > MAX_SOURCE_BYTES {
        return Err("The main window can open a scratch file up to 64 KiB.".into());
    }
    let mut session = state
        .lock()
        .map_err(|_| "Scratch editor state unavailable.")?;
    if session
        .as_ref()
        .and_then(|monitor| monitor.worker.as_ref())
        .is_some_and(|worker| !worker.is_finished())
    {
        return Err("An external scratch editor is already open.".into());
    }

    let directory = tempfile::Builder::new()
        .prefix("quanta-scratch-")
        .tempdir()
        .map_err(|error| error.to_string())?;
    let path = directory.path().join("scratch.py");
    fs::write(&path, &source).map_err(|error| error.to_string())?;

    let stop = Arc::new(AtomicBool::new(false));
    let stopping = Arc::clone(&stop);
    let worker = thread::Builder::new()
        .name("quanta-scratch-monitor".into())
        .spawn(move || {
            let emit = |event| {
                let _ = window.emit_to("main", EXTERNAL_EVENT, event);
            };
            let result = watch_editor(&path, source, &stopping, &emit);
            drop(directory);
            if let Err(error) = result {
                emit(ExternalEvent::Error {
                    message: error.to_string(),
                });
            }
            emit(ExternalEvent::Closed);
        })
        .map_err(|error| error.to_string())?;

    *session = Some(Monitor {
        stop,
        worker: Some(worker),
    });
    Ok(())
}

fn watch_editor(
    path: &Path,
    mut previous: String,
    stop: &AtomicBool,
    emit: &impl Fn(ExternalEvent),
) -> io::Result<()> {
    let mut child = Command::new("/usr/bin/foot")
        .args([
            "--app-id=quanta-scratch-editor",
            "--title=Quanta Python Scratchpad",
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
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .spawn()?;

    let mut last_error = None;
    loop {
        if stop.load(Ordering::Relaxed) {
            let _ = child.kill();
            child.wait()?;
            return Ok(());
        }
        let done = child.try_wait()?;
        match read_source(path) {
            Ok(source) => {
                last_error = None;
                if source != previous {
                    previous.clone_from(&source);
                    emit(ExternalEvent::Changed { source });
                }
            }
            Err(error) if error.kind() == io::ErrorKind::NotFound => {
                // An editor may temporarily remove the file during a replacement.
            }
            Err(error) => {
                let message = error.to_string();
                if last_error.as_ref() != Some(&message) {
                    last_error = Some(message.clone());
                    emit(ExternalEvent::Error { message });
                }
            }
        }
        if let Some(status) = done {
            return if status.success() {
                Ok(())
            } else {
                Err(io::Error::other(format!(
                    "Foot or Neovim exited with {status}."
                )))
            };
        }
        thread::park_timeout(Duration::from_millis(150));
    }
}

#[cfg(test)]
mod tests {
    use super::{read_source, MAX_SOURCE_BYTES};
    use std::{fs, os::unix::fs::symlink};

    #[test]
    fn reads_replaced_scratch_files_and_preserves_utf8() {
        let directory = tempfile::tempdir().unwrap();
        let path = directory.path().join("scratch.py");
        let replacement = directory.path().join("replacement.py");
        fs::write(&path, "window = 20\n").unwrap();
        assert_eq!(read_source(&path).unwrap(), "window = 20\n");
        fs::write(&replacement, "# Δ\nwindow = 40\n").unwrap();
        fs::rename(&replacement, &path).unwrap();
        assert_eq!(read_source(&path).unwrap(), "# Δ\nwindow = 40\n");
    }

    #[test]
    fn rejects_links_directories_oversized_and_invalid_source() {
        let directory = tempfile::tempdir().unwrap();
        let path = directory.path().join("scratch.py");
        let other = directory.path().join("other.py");
        fs::write(&other, "private\n").unwrap();
        symlink(&other, &path).unwrap();
        assert!(read_source(&path).is_err());
        fs::remove_file(&path).unwrap();
        fs::hard_link(&other, &path).unwrap();
        assert!(read_source(&path).is_err());
        fs::remove_file(&path).unwrap();
        fs::write(&path, vec![b'x'; MAX_SOURCE_BYTES + 1]).unwrap();
        assert!(read_source(&path).is_err());
        fs::write(&path, [0xff]).unwrap();
        assert!(read_source(&path).is_err());
        assert!(read_source(directory.path()).is_err());
    }
}
