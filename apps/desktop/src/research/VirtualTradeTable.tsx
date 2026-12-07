import { invoke } from "@tauri-apps/api/core";
import { Button } from "@quanta/desktop/ui";
import { useEffect, useLayoutEffect, useRef, useState, type CSSProperties, type RefObject } from "react";
import type { SavedTrade } from "./TradeInspector";
import { tradeRowHeight, tradeWindowOffset } from "./tradeWindow";
import "./virtualTradeTable.css";

type TradePage = { offset: number; total: number; rows: SavedTrade[] };
const utc = (at: number) => new Date(at).toISOString();

function TradeTimestamp({ at }: { at: number }) {
  const timestamp = utc(at);
  return <time dateTime={timestamp} title={timestamp}>
    <span>{timestamp.slice(0, 10)}</span><span>{timestamp.slice(11, -1).replace(/\.000$/, "")}</span>
  </time>;
}

export function VirtualTradeTable({ id, count, currency, position, onSelect }: {
  id: string; count: number; currency: string; position: RefObject<number>; onSelect: (trade: SavedTrade) => void;
}) {
  const viewport = useRef<HTMLDivElement>(null);
  const [offset, setOffset] = useState(() => tradeWindowOffset(position.current, count));
  const [page, setPage] = useState<TradePage>();
  const [failedOffset, setFailedOffset] = useState<number>();
  const [retry, setRetry] = useState(0);
  const visiblePage = page?.offset === offset ? page : undefined;

  useLayoutEffect(() => {
    if (viewport.current) viewport.current.scrollTop = position.current;
  }, [position]);

  useEffect(() => {
    if (count === 0) return;
    let active = true;
    const timer = setTimeout(() => {
      void invoke<TradePage>("experiment_trades", { id, offset }).then(result => {
        if (!active) return;
        setPage(result);
        setFailedOffset(undefined);
      }, () => { if (active) setFailedOffset(offset); });
    }, 75);
    return () => { active = false; clearTimeout(timer); };
  }, [id, count, offset, retry]);

  if (count === 0) return <p>No completed trades.</p>;
  const rows = page?.rows ?? [];
  const first = page?.offset ?? 0;
  const last = first + rows.length;
  const spacer = (length: number) => length > 0 && <tr className="trade-table__spacer" aria-hidden="true">
    <td colSpan={4} style={{ height: length * tradeRowHeight }} />
  </tr>;

  return <>
    <div ref={viewport} className="decision-inspector__table trade-table" tabIndex={0}
      role="region" aria-label="Scrollable closed trades"
      style={{ "--trade-row-height": `${tradeRowHeight}px` } as CSSProperties}
      onScroll={event => {
        position.current = event.currentTarget.scrollTop;
        setOffset(tradeWindowOffset(position.current, count));
      }}>
      <table aria-label="Closed trades" aria-rowcount={count + 1}>
        <thead><tr aria-rowindex={1}><th scope="col">Trade</th><th scope="col">Entry UTC</th><th scope="col">Exit UTC</th>
          <th scope="col">Net P&L{currency}</th></tr></thead>
        <tbody>
          {spacer(first)}
          {rows.map(trade => <tr key={trade.index} aria-rowindex={trade.index + 2}>
            <th scope="row"><Button onClick={() => onSelect(trade)}>Trade {trade.index + 1}</Button></th>
            <td><TradeTimestamp at={trade.entry_ms} /></td>
            <td><TradeTimestamp at={trade.exit_ms} /></td>
            <td title={trade.net_pnl}>{trade.net_pnl}</td>
          </tr>)}
          {spacer(count - last)}
        </tbody>
      </table>
    </div>
    {failedOffset === offset && !visiblePage ? <p role="status">Could not read those trades. <Button onClick={() => {
      setFailedOffset(undefined);
      setRetry(attempt => attempt + 1);
    }}>Retry</Button></p> : <p role="status">{visiblePage?.rows.length
      ? `${first + 1}–${last} of ${count.toLocaleString()} closed trades`
      : "Loading closed trades…"}</p>}
  </>;
}
