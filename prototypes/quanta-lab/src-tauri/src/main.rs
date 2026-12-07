use tauri::webview::PageLoadEvent;

fn main() {
    tauri::Builder::default()
        .on_page_load(|_webview, payload| {
            if payload.event() == PageLoadEvent::Finished {
                eprintln!("quanta-lab: webview load finished");
            }
        })
        .run(tauri::generate_context!())
        .expect("error while running Quanta Lab");
}
