use quanta_desktop_host::catalog::Catalog;
use quanta_desktop_host::diagnostics::{Code, Entry, Journal};
use quanta_desktop_host::runtime::{Phase, Runtime, Snapshot};
use std::{
    path::PathBuf,
    sync::{Arc, Mutex},
};
use tauri::{Manager, State, webview::PageLoadEvent};

struct JournalState(Option<Arc<Journal>>);
struct CatalogState(Option<Catalog>);

type RuntimeState = Mutex<Option<Runtime>>;

#[derive(serde::Deserialize)]
#[serde(rename_all = "camelCase")]
enum UiFailure {
    UiRenderFailed,
    UiOperationFailed,
}

#[tauri::command]
fn report_ui_failure(state: State<'_, JournalState>, code: UiFailure) -> Result<u64, &'static str> {
    let code = match code {
        UiFailure::UiRenderFailed => Code::UiRenderFailed,
        UiFailure::UiOperationFailed => Code::UiOperationFailed,
    };
    state
        .0
        .as_ref()
        .and_then(|journal| journal.record(code).ok())
        .ok_or("Recent diagnostics are unavailable.")
}

#[tauri::command]
fn diagnostic_entries(state: State<'_, JournalState>) -> Result<Vec<Entry>, &'static str> {
    state
        .0
        .as_ref()
        .and_then(|journal| journal.recent().ok())
        .ok_or("Recent diagnostics are unavailable. Check local app data permissions.")
}

#[tauri::command]
fn catalog_version(state: State<'_, CatalogState>) -> Result<u32, &'static str> {
    state.0.as_ref().and_then(|catalog| catalog.version().ok())
        .ok_or("Quanta could not open the local catalog. Check private app data permissions or restore a verified copy.")
}

#[tauri::command]
fn python_status(state: State<'_, RuntimeState>) -> Result<Snapshot, &'static str> {
    state
        .lock()
        .map_err(|_| "The Python supervisor is unavailable.")?
        .as_ref()
        .map(Runtime::snapshot)
        .ok_or("The Python supervisor has stopped.")
}

#[tauri::command]
fn python_restart(state: State<'_, RuntimeState>) -> Result<(), &'static str> {
    state
        .lock()
        .map_err(|_| "The Python supervisor is unavailable.")?
        .as_ref()
        .ok_or("The Python supervisor has stopped.")?
        .restart()
}

fn main() {
    tauri::Builder::default()
        .setup(|app| {
            let data = app
                .path()
                .app_local_data_dir()
                .ok()
                .filter(|path| std::fs::create_dir_all(path).is_ok());
            let journal = data
                .as_ref()
                .and_then(|path| Journal::open(&path.join("diagnostics")).ok())
                .map(Arc::new);
            if let Some(journal) = &journal {
                let _ = journal.record(Code::DesktopOpened);
            }
            let catalog = data.and_then(|path| Catalog::open(&path.join("private")).ok());
            if let Some(journal) = &journal {
                let _ = journal.record(if catalog.is_some() {
                    Code::CatalogReady
                } else {
                    Code::CatalogUnavailable
                });
            }
            app.manage(CatalogState(catalog));
            app.manage(JournalState(journal.clone()));
            let path = std::env::var_os("QUANTA_PYTHON").map(PathBuf::from);
            let runtime = Runtime::observe(path, move |snapshot| {
                let code = match snapshot.phase {
                    Phase::Starting => return,
                    Phase::Ready => Code::PythonReady,
                    Phase::Unconfigured => Code::PythonUnconfigured,
                    Phase::Unavailable => Code::PythonUnavailable,
                    Phase::Incompatible => Code::PythonIncompatible,
                    Phase::StartupFailed => Code::PythonStartupFailed,
                    Phase::TimedOut => Code::PythonTimedOut,
                    Phase::ProtocolFailed => Code::PythonProtocolFailed,
                    Phase::Crashed => Code::PythonCrashed,
                };
                if let Some(journal) = &journal {
                    let _ = journal.record(code);
                }
            });
            app.manage(Mutex::new(runtime.ok()));
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![
            python_status,
            python_restart,
            catalog_version,
            diagnostic_entries,
            report_ui_failure
        ])
        .on_page_load(|_, payload| {
            if payload.event() == PageLoadEvent::Finished {
                eprintln!("quanta: desktop document loaded");
            }
        })
        .build(tauri::generate_context!())
        .expect("failed to build the Quanta desktop shell")
        .run(|app, event| {
            if let tauri::RunEvent::Exit = event {
                let state = app.state::<RuntimeState>();
                let runtime = state
                    .lock()
                    .unwrap_or_else(|error| error.into_inner())
                    .take();
                drop(runtime);
            }
        });
}
