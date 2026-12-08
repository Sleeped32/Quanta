use quanta_desktop_host::catalog::Catalog;
use quanta_desktop_host::diagnostics::{Code, Entry, Journal};
use quanta_desktop_host::download::ResourceBudget;
use quanta_desktop_host::experiment_queue::{
    ExperimentBatch, ExperimentJob, ExperimentQueue, ExperimentTemplate, IntelligentSearchRequest,
    ParetoStudy, SearchPlan, plan_intelligent,
};
use quanta_desktop_host::external_editor::{EditorUpdate, ExternalEditor};
use quanta_desktop_host::go::{Go, Model};
use quanta_desktop_host::historical_replay::saved::{self, ReplayComparison, SavedReplay};
use quanta_desktop_host::historical_replay::{
    Breakpoint, HistoricalReplay, ObservedCandle, OrderSide, ReplaySnapshot, ReplayTimeline,
};
use quanta_desktop_host::ipc::JobState;
use quanta_desktop_host::jobs::{Job, Scheduler};
use quanta_desktop_host::mentor::{FIXTURE_CONTEXT, MODEL, MODEL_NAME, Mentor, Turn, Update};
use quanta_desktop_host::runtime::{Phase, Runtime, Snapshot};
use std::{
    num::NonZeroU16,
    path::PathBuf,
    sync::{Arc, Mutex},
    time::Instant,
};
use tauri::{Manager, State, webview::PageLoadEvent};

#[derive(Default)]
struct HistoricalReplayState(Mutex<HistoricalReplay>);

struct MentorState(Option<Mentor>);

struct GoState {
    provider: Option<Arc<Go>>,
    mock: bool,
}

struct JournalState(Option<Arc<Journal>>);
struct CatalogState(Option<Arc<Catalog>>);
struct JobStateStore(Mutex<Option<Scheduler>>);

type RuntimeState = Mutex<Option<Runtime>>;

#[derive(serde::Deserialize)]
#[serde(rename_all = "camelCase")]
enum UiFailure {
    UiRenderFailed,
    UiOperationFailed,
}

#[tauri::command]
async fn dataset_quality(
    app: tauri::AppHandle,
    id: String,
    offset: usize,
) -> Result<serde_json::Value, String> {
    let root = market_root(&app)?;
    tauri::async_runtime::spawn_blocking(move || {
        quanta_desktop_host::library::quality(&root, &id, offset)
    })
    .await
    .map_err(|e| e.to_string())?
}

#[tauri::command]
async fn start_historical_replay(
    app: tauri::AppHandle,
    dataset_id: String,
    start_ms: u64,
    strategy_revision: Option<String>,
) -> Result<ReplaySnapshot, String> {
    let generation = with_historical_replay(app.clone(), |replay| Ok(replay.reserve())).await?;
    let (timeline, python) =
        prepare_historical_replay(&app, dataset_id, start_ms, strategy_revision).await?;
    with_historical_replay(app, move |replay| {
        replay.install(generation, timeline, python)
    })
    .await
}

async fn prepare_historical_replay(
    app: &tauri::AppHandle,
    dataset_id: String,
    start_ms: u64,
    strategy_revision: Option<String>,
) -> Result<(ReplayTimeline, PathBuf), String> {
    if dataset_id.len() != 64 || !dataset_id.bytes().all(|byte| byte.is_ascii_hexdigit()) {
        return Err("Choose a pinned historical dataset.".into());
    }
    if strategy_revision.as_deref().is_some_and(|id| {
        id != "buy-hold" && (id.len() != 64 || !id.bytes().all(|byte| byte.is_ascii_hexdigit()))
    }) {
        return Err("Choose a published replay strategy.".into());
    }
    let root = market_root(app)?;
    let python = std::env::var_os("QUANTA_PYTHON")
        .map(PathBuf::from)
        .filter(|path| path.is_absolute())
        .ok_or("Configure the research interpreter.")?;
    let reader = python.clone();
    let timeline = tauri::async_runtime::spawn_blocking(move || {
        let mut command = std::process::Command::new(reader);
        command
            .env_clear()
            .args(["-I", "-B", "-m", "quanta_research.interactive_replay"])
            .arg(root)
            .arg(&dataset_id)
            .arg(start_ms.to_string())
            .arg("10000");
        if let Some(revision) = &strategy_revision {
            command.arg(revision);
        }
        let output = command
            .output()
            .map_err(|_| "Could not start the historical replay reader.")?;
        if !output.status.success() || output.stdout.len() > 16 * 1024 * 1024 {
            return Err("Could not prepare the historical replay timeline.".to_owned());
        }
        let report: serde_json::Value = serde_json::from_slice(&output.stdout)
            .map_err(|_| "Invalid historical replay response.")?;
        if report["valid"] != true {
            return Err(report["error"]
                .as_str()
                .unwrap_or("Historical replay unavailable.")
                .to_owned());
        }
        let timeline: ReplayTimeline =
            serde_json::from_value(report).map_err(|_| "Invalid historical replay timeline.")?;
        if timeline.dataset_id != dataset_id || timeline.start_ms != start_ms {
            return Err("Historical replay returned the wrong dataset window.".into());
        }
        if timeline.strategy_id() != strategy_revision.as_deref() {
            return Err("Historical replay returned the wrong strategy identity.".into());
        }
        Ok(timeline)
    })
    .await
    .map_err(|error| error.to_string())??;
    Ok((timeline, python))
}

// Settlement can do subprocess I/O. Serialize transitions off the webview thread.
async fn with_historical_replay<T: Send + 'static>(
    app: tauri::AppHandle,
    operation: impl FnOnce(&mut HistoricalReplay) -> Result<T, String> + Send + 'static,
) -> Result<T, String> {
    tauri::async_runtime::spawn_blocking(move || {
        let state = app.state::<HistoricalReplayState>();
        let mut replay = state.0.lock().map_err(|_| "Replay runtime unavailable.")?;
        operation(&mut replay)
    })
    .await
    .map_err(|_| "Replay operation could not finish.")?
}

fn replay_catalog(app: &tauri::AppHandle) -> Result<Arc<Catalog>, String> {
    app.state::<CatalogState>()
        .0
        .clone()
        .ok_or_else(|| "The saved replay catalog is unavailable.".into())
}

