import { invoke, isTauri } from "@tauri-apps/api/core";
import { useEffect, useState } from "react";
import { Button } from "@quanta/desktop/ui";

export type StrategyKind = "structured" | "programmatic";
export type Version = { id: string; kind: StrategyKind; strategy_id: string; compiled_revision: string };
export type TemplateOrigin = { id: string; version: number };
type VersionDocument = Version & { definition: Record<string, unknown>; source?: string; template_origin?: TemplateOrigin };
const pageSize = 16;

export async function library<T>(request: Record<string, unknown>): Promise<T> {
  const result = await invoke<T | { error: string }>("strategy_editor", { request });
  if (result && typeof result === "object" && "error" in result) throw new Error(String(result.error));
  return result as T;
}

export async function readDraft<T>(kind: StrategyKind): Promise<T | null> {
  const { draft } = await library<{ draft: T | null }>({ op: "load_strategy_draft", kind });
  return draft;
}

export async function writeDraft(kind: StrategyKind, draft: object): Promise<void> {
  await library({ op: "save_strategy_draft", kind, draft });
}

export function publishVersion(kind: StrategyKind, draft: object): Promise<Version> {
  return library({ op: "publish_strategy", kind, draft });
}

export function loadVersion(id: string): Promise<VersionDocument> {
  return library({ op: "load_strategy_version", id });
}

export function libraryError(error: unknown, fallback: string): string {
  return error instanceof Error ? error.message : fallback;
}

export function VersionPicker({ kind, selected, onSelect, refresh = "" }: {
  kind?: StrategyKind;
  selected?: Version;
  onSelect: (version?: Version) => void;
  refresh?: string;
}) {
  const [versions, setVersions] = useState<Version[]>([]);
  const [offset, setOffset] = useState(0);
  const [status, setStatus] = useState("");
  useEffect(() => {
    if (!isTauri()) return;
    let active = true;
    void library<{ versions: Version[] }>({ op: "list_strategy_versions", offset, kind }).then(({ versions }) => {
      if (!active) return;
      setVersions(versions);
      setStatus(versions.length ? "" : "No published revisions on this page.");
    }, () => {
      if (!active) return;
      setVersions([]);
      setStatus("Published revisions unavailable.");
    });
    return () => { active = false; };
  }, [kind, offset, refresh]);
  function go(delta: number) {
    onSelect(undefined);
    setOffset(page => page + delta);
  }
  return <div>
    <label>Published revision <select value={selected?.id ?? ""} onChange={event =>
      onSelect(versions.find(version => version.id === event.target.value))}>
      <option value="">Choose revision</option>
      {versions.map(version => <option key={version.id} value={version.id}>
        {version.strategy_id} · {version.id.slice(0, 12)}
      </option>)}
    </select></label>
    {offset > 0 && <Button onClick={() => go(-pageSize)}>Newer revisions</Button>}
    {versions.length === pageSize && <Button onClick={() => go(pageSize)}>Older revisions</Button>}
    {status && <span role="status"> {status}</span>}
  </div>;
}

type LineagePage = { versions: Version[]; next: string | null };

export function BranchControls<T>({ version, onBranch }: {
  version: Version;
  onBranch: (draft: T) => void;
}) {
  const [strategyId, setStrategyId] = useState(`${version.strategy_id.slice(0, 41)}-branch`);
  const [ancestors, setAncestors] = useState<Version[]>([]);
  const [next, setNext] = useState<string | null>(null);
  const [status, setStatus] = useState("");
  const [opening, setOpening] = useState(false);

  useEffect(() => {
    let active = true;
    void library<LineagePage>({ op: "strategy_lineage", id: version.id }).then(page => {
      if (active) { setAncestors(page.versions); setNext(page.next); }
    }, () => { if (active) setStatus("Could not verify the strategy lineage."); });
    return () => { active = false; };
  }, [version.id]);

  async function older() {
    if (!next) return;
    try {
      const page = await library<LineagePage>({ op: "strategy_lineage", id: next });
      setAncestors(previous => [...previous, ...page.versions]);
      setNext(page.next);
    } catch (error) { setStatus(libraryError(error, "Could not read earlier ancestors.")); }
  }

  async function branch() {
    setOpening(true);
    try {
      const { draft } = await library<{ draft: T }>({ op: "branch_strategy", id: version.id, strategy_id: strategyId });
      onBranch(draft);
      setStatus("Branch loaded into the editor.");
    } catch (error) { setStatus(libraryError(error, "Could not open the branch.")); }
    finally { setOpening(false); }
  }

  return <details>
    <summary>Branch and lineage</summary>
    <ol aria-label="Revision and ancestors">
      {ancestors.map(ancestor => <li key={ancestor.id}>
        {ancestor.strategy_id} · <code title={ancestor.id}>{ancestor.id.slice(0, 12)}</code>
      </li>)}
    </ol>
    {next && <Button onClick={() => void older()}>Earlier ancestors</Button>}
    <label>Branch strategy ID <input value={strategyId} onChange={event => setStrategyId(event.target.value)} /></label>
    <Button disabled={opening || !strategyId} onClick={() => void branch()}>Branch from revision</Button>
    {status && <p role="status">{status}</p>}
  </details>;
}
