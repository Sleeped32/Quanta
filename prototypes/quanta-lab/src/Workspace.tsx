import { getCurrentWindow } from "@tauri-apps/api/window";
import {
  DockviewReact,
  themeNord,
  type DockviewApi,
  type DockviewIDisposable,
  type DockviewReadyEvent,
  type DockviewTheme,
  type IDockviewPanelHeaderProps,
} from "dockview-react";
import "dockview-react/dist/styles/dockview.css";
import RuntimeDiagnostics from "./RuntimeDiagnostics";
import GoDiagnostics from "./GoDiagnostics";
import {
  lazy,
  Suspense,
  useCallback,
  useEffect,
  useRef,
  useState,
  type ChangeEvent,
} from "react";
import {
  RESEARCH_OBJECTS,
  SelectionContext,
  useSelection,
  useSelectionController,
  type ResearchObjectId,
  type SelectionController,
} from "./inspector";
import {
  PANEL_TITLES,
  readStoredLayout,
  restoreDockviewLayout,
  serializeLayoutEnvelope,
  writeStoredLayout,
  type PanelId,
} from "./layout";

const NORD_RESEARCH_THEME: DockviewTheme = {
  ...themeNord,
  name: "nord-research",
  className: "dockview-theme-nord nord-research",
  gap: 4,
  dndOverlayBorder: "1px solid #88c0d0",
  dndTabIndicator: "line",
};

function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}

function selectedObject(objectId: ResearchObjectId) {
  return (
    RESEARCH_OBJECTS.find((object) => object.id === objectId) ??
    RESEARCH_OBJECTS[0]
  );
}

function ResearchObjectButton({
  object,
  selected,
  onSelect,
}: {
  object: (typeof RESEARCH_OBJECTS)[number];
  selected: boolean;
  onSelect: (objectId: ResearchObjectId) => Promise<void>;
}) {
  const handleClick = useCallback(() => {
    void onSelect(object.id);
  }, [object.id, onSelect]);

  return (
    <button
      type="button"
      className={selected ? "object-button selected" : "object-button"}
      aria-pressed={selected}
      onClick={handleClick}
    >
      <strong>{object.id}</strong>
      <span>{object.market}</span>
    </button>
  );
}

function ObjectSelector({ controller }: { controller: SelectionController }) {
  return (
    <div className="object-list" aria-label="Synthetic research objects">
      {RESEARCH_OBJECTS.map((object) => (
        <ResearchObjectButton
          key={object.id}
          object={object}
          selected={controller.snapshot.selectedObjectId === object.id}
          onSelect={controller.selectObject}
        />
      ))}
    </div>
  );
}

function ExplorerPanel() {
  const controller = useSelection();
  return (
    <section className="panel-content" aria-label="Market Explorer">
      <div className="panel-heading">
        <p className="eyebrow">FIXED SYNTHETIC OBJECTS</p>
        <h2>Market Explorer</h2>
      </div>
      <ObjectSelector controller={controller} />
    </section>
  );
}

const EditorLab = lazy(() => import("./EditorLab"));
const ChartLab = lazy(() => import("./ChartLab"));

function PreviewPanel() {
  return (
    <div className="panel-content">
      <Suspense fallback={<p role="status">Loading chart engines…</p>}>
        <ChartLab />
      </Suspense>
    </div>
  );
}

function InspectorDetails({ controller }: { controller: SelectionController }) {
  const { snapshot } = controller;
  const object = selectedObject(snapshot.selectedObjectId);
  return (
    <>
      <dl className="detail-grid">
        <div>
          <dt>Selected object</dt>
          <dd>{object.id}</dd>
        </div>
        <div>
          <dt>Fixture</dt>
          <dd>{object.market}</dd>
        </div>
        <div>
          <dt>Snapshot</dt>
          <dd>
            v{snapshot.version} · revision {snapshot.revision}
          </dd>
        </div>
        <div>
          <dt>Native state</dt>
          <dd>{snapshot.inspectorDetached ? "Detached" : "Docked"}</dd>
        </div>
      </dl>
      <h3>Change shared selection</h3>
      <ObjectSelector controller={controller} />
    </>
  );
}

