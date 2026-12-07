mod inspector;

use std::sync::Mutex;
use tauri::webview::PageLoadEvent;

fn main() {
    tauri::Builder::default()
        .manage(Mutex::new(inspector::SelectionState::default()))
        .invoke_handler(tauri::generate_handler![
            inspector::read_selection_snapshot,
            inspector::update_selection,
            inspector::detach_inspector,
            inspector::return_inspector,
        ])
        .on_window_event(inspector::handle_window_event)
        .on_page_load(|_webview, payload| {
            if payload.event() == PageLoadEvent::Finished {
                eprintln!("quanta-lab: webview load finished");
            }
        })
        .run(tauri::generate_context!())
        .expect("error while running Quanta Lab");
}
