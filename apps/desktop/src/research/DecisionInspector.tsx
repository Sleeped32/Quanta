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
type Filter = Outcome;
const reasonOutcomes = ["rejected", "cancelled", "no_order"] as const;

export type SignalDiagnostics = {
  actions: Partial<Record<"buy" | "sell" | "hold", number>>;
  outcomes: Partial<Record<Exclude<Outcome, "all">, number>>;
  reasons: Record<(typeof reasonOutcomes)[number], { reason: string; count: number }[]>;
};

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

export function DecisionInspector({ id, diagnostics, evidenceId, onSelect }: {
  id: string; diagnostics?: SignalDiagnostics; evidenceId?: string; onSelect: (row?: SavedDecision) => void;
}) {
  const [open, setOpen] = useState(false);
  const [outcome, setOutcome] = useState<Filter>("all");
  const [reason, setReason] = useState<string>();
  const [offset, setOffset] = useState(0);
  const [page, setPage] = useState<DecisionPage>();
  const [selected, setSelected] = useState<number>();
  const [status, setStatus] = useState("");

  useEffect(() => {
    if (!open) return;
    let active = true;
    setPage(undefined);
    setStatus("Loading saved decisions…");
    void invoke<DecisionPage>("experiment_decisions", { id, outcome, offset, reason }).then(result => {
      if (!active) return;
      setPage(result);
      setStatus(result.rows.length ? "" : "No decisions match the current filters.");
    }, () => { if (active) setStatus("Could not read decisions from the saved result."); });
    return () => { active = false; };
  }, [id, outcome, offset, reason, open]);

  function clearSelection() {
    setSelected(undefined);
    onSelect(undefined);
  }

  function filter(nextOutcome: Filter, nextReason?: string) {
    clearSelection();
    setOutcome(nextOutcome);
    setReason(nextReason);
    setOffset(0);
  }

  return <details id={evidenceId} className="decision-inspector" onToggle={event => {
    const expanded = event.currentTarget.open;
    setOpen(expanded);
    if (!expanded) clearSelection();
  }}>
    <summary>Signal decisions</summary>
    {diagnostics && <section aria-label="Signal diagnostics">
      <p>{diagnostics.actions.buy ?? 0} buy · {diagnostics.actions.sell ?? 0} sell · {diagnostics.actions.hold ?? 0} hold</p>
      <p>{diagnostics.outcomes.filled ?? 0} filled · {diagnostics.outcomes.rejected ?? 0} rejected · {diagnostics.outcomes.cancelled ?? 0} cancelled · {diagnostics.outcomes.no_order ?? 0} no order
        {!!diagnostics.outcomes.pending && ` · ${diagnostics.outcomes.pending} pending`}</p>
      {reasonOutcomes.map(kind => diagnostics.reasons[kind].length > 0 && <div key={kind}>
        <span>{labels[kind]} reasons </span>
        {diagnostics.reasons[kind].map(item => <Button key={item.reason}
          aria-pressed={outcome === kind && reason === item.reason}
          onClick={() => filter(kind, item.reason)}>{reasonText(item.reason)} · {item.count}</Button>)}
      </div>)}
    </section>}
    <label>Order outcome <select value={outcome} onChange={event => filter(event.target.value as Filter)}>
      {(["all", "filled", "rejected", "cancelled", "no_order", "pending"] as const).map(value =>
        <option key={value} value={value}>{labels[value]}</option>)}
    </select></label>
    {reason && <Button onClick={() => filter(outcome)}>Clear reason filter</Button>}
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
