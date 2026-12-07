import { useEffect, useReducer, useState } from "react";
import { Button, Panel, StatusMessage } from "@quanta/desktop/ui";
import { AppearancePanel } from "./appearance/AppearancePanel";
import { applyAppearance, writeAppearance, type Appearance } from "./appearance/settings";
import { WorkspaceDock } from "./workspace/WorkspaceDock";
import { isWorkspaceId, navigate, NAVIGATION_KEY, readNavigation, workspaces } from "./workspace/navigation";

export function App({ initialAppearance }: { initialAppearance: Appearance }) {
  const [disclosure, setDisclosure] = useState<"settings" | "about" | null>(null);
  const [appearance, setAppearance] = useState(initialAppearance);
  const [appearanceSaveFailed, setAppearanceSaveFailed] = useState(false);
  const [state, dispatch] = useReducer(navigate, undefined, readNavigation);
  const [storageFailed, setStorageFailed] = useState(false);

  useEffect(() => {
    try {
      localStorage.setItem(NAVIGATION_KEY, JSON.stringify(state));
      setStorageFailed(false);
    } catch {
      setStorageFailed(true);
    }
  }, [state]);

  function changeAppearance(next: Appearance) {
    applyAppearance(document.documentElement, next);
    setAppearance(next);
    setAppearanceSaveFailed(!writeAppearance(next));
  }

  return (
    <div className="shell">
      <a className="shell__skip" href="#workspace">Skip to workspace</a>
      <header className="shell__header">
        <span className="shell__brand">Quanta</span>
        <div className="shell__actions">
          <label className="shell__picker">
            Workspace
            <select className="quanta-input" value={state.workspace} onChange={(event) => {
              const workspace = event.currentTarget.value;
              if (isWorkspaceId(workspace)) dispatch({ type: "switch", workspace });
            }}>
              {Object.entries(workspaces).map(([id, workspace]) => (
                <option value={id} key={id}>{workspace.title}</option>
              ))}
            </select>
          </label>
          <Button aria-controls="appearance-settings" aria-expanded={disclosure === "settings"}
            onClick={() => setDisclosure((open) => open === "settings" ? null : "settings")}>
            Settings
          </Button>
          <Button aria-controls="about-quanta" aria-expanded={disclosure === "about"}
            onClick={() => setDisclosure((open) => open === "about" ? null : "about")}>
            About Quanta
          </Button>
        </div>
      </header>
      <main className="shell__workspace" id="workspace" tabIndex={-1} aria-labelledby="workspace-heading"
        data-workspace-id={state.workspace}>
        <h1 id="workspace-heading">{workspaces[state.workspace].title}</h1>
        {storageFailed && <StatusMessage tone="warning">Workspace navigation could not be saved locally.</StatusMessage>}
        <AppearancePanel hidden={disclosure !== "settings"} appearance={appearance}
          saveFailed={appearanceSaveFailed} onChange={changeAppearance} />
        <Panel heading="About Quanta" id="about-quanta" hidden={disclosure !== "about"}>
          <p>Quanta is a local workstation for historical spot market research and simulated orders.</p>
        </Panel>
        <WorkspaceDock key={state.workspace} state={state} dispatch={dispatch} />
      </main>
    </div>
  );
}
