import { invoke, isTauri } from "@tauri-apps/api/core";
import { lazy, Suspense, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Button } from "@quanta/desktop/ui";
import { ComponentVersions } from "./ComponentVersions";
import { ExternalPython } from "./ExternalPython";
import { StrategyVerification } from "./StrategyVerification";
import { BranchControls, libraryError, loadVersion, publishVersion, readDraft, VersionPicker, writeDraft, type Version } from "./StrategyVersions";
import type { SourceDiagnostic } from "./PythonMonaco";
import { pythonManifest, pythonStarter, type PythonDraft } from "./strategyWizard";
import "./pythonSource.css";

const PythonMonaco = lazy(() => import("./PythonMonaco"));
const draftKey = "quanta.strategy.python-source";
const sourceLimit = 64 * 1024;
const starterManifest = pythonManifest("python-strategy", 1);

type Identity = { source_sha256: string; dependencies_sha256: string };
type SourceCheck = Identity | { error: string; line?: number; column?: number };

function readLegacySource(): string {
  try { return localStorage.getItem(draftKey) ?? pythonStarter; }
  catch { return pythonStarter; }
}

export function PythonSource({ hidden, onComponentPublished, initialDraft }: {
  hidden: boolean; onComponentPublished: (id: string) => void; initialDraft?: PythonDraft;
}) {
  const [source, setSource] = useState(() => initialDraft?.source ?? readLegacySource());
  const [manifest, setManifest] = useState(initialDraft?.manifest ?? starterManifest);
  const verificationDraft = useMemo(() => ({ source, manifest }), [source, manifest]);
  const [saving, setSaving] = useState(false);
  const [published, setPublished] = useState("");
  const [parentId, setParentId] = useState<string>();
  const [version, setVersion] = useState<Version>();
  const [status, setStatus] = useState(initialDraft ? "New Python draft." : "");
  const [diagnostic, setDiagnostic] = useState<SourceDiagnostic>();
  const [identity, setIdentity] = useState<Identity>();
  const revision = useRef(0);
  useEffect(() => {
    if (!isTauri() || initialDraft) return;
    let active = true;
    void readDraft<PythonDraft>("programmatic").then(draft => {
      if (!active || revision.current || !draft) return;
      setManifest(draft.manifest);
      setSource(draft.source);
      setParentId(draft.parent_id);
    }, () => { if (active) setStatus("Saved Python draft unavailable."); });
    return () => { active = false; };
  }, [initialDraft]);
  const edit = useCallback((value: string) => {
    revision.current++;
    setSource(value);
    setDiagnostic(undefined);
    setIdentity(undefined);
    setStatus("Unsaved changes.");
  }, []);

  async function save() {
    if (new TextEncoder().encode(source).length > sourceLimit) {
      setStatus("Python source exceeds the 64 KiB limit.");
      return;
    }
    const token = revision.current;
    setSaving(true);
    try {
      if (isTauri()) await writeDraft("programmatic", { manifest, source, parent_id: parentId });
      else localStorage.setItem(draftKey, source);
      if (token === revision.current) setStatus("Python draft saved.");
    } catch (error) {
      if (token === revision.current) setStatus(libraryError(error, "Could not save the Python draft."));
    } finally {
      setSaving(false);
    }
  }

  async function publish() {
    const token = revision.current;
    try {
      const result = await publishVersion("programmatic", { manifest, source, parent_id: parentId });
      setPublished(result.id);
      if (revision.current === token) {
        setParentId(result.id);
        setStatus("Published revision " + result.id);
      }
    } catch (error) { setStatus(libraryError(error, "Could not publish the Python strategy.")); }
  }

  async function restore() {
    if (!version) return;
    const token = ++revision.current;
    try {
      const record = await loadVersion(version.id);
      if (token !== revision.current) return;
      if (typeof record.source !== "string") throw new Error("Python source is missing from the revision.");
      const definition = { ...record.definition };
      delete definition.source_sha256;
      delete definition.dependencies_sha256;
      applyDraft({ source: record.source, manifest: JSON.stringify(definition, null, 2), parent_id: record.id });
      setStatus("Revision loaded into the editor.");
    } catch (error) { setStatus(libraryError(error, "Could not load the Python revision.")); }
  }

  function applyDraft(draft: PythonDraft) {
    edit(draft.source);
    setManifest(draft.manifest);
    setParentId(draft.parent_id);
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
      <Button disabled={saving} onClick={() => void save()}>Save Python draft</Button>
      <Button onClick={() => void check()}>Check syntax</Button>
      <ExternalPython source={source} edit={edit} />
    </div>
    <details>
      <summary>Programmatic strategy revisions</summary>
      <label className="python-source__manifest">Strategy manifest
        <textarea value={manifest} rows={8} spellCheck={false} onChange={event => {
          revision.current++;
          setManifest(event.target.value);
          setStatus("Unsaved changes.");
        }} />
      </label>
      <Button onClick={() => void publish()}>Publish Python revision</Button>
      <VersionPicker kind="programmatic" selected={version} onSelect={setVersion} refresh={published} />
      <Button disabled={!version} onClick={() => void restore()}>Load into editor</Button>
      {version && <BranchControls<PythonDraft> key={version.id} version={version} onBranch={applyDraft} />}
      {parentId && <p>Based on revision <code title={parentId}>{parentId.slice(0, 12)}</code></p>}
    </details>
    <ComponentVersions source={source} edit={edit} refresh={onComponentPublished} />
    <StrategyVerification kind="programmatic" draft={verificationDraft} />
    <p className="python-source__message" role="status">{status}</p>
    <Suspense fallback={<p>Loading Python editor…</p>}>
      <PythonMonaco source={source} onChange={edit} diagnostic={diagnostic} />
    </Suspense>
    {identity && <dl className="python-source__identity">
      <dt>Source SHA-256</dt><dd><code>{identity.source_sha256}</code></dd>
      <dt>Dependencies SHA-256</dt><dd><code>{identity.dependencies_sha256}</code></dd>
    </dl>}
  </section>;
}
