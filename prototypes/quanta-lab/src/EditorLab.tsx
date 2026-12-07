import "@xyflow/react/dist/style.css";
import "./editorLab.css";
import { lazy, Suspense, useState } from "react";
import type { ResearchObjectId } from "./inspector";
import ResearchCanvas from "./ResearchCanvas";
import StrategyFlow from "./StrategyFlow";

const PythonLab = lazy(() => import("./PythonLab"));
const VIEWS = ["Strategy graph", "Research canvas", "Python scratchpad"] as const;
type EditorView = (typeof VIEWS)[number];

export default function EditorLab({ onOpen }: { onOpen: (id: ResearchObjectId, chart: boolean) => void }) {
  const [view, setView] = useState<EditorView>(VIEWS[0]);
  const [visited, setVisited] = useState<EditorView[]>([VIEWS[0]]);

  function show(next: EditorView) {
    setView(next);
    if (!visited.includes(next)) setVisited([...visited, next]);
  }

  return (
    <div className="editor-stack">
      <nav className="editor-toolbar" aria-label="Editors">
        {VIEWS.map((item) => (
          <button
            className={view === item ? "control" : "control secondary"}
            key={item}
            aria-pressed={view === item}
            onClick={() => show(item)}
          >{item}</button>
        ))}
      </nav>
      {visited.map((item) => (
        <div className="editor-view" hidden={view !== item} key={item}>
          {item === "Strategy graph" && <StrategyFlow />}
          {item === "Research canvas" && <ResearchCanvas onOpen={onOpen} />}
          {item === "Python scratchpad" && (
            <Suspense fallback={<p role="status">Loading Monaco…</p>}>
              <PythonLab />
            </Suspense>
          )}
        </div>
      ))}
    </div>
  );
}
