use serde::Serialize;
use tauri::Manager;

pub const BTC_ID: &str = "BTC/USDT";
pub const ETH_ID: &str = "ETH/USDT";
const SNAPSHOT_VERSION: u16 = 1;

#[derive(Clone, Debug, PartialEq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct SelectionSnapshot {
    pub version: u16,
    pub revision: u64,
    pub selected_object_id: String,
    pub inspector_detached: bool,
}

#[derive(Debug)]
pub struct SelectionState {
    snapshot: SelectionSnapshot,
}

impl Default for SelectionState {
    fn default() -> Self {
        Self {
            snapshot: SelectionSnapshot {
                version: SNAPSHOT_VERSION,
                revision: 0,
                selected_object_id: BTC_ID.to_owned(),
                inspector_detached: false,
            },
        }
    }
}

impl SelectionState {
    pub fn snapshot(&self) -> SelectionSnapshot {
        self.snapshot.clone()
    }

    pub fn select(&mut self, object_id: &str) -> Result<SelectionSnapshot, String> {
        if object_id != BTC_ID && object_id != ETH_ID {
            return Err("unknown object ID".to_owned());
        }
        if self.snapshot.selected_object_id == object_id {
            return Ok(self.snapshot());
        }

        self.advance_revision()?;
        self.snapshot.selected_object_id = object_id.to_owned();
        Ok(self.snapshot())
    }

    pub fn set_inspector_detached(&mut self, detached: bool) -> Result<SelectionSnapshot, String> {
        if self.snapshot.inspector_detached == detached {
            return Ok(self.snapshot());
        }

        self.advance_revision()?;
        self.snapshot.inspector_detached = detached;
        Ok(self.snapshot())
    }

    fn advance_revision(&mut self) -> Result<(), String> {
        self.snapshot.revision = self
            .snapshot
            .revision
            .checked_add(1)
            .ok_or_else(|| "selection revision exhausted".to_owned())?;
        Ok(())
    }
}

pub const MAIN_LABEL: &str = "main";
pub const INSPECTOR_LABEL: &str = "inspector";
pub const SNAPSHOT_EVENT: &str = "quanta://snapshot-changed";
const STATE_ERROR: &str = "selection state unavailable";

fn ensure_caller(label: &str, allowed: &[&str]) -> Result<(), String> {
    if allowed.contains(&label) {
        Ok(())
    } else {
        Err("window is not allowed to use this command".to_owned())
    }
}

fn emit_snapshot(app: &tauri::AppHandle, snapshot: &SelectionSnapshot) -> Result<(), String> {
    tauri::Emitter::emit(app, SNAPSHOT_EVENT, snapshot).map_err(|error| error.to_string())
}

fn current_snapshot(app: &tauri::AppHandle) -> Result<SelectionSnapshot, String> {
    let state = app.state::<std::sync::Mutex<SelectionState>>();
    let state = state.lock().map_err(|_| STATE_ERROR.to_owned())?;
    Ok(state.snapshot())
}

fn set_detached(app: &tauri::AppHandle, detached: bool) -> Result<SelectionSnapshot, String> {
    let snapshot = {
        let state = app.state::<std::sync::Mutex<SelectionState>>();
        let mut state = state.lock().map_err(|_| STATE_ERROR.to_owned())?;
        state.set_inspector_detached(detached)?
    };
    emit_snapshot(app, &snapshot)?;
    Ok(snapshot)
}

#[tauri::command]
pub fn read_selection_snapshot(
    window: tauri::WebviewWindow,
    app: tauri::AppHandle,
) -> Result<SelectionSnapshot, String> {
    ensure_caller(window.label(), &[MAIN_LABEL, INSPECTOR_LABEL])?;
    current_snapshot(&app)
}

#[tauri::command]
pub fn update_selection(
    window: tauri::WebviewWindow,
    app: tauri::AppHandle,
    object_id: String,
) -> Result<SelectionSnapshot, String> {
    ensure_caller(window.label(), &[MAIN_LABEL, INSPECTOR_LABEL])?;
    let snapshot = {
        let state = app.state::<std::sync::Mutex<SelectionState>>();
        let mut state = state.lock().map_err(|_| STATE_ERROR.to_owned())?;
        state.select(&object_id)?
    };
    emit_snapshot(&app, &snapshot)?;
    Ok(snapshot)
}