function InspectorPanel() {
  const controller = useSelection();
  if (controller.snapshot.inspectorDetached) {
    return (
      <section className="panel-content placeholder" aria-label="Inspector placeholder">
        <p className="eyebrow">DOCK POSITION RESERVED</p>
        <h2>Inspector detached</h2>
        <p>
          The native Inspector remains linked at revision {controller.snapshot.revision}.
          Close it through Sway or choose <strong>Return to workspace</strong> there.
        </p>
      </section>
    );
  }

  return (
    <section className="panel-content" aria-label="Docked Inspector">
      <p className="eyebrow">CONTEXT INSPECTOR</p>
      <h2>Selection</h2>
      <InspectorDetails controller={controller} />
    </section>
  );
}

interface FileSelection {
  name: string;
  size: number;
}

interface ViewportState {
  width: number;
  height: number;
  dpr: number;
}

function readViewport(): ViewportState {
  return {
    width: window.innerWidth,
    height: window.innerHeight,
    dpr: window.devicePixelRatio,
  };
}

function DiagnosticsPanel() {
  const [viewport, setViewport] = useState(readViewport);
  const [focused, setFocused] = useState(() => document.hasFocus());
  const [fileSelection, setFileSelection] = useState<FileSelection | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const updateViewport = () => setViewport(readViewport());
    const handleFocus = () => setFocused(true);
    const handleBlur = () => setFocused(false);
    const currentResolution = () =>
      window.matchMedia(`(resolution: ${window.devicePixelRatio}dppx)`);
    let resolution = currentResolution();

    function handleResolutionChange() {
      resolution.removeEventListener("change", handleResolutionChange);
      resolution = currentResolution();
      resolution.addEventListener("change", handleResolutionChange);
      updateViewport();
    }

    window.addEventListener("resize", updateViewport);
    window.addEventListener("focus", handleFocus);
    window.addEventListener("blur", handleBlur);
    resolution.addEventListener("change", handleResolutionChange);
    return () => {
      window.removeEventListener("resize", updateViewport);
      window.removeEventListener("focus", handleFocus);
      window.removeEventListener("blur", handleBlur);
      resolution.removeEventListener("change", handleResolutionChange);
    };
  }, []);

  const requestFullscreen = useCallback(async (fullscreen: boolean) => {
    try {
      await getCurrentWindow().setFullscreen(fullscreen);
      setError(null);
    } catch (cause) {
      setError(errorMessage(cause));
    }
  }, []);
  const enterFullscreen = useCallback(() => {
    void requestFullscreen(true);
  }, [requestFullscreen]);
  const exitFullscreen = useCallback(() => {
    void requestFullscreen(false);
  }, [requestFullscreen]);
  const handleFileChange = useCallback((event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (file) {
      setFileSelection({ name: file.name, size: file.size });
    }
  }, []);

  return (
    <section className="panel-content diagnostics" aria-label="Desktop diagnostics">
      <h2>Diagnostics</h2>
      <GoDiagnostics />
      <RuntimeDiagnostics />
      {error && <p role="alert" className="error">Error: {error}</p>}
      <div className="validation-section">
        <h3>Window controls</h3>
        <div className="button-row">
          <button type="button" className="control" onClick={enterFullscreen}>
            Enter fullscreen
          </button>
          <button type="button" className="control secondary" onClick={exitFullscreen}>
            Exit fullscreen
          </button>
        </div>
        <label className="field" htmlFor="clipboard-source">
          <span>Clipboard source</span>
          <input id="clipboard-source" type="text" defaultValue="Select this text and press Ctrl+C" />
        </label>
        <label className="field" htmlFor="clipboard-destination">
          <span>Clipboard destination</span>
          <input id="clipboard-destination" type="text" placeholder="Focus here and press Ctrl+V" />
        </label>
        <label className="field" htmlFor="file-input">
          <span>Choose file</span>
          <input id="file-input" type="file" onChange={handleFileChange} />
        </label>
      </div>
      <dl className="detail-grid">
        <div><dt>Viewport width</dt><dd>{viewport.width}px</dd></div>
        <div><dt>Viewport height</dt><dd>{viewport.height}px</dd></div>
        <div><dt>Device pixel ratio</dt><dd>{viewport.dpr}</dd></div>
        <div><dt>Webview focus</dt><dd>{focused ? "Focused" : "Unfocused"}</dd></div>
      </dl>
      <p className="file-result">
        {fileSelection
          ? `Selected: ${fileSelection.name} (${fileSelection.size} bytes)`
          : "No file selected."}
      </p>
    </section>
  );
}

