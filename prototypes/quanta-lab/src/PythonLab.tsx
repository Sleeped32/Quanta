import { invoke } from "@tauri-apps/api/core";
import { listen, type UnlistenFn } from "@tauri-apps/api/event";
import * as monaco from "monaco-editor/editor/editor.api.js";
import "monaco-editor/features/codicon/register.js";
import "monaco-editor/languages/definitions/python/register.js";
import EditorWorker from "monaco-editor/editor/editor.worker.js?worker&inline";
import { useEffect, useRef, useState } from "react";

const BASE = "def signal(close, average):\n    return close > average\n\nwindow = 12\n";
const DRAFT = BASE.replace("window = 12", "window = 20");
const EXTERNAL_EVENT = "quanta://external-python";

type ExternalEvent =
  | { kind: "changed"; source: string }
  | { kind: "error"; message: string }
  | { kind: "closed" };

let workerStatus = "Waiting for Monaco worker";
const workerObservers = new Set<(status: string) => void>();

function reportWorker(status: string) {
  workerStatus = status;
  for (const observe of workerObservers) observe(status);
}

self.MonacoEnvironment = {
  getWorker() {
    try {
      const worker = new EditorWorker({ name: "quanta-monaco-editor" });
      worker.addEventListener("message", () => reportWorker("Monaco worker replied"), { once: true });
      worker.addEventListener("error", () => reportWorker("Monaco worker failed"), { once: true });
      return worker;
    } catch (cause) {
      reportWorker("Monaco worker could not start");
      throw cause;
    }
  },
};

export default function PythonLab() {
  const host = useRef<HTMLDivElement>(null);
  const model = useRef<monaco.editor.ITextModel>(null);
  const externalBase = useRef("");
  const [worker, setWorker] = useState(workerStatus);
  const [diff, setDiff] = useState("Comparing with the fixture…");
  const [ready, setReady] = useState(false);
  const [running, setRunning] = useState(false);
  const [updates, setUpdates] = useState(0);
  const [pending, setPending] = useState<string | null>(null);
  const [externalStatus, setExternalStatus] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    if (!host.current) return;
    workerObservers.add(setWorker);
    const original = monaco.editor.createModel(BASE, "python");
    const modified = monaco.editor.createModel(DRAFT, "python");
    model.current = modified;
    const editor = monaco.editor.createDiffEditor(host.current, {
      automaticLayout: true,
      theme: "vs-dark",
      originalEditable: false,
      minimap: { enabled: false },
      renderSideBySide: true,
      ariaLabel: "Python scratchpad",
      wordWrap: "on",
    });
    const changes = editor.onDidUpdateDiff(() => {
      const lines = editor.getLineChanges();
      if (lines !== null) setDiff(`${lines.length} change blocks · Python`);
    });
    editor.setModel({ original, modified });
    return () => {
      workerObservers.delete(setWorker);
      changes.dispose();
      editor.dispose();
      original.dispose();
      modified.dispose();
      model.current = null;
    };
  }, []);

  useEffect(() => {
    let active = true;
    let unlisten: UnlistenFn | undefined;
    void listen<ExternalEvent>(EXTERNAL_EVENT, ({ payload }) => {
      if (!active) return;
      switch (payload.kind) {
        case "changed": {
          const current = model.current;
          if (!current) return;
          setUpdates((count) => count + 1);
          setError("");
          if (current.getValue() === externalBase.current) {
            current.setValue(payload.source);
            externalBase.current = current.getValue();
            setPending(null);
          } else {
            setPending(payload.source);
          }
          break;
        }
        case "error":
          setError(payload.message);
          break;
        case "closed":
          setRunning(false);
          setExternalStatus("External editor closed");
          break;
      }
    }).then((stop) => {
      if (active) {
        unlisten = stop;
        setReady(true);
      } else {
        stop();
      }
    }).catch((cause: unknown) => {
      if (active) setError(String(cause));
    });
    return () => {
      active = false;
      unlisten?.();
    };
  }, []);

  async function openExternal() {
    if (!model.current) return;
    const source = model.current.getValue();
    externalBase.current = source;
    setUpdates(0);
    setError("");
    setRunning(true);
    setExternalStatus("External editor open");
    try {
      await invoke("start_external_editor", { source });
    } catch (cause) {
      setRunning(false);
      setExternalStatus("");
      setError(String(cause));
    }
  }

  function applyPending() {
    if (pending === null || !model.current) return;
    model.current.setValue(pending);
    externalBase.current = model.current.getValue();
    setPending(null);
  }

  return (
    <section className="editor-stack" aria-label="Python scratchpad">
      <div className="editor-toolbar">
        <button className="control" disabled={!ready || running || pending !== null} onClick={() => void openExternal()}>
          Edit in Neovim
        </button>
        {pending !== null && (
          <>
            <button className="control" onClick={applyPending}>Use external version</button>
            <button className="control secondary" onClick={() => setPending(null)}>Keep scratchpad</button>
          </>
        )}
      </div>
      <p className="editor-status" role="status">
        {worker} · {diff}
        {externalStatus && ` · ${externalStatus} · ${updates} file changes`}
        {pending !== null && " · Scratchpad and external file both changed"}
      </p>
      {error && <p className="error" role="alert">{error}</p>}
      <div ref={host} className="python-surface" />
    </section>
  );
}