#[tauri::command]
pub fn detach_inspector(
    window: tauri::WebviewWindow,
    app: tauri::AppHandle,
) -> Result<SelectionSnapshot, String> {
    ensure_caller(window.label(), &[MAIN_LABEL])?;
    if let Some(inspector) = app.get_webview_window(INSPECTOR_LABEL) {
        inspector.set_focus().map_err(|error| error.to_string())?;
    } else {
        tauri::WebviewWindowBuilder::new(
            &app,
            INSPECTOR_LABEL,
            tauri::WebviewUrl::App("index.html".into()),
        )
        .title("Quanta Lab — Inspector")
        .inner_size(420.0, 560.0)
        .min_inner_size(300.0, 320.0)
        .build()
        .map_err(|error| error.to_string())?;
    }

    set_detached(&app, true)
}

#[tauri::command]
pub fn return_inspector(window: tauri::WebviewWindow) -> Result<(), String> {
    ensure_caller(window.label(), &[INSPECTOR_LABEL])?;
    window.close().map_err(|error| error.to_string())
}

pub fn handle_window_event(window: &tauri::Window, event: &tauri::WindowEvent) {
    match (window.label(), event) {
        (MAIN_LABEL, tauri::WindowEvent::CloseRequested { api, .. }) => {
            api.prevent_close();
            if let Some(inspector) = window.app_handle().get_webview_window(INSPECTOR_LABEL) {
                if let Err(error) = inspector.destroy() {
                    eprintln!("quanta-lab: failed to destroy Inspector during exit: {error}");
                }
            }
            window.app_handle().exit(0);
        }
        (INSPECTOR_LABEL, tauri::WindowEvent::Destroyed) => {
            if let Err(error) = set_detached(&window.app_handle(), false) {
                eprintln!("quanta-lab: failed to publish Inspector close: {error}");
            }
        }
        _ => {}
    }
}

#[cfg(test)]
mod tests {
    use super::{SelectionState, BTC_ID, ETH_ID};

    #[test]
    fn default_snapshot_is_versioned_docked_and_btc() {
        let snapshot = SelectionState::default().snapshot();

        assert_eq!(snapshot.version, 1);
        assert_eq!(snapshot.revision, 0);
        assert_eq!(snapshot.selected_object_id, BTC_ID);
        assert!(!snapshot.inspector_detached);
    }

    #[test]
    fn fixed_object_selection_increments_revision() {
        let mut state = SelectionState::default();

        let updated = state.select(ETH_ID).expect("ETH is a fixed object");

        assert_eq!(updated.selected_object_id, ETH_ID);
        assert_eq!(updated.revision, 1);
        assert_eq!(state.snapshot(), updated);
    }

    #[test]
    fn repeated_selection_does_not_advance_revision() {
        let mut state = SelectionState::default();

        let updated = state.select(BTC_ID).expect("BTC is a fixed object");

        assert_eq!(updated.revision, 0);
        assert_eq!(state.snapshot(), updated);
    }

    #[test]
    fn unknown_object_is_rejected_without_mutation() {
        let mut state = SelectionState::default();
        let before = state.snapshot();

        let error = state
            .select("DOGE/USDT")
            .expect_err("unknown IDs are invalid");

        assert!(error.contains("unknown object"));
        assert_eq!(state.snapshot(), before);
    }

    #[test]
    fn caller_validation_accepts_only_explicit_windows() {
        assert!(super::ensure_caller("main", &["main"]).is_ok());
        assert!(super::ensure_caller("inspector", &["main", "inspector"]).is_ok());
        assert!(super::ensure_caller("inspector", &["main"]).is_err());
        assert!(super::ensure_caller("main", &["inspector"]).is_err());
        assert!(super::ensure_caller("other", &["main", "inspector"]).is_err());
    }

    #[test]
    fn detached_changes_are_monotonic_and_idempotent() {
        let mut state = SelectionState::default();

        let detached = state
            .set_inspector_detached(true)
            .expect("revision available");
        let repeated = state
            .set_inspector_detached(true)
            .expect("repeat is a no-op");
        let docked = state
            .set_inspector_detached(false)
            .expect("revision available");

        assert_eq!(detached.revision, 1);
        assert!(detached.inspector_detached);
        assert_eq!(repeated, detached);
        assert_eq!(docked.revision, 2);
        assert!(!docked.inspector_detached);
        assert_eq!(docked.selected_object_id, BTC_ID);
    }
}