#[tauri::command]
async fn list_historical_replay_sessions(
    app: tauri::AppHandle,
    before: Option<u32>,
) -> Result<Vec<SavedReplay>, String> {
    let catalog = replay_catalog(&app)?;
    tauri::async_runtime::spawn_blocking(move || saved::list(&catalog, before))
        .await
        .map_err(|_| "Could not list saved replay sessions.")?
}

#[tauri::command]
async fn save_historical_replay_session(
    app: tauri::AppHandle,
    generation: u32,
    name: String,
) -> Result<SavedReplay, String> {
    let catalog = replay_catalog(&app)?;
    with_historical_replay(app, move |replay| {
        replay.save_session(&catalog, generation, &name)
    })
    .await
}

#[tauri::command]
async fn branch_historical_replay_session(
    app: tauri::AppHandle,
    source: u32,
    name: String,
) -> Result<SavedReplay, String> {
    let catalog = replay_catalog(&app)?;
    tauri::async_runtime::spawn_blocking(move || saved::branch(&catalog, source, &name))
        .await
        .map_err(|_| "Could not create the replay branch.")?
}

#[tauri::command]
async fn compare_historical_replay_sessions(
    app: tauri::AppHandle,
    manual_id: u32,
    strategy_id: u32,
) -> Result<ReplayComparison, String> {
    let catalog = replay_catalog(&app)?;
    let pair = tauri::async_runtime::spawn_blocking(move || {
        saved::read_comparison(&catalog, manual_id, strategy_id)
    })
    .await
    .map_err(|_| "Could not load the replay comparison.")??;
    let (manual_timeline, python) = prepare_historical_replay(
        &app,
        pair.manual.dataset_id.clone(),
        pair.manual.start_ms,
        None,
    )
    .await?;
    let (strategy_timeline, _) = prepare_historical_replay(
        &app,
        pair.strategy.dataset_id.clone(),
        pair.strategy.start_ms,
        pair.strategy.strategy_id.clone(),
    )
    .await?;
    tauri::async_runtime::spawn_blocking(move || {
        pair.restore(manual_timeline, strategy_timeline, python)
    })
    .await
    .map_err(|_| "Could not reconstruct the replay comparison.")?
}

#[tauri::command]
async fn open_historical_replay_session(
    app: tauri::AppHandle,
    id: u32,
) -> Result<ReplaySnapshot, String> {
    let catalog = replay_catalog(&app)?;
    let generation = with_historical_replay(app.clone(), |replay| Ok(replay.reserve())).await?;
    let checkpoint = tauri::async_runtime::spawn_blocking(move || saved::read(&catalog, id))
        .await
        .map_err(|_| "Could not load the saved replay session.")??;
    let (timeline, python) = prepare_historical_replay(
        &app,
        checkpoint.dataset_id.clone(),
        checkpoint.start_ms,
        checkpoint.strategy_id.clone(),
    )
    .await?;
    with_historical_replay(app, move |replay| {
        replay.restore(generation, timeline, python, checkpoint)
    })
    .await
}

#[tauri::command]
async fn step_historical_replay(
    app: tauri::AppHandle,
    generation: u32,
    restart: bool,
) -> Result<ReplaySnapshot, String> {
    with_historical_replay(app, move |replay| replay.step(generation, restart)).await
}

#[tauri::command]
async fn step_historical_replay_signal(
    app: tauri::AppHandle,
    generation: u32,
) -> Result<ReplaySnapshot, String> {
    with_historical_replay(app, move |replay| replay.step_signal(generation)).await
}

#[tauri::command]
async fn submit_historical_replay_order(
    app: tauri::AppHandle,
    generation: u32,
    revision: u32,
    side: OrderSide,
    quantity: String,
) -> Result<ReplaySnapshot, String> {
    with_historical_replay(app, move |replay| {
        replay.submit(generation, revision, side, quantity)
    })
    .await
}

#[tauri::command]
async fn play_historical_replay(
    app: tauri::AppHandle,
    generation: u32,
    rate: u8,
    breakpoint: Option<Breakpoint>,
) -> Result<ReplaySnapshot, String> {
    with_historical_replay(app, move |replay| {
        replay.play_at(generation, rate, breakpoint, Instant::now())
    })
    .await
}

#[tauri::command]
async fn pause_historical_replay(
    app: tauri::AppHandle,
    generation: u32,
) -> Result<ReplaySnapshot, String> {
    with_historical_replay(app, move |replay| {
        replay.pause_at(generation, Instant::now())
    })
    .await
}

#[tauri::command]
async fn tick_historical_replay(
    app: tauri::AppHandle,
    generation: u32,
) -> Result<ReplaySnapshot, String> {
    with_historical_replay(app, move |replay| {
        replay.tick_at(generation, Instant::now())
    })
    .await
}

#[tauri::command]
async fn visible_replay_candles(
    app: tauri::AppHandle,
    generation: u32,
    position: usize,
) -> Result<Vec<ObservedCandle>, String> {
    with_historical_replay(app, move |replay| {
        replay.visible_candles(generation, position)
    })
    .await
}

#[tauri::command]
async fn chart_page(
    app: tauri::AppHandle,
    id: String,
    offset: u32,
    period: u16,
    focus_open_ms: Option<u64>,
    comparison_period: Option<u16>,
) -> Result<serde_json::Value, String> {
    if id.len() != 64 || !id.bytes().all(|b| b.is_ascii_hexdigit()) {
        return Err("Invalid version.".into());
    }
    let root = market_root(&app)?;
    let python = std::env::var_os("QUANTA_PYTHON")
        .map(PathBuf::from)
        .filter(|p| p.is_absolute())
        .ok_or("Configure the research interpreter.")?;
    tauri::async_runtime::spawn_blocking(move || {
        let mut command = std::process::Command::new(python);
        command
            .env_clear()
            .args(["-I", "-B", "-m", "quanta_research.chart_page"])
            .arg(root)
            .arg(id)
            .arg(offset.to_string())
            .arg(period.to_string());
        if let Some(focus) = focus_open_ms {
            command.arg(focus.to_string());
        }
        if let Some(period) = comparison_period {
            command.arg("--comparison-period").arg(period.to_string());
        }
        let output = command
            .output()
            .map_err(|_| "Could not start chart reader.")?;
        if !output.status.success() || output.stdout.len() > 512 * 1024 {
            return Err("Could not read the selected dataset page.".into());
        }
        serde_json::from_slice(&output.stdout).map_err(|_| "Invalid chart response.".into())
    })
    .await
    .map_err(|e| e.to_string())?
}

