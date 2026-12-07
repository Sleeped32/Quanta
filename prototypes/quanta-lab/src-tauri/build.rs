fn main() {
    let attributes =
        tauri_build::Attributes::new().app_manifest(tauri_build::AppManifest::new().commands(&[
            "read_selection_snapshot",
            "update_selection",
            "detach_inspector",
            "return_inspector",
            "start_external_editor",
            "read_python_runtime",
            "restart_python_runtime",
            "compare_python_ipc",
            "worker_queue",
            "read_market_window",
            "go_snapshot",
            "go_discover",
            "go_chat",
            "go_cancel",
        ]));
    tauri_build::try_build(attributes).expect("failed to run tauri-build");
}