const DOCK_COMPONENTS = {
  explorer: ExplorerPanel,
  preview: PreviewPanel,
  inspector: InspectorPanel,
  diagnostics: DiagnosticsPanel,
};

function WorkspaceTab({ api }: IDockviewPanelHeaderProps) {
  return (
    <div className="dv-default-tab" title={api.title}>
      <span className="dv-default-tab-content">{api.title}</span>
    </div>
  );
}

function addPanel(api: DockviewApi, id: PanelId) {
  return api.addPanel({
    id,
    component: id,
    title: PANEL_TITLES[id],
    minimumHeight: 140,
  });
}

function buildDefaultLayout(api: DockviewApi): void {
  addPanel(api, "explorer");
  const preview = api.addPanel({
    id: "preview",
    component: "preview",
    title: PANEL_TITLES.preview,
    position: { referencePanel: "explorer", direction: "right" },
    minimumHeight: 140,
  });
  api.addPanel({
    id: "diagnostics",
    component: "diagnostics",
    title: PANEL_TITLES.diagnostics,
    position: { referencePanel: "preview", direction: "within" },
    inactive: true,
    minimumHeight: 140,
  });
  api.addPanel({
    id: "inspector",
    component: "inspector",
    title: PANEL_TITLES.inspector,
    position: { referencePanel: "preview", direction: "right" },
    minimumHeight: 140,
  });
  preview.api.setActive();
}

export function DetachedInspector() {
  const controller = useSelectionController();
  const handleReturn = useCallback(() => {
    void controller.returnToWorkspace();
  }, [controller.returnToWorkspace]);

  return (
    <main className="detached-screen">
      <header className="workspace-header">
        <div>
          <p className="eyebrow">NATIVE WINDOW · INSPECTOR</p>
          <h1>Quanta Inspector</h1>
        </div>
        <button type="button" className="control" onClick={handleReturn}>
          Return to workspace
        </button>
      </header>
      {controller.error && <p role="alert" className="error">{controller.error}</p>}
      <section className="detached-content">
        <InspectorDetails controller={controller} />
      </section>
    </main>
  );
}

