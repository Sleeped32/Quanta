import { invoke, isTauri } from "@tauri-apps/api/core";
import { useEffect, useState } from "react";
import { Button } from "@quanta/desktop/ui";

export type StrategyKind = "structured" | "programmatic";
export type Version = { id: string; kind: StrategyKind; strategy_id: string; compiled_revision: string };
type VersionDocument = Version & { definition: Record<string, unknown>; source?: string };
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