#[tauri::command]
async fn strategy_editor(
    app: tauri::AppHandle,
    request: serde_json::Value,
) -> Result<serde_json::Value, String> {
    let python = std::env::var_os("QUANTA_PYTHON")
        .map(PathBuf::from)
        .filter(|p| p.is_absolute())
        .ok_or("Configure the research interpreter.")?;
    let operation = request.get("op").and_then(serde_json::Value::as_str);
    let source_request = operation == Some("validate_source");
    let library_request = matches!(
        operation,
        Some(
            "save_strategy_draft"
                | "load_strategy_draft"
                | "publish_strategy"
                | "list_strategy_versions"
                | "load_strategy_version"
                | "branch_strategy"
                | "strategy_lineage"
                | "preview_signal"
                | "verify_strategy"
                | "publish_component"
                | "list_component_versions"
                | "load_component_version"
        )
    );
    let library_root = library_request.then(|| market_root(&app)).transpose()?;
    let request_limit = if source_request || library_request {
        512 * 1024
    } else {
        64 * 1024
    };
    let response_limit = if library_request {
        512 * 1024
    } else {
        64 * 1024
    };
    if source_request
        && request
            .get("source")
            .and_then(serde_json::Value::as_str)
            .is_some_and(|source| source.len() > 64 * 1024)
    {
        return Err("Python source exceeds the 64 KiB limit.".into());
    }
    let payload = serde_json::to_vec(&request).map_err(|e| e.to_string())?;
    if payload.len() > request_limit {
        return Err("Request exceeds the editor budget.".into());
    }
    tauri::async_runtime::spawn_blocking(move || {
        use std::io::Write;
        use std::process::{Command, Stdio};
        let mut command = Command::new(python);
        command
            .env_clear()
            .args(["-I", "-B", "-m", "quanta_research.studio_bridge"]);
        if let Some(root) = library_root {
            command.arg(root);
        }
        let mut child = command
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::null())
            .spawn()
            .map_err(|e| e.to_string())?;
        let written = child
            .stdin
            .take()
            .ok_or("Editor pipe unavailable.")?
            .write_all(&payload);
        let output = child.wait_with_output().map_err(|e| e.to_string())?;
        if written.is_err() || !output.status.success() || output.stdout.len() > response_limit {
            return Err("Could not complete editor request.".into());
        }
        serde_json::from_slice(&output.stdout).map_err(|_| "Invalid editor response.".into())
    })
    .await
    .map_err(|e| e.to_string())?
}

type ExternalEditorState = Mutex<ExternalEditor>;

#[tauri::command]
fn start_external_python(
    window: tauri::WebviewWindow,
    state: State<'_, ExternalEditorState>,
    source: String,
) -> Result<String, &'static str> {
    if window.label() != "main" {
        return Err("Open the Python editor from Strategy Studio.");
    }
    state
        .lock()
        .map_err(|_| "External editor unavailable.")?
        .start(source)
}

#[tauri::command]
fn update_external_python(
    state: State<'_, ExternalEditorState>,
    id: String,
) -> Result<EditorUpdate, &'static str> {
    state
        .lock()
        .map_err(|_| "External editor unavailable.")?
        .update(&id)
}

#[tauri::command]
fn stop_external_python(state: State<'_, ExternalEditorState>, id: String) {
    if let Ok(mut editor) = state.lock() {
        editor.stop(&id);
    }
}

struct ExperimentQueueState(Mutex<Option<ExperimentQueue>>);

#[tauri::command]
async fn experiment_compatibility(
    app: tauri::AppHandle,
    config: serde_json::Value,
) -> Result<serde_json::Value, String> {
    let config = config.to_string();
    if config.len() > 65536 {
        return Err("Invalid experiment configuration.".into());
    }
    let python = std::env::var_os("QUANTA_PYTHON")
        .map(PathBuf::from)
        .filter(|p| p.is_absolute())
        .ok_or("Configure the research interpreter.")?;
    let root = market_root(&app)?;
    tauri::async_runtime::spawn_blocking(move || {
        let output = std::process::Command::new(python)
            .env_clear()
            .args(["-I", "-B", "-m", "quanta_research.engine_compatibility"])
            .arg(root)
            .arg(config)
            .output()
            .map_err(|_| "Could not start engine compatibility check.")?;
        if !output.status.success() || output.stdout.len() > 4096 {
            return Err("Could not verify engine compatibility for the saved inputs.".into());
        }
        serde_json::from_slice(&output.stdout)
            .map_err(|_| "Invalid engine compatibility result.".into())
    })
    .await
    .map_err(|e| e.to_string())?
}

#[tauri::command]
fn start_experiment(
    state: State<'_, ExperimentQueueState>,
    config: serde_json::Value,
    budget: Option<ResourceBudget>,
) -> Result<u32, String> {
    let queue = state
        .0
        .lock()
        .map_err(|_| "Experiment queue unavailable.")?;
    let queue = queue.as_ref().ok_or("Experiment queue unavailable.")?;
    match budget {
        Some(budget) => queue.enqueue_with_budget(config.to_string(), budget),
        None => queue.enqueue(config.to_string()),
    }
    .map_err(|error| error.to_string())
}

#[tauri::command]
fn save_experiment_template(
    state: State<'_, ExperimentQueueState>,
    job: u32,
    name: String,
) -> Result<u32, String> {
    state
        .0
        .lock()
        .map_err(|_| "Experiment queue unavailable.")?
        .as_ref()
        .ok_or("Experiment queue unavailable.")?
        .save_template(job, &name)
        .map_err(|error| error.to_string())
}

#[tauri::command]
fn list_experiment_templates(
    state: State<'_, ExperimentQueueState>,
    offset: u32,
) -> Result<Vec<ExperimentTemplate>, String> {
    state
        .0
        .lock()
        .map_err(|_| "Experiment queue unavailable.")?
        .as_ref()
        .ok_or("Experiment queue unavailable.")?
        .templates(offset)
        .map_err(|error| error.to_string())
}