export default function Workspace() {
  const controller = useSelectionController();
  const apiRef = useRef<DockviewApi | null>(null);
  const disposables = useRef<DockviewIDisposable[]>([]);
  const [showEditors, setShowEditors] = useState(false);
  const [visitedEditors, setVisitedEditors] = useState(false);
  const [feedback, setFeedback] = useState("Preparing workspace layout…");
  const [activeGroupId, setActiveGroupId] = useState<string | null>(null);
  const [maximizedGroupId, setMaximizedGroupId] = useState<string | null>(null);

  const persistLayout = useCallback((api: DockviewApi): string | null => {
    try {
      const raw = serializeLayoutEnvelope(api.toJSON());
      writeStoredLayout(window.localStorage, raw);
      return null;
    } catch (cause) {
      return errorMessage(cause);
    }
  }, []);

  const handleReady = useCallback(
    ({ api }: DockviewReadyEvent) => {
      apiRef.current = api;
      for (const disposable of disposables.current) {
        disposable.dispose();
      }

      let raw: string | null = null;
      let readError: string | null = null;
      try {
        raw = readStoredLayout(window.localStorage);
      } catch (cause) {
        readError = errorMessage(cause);
      }

      const result = restoreDockviewLayout(api, raw, () => {
        buildDefaultLayout(api);
      });
      let message = readError
        ? `Recovered default layout: ${readError}`
        : result.message;
      if (readError || result.recovered) {
        const saveError = persistLayout(api);
        if (saveError) {
          message = `${message} ${saveError}`;
        }
      }
      setFeedback(message);
      setActiveGroupId(api.activeGroup?.id ?? null);
      setMaximizedGroupId(
        api.groups.find((group) => group.api.isMaximized())?.id ?? null,
      );

      disposables.current = [
        api.onDidLayoutChange(() => {
          const saveError = persistLayout(api);
          if (saveError) {
            setFeedback(`Layout not saved: ${saveError}`);
          }
        }),
        api.onDidActiveGroupChange((group) => {
          setActiveGroupId(group?.id ?? null);
        }),
        api.onDidMaximizedGroupChange((event) => {
          setMaximizedGroupId(event.isMaximized ? event.group.id : null);
        }),
      ];
    },
    [persistLayout],
  );

  useEffect(
    () => () => {
      for (const disposable of disposables.current) {
        disposable.dispose();
      }
      disposables.current = [];
      apiRef.current = null;
    },
    [],
  );

  const resetLayout = useCallback(() => {
    const api = apiRef.current;
    if (!api) {
      return;
    }
    api.clear();
    buildDefaultLayout(api);
    const saveError = persistLayout(api);
    setFeedback(
      saveError
        ? `Default layout restored. ${saveError}`
        : "Layout reset to the Nord Research defaults.",
    );
    setMaximizedGroupId(null);
  }, [persistLayout]);

  const maximizeGroup = useCallback(() => {
    apiRef.current?.activeGroup?.api.maximize();
  }, []);

  const restoreGroup = useCallback(() => {
    const api = apiRef.current;
    if (!api) {
      return;
    }
    const group = maximizedGroupId
      ? api.getGroup(maximizedGroupId)
      : api.groups.find((candidate) => candidate.api.isMaximized());
    group?.api.exitMaximized();
  }, [maximizedGroupId]);

  const detachInspector = useCallback(() => {
    void controller.detach();
  }, [controller.detach]);

  function toggleEditors() {
    setVisitedEditors(true);
    setShowEditors(!showEditors);
  }

  async function openSource(objectId: ResearchObjectId, chart: boolean) {
    await controller.selectObject(objectId);
    setShowEditors(false);
    if (chart) apiRef.current?.getPanel("preview")?.api.setActive();
  }

  return (
    <SelectionContext.Provider value={controller}>
      <main className="workspace-screen">
        <header className="workspace-header">
          <div className="brand-block">
            <p className="eyebrow">{showEditors ? "EDITOR VALIDATION" : "DOCKABLE WORKSPACE"}</p>
            <h1>Quanta Lab</h1>
            <span className="theme-label">Nord Research</span>
          </div>
          <div className="workspace-actions" aria-label="Workspace controls">
            <button type="button" className="control" onClick={toggleEditors}>
              {showEditors ? "Workspace" : "Editors"}
            </button>
            {!showEditors && (
              <>
                <button
                  type="button"
                  className="control secondary"
                  disabled={!activeGroupId || maximizedGroupId !== null}
                  onClick={maximizeGroup}
                >
                  Maximize group
                </button>
                <button
                  type="button"
                  className="control secondary"
                  disabled={maximizedGroupId === null}
                  onClick={restoreGroup}
                >
                  Restore group
                </button>
                <button type="button" className="control secondary" onClick={resetLayout}>
                  Reset layout
                </button>
                <button
                  type="button"
                  className="control"
                  disabled={controller.snapshot.inspectorDetached}
                  onClick={detachInspector}
                >
                  Detach Inspector
                </button>
              </>
            )}
          </div>
        </header>
        <div className="workspace-status">
          <p className="status-message" role="status">{feedback}</p>
          <span>
            {controller.snapshot.selectedObjectId} · revision {controller.snapshot.revision}
            {activeGroupId ? ` · group ${activeGroupId}` : ""}
          </span>
        </div>
        {controller.error && <p role="alert" className="error">{controller.error}</p>}
        <section className="dock-frame" aria-label="Dockable research workspace" hidden={showEditors}>
          <DockviewReact
            components={DOCK_COMPONENTS}
            defaultTabComponent={WorkspaceTab}
            onReady={handleReady}
            theme={NORD_RESEARCH_THEME}
            disableFloatingGroups
            keyboardNavigation
            dndStrategy="pointer"
            scrollbars="native"
          />
        </section>
        {visitedEditors && (
          <section className="dock-frame" aria-label="Editor validation" hidden={!showEditors}>
            <Suspense fallback={<p role="status">Loading editors…</p>}>
              <EditorLab onOpen={openSource} />
            </Suspense>
          </section>
        )}
        <footer className="workspace-help" hidden={showEditors}>
          Drag tabs to reorder, split, or move between groups. Drag sashes to resize.
          Keyboard: F6 changes group; Ctrl+M starts docking. Layout saves automatically.
        </footer>
      </main>
    </SelectionContext.Provider>
  );
}
