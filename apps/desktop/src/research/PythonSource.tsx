import { invoke } from "@tauri-apps/api/core";
import { lazy, Suspense, useCallback, useRef, useState } from "react";
import { Button } from "@quanta/desktop/ui";
import { ExternalPython } from "./ExternalPython";
import type { SourceDiagnostic } from "./PythonMonaco";
import "./pythonSource.css";

const PythonMonaco = lazy(() => import("./PythonMonaco"));
const draftKey = "quanta.strategy.python-source";
const sourceLimit = 64 * 1024;
const starter = "def on_close(context):\n    return None\n";

type Identity = { source_sha256: string; dependencies_sha256: string };
type SourceCheck = Identity | { error: string; line?: number; column?: number };

function readDraft(): string {
  try { return localStorage.getItem(draftKey) ?? starter; }
  catch { return starter; }
}

export function PythonSource({ hidden }: { hidden: boolean }) {
  const [source, setSource] = useState(readDraft);
  const [status, setStatus] = useState("");
  const [diagnostic, setDiagnostic] = useState<SourceDiagnostic>();
  const [identity, setIdentity] = useState<Identity>();
  const revision = useRef(0);
  const edit = useCallback((value: string) => {
    revision.current++;
    setSource(value);
    setDiagnostic(undefined);
    setIdentity(undefined);
    setStatus("Unsaved changes.");
  }, []);

  function save() {
    if (new TextEncoder().encode(source).length > sourceLimit) {
      setStatus("Python source exceeds the 64 KiB limit.");
      return;
    }
    try {
      localStorage.setItem(draftKey, source);
      setStatus("Python draft saved.");
    } catch {
      setStatus("Could not save the Python draft.");
    }
  }

  async function check() {
    if (new TextEncoder().encode(source).length > sourceLimit) {
      setStatus("Python source exceeds the 64 KiB limit.");
      return;
    }
    const checkedRevision = ++revision.current;
    setStatus("Checking Python syntax…");
    try {
      const result = await invoke<SourceCheck>("strategy_editor", { request: { op: "validate_source", source } });
      if (checkedRevision !== revision.current) return;
      if ("error" in result) {
        const { error, line, column } = result;
        setDiagnostic(line && column ? { error, line, column } : undefined);
        setIdentity(undefined);
        setStatus(line ? `Line ${line}, column ${column}. ${error}` : error);
      } else {
        setIdentity(result);
        setDiagnostic(undefined);
        setStatus("Python syntax passed.");
      }
    } catch {
      if (checkedRevision === revision.current) setStatus("Could not check Python syntax.");
    }
  }

  return <section hidden={hidden} className="python-source" aria-label="Python source">
    <div className="python-source__toolbar">
      <Button onClick={save}>Save Python draft</Button>
      <Button onClick={() => void check()}>Check syntax</Button>
      <ExternalPython source={source} edit={edit} />
    </div>
    <p role="status">{status}</p>
    <Suspense fallback={<p>Loading Python editor…</p>}>
      <PythonMonaco source={source} onChange={edit} diagnostic={diagnostic} />
    </Suspense>
    {identity && <dl className="python-source__identity">
      <dt>Source SHA-256</dt><dd><code>{identity.source_sha256}</code></dd>
      <dt>Dependencies SHA-256</dt><dd><code>{identity.dependencies_sha256}</code></dd>
    </dl>}
  </section>;
}