#[tauri::command]
fn run_experiment_template(
    state: State<'_, ExperimentQueueState>,
    id: u32,
    dataset: Option<String>,
) -> Result<u32, String> {
    state
        .0
        .lock()
        .map_err(|_| "Experiment queue unavailable.")?
        .as_ref()
        .ok_or("Experiment queue unavailable.")?
        .run_template(id, dataset)
        .map_err(|error| error.to_string())
}

#[tauri::command]
fn experiment_worker_limit(
    state: State<'_, ExperimentQueueState>,
    limit: Option<usize>,
) -> Result<usize, String> {
    let queue = state
        .0
        .lock()
        .map_err(|_| "Experiment queue unavailable.")?;
    let queue = queue.as_ref().ok_or("Experiment queue unavailable.")?;
    if let Some(limit) = limit {
        queue
            .set_worker_limit(limit)
            .map_err(|error| error.to_string())?;
    }
    queue.worker_limit().map_err(|error| error.to_string())
}

#[tauri::command]
fn start_experiment_batch(
    state: State<'_, ExperimentQueueState>,
    config: serde_json::Value,
    datasets: Vec<String>,
    budget: ResourceBudget,
) -> Result<ExperimentBatch, String> {
    state
        .0
        .lock()
        .map_err(|_| "Experiment queue unavailable.")?
        .as_ref()
        .ok_or("Experiment queue unavailable.")?
        .enqueue_batch(config, datasets, budget)
        .map_err(|error| error.to_string())
}

#[tauri::command]
async fn validate_experiment_search_space(input: String) -> Result<serde_json::Value, String> {
    if input.len() > 16384 {
        return Err("Search space exceeds the input size limit.".into());
    }
    let python = std::env::var_os("QUANTA_PYTHON")
        .map(PathBuf::from)
        .filter(|path| path.is_absolute())
        .ok_or("Configure the research interpreter.")?;
    tauri::async_runtime::spawn_blocking(move || {
        let output = std::process::Command::new(python)
            .env_clear()
            .args(["-I", "-B", "-m", "quanta_research.search_space"])
            .arg(input)
            .output()
            .map_err(|_| "Could not start the search validation worker.")?;
        if !output.status.success() || output.stdout.len() > 4096 {
            return Err("Could not verify the search space.".into());
        }
        serde_json::from_slice(&output.stdout)
            .map_err(|_| "Invalid search validation response.".into())
    })
    .await
    .map_err(|error| error.to_string())?
}

#[derive(serde::Deserialize, serde::Serialize)]
struct RandomSearchRequest {
    trials: u32,
    seed: u32,
}

#[tauri::command]
async fn start_experiment_search(
    app: tauri::AppHandle,
    state: State<'_, ExperimentQueueState>,
    config: serde_json::Value,
    input: String,
    budget: ResourceBudget,
    random: Option<RandomSearchRequest>,
    intelligent: Option<IntelligentSearchRequest>,
) -> Result<ExperimentBatch, String> {
    let dataset_id = config
        .get("dataset_id")
        .and_then(serde_json::Value::as_str)
        .filter(|id| id.len() == 64)
        .ok_or("Choose a pinned dataset.")?
        .to_owned();
    let config = config.to_string();
    if config.len() > 65536 || input.len() > 16384 {
        return Err("Search configuration exceeds the input size limit.".into());
    }
    let root = market_root(&app)?;
    tauri::async_runtime::spawn_blocking(move || {
        quanta_desktop_host::library::require_search_dataset(&root, &dataset_id)
    })
    .await
    .map_err(|error| error.to_string())??;
    let python = std::env::var_os("QUANTA_PYTHON")
        .map(PathBuf::from)
        .filter(|path| path.is_absolute())
        .ok_or("Configure the research interpreter.")?;
    let source = input.clone();
    if let Some(request) = intelligent {
        if random.is_some() {
            return Err("Choose one search method.".into());
        }
        let base = config.clone();
        let plan = tauri::async_runtime::spawn_blocking(move || {
            plan_intelligent(&python, &config, &input, request, "[]")
                .map_err(|error| error.to_string())
        })
        .await
        .map_err(|error| error.to_string())??;
        return state
            .0
            .lock()
            .map_err(|_| "Experiment queue unavailable.")?
            .as_ref()
            .ok_or("Experiment queue unavailable.")?
            .enqueue_intelligent(plan, source, base, request, budget)
            .map_err(|error| error.to_string());
    }
    let seed = random.as_ref().map(|request| request.seed);
    let planned = tauri::async_runtime::spawn_blocking(move || -> Result<SearchPlan, String> {
        let mut command = std::process::Command::new(python);
        command
            .env_clear()
            .args(["-I", "-B", "-m", "quanta_research.grid_search"])
            .arg(config)
            .arg(input);
        if let Some(random) = random {
            command.arg(serde_json::to_string(&random).map_err(|error| error.to_string())?);
        }
        let output = command
            .output()
            .map_err(|_| "Could not start the search planner.")?;
        if !output.status.success() || output.stdout.len() > 2 * 1024 * 1024 {
            return Err("Could not verify the search plan.".into());
        }
        let report: serde_json::Value =
            serde_json::from_slice(&output.stdout).map_err(|_| "Invalid search plan.")?;
        if report.get("valid").and_then(serde_json::Value::as_bool) != Some(true) {
            return Err(report
                .get("error")
                .and_then(serde_json::Value::as_str)
                .unwrap_or("Could not validate the search plan.")
                .to_owned());
        }
        serde_json::from_value(report).map_err(|_| "Invalid search plan.".into())
    })
    .await
    .map_err(|error| error.to_string())??;
    state
        .0
        .lock()
        .map_err(|_| "Experiment queue unavailable.")?
        .as_ref()
        .ok_or("Experiment queue unavailable.")?
        .enqueue_search(planned.space_id, source, seed, planned.trials, budget)
        .map_err(|error| error.to_string())
}

