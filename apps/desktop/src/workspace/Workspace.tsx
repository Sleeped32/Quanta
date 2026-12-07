import { StrategyEditor } from "../research/StrategyEditor";
import { HistoricalReplay } from "../market/HistoricalReplay";
import { ResearchCommandCentre } from "../research/ResearchCommandCentre";
import { useExperimentJobs } from "../research/useExperimentJobs";
import { ExperimentPanel, type ResultSelection } from "../research/ExperimentPanel";
import { DatasetLibrary } from "../market/DatasetLibrary";
import { useCallback, useLayoutEffect, useRef, useState, type Dispatch, type KeyboardEvent } from "react";
import { Button, Panel } from "@quanta/desktop/ui";
import type { Inspection } from "./inspectorSelection";
import {
  documents, panels, workspaces, type DocumentId, type Navigation, type NavigationAction,
} from "./navigation";

export type WorkspaceProps = { state: Navigation; dispatch: Dispatch<NavigationAction> };

export function Explorer({ state, dispatch }: WorkspaceProps) {
  const active = state.workspaces[state.workspace].active;
  return (
    <Panel heading="Explorer" id={panels.explorer} className="workspace-panel">
      <nav aria-label="Workspace documents" className="workspace-explorer">
        {workspaces[state.workspace].documents.map((id) => (
          <Button key={id} data-document-id={id} aria-current={id === active ? "page" : undefined}
            onClick={() => dispatch({ type: "open", id })}>
            {documents[id].title}
          </Button>
        ))}
      </nav>
    </Panel>
  );
}

function tabId(id: DocumentId): string {
  return `document-tab-${id}`;
}

export function DocumentPanel({ state, dispatch, inspect }: WorkspaceProps & {
  inspect: (document: DocumentId, selection?: Inspection) => void;
}) {
  const inspectDataset = useCallback((selection?: Inspection) => inspect("market-explorer", selection), [inspect]);
  const inspectStrategy = useCallback((selection?: Inspection) => inspect("strategy-studio", selection), [inspect]);
  const inspectResult = useCallback((selection?: Inspection) => inspect("results", selection), [inspect]);
  const { active, open } = state.workspaces[state.workspace];
  const { jobs, error: queueError } = useExperimentJobs(state.workspace === "review" && open.length > 0);
  const [resultSelection, setResultSelection] = useState<ResultSelection>();
  function openResult(selection?: ResultSelection) {
    if (selection) setResultSelection(selection);
    dispatch({ type: "open", id: "results" });
  }
  const focusAfterClose = useRef(false);
  const empty = useRef<HTMLParagraphElement>(null);

  useLayoutEffect(() => {
    if (!focusAfterClose.current) return;
    focusAfterClose.current = false;
    (active ? document.getElementById(tabId(active)) : empty.current)?.focus();
  }, [active, open]);

  function close(id: DocumentId) {
    focusAfterClose.current = true;
    dispatch({ type: "close", id });
  }

  function handleTabKey(event: KeyboardEvent<HTMLButtonElement>, index: number) {
    let next: DocumentId;
    switch (event.key) {
      case "ArrowRight": next = open[(index + 1) % open.length]; break;
      case "ArrowLeft": next = open[(index + open.length - 1) % open.length]; break;
      case "Home": next = open[0]; break;
      case "End": next = open[open.length - 1]; break;
      case "Delete":
        event.preventDefault();
        close(open[index]);
        return;
      default: return;
    }
    event.preventDefault();
    dispatch({ type: "open", id: next });
    document.getElementById(tabId(next))?.focus();
  }

  return (
    <Panel heading="Documents" id={panels.document} className="workspace-panel">
      {active === null ? (
        <p ref={empty} tabIndex={-1}>No documents are open. Open a view from Explorer.</p>
      ) : (
        <div className="workspace-documents">
          <div className="workspace-documents__header">
            <div className="workspace-tabs" role="tablist" aria-label="Open documents">
              {open.map((id, index) => (
                <Button key={id} id={tabId(id)} role="tab" aria-selected={id === active}
                  aria-controls={`document-${id}`} tabIndex={id === active ? 0 : -1}
                  onClick={() => dispatch({ type: "open", id })}
                  onKeyDown={(event) => handleTabKey(event, index)}>
                  {documents[id].title}
                </Button>
              ))}
            </div>
            <Button aria-label={`Close ${documents[active].title}`} onClick={() => close(active)}>Close</Button>
          </div>
          {open.map((id) => (
            <article key={id} id={`document-${id}`} data-document-id={id}
              role="tabpanel" aria-labelledby={tabId(id)} hidden={id !== active} tabIndex={0}>
              <h3>{documents[id].title}</h3>
              {id === "market-explorer" ? <DatasetLibrary inspect={inspectDataset} /> :
                id === "historical-replay" ? <HistoricalReplay /> :
                id === "results" ? <ExperimentPanel inspect={inspectResult} jobs={jobs} queueError={queueError}
                  selectionRequest={resultSelection} /> :
                  id === "research-command-centre" ? <ResearchCommandCentre jobs={jobs} error={queueError}
                    onConfigure={() => openResult()} onOpen={resultId => openResult({ id: resultId })}
                    onOpenStudy={(workflow, resultId) => openResult({ id: resultId, workflow })} /> :
                    <StrategyEditor inspect={inspectStrategy} />}
            </article>
          ))}
        </div>
      )}
    </Panel>
  );
}

export function Inspector({ state, inspection }: WorkspaceProps & { inspection?: Inspection }) {
  const selected = state.workspaces[state.workspace].active;
  return (
    <Panel heading="Inspector" id={panels.inspector} className="workspace-panel">
      {inspection ? <div aria-label="Selected research object">
        <dl className="workspace-inspector">
          <dt>{inspection.kind}</dt><dd><strong>{inspection.title}</strong></dd>
          <dt>ID</dt><dd><code>{inspection.id}</code></dd>
          {inspection.description && <><dt>Behavior</dt><dd>{inspection.description}</dd></>}
          {inspection.fields.map(field => <div key={field.label}>
            <dt>{field.label}</dt>
            <dd>{field.code ? <code>{field.value}</code> : field.value}</dd>
          </div>)}
        </dl>
      </div> : selected ? <dl className="workspace-inspector">
        <dt>Selected view</dt>
        <dd>{documents[selected].title}</dd>
        <dt>Document ID</dt>
        <dd><code>{selected}</code></dd>
      </dl> : <p>No document selected.</p>}
    </Panel>
  );
}
