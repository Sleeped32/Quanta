import { invoke } from "@tauri-apps/api/core";
import { useEffect, useRef, useState } from "react";
import { Button } from "@quanta/desktop/ui";
import type { Inspection } from "../workspace/inspectorSelection";
import { VirtualTradeTable } from "./VirtualTradeTable";
import type { ChartFocus } from "../market/MarketChart";
import { formatDuration } from "./formatDuration";
import "./decisionInspector.css";

export type SavedTrade = {
  index: number; entry_ms: number; exit_ms: number; duration_ms: number;
  entry_order_id: number; exit_order_id: number; net_pnl: string; fill_count: number;
  excursion: { favorable: string; adverse: string } | null;
};

type TradeDetail = {
  trade: SavedTrade; offset: number; limit: number; fillCount: number;
  fills: { order_id: number; at_ms: number; side: string; quantity: string; price: string; fee: string; slippage: string }[];
};

const utc = (at: number) => new Date(at).toISOString();

export function describeTrade(id: string, row: SavedTrade, quoteAsset?: string | null): Inspection {
  const unit = quoteAsset ? ` ${quoteAsset}` : "";
  return {
    kind: "Closed trade", title: `Trade ${row.index + 1}`, id: `${id.slice(0, 12)} · ${row.index + 1}`,
    fields: [
      { label: "Entry", value: utc(row.entry_ms) },
      { label: "Exit", value: utc(row.exit_ms) },
      { label: "Duration", value: formatDuration(row.duration_ms) },
      { label: "Net P&L", value: row.net_pnl + unit },
      { label: "Entry order", value: String(row.entry_order_id) },
      { label: "Exit order", value: String(row.exit_order_id) },
      { label: "Fills", value: String(row.fill_count) },
      ...(row.excursion ? [
        { label: "Favourable excursion", value: row.excursion.favorable + unit },
        { label: "Adverse excursion", value: row.excursion.adverse + unit },
      ] : []),
    ],
  };
}

export function TradeInspector({ id, count, quoteAsset, onSelect, onChart }: {
  id: string; count: number; quoteAsset?: string | null; onSelect: (row?: SavedTrade) => void;
  onChart: (focus: ChartFocus) => void;
}) {
  const [open, setOpen] = useState(false);
  const position = useRef(0);
  const [index, setIndex] = useState<number>();
  const [fillOffset, setFillOffset] = useState(0);
  const [detail, setDetail] = useState<TradeDetail>();
  const [status, setStatus] = useState("");

  useEffect(() => {
    if (!open || index === undefined) return;
    let active = true;
    setDetail(undefined);
    setStatus("Loading settled fills…");
    void invoke<TradeDetail>("experiment_trades", { id, offset: fillOffset, index }).then(response => {
      if (!active) return;
      setDetail(response);
      setStatus("");
    }, () => { if (active) setStatus("Could not read fills from the saved result."); });
    return () => { active = false; };
  }, [id, index, open, fillOffset]);

  function backToTrades() {
    setIndex(undefined);
    setFillOffset(0);
    setStatus("");
    setDetail(undefined);
    onSelect(undefined);
  }

  const currency = quoteAsset ? ` (${quoteAsset})` : "";

  return <details className="decision-inspector" onToggle={event => {
    const expanded = event.currentTarget.open;
    setOpen(expanded);
    if (!expanded) backToTrades();
  }}>
    <summary>Closed trade inspector</summary>
    {index !== undefined && <Button onClick={backToTrades}>Back to closed trades</Button>}
    {status && <p role="status">{status}</p>}
    {open && index === undefined && <VirtualTradeTable id={id} count={count} currency={currency} position={position}
      onSelect={trade => {
        setIndex(trade.index);
        onSelect(trade);
      }} />}
    {detail && <>
      <p>Trade {detail.trade.index + 1} · {formatDuration(detail.trade.duration_ms)} · Net P&L {detail.trade.net_pnl} {quoteAsset}</p>
      <Button onClick={() => onChart({ openMs: detail.trade.entry_ms, label: "Trade entry" })}>Show entry on price chart</Button>
      <Button onClick={() => onChart({ openMs: detail.trade.exit_ms, label: "Trade exit" })}>Show exit on price chart</Button>
      <div className="decision-inspector__table">
        <table aria-label="Settled trade fills">
          <thead><tr><th scope="col">Order</th><th scope="col">Fill UTC</th><th scope="col">Side</th>
            <th scope="col">Quantity</th><th scope="col">Price{currency}</th><th scope="col">Fee{currency}</th>
            <th scope="col">Slippage{currency}</th></tr></thead>
          <tbody>{detail.fills.map(fill => <tr key={fill.order_id}>
            <th scope="row">{fill.order_id}</th><td>{utc(fill.at_ms)}</td><td>{fill.side}</td>
            <td>{fill.quantity}</td><td>{fill.price}</td><td>{fill.fee}</td><td>{fill.slippage}</td>
          </tr>)}</tbody>
        </table>
      </div>
      <p>{detail.offset + 1}–{detail.offset + detail.fills.length} of {detail.fillCount} fills</p>
      {detail.offset > 0 && <Button onClick={() => setFillOffset(Math.max(0, detail.offset - detail.limit))}>Previous fills</Button>}
      {detail.offset + detail.fills.length < detail.fillCount && <Button onClick={() => setFillOffset(detail.offset + detail.limit)}>More fills</Button>}
    </>}
  </details>;
}