#[tauri::command]
fn experiment_pareto(
    state: State<'_, ExperimentQueueState>,
    batch_id: u32,
) -> Result<ParetoStudy, String> {
    state
        .0
        .lock()
        .map_err(|_| "Experiment queue unavailable.")?
        .as_ref()
        .ok_or("Experiment queue unavailable.")?
        .pareto_study(batch_id)
        .map_err(|error| error.to_string())
}

#[tauri::command]
fn experiment_status(state: State<'_, ExperimentQueueState>) -> Result<Vec<ExperimentJob>, String> {
    state
        .0
        .lock()
        .map_err(|_| "Experiment queue unavailable.")?
        .as_ref()
        .ok_or("Experiment queue unavailable.")?
        .recent()
        .map_err(|error| error.to_string())
}

#[tauri::command]
fn cancel_experiment(state: State<'_, ExperimentQueueState>, id: u32) -> Result<(), String> {
    state
        .0
        .lock()
        .map_err(|_| "Experiment queue unavailable.")?
        .as_ref()
        .ok_or("Experiment queue unavailable.")?
        .cancel(id)
        .map_err(|error| error.to_string())
}

#[tauri::command]
fn retry_experiment(state: State<'_, ExperimentQueueState>, id: u32) -> Result<u32, String> {
    state
        .0
        .lock()
        .map_err(|_| "Experiment queue unavailable.")?
        .as_ref()
        .ok_or("Experiment queue unavailable.")?
        .retry(id)
        .map_err(|error| error.to_string())
}

#[tauri::command]
fn recover_experiment(state: State<'_, ExperimentQueueState>, id: u32) -> Result<u32, String> {
    state
        .0
        .lock()
        .map_err(|_| "Experiment queue unavailable.")?
        .as_ref()
        .ok_or("Experiment queue unavailable.")?
        .recover(id)
        .map_err(|error| error.to_string())
}

#[tauri::command]
async fn walk_forward_result(
    app: tauri::AppHandle,
    id: String,
) -> Result<serde_json::Value, String> {
    read_study_result(app, id, "walk-forward").await
}

#[tauri::command]
async fn component_ablation_result(
    app: tauri::AppHandle,
    id: String,
) -> Result<serde_json::Value, String> {
    read_study_result(app, id, "component-ablation").await
}

#[tauri::command]
async fn execution_cost_result(
    app: tauri::AppHandle,
    id: String,
) -> Result<serde_json::Value, String> {
    read_study_result(app, id, "execution-cost").await
}

async fn read_study_result(
    app: tauri::AppHandle,
    id: String,
    folder: &'static str,
) -> Result<serde_json::Value, String> {
    use sha2::{Digest, Sha256};
    use std::{fs::File, io::Read};

    if id.len() != 64 || !id.bytes().all(|byte| byte.is_ascii_hexdigit()) {
        return Err("Invalid study result ID.".into());
    }
    let directory = market_root(&app)?.join(folder);
    tauri::async_runtime::spawn_blocking(move || {
        const MAX_BYTES: u64 = 262144;
        let mut data = Vec::new();
        File::open(directory.join(format!("{id}.json")))
            .map_err(|_| "Study result unavailable.")?
            .take(MAX_BYTES + 1)
            .read_to_end(&mut data)
            .map_err(|_| "Could not read study result.")?;
        if data.len() as u64 > MAX_BYTES || hex::encode(Sha256::digest(&data)) != id {
            return Err("Study result failed checksum verification.".into());
        }
        serde_json::from_slice(&data).map_err(|_| "Invalid study result.".into())
    })
    .await
    .map_err(|error| error.to_string())?
}

#[derive(serde::Deserialize, serde::Serialize)]
struct ResamplingRequest {
    paths: u32,
    steps: u32,
    block: u32,
    seed: u32,
}

#[tauri::command]
async fn resample_experiment(
    app: tauri::AppHandle,
    id: String,
    settings: ResamplingRequest,
) -> Result<serde_json::Value, String> {
    require_analysis_id(&id)?;
    let request = serde_json::to_string(&settings).map_err(|error| error.to_string())?;
    run_saved_analysis(app, id, "quanta_research.resampling", Some(request)).await
}

#[tauri::command]
async fn analyze_resampling(
    app: tauri::AppHandle,
    id: String,
) -> Result<serde_json::Value, String> {
    require_analysis_id(&id)?;
    run_saved_analysis(app, id, "quanta_research.uncertainty", None).await
}

#[tauri::command]
async fn parameter_sensitivity(
    app: tauri::AppHandle,
    state: State<'_, ExperimentQueueState>,
    batch_id: u32,
) -> Result<serde_json::Value, String> {
    let source = state
        .0
        .lock()
        .map_err(|_| "Experiment queue unavailable.")?
        .as_ref()
        .ok_or("Experiment queue unavailable.")?
        .sensitivity_source(batch_id)
        .map_err(|error| error.to_string())?;
    let request = serde_json::to_string(&source).map_err(|error| error.to_string())?;
    run_saved_analysis(
        app,
        batch_id.to_string(),
        "quanta_research.parameter_sensitivity",
        Some(request),
    )
    .await
}

#[tauri::command]
async fn experiment_lineage(app: tauri::AppHandle, id: u32) -> Result<serde_json::Value, String> {
    run_saved_analysis(
        app,
        id.to_string(),
        "quanta_research.experiment_lineage",
        None,
    )
    .await
}

fn require_analysis_id(id: &str) -> Result<(), String> {
    if id.len() != 64 || !id.bytes().all(|byte| byte.is_ascii_hexdigit()) {
        return Err("Invalid analysis source ID.".into());
    }
    Ok(())
}

async fn run_saved_analysis(
    app: tauri::AppHandle,
    id: String,
    module: &'static str,
    request: Option<String>,
) -> Result<serde_json::Value, String> {
    let root = market_root(&app)?;
    let python = std::env::var_os("QUANTA_PYTHON")
        .map(PathBuf::from)
        .filter(|path| path.is_absolute())
        .ok_or("Configure the research interpreter.")?;
    tauri::async_runtime::spawn_blocking(move || {
        let output = std::process::Command::new(python)
            .env_clear()
            .args(["-I", "-B", "-m", module])
            .arg(root)
            .arg(id)
            .args(request)
            .output()
            .map_err(|_| "Could not start analysis.")?;
        if !output.status.success() || output.stdout.len() > 131072 {
            return Err("Could not complete analysis.".into());
        }
        let report: serde_json::Value =
            serde_json::from_slice(&output.stdout).map_err(|_| "Invalid analysis report.")?;
        if report.get("valid").and_then(serde_json::Value::as_bool) != Some(true) {
            return Err(report
                .get("error")
                .and_then(serde_json::Value::as_str)
                .unwrap_or("Could not complete analysis.")
                .to_owned());
        }
        Ok(report)
    })
    .await
    .map_err(|error| error.to_string())?
}

