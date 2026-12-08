import { invoke, isTauri } from "@tauri-apps/api/core";
import { Button } from "@quanta/desktop/ui";
import { useEffect, useState } from "react";
import { ReplayComparison, type ReplayComparisonResult } from "./ReplayComparison";

export type SavedReplay = {
  id: number;
  name: string;
  datasetId: string;
  startMs: number;
  strategyId: string | null;
  position: number;
  savedAt: number;
  parentId: number | null;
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
  const [branching, setBranching] = useState(false);
  const [manual, setManual] = useState<SavedReplay>();
  const [strategy, setStrategy] = useState<SavedReplay>();
  const [comparing, setComparing] = useState(false);
  const [comparison, setComparison] = useState<ReplayComparisonResult>();
  const [comparisonError, setComparisonError] = useState("");
  const selectedSession = sessions.find(session => String(session.id) === selectedId);
  const controlsDisabled = disabled || branching || comparing;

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

  function selectNewSession(saved: SavedReplay, message: string) {
    setName("");
    setNotice(message);
    setBefore(null);
    setSelectedId(String(saved.id));
    setRefresh(current => current + 1);
  }

  async function saveWindow() {
    setNotice("");
    const saved = await save(name);
    if (saved) selectNewSession(saved, `Saved ${saved.name}.`);
  }

  async function branchWindow() {
    if (!selectedSession) return;
    setNotice("");
    setBranching(true);
    try {
      const saved = await invoke<SavedReplay>("branch_historical_replay_session", { source: selectedSession.id, name });
      selectNewSession(saved, `Created ${saved.name} from ${selectedSession.name}.`);
    } catch (reason) {
      setNotice(typeof reason === "string" ? reason : "Could not create the replay branch.");
    } finally {
      setBranching(false);
    }
  }

  async function openWindow() {
    if (!selectedSession) return;
    setNotice("");
    if (await open(selectedSession.id)) {
      setNotice(`Opened ${selectedSession.name} at event ${selectedSession.position}.`);
    }
  }

  function useForComparison() {
    if (!selectedSession) return;
    if (selectedSession.strategyId === null) setManual(selectedSession);
    else setStrategy(selectedSession);
    setComparison(undefined);
    setComparisonError("");
  }

  async function compareSessions() {
    if (!manual || !strategy) return;
    setComparing(true);
    setComparison(undefined);
    setComparisonError("");
    try {
      setComparison(await invoke<ReplayComparisonResult>("compare_historical_replay_sessions", {
        manualId: manual.id, strategyId: strategy.id,
      }));
    } catch (reason) {
      setComparisonError(typeof reason === "string" ? reason : "Could not compare the saved replays.");
    } finally {
      setComparing(false);
    }
  }

  return <details onToggle={event => setExpanded(event.currentTarget.open)}>
    <summary>Saved replay sessions</summary>
    <label>Saved session <select value={selectedId} disabled={controlsDisabled || loading || !sessions.length}
      onChange={event => setSelectedId(event.currentTarget.value)}>
      {sessions.length === 0 && <option value="">No saved sessions on this page</option>}
      {sessions.map(session => <option key={session.id} value={session.id}>
        #{session.id} · {session.name} · event {session.position} · {utc.format(session.savedAt * 1000)} UTC
        {session.parentId !== null && ` · from #${session.parentId}`}
      </option>)}
    </select></label>
    <Button disabled={controlsDisabled || loading || !selectedId} onClick={() => void openWindow()}>Open session</Button>
    {selectedSession && <Button disabled={controlsDisabled || loading}
      onClick={useForComparison}>Use for comparison</Button>}
    {before !== null && <Button disabled={controlsDisabled || loading} onClick={() => setBefore(null)}>Latest sessions</Button>}
    {sessions.length === pageSize && <Button disabled={controlsDisabled || loading}
      onClick={() => setBefore(sessions[sessions.length - 1].id)}>Older sessions</Button>}
    {(canSave || selectedSession) && <div>
      <label>Session name <input value={name} maxLength={80} disabled={controlsDisabled}
        onChange={event => setName(event.currentTarget.value)} /></label>
      {canSave && <Button disabled={controlsDisabled || !name.trim()}
        onClick={() => void saveWindow()}>Save session</Button>}
      {selectedSession && <Button disabled={controlsDisabled || loading || !name.trim()}
        onClick={() => void branchWindow()}>Branch selected session</Button>}
    </div>}
    {(manual || strategy) && <fieldset>
      <legend>Manual versus strategy</legend>
      <p>Manual · {manual?.name ?? "Choose a manual session"}</p>
      <p>Strategy · {strategy?.name ?? "Choose a strategy session"}</p>
      <Button disabled={controlsDisabled || !manual || !strategy}
        onClick={() => void compareSessions()}>Compare saved sessions</Button>
      {comparisonError && <p role="status">{comparisonError}</p>}
      {comparison && manual && strategy && <ReplayComparison result={comparison}
        manualName={manual.name} strategyName={strategy.name} />}
    </fieldset>}
    {(notice || listError) && <p role="status">{listError || notice}</p>}
  </details>;
}
