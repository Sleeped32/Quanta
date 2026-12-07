import { invoke } from "@tauri-apps/api/core";
import { useEffect, useState } from "react";
import { Button } from "@quanta/desktop/ui";
import type { Inspection } from "../workspace/inspectorSelection";
import "./decisionInspector.css";

const pageSize = 24;
const labels = {
  all: "All outcomes",
  filled: "Filled",
  rejected: "Rejected",
  cancelled: "Cancelled",
  no_order: "No order",
  pending: "Pending",
} as const;
type Outcome = keyof typeof labels;
type Filter = Exclude<Outcome, "pending">;

export type SavedDecision = {
  index: number; at_ms: number; source_open_ms: number; action: string; reason: string;
  order_id: number | null; outcome: Exclude<Outcome, "all">; settlement_reason: string | null; resolved_ms: number | null;
};
type DecisionPage = { offset: number; total: number; rows: SavedDecision[] };
const utc = (timestamp: number) => new Date(timestamp).toISOString();
const reasonText = (reason: string) => reason.replace(/_/g, " ");

export function describeDecision(resultId: string, decision: SavedDecision): Inspection {
  return {
    kind: "Signal decision", id: `${resultId.slice(0, 12)} · ${decision.index + 1}`,
    title: labels[decision.outcome],
    fields: [
      { label: "Decision available", value: utc(decision.at_ms) },
      { label: "Candle open", value: utc(decision.source_open_ms) },
      { label: "Action", value: decision.action },
      { label: "Decision reason", value: reasonText(decision.reason) },
      ...(decision.order_id !== null ? [{ label: "Order", value: String(decision.order_id) }] : []),
      ...(decision.resolved_ms !== null ? [{ label: "Resolved at", value: utc(decision.resolved_ms) }] : []),
      ...(decision.settlement_reason ? [{ label: "Order reason", value: reasonText(decision.settlement_reason) }] : []),
    ],
  };
}

export function DecisionInspector({ id, onSelect }: { id: string; onSelect: (row?: SavedDecision) => void }) {
  const [open, setOpen] = useState(false);
  const [outcome, setOutcome] = useState<Filter>("all");
  const [offset, setOffset] = useState(0);
  const [page, setPage] = useState<DecisionPage>();
  const [selected, setSelected] = useState<number>();
  const [status, setStatus] = useState("");

  useEffect(() => {
    if (!open) return;
    let active = true;
    setPage(undefined);
    setStatus("Loading saved decisions…");
    void invoke<DecisionPage>("experiment_decisions", { id, outcome, offset }).then(result => {
      if (!active) return;
      setPage(result);
      setStatus(result.rows.length ? "" : "No decisions match this outcome.");
    }, () => { if (active) setStatus("Could not read decisions from the saved result."); });
    return () => { active = false; };
  }, [id, outcome, offset, open]);

  function clearSelection() {
    setSelected(undefined);
    onSelect(undefined);
  }

  return <details className="decision-inspector" onToggle={event => {
    const expanded = event.currentTarget.open;
    setOpen(expanded);
    if (!expanded) clearSelection();
  }}>
    <summary>Signal decisions</summary>
    <label>Order outcome <select value={outcome} onChange={event => {
      clearSelection();
      setOutcome(event.target.value as Filter);
      setOffset(0);
    }}>
      {(["all", "filled", "rejected", "cancelled", "no_order"] as const).map(value =>
        <option key={value} value={value}>{labels[value]}</option>)}
    </select></label>
    {status && <p role="status">{status}</p>}
    {page && page.rows.length > 0 && <>
      <div className="decision-inspector__table">
        <table aria-label="Saved signal decisions">
          <thead><tr><th scope="col">Available UTC</th><th scope="col">Action</th><th scope="col">Outcome</th><th scope="col">Reason</th></tr></thead>
          <tbody>
            {page.rows.map(row => <tr key={row.index} data-selected={selected === row.index || undefined}>
              <td><Button aria-pressed={selected === row.index} onClick={() => {
                setSelected(row.index);
                onSelect(row);
              }}>{utc(row.at_ms)}</Button></td>
              <td>{row.action}</td>
              <td>{labels[row.outcome]}</td>
              <td>{reasonText(row.settlement_reason ?? row.reason)}</td>
            </tr>)}
          </tbody>
        </table>
      </div>
      <p>{page.offset + 1}–{page.offset + page.rows.length} of {page.total} decisions</p>
    </>}
    {offset > 0 && <Button onClick={() => { clearSelection(); setOffset(value => value - pageSize); }}>Previous decisions</Button>}
    {page && offset + page.rows.length < page.total && <Button
      onClick={() => { clearSelection(); setOffset(value => value + pageSize); }}>More decisions</Button>}
  </details>;
}