#[tauri::command]
async fn experiment_result(app: tauri::AppHandle, id: String) -> Result<serde_json::Value, String> {
    read_result_projection(app, id, Vec::new()).await
}

#[tauri::command]
async fn experiment_decisions(
    app: tauri::AppHandle,
    id: String,
    offset: u32,
    outcome: String,
    reason: Option<String>,
) -> Result<serde_json::Value, String> {
    if !matches!(
        outcome.as_str(),
        "all" | "filled" | "rejected" | "cancelled" | "no_order" | "pending"
    ) {
        return Err("Invalid signal outcome filter.".into());
    }
    let mut arguments = vec![offset.to_string(), outcome];
    arguments.extend(reason);
    read_result_projection(app, id, arguments).await
}

#[tauri::command]
async fn experiment_trades(
    app: tauri::AppHandle,
    id: String,
    offset: u32,
    index: Option<u32>,
) -> Result<serde_json::Value, String> {
    let mut arguments = vec!["trades".to_string(), offset.to_string()];
    arguments.extend(index.map(|value| value.to_string()));
    read_result_projection(app, id, arguments).await
}

#[tauri::command]
async fn experiment_chart(app: tauri::AppHandle, id: String) -> Result<serde_json::Value, String> {
    read_result_projection(app, id, vec!["chart".to_string()]).await
}

#[tauri::command]
async fn export_experiment_report(
    app: tauri::AppHandle,
    id: String,
) -> Result<serde_json::Value, String> {
    read_result_projection(app, id, vec!["report".to_string()]).await
}

async fn read_result_projection(
    app: tauri::AppHandle,
    id: String,
    arguments: Vec<String>,
) -> Result<serde_json::Value, String> {
    if id.len() != 64 || !id.bytes().all(|b| b.is_ascii_hexdigit()) {
        return Err("Invalid experiment ID.".into());
    }
    let python = std::env::var_os("QUANTA_PYTHON")
        .map(PathBuf::from)
        .filter(|p| p.is_absolute())
        .ok_or("Configure the research interpreter.")?;
    let root = market_root(&app)?;
    tauri::async_runtime::spawn_blocking(move || {
        let mut command = std::process::Command::new(python);
        command
            .env_clear()
            .args(["-I", "-B", "-m", "quanta_research.result_summary"])
            .arg(root)
            .arg(id)
            .args(arguments);
        let output = command
            .output()
            .map_err(|_| "Could not launch results reader.")?;
        if !output.status.success() || output.stdout.len() > 65536 {
            return Err("Result unavailable or damaged.".into());
        }
        serde_json::from_slice(&output.stdout).map_err(|_| "Invalid results projection.".into())
    })
    .await
    .map_err(|e| e.to_string())?
}

type DownloadState = Mutex<quanta_desktop_host::download::Manager>;

#[tauri::command]
fn start_download(
    app: tauri::AppHandle,
    state: State<'_, DownloadState>,
    first: String,
    last: String,
    parent: String,
) -> Result<(), String> {
    let python = std::env::var_os("QUANTA_PYTHON")
        .map(PathBuf::from)
        .ok_or("Configure the research interpreter in QUANTA_PYTHON.")?;
    state
        .lock()
        .map_err(|_| "Download manager unavailable.")?
        .start(&python, &market_root(&app)?, &first, &last, &parent)
}

#[tauri::command]
fn download_status(
    state: State<'_, DownloadState>,
) -> Result<quanta_desktop_host::download::Status, String> {
    state
        .lock()
        .map_err(|_| "Download manager unavailable.")?
        .status()
}

#[tauri::command]
fn cancel_download(state: State<'_, DownloadState>) -> Result<(), String> {
    state
        .lock()
        .map_err(|_| "Download manager unavailable.")?
        .cancel()
}

fn market_root(app: &tauri::AppHandle) -> Result<PathBuf, String> {
    app.path()
        .app_local_data_dir()
        .map(|p| p.join("private/market"))
        .map_err(|e| e.to_string())
}

#[derive(serde::Deserialize, serde::Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct SyntheticRegime {
    candles: u16,
    trend_bps: i16,
    volatility_bps: u16,
    gap_before: u16,
}

#[derive(serde::Deserialize, serde::Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct SyntheticSettings {
    seed: u32,
    candles: u16,
    start_price_cents: u32,
    trend_bps: i16,
    volatility_bps: u16,
    #[serde(skip_serializing_if = "Option::is_none")]
    regimes: Option<Vec<SyntheticRegime>>,
}

fn synthetic_market_request(
    arguments: Vec<std::ffi::OsString>,
) -> Result<serde_json::Value, String> {
    let python = std::env::var_os("QUANTA_PYTHON")
        .map(PathBuf::from)
        .filter(|path| path.is_absolute())
        .ok_or("Configure the research interpreter.")?;
    let output = std::process::Command::new(python)
        .env_clear()
        .args(["-I", "-B", "-m", "quanta_research.synthetic_market"])
        .args(arguments)
        .output()
        .map_err(|_| "Could not start the synthetic market operation.")?;
    if !output.status.success() || output.stdout.len() > 8192 {
        return Err("The synthetic market operation failed.".into());
    }
    let report: serde_json::Value =
        serde_json::from_slice(&output.stdout).map_err(|_| "Invalid synthetic market response.")?;
    if report["valid"] != true {
        return Err(report["error"]
            .as_str()
            .unwrap_or("The synthetic market operation failed.")
            .into());
    }
    Ok(report)
}

