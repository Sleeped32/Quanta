import { createContext, useCallback, useContext, useLayoutEffect, useRef, useState } from "react";
import {
  DockviewReact, themeNord, type AddPanelOptions, type DockviewApi,
  type DockviewReadyEvent, type DockviewTheme, type IDockviewPanelHeaderProps,
} from "dockview-react";
import { Button, StatusMessage } from "@quanta/desktop/ui";
import { DocumentPanel, Explorer, Inspector, type WorkspaceProps } from "./Workspace";
import { activeInspection, setInspection, type Inspection, type Inspections } from "./inspectorSelection";
import { panels, type DocumentId } from "./navigation";
import { isPanelId, layoutKey, panelTitles, parseLayout, serializeLayout, type PanelId } from "./layout";
import "dockview-react/dist/styles/dockview.css";
import "./dock.css";

const theme: DockviewTheme = {
  ...themeNord,
  name: "quanta-nord",
  className: "dockview-theme-nord quanta-dock-theme",
  gap: 4,
  dndOverlayBorder: "1px solid var(--quanta-accent)",
  dndTabIndicator: "line",
};

type PaneContext = WorkspaceProps & {
  openDocument: () => void;
  inspect: (document: DocumentId, selection?: Inspection) => void;
  inspections: Inspections;
};
const paneContext = createContext<PaneContext | null>(null);

function useWorkspace() {
  const context = useContext(paneContext);
  if (!context) throw new Error("Workspace pane is missing its owner.");
  return context;
}

function ExplorerPane() {
  const { dispatch, openDocument, state } = useWorkspace();
  return <Explorer state={state} dispatch={(action) => {
    dispatch(action);
    if (action.type === "open") openDocument();
  }} />;
}

function DocumentsPane() {
  return <DocumentPanel {...useWorkspace()} />;
}

function InspectorPane() {
  const { state, dispatch, inspections } = useWorkspace();
  return <Inspector state={state} dispatch={dispatch} inspection={activeInspection(state, inspections)} />;
}

const components = {
  [panels.explorer]: ExplorerPane,
  [panels.document]: DocumentsPane,
  [panels.inspector]: InspectorPane,
};

function PaneTab({ api }: IDockviewPanelHeaderProps) {
  return <div className="dv-default-tab" title={api.title} data-pane-tab={api.id}>
    <span className="dv-default-tab-content">{api.title}</span>
  </div>;
}

function defaultLayout(api: DockviewApi, narrow: boolean) {
  const add = (id: PanelId, position?: AddPanelOptions["position"], initialWidth?: number) =>
    api.addPanel({ id, component: id, title: panelTitles[id], position, initialWidth, minimumWidth: 88, minimumHeight: 100 });
  api.clear();
  if (narrow) {
    add(panels.document);
    add(panels.explorer, { referencePanel: panels.document, direction: "within" });
    add(panels.inspector, { referencePanel: panels.document, direction: "within" });
  } else {
    add(panels.document);
    add(panels.explorer, { referencePanel: panels.document, direction: "left" }, 190);
    add(panels.inspector, { referencePanel: panels.document, direction: "right" }, 208);
  }
  api.getPanel(panels.document)?.api.setActive();
}

export function WorkspaceDock(props: WorkspaceProps) {
  const key = layoutKey(props.state.workspace);
  const dockElement = useRef<HTMLDivElement>(null);
  const subscriptions = useRef<{ dispose(): void }[]>([]);
  const [api, setApi] = useState<DockviewApi | null>(null);
  const [active, setActive] = useState<PanelId>(panels.document);
  const [maximized, setMaximized] = useState(false);
  const [notice, setNotice] = useState("");
  const [inspections, setInspections] = useState<Inspections>({});
  const inspect = useCallback((source: DocumentId, selection?: Inspection) => {
    setInspections(previous => setInspection(previous, source, selection));
  }, []);

  const isNarrow = () => (dockElement.current?.clientWidth ?? 0) < 650;

  function save(dock: DockviewApi) {
    // Maximise is a temporary view; keep the last normal arrangement.
    if (dock.groups.some((group) => group.api.isMaximized())) return;
    try {
      const snapshot = serializeLayout(dock.toJSON());
      if (localStorage.getItem(key) !== snapshot) localStorage.setItem(key, snapshot);
    } catch {
      setNotice("The pane layout could not be saved.");
    }
  }

  function onReady(event: DockviewReadyEvent) {
    const dock = event.api;
    for (const disposable of subscriptions.current) disposable.dispose();
    let restored = false;
    try {
      const raw = localStorage.getItem(key);
      if (raw !== null) {
        dock.fromJSON(parseLayout(raw));
        restored = true;
      }
    } catch {
      setNotice("The saved pane layout could not be restored. The default layout is open.");
    }
    if (!restored) defaultLayout(dock, isNarrow());
    const activeId = dock.activePanel?.id;
    setActive(isPanelId(activeId) ? activeId : panels.document);
    setApi(dock);
    subscriptions.current = [
      dock.onDidLayoutChange(() => save(dock)),
      dock.onDidActivePanelChange(({ panel }) => { if (isPanelId(panel?.id)) setActive(panel.id); }),
      dock.onDidMaximizedGroupChange(({ isMaximized }) => setMaximized(isMaximized)),
    ];
    if (!restored) save(dock);
  }

  useLayoutEffect(() => () => {
    for (const disposable of subscriptions.current) disposable.dispose();
    subscriptions.current = [];
  }, []);

  function selectPane(id: PanelId) {
    const panel = api?.getPanel(id);
    if (!panel) return;
    if (maximized && !panel.api.isMaximized()) api?.exitMaximizedGroup();
    panel.api.setActive();
  }

  function toggleMaximize() {
    if (maximized) api?.exitMaximizedGroup();
    else api?.activePanel?.api.maximize();
  }

  function reset() {
    if (!api) return;
    api.exitMaximizedGroup();
    defaultLayout(api, isNarrow());
    setNotice("Default pane layout restored.");
    save(api);
  }

  return (
    <div className="workspace-dock-shell">
      <div className="workspace-dock-toolbar" aria-label="Pane layout controls" role="group">
        <label className="shell__picker">
          Active pane
          <select className="quanta-input" value={active} disabled={!api} onChange={(event) => {
            if (isPanelId(event.currentTarget.value)) selectPane(event.currentTarget.value);
          }}>
            {Object.entries(panelTitles).map(([id, title]) => <option value={id} key={id}>{title}</option>)}
          </select>
        </label>
        <Button disabled={!api} onClick={toggleMaximize}>{maximized ? "Restore pane" : "Maximise pane"}</Button>
        <Button disabled={!api} onClick={reset}>Reset layout</Button>
      </div>
      {notice && <StatusMessage>{notice}</StatusMessage>}
      <div className="workspace-dock" ref={dockElement}>
        <paneContext.Provider value={{ ...props, inspect, inspections, openDocument: () => selectPane(panels.document) }}>
          <DockviewReact components={components} defaultTabComponent={PaneTab} onReady={onReady} theme={theme}
            disableFloatingGroups keyboardNavigation dndStrategy="pointer" scrollbars="native" />
        </paneContext.Provider>
      </div>
    </div>
  );
}
