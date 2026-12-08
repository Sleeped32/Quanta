import { invoke, isTauri } from "@tauri-apps/api/core";
import { Button } from "@quanta/desktop/ui";
import { useEffect, useState } from "react";

export type SavedReplay = {
  id: number;
  name: string;
  datasetId: string;
  startMs: number;
  strategyId: string | null;
  position: number;
  savedAt: number;
};

const pageSize = 16;
const utc = new Intl.DateTimeFormat(undefined, { dateStyle: "short", timeStyle: "short", timeZone: "UTC" });

export function ReplaySessions({ disabled, canSave, save, open }: {
  disabled: boolean;
  canSave: boolean;
  save: (name: string) => Promise<SavedReplay | undefined>;
  open: (id: number) => Promise<boolean>;
}) {
  const [expanded, setExpanded] = useState(false);
  const [before, setBefore] = useState<number | null>(null);
  const [sessions, setSessions] = useState<SavedReplay[]>([]);
  const [selectedId, setSelectedId] = useState("");
  const [name, setName] = useState("");
  const [notice, setNotice] = useState("");
  const [listError, setListError] = useState("");
  const [loading, setLoading] = useState(false);
  const [refresh, setRefresh] = useState(0);

  useEffect(() => {
    if (!expanded || !isTauri()) return;
    let active = true;
    setLoading(true);
    setListError("");
    void invoke<SavedReplay[]>("list_historical_replay_sessions", { before }).then(rows => {
      if (!active) return;
      setSessions(rows);
      setSelectedId(current => rows.some(row => String(row.id) === current) ? current : String(rows[0]?.id ?? ""));
      setLoading(false);
    }, () => {
      if (!active) return;
      setSessions([]);
      setSelectedId("");
      setLoading(false);
      setListError("Could not list saved replay sessions.");
    });
    return () => { active = false; };
  }, [before, expanded, refresh]);

  async function saveWindow() {
    setNotice("");
    const saved = await save(name);
    if (!saved) return;
    setName("");
    setNotice(`Saved ${saved.name}.`);
    setBefore(null);
    setSelectedId(String(saved.id));
    setRefresh(current => current + 1);
  }

  async function openWindow() {
    const session = sessions.find(row => String(row.id) === selectedId);
    if (!session) return;
    setNotice("");
    if (await open(session.id)) setNotice(`Opened ${session.name} at event ${session.position}.`);
  }

  return <details onToggle={event => setExpanded(event.currentTarget.open)}>
    <summary>Saved replay sessions</summary>
    {canSave && <div>
      <label>Session name <input value={name} maxLength={80} disabled={disabled}
        onChange={event => setName(event.currentTarget.value)} /></label>
      <Button disabled={disabled || !name.trim()} onClick={() => void saveWindow()}>Save session</Button>
    </div>}
    <label>Saved session <select value={selectedId} disabled={disabled || loading || !sessions.length}
      onChange={event => setSelectedId(event.currentTarget.value)}>
      {sessions.length === 0 && <option value="">No saved sessions on this page</option>}
      {sessions.map(session => <option key={session.id} value={session.id}>
        {session.name} · event {session.position} · {utc.format(session.savedAt * 1000)} UTC
      </option>)}
    </select></label>
    <Button disabled={disabled || loading || !selectedId} onClick={() => void openWindow()}>Open session</Button>
    {before !== null && <Button disabled={loading} onClick={() => setBefore(null)}>Latest sessions</Button>}
    {sessions.length === pageSize && <Button disabled={loading}
      onClick={() => setBefore(sessions[sessions.length - 1].id)}>Older sessions</Button>}
    {(notice || listError) && <p role="status">{listError || notice}</p>}
  </details>;
}
