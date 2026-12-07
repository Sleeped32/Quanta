mod external_editor;
mod inspector;

use std::sync::Mutex;
use tauri::webview::PageLoadEvent;
use tauri::Manager;

fn main() {
    tauri::Builder::default()
        .manage(Mutex::new(inspector::SelectionState::default()))
        .manage(external_editor::ExternalEditor::default())
        .invoke_handler(tauri::generate_handler![
            inspector::read_selection_snapshot,
            inspector::update_selection,
            inspector::detach_inspector,
            inspector::return_inspector,
            external_editor::start_external_editor,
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
                if let Ok(mut session) = app.state::<external_editor::ExternalEditor>().lock() {
                    session.take();
                }
            }
        });
}