#[tauri::command]
async fn list_synthetic_scenario_templates() -> Result<serde_json::Value, String> {
    tauri::async_runtime::spawn_blocking(|| {
        let mut report = synthetic_market_request(vec!["--templates".into()])?;
        let templates = report["templates"].take();
        if !templates.is_array() {
            return Err("Invalid synthetic scenario templates.".into());
        }
        Ok(templates)
    })
    .await
    .map_err(|_| "Could not load synthetic scenario templates.")?
}

#[tauri::command]
async fn verify_synthetic_dataset_seed(
    app: tauri::AppHandle,
    id: String,
) -> Result<serde_json::Value, String> {
    if id.len() != 64 || !id.bytes().all(|byte| byte.is_ascii_hexdigit()) {
        return Err("Choose a published synthetic dataset.".into());
    }
    let root = market_root(&app)?;
    tauri::async_runtime::spawn_blocking(move || {
        let report = synthetic_market_request(vec![
            "--verify".into(),
            root.into_os_string(),
            id.clone().into(),
        ])?;
        if report["datasetId"].as_str() != Some(id.as_str())
            || !report["seed"].is_u64()
            || !report["generatorVersion"].is_u64()
        {
            return Err("Invalid synthetic seed verification response.".into());
        }
        Ok(report)
    })
    .await
    .map_err(|_| "Synthetic seed verification could not finish.")?
}

#[tauri::command]
async fn generate_synthetic_dataset(
    app: tauri::AppHandle,
    settings: SyntheticSettings,
    template_id: Option<String>,
) -> Result<String, String> {
    let root = market_root(&app)?;
    if settings
        .regimes
        .as_ref()
        .is_some_and(|regimes| regimes.len() > 8)
    {
        return Err("Choose two to eight market regimes.".into());
    }
    let payload =
        serde_json::to_string(&settings).map_err(|_| "Could not encode scenario settings.")?;
    if template_id.as_ref().is_some_and(|id| id.len() > 64) {
        return Err("Unknown synthetic scenario template.".into());
    }
    tauri::async_runtime::spawn_blocking(move || {
        let mut arguments = vec![root.clone().into_os_string(), payload.into()];
        if let Some(template_id) = template_id {
            arguments.push(template_id.into());
        }
        let report = synthetic_market_request(arguments)?;
        let dataset_id = report["datasetId"]
            .as_str()
            .ok_or("Missing synthetic dataset identity.")?;
        quanta_desktop_host::library::verify(&root, dataset_id)?;
        Ok(dataset_id.to_owned())
    })
    .await
    .map_err(|_| "Synthetic market generation could not finish.")?
}

#[tauri::command]
async fn partition_dataset(
    app: tauri::AppHandle,
    id: String,
    validation_start_ms: u64,
    test_start_ms: u64,
) -> Result<serde_json::Value, String> {
    if id.len() != 64 {
        return Err("Choose a pinned source dataset.".into());
    }
    let root = market_root(&app)?;
    let python = std::env::var_os("QUANTA_PYTHON")
        .map(PathBuf::from)
        .filter(|path| path.is_absolute())
        .ok_or("Configure the research interpreter.")?;
    tauri::async_runtime::spawn_blocking(move || {
        let output = std::process::Command::new(python)
            .env_clear()
            .args(["-I", "-B", "-m", "quanta_research.dataset_partitions"])
            .arg(root)
            .arg(id)
            .arg(validation_start_ms.to_string())
            .arg(test_start_ms.to_string())
            .output()
            .map_err(|_| "Could not start dataset partitioning.")?;
        if !output.status.success() || output.stdout.len() > 8192 {
            return Err("Could not create dataset partitions.".into());
        }
        let report: serde_json::Value = serde_json::from_slice(&output.stdout)
            .map_err(|_| "Invalid dataset partition report.")?;
        if report.get("valid").and_then(serde_json::Value::as_bool) != Some(true) {
            return Err(report
                .get("error")
                .and_then(serde_json::Value::as_str)
                .unwrap_or("Could not create dataset partitions.")
                .to_owned());
        }
        Ok(report)
    })
    .await
    .map_err(|error| error.to_string())?
}

#[tauri::command]
async fn list_datasets(
    app: tauri::AppHandle,
    offset: u32,
) -> Result<Vec<quanta_desktop_host::library::Dataset>, String> {
    let root = market_root(&app)?;
    tauri::async_runtime::spawn_blocking(move || quanta_desktop_host::library::list(&root, offset))
        .await
        .map_err(|e| e.to_string())?
}

#[tauri::command]
async fn open_dataset(app: tauri::AppHandle, id: String) -> Result<(), String> {
    let root = market_root(&app)?;
    tauri::async_runtime::spawn_blocking(move || quanta_desktop_host::library::verify(&root, &id))
        .await
        .map_err(|e| e.to_string())?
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

#[derive(serde::Serialize)]
#[serde(rename_all = "camelCase")]
struct GoConfig {
    configured: bool,
    mock: bool,
    model: &'static str,
    model_name: &'static str,
    fixture: &'static str,
}

#[tauri::command]
fn go_config(state: State<'_, GoState>) -> GoConfig {
    GoConfig {
        configured: state.provider.as_ref().is_some_and(|go| go.configured()),
        mock: state.mock,
        model: MODEL,
        model_name: MODEL_NAME,
        fixture: FIXTURE_CONTEXT,
    }
}

#[tauri::command]
async fn go_models(state: State<'_, GoState>) -> Result<Vec<Model>, String> {
    let provider = state
        .provider
        .as_ref()
        .ok_or("The OpenCode Go adapter is unavailable.")?;
    provider.discover().await
}

#[tauri::command]
fn mentor_snapshot(mentor: State<'_, MentorState>) -> Result<Vec<Turn>, String> {
    mentor
        .0
        .as_ref()
        .ok_or("The local transcript is unavailable.")?
        .snapshot()
}

#[tauri::command]
async fn mentor_send(
    state: State<'_, GoState>,
    mentor: State<'_, MentorState>,
    prompt: String,
    include_fixture: bool,
    on_update: tauri::ipc::Channel<serde_json::Value>,
) -> Result<Turn, String> {
    let provider = state
        .provider
        .as_ref()
        .ok_or("The OpenCode Go adapter is unavailable.")?;
    let mentor = mentor
        .0
        .as_ref()
        .ok_or("The local transcript is unavailable. The request was not sent.")?;
    mentor
        .send(provider, prompt, include_fixture, |event: Update<'_>| {
            serde_json::to_value(event).is_ok_and(|payload| on_update.send(payload).is_ok())
        })
        .await
}

