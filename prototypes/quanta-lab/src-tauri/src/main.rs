mod external_editor;
mod go;
mod inspector;
mod ipc;
mod market;
mod runtime;
mod workers;

use std::{
    path::PathBuf,
    sync::{Arc, Mutex},
};
use tauri::webview::PageLoadEvent;
use tauri::Manager;

fn main() {
    tauri::Builder::default()
        .manage(Mutex::new(inspector::SelectionState::default()))
        .manage(external_editor::ExternalEditor::default())
        .manage(Arc::new(ipc::Comparison::default()))
        .setup(|app| {
            let python = std::env::var_os("QUANTA_LAB_PYTHON").map(PathBuf::from);
            let supervisor = runtime::RuntimeSupervisor::spawn(python.clone())?;
            let data = app.path().app_local_data_dir()?;
            app.manage(Arc::new(market::Market {
                python: python.clone(),
                root: data.join("market-lab"),
                gate: Mutex::new(()),
            }));
            app.manage(Arc::new(workers::Queue::new(
                python,
                data.join("worker-lab"),
            )));
            let key_file = std::env::var_os("QUANTA_OPENCODE_GO_KEY_FILE")
                .map(PathBuf::from)
                .unwrap_or(app.path().app_config_dir()?.join("opencode-go.key"));
            let mock_port = std::env::var("QUANTA_GO_MOCK_PORT")
                .ok()
                .and_then(|value| value.parse::<u16>().ok())
                .filter(|port| *port != 0);
            app.manage(Arc::new(go::GoRuntime::new(data, key_file, mock_port)));
            app.manage(runtime::RuntimeState::new(Some(supervisor)));
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![
            inspector::read_selection_snapshot,
            inspector::update_selection,
            inspector::detach_inspector,
            inspector::return_inspector,
            external_editor::start_external_editor,
            runtime::read_python_runtime,
            runtime::restart_python_runtime,
            ipc::compare_python_ipc,
            workers::worker_queue,
            market::read_market_window,
            go::go_snapshot,
            go::go_discover,
            go::go_chat,
            go::go_cancel,
        ])
        .on_window_event(inspector::handle_window_event)
        .on_page_load(|_webview, payload| {
            if payload.event() == PageLoadEvent::Finished {
                eprintln!("quanta-lab: webview load finished");
            }
        })
        .build(tauri::generate_context!())
        .expect("error while building Quanta Lab")
        .run(|app, event| {
            if matches!(event, tauri::RunEvent::Exit) {
                app.state::<Arc<workers::Queue>>().close();
                app.state::<Arc<go::GoRuntime>>().close();
                app.state::<Arc<ipc::Comparison>>().close();
                if let Ok(mut python) = app.state::<runtime::RuntimeState>().lock() {
                    python.take();
                }
                if let Ok(mut session) = app.state::<external_editor::ExternalEditor>().lock() {
                    session.take();
                }
            }
        });
}
