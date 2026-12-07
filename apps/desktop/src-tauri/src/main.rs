use tauri::webview::PageLoadEvent;

fn main() {
    tauri::Builder::default()
        .on_page_load(|_, payload| {
            if payload.event() == PageLoadEvent::Finished {
                eprintln!("quanta: desktop document loaded");
            }
        })
        .run(tauri::generate_context!())
        .expect("failed to run the Quanta desktop shell");
}