#[tauri::command]
fn mentor_stop(state: State<'_, GoState>) {
    if let Some(provider) = &state.provider {
        provider.stop();
    }
}

#[tauri::command]
fn list_jobs(catalog: State<'_, CatalogState>) -> Result<Vec<Job>, &'static str> {
    catalog
        .0
        .as_deref()
        .and_then(|catalog| Scheduler::recent(catalog).ok())
        .ok_or("The job history is unavailable. Check the local catalog in Diagnostics.")
}

#[tauri::command]
fn enqueue_job(
    jobs: State<'_, JobStateStore>,
    runtime: State<'_, RuntimeState>,
) -> Result<u32, &'static str> {
    if python_status(runtime)?.phase != Phase::Ready {
        return Err("Start Python in Diagnostics before submitting a local job.");
    }
    jobs.0
        .lock()
        .map_err(|_| "The job queue is unavailable.")?
        .as_ref()
        .ok_or(
            "The job queue is unavailable. Check the catalog or close the other Quanta instance.",
        )?
        .enqueue()
        .map_err(|_| "Could not queue a job. Check the catalog or free a queue slot.")
}

#[tauri::command]
fn cancel_job(jobs: State<'_, JobStateStore>, id: u32) -> Result<JobState, &'static str> {
    jobs.0
        .lock()
        .map_err(|_| "The job queue is unavailable.")?
        .as_ref()
        .ok_or("The job queue is unavailable.")?
        .cancel(id)
        .map_err(|_| "The job could not be cancelled. Refresh the queue and try again.")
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
            let key = std::env::var_os("QUANTA_GO_KEY_FILE")
                .map(PathBuf::from)
                .or_else(|| {
                    app.path()
                        .app_config_dir()
                        .ok()
                        .map(|folder| folder.join("opencode-go.key"))
                });
            let mock_setting = std::env::var_os("QUANTA_GO_MOCK_PORT");
            let mock = mock_setting
                .as_ref()
                .and_then(|value| value.to_str()?.parse::<NonZeroU16>().ok());
            let provider = if mock_setting.is_some() && mock.is_none() {
                None
            } else {
                Go::new(key, mock).ok().map(Arc::new)
            };
            app.manage(GoState {
                provider,
                mock: mock_setting.is_some(),
            });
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
            let catalog =
                data.and_then(|path| Catalog::open(&path.join("private")).ok().map(Arc::new));
            if let Some(journal) = &journal {
                let _ = journal.record(if catalog.is_some() {
                    Code::CatalogReady
                } else {
                    Code::CatalogUnavailable
                });
            }
            app.manage(JournalState(journal.clone()));
            let path = std::env::var_os("QUANTA_PYTHON").map(PathBuf::from);
            let scheduler = catalog
                .as_ref()
                .zip(path.clone())
                .and_then(|(catalog, path)| Scheduler::start(Arc::clone(catalog), path).ok());
            let experiments = catalog
                .as_ref()
                .zip(path.clone())
                .and_then(|(catalog, python)| {
                    let root = market_root(app.handle()).ok()?;
                    ExperimentQueue::start(Arc::clone(catalog), python, root).ok()
                });
            let mentor = catalog
                .as_ref()
                .and_then(|catalog| Mentor::open(Arc::clone(catalog), mock_setting.is_some()).ok());
            app.manage(DownloadState::default());
            app.manage(HistoricalReplayState::default());
            app.manage(ExperimentQueueState(Mutex::new(experiments)));
            app.manage(ExternalEditorState::default());
            app.manage(MentorState(mentor));
            app.manage(CatalogState(catalog));
            app.manage(JobStateStore(Mutex::new(scheduler)));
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
            strategy_editor,
            start_external_python,
            update_external_python,
            stop_external_python,
            start_experiment,
            start_experiment_batch,
            validate_experiment_search_space,
            start_experiment_search,
            experiment_pareto,
            experiment_compatibility,
            experiment_status,
            experiment_worker_limit,
            save_experiment_template,
            list_experiment_templates,
            run_experiment_template,
            cancel_experiment,
            retry_experiment,
            recover_experiment,
            experiment_result,
            walk_forward_result,
            component_ablation_result,
            execution_cost_result,
            resample_experiment,
            analyze_resampling,
            parameter_sensitivity,
            experiment_lineage,
            experiment_decisions,
            experiment_trades,
            experiment_chart,
            export_experiment_report,
            start_download,
            download_status,
            cancel_download,
            list_datasets,
            partition_dataset,
            generate_synthetic_dataset,
            verify_synthetic_dataset_seed,
            list_synthetic_scenario_templates,
            open_dataset,
            chart_page,
            start_historical_replay,
            list_historical_replay_sessions,
            save_historical_replay_session,
            branch_historical_replay_session,
            compare_historical_replay_sessions,
            open_historical_replay_session,
            step_historical_replay,
            step_historical_replay_signal,
            submit_historical_replay_order,
            play_historical_replay,
            pause_historical_replay,
            tick_historical_replay,
            visible_replay_candles,
            dataset_quality,
            diagnostic_entries,
            report_ui_failure,
            list_jobs,
            enqueue_job,
            cancel_job,
            go_config,
            go_models,
            mentor_snapshot,
            mentor_send,
            mentor_stop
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
                mentor_stop(app.state::<GoState>());
                if let Ok(mut editor) = app.state::<ExternalEditorState>().lock() {
                    *editor = Default::default();
                }
                if let Ok(mut queue) = app.state::<ExperimentQueueState>().0.lock() {
                    drop(queue.take());
                }
                if let Ok(mut manager) = app.state::<DownloadState>().lock() {
                    *manager = Default::default();
                }
                let jobs = app.state::<JobStateStore>();
                let scheduler = jobs
                    .0
                    .lock()
                    .unwrap_or_else(|error| error.into_inner())
                    .take();
                drop(scheduler);
                let state = app.state::<RuntimeState>();
                let runtime = state
                    .lock()
                    .unwrap_or_else(|error| error.into_inner())
                    .take();
                drop(runtime);
            }
        });
}
