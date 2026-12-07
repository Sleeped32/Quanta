import { useEffect, useReducer, useState } from "react";
import { Button, Panel, StatusMessage } from "@quanta/desktop/ui";
import { AppRecovery, UnexpectedFailure } from "./runtime/AppRecovery";
import { CatalogPanel } from "./runtime/CatalogPanel";
import { DiagnosticPanel } from "./runtime/DiagnosticPanel";
import { PythonPanel } from "./runtime/PythonPanel";
import { MentorPanel } from "./runtime/MentorPanel";
import { JobsPanel } from "./runtime/JobsPanel";
import { AppearancePanel } from "./appearance/AppearancePanel";
import { applyAppearance, writeAppearance, type Appearance } from "./appearance/settings";
import { CommandPalette } from "./workspace/CommandPalette";
import type { Command } from "./workspace/commands";
import { WorkspaceDock } from "./workspace/WorkspaceDock";
import { isWorkspaceId, navigate, NAVIGATION_KEY, readNavigation, workspaces } from "./workspace/navigation";

export function App({ initialAppearance }: { initialAppearance: Appearance }) {
  const [disclosure, setDisclosure] = useState<"settings" | "about" | "diagnostics" | "jobs" | "mentor" | null>(null);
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

  function runCommand({ action }: Command) {
    if (action.type === "settings" || action.type === "about" || action.type === "jobs" || action.type === "mentor") {
      setDisclosure(action.type);
    } else if (action.type === "switch") {
      dispatch(action);
    } else if (action.type === "document") {
      dispatch({ type: "switch", workspace: action.workspace });
      dispatch({ type: "open", id: action.document });
    }
    requestAnimationFrame(() => {
      const target = action.type === "settings" ? "appearance-settings"
        : action.type === "about" ? "about-quanta" : action.type === "jobs" || action.type === "mentor" ? action.type : "workspace";
      document.getElementById(target)?.focus();
    });
  }

  return (
    <AppRecovery>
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
            <CommandPalette run={runCommand} />
            <Button aria-controls="appearance-settings" aria-expanded={disclosure === "settings"}
              onClick={() => setDisclosure((open) => open === "settings" ? null : "settings")}>
              Settings
            </Button>
            <Button aria-controls="jobs" aria-expanded={disclosure === "jobs"}
              onClick={() => setDisclosure((open) => open === "jobs" ? null : "jobs")}>
              Jobs
            </Button>
            <Button aria-controls="mentor" aria-expanded={disclosure === "mentor"}
              onClick={() => setDisclosure((open) => open === "mentor" ? null : "mentor")}>
              Mentor
            </Button>
            <Button aria-controls="diagnostics" aria-expanded={disclosure === "diagnostics"}
              onClick={() => setDisclosure((open) => open === "diagnostics" ? null : "diagnostics")}>
              Diagnostics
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
          <UnexpectedFailure />
          {storageFailed && <StatusMessage tone="warning">Workspace navigation could not be saved locally.</StatusMessage>}
          <AppearancePanel hidden={disclosure !== "settings"} appearance={appearance}
            saveFailed={appearanceSaveFailed} onChange={changeAppearance} />
          <div id="jobs" tabIndex={-1} hidden={disclosure !== "jobs"}>
            {disclosure === "jobs" && <JobsPanel />}
          </div>
          <div id="mentor" tabIndex={-1} hidden={disclosure !== "mentor"}>
            <MentorPanel />
          </div>
          <div id="diagnostics" hidden={disclosure !== "diagnostics"}>
            {disclosure === "diagnostics" && <><PythonPanel /><CatalogPanel /><DiagnosticPanel /></>}
          </div>
          <Panel heading="About Quanta" id="about-quanta" tabIndex={-1} hidden={disclosure !== "about"}>
            <p>Quanta is a local workstation for historical spot market research and simulated orders.</p>
          </Panel>
          <WorkspaceDock key={state.workspace} state={state} dispatch={dispatch} />
        </main>
      </div>
    </AppRecovery>
  );
}
