import { Button } from "@quanta/desktop/ui";
import { useId, useState } from "react";

export type OrderSide = "buy" | "sell";
type ReplayOrder = {
  id: number; intent: { side: OrderSide; quantity: string | null }; submitted_ms: number; resolved_ms: number | null;
  status: "pending" | "filled" | "rejected" | "cancelled"; reason: string | null;
};
type ReplayFill = {
  order_id: number; at_ms: number; price: string; quantity: string;
  reference: string; gross: string; fee: string; realized: string;
};
export type ReplayAccount = {
  cash: string; quantity: string; realized: string; equity: string; baseAsset: string; quoteAsset: string;
  orderCount: number; costBasis: string; marketValue: string; unrealized: string;
  orders: ReplayOrder[];
  fills: ReplayFill[];
};

const orderReasons: Record<string, string> = {
  missed_eligible_open: "The scheduled open preceded the close release",
  missing_open: "The next scheduled open was missing",
  end_of_data: "Replay window ended before the next open",
  insufficient_balance_or_size: "Insufficient balance or quantity below the market lot size",
};
const utc = new Intl.DateTimeFormat(undefined, {
  dateStyle: "short", timeStyle: "medium", timeZone: "UTC",
});

export function OrderLedger({ account }: { account: ReplayAccount }) {
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const inspectorId = useId();
  const { orders, fills, baseAsset, quoteAsset, orderCount } = account;
  if (orders.length === 0) return null;
  const fillsByOrder = new Map(fills.map(fill => [fill.order_id, fill]));
  const selected = orders.find(order => order.id === selectedId);
  return <>
    <div className="decision-inspector__table" style={{ maxBlockSize: "12rem" }}>
      <table aria-label="Simulated orders">
        {orderCount > orders.length && <caption>Showing the latest {orders.length} of {orderCount} orders</caption>}
        <thead><tr><th scope="col">Order</th><th scope="col">Submitted (UTC)</th>
          <th scope="col">Status</th><th scope="col">Settlement (UTC)</th><th scope="col">Details</th></tr></thead>
        <tbody>{[...orders].reverse().map(order => {
          const fill = fillsByOrder.get(order.id);
          const expanded = selectedId === order.id;
          return <tr key={order.id}>
            <th scope="row">#{order.id} · {order.intent.side}{" "}
              {order.intent.quantity === null ? "· available balance" : `${order.intent.quantity} ${baseAsset}`}</th>
            <td>{utc.format(order.submitted_ms)}</td>
            <td>{order.status}{order.reason && ` · ${orderReasons[order.reason] ?? order.reason}`}</td>
            <td>{order.resolved_ms === null ? "—" : utc.format(order.resolved_ms)}
              {fill && ` · ${fill.quantity} ${baseAsset} at ${fill.price} ${quoteAsset}`}</td>
            <td><Button aria-label={`${expanded ? "Hide" : "Inspect"} order #${order.id}`}
              aria-expanded={expanded} aria-controls={inspectorId}
              onClick={() => setSelectedId(expanded ? null : order.id)}>
              {expanded ? "Hide" : "Inspect"}
            </Button></td>
          </tr>;
        })}</tbody>
      </table>
    </div>
    <div id={inspectorId}>
      {selected && <OrderDetails order={selected} fill={fillsByOrder.get(selected.id)}
        baseAsset={baseAsset} quoteAsset={quoteAsset} />}
    </div>
  </>;
}

function OrderDetails({ order, fill, baseAsset, quoteAsset }: {
  order: ReplayOrder; fill?: ReplayFill; baseAsset: string; quoteAsset: string;
}) {
  return <section aria-label={`Order #${order.id} details`}>
    <h3>Order #{order.id} · {order.intent.side}</h3>
    <dl className="replay-inspector-details">
      <dt>Requested size</dt>
      <dd>{order.intent.quantity === null ? "Available balance" : `${order.intent.quantity} ${baseAsset}`}</dd>
      <dt>Submitted</dt><dd>{utc.format(order.submitted_ms)} UTC</dd>
      <dt>Status</dt><dd>{order.status}{order.reason && ` · ${orderReasons[order.reason] ?? order.reason}`}</dd>
      {order.resolved_ms !== null && <><dt>Resolved</dt><dd>{utc.format(order.resolved_ms)} UTC</dd></>}
      {fill && <>
        <dt>Filled</dt><dd>{fill.quantity} {baseAsset} at {fill.price} {quoteAsset} · {utc.format(fill.at_ms)} UTC</dd>
        <dt>Reference price</dt><dd>{fill.reference} {quoteAsset}</dd>
        <dt>Gross value</dt><dd>{fill.gross} {quoteAsset}</dd>
        <dt>Fee</dt><dd>{fill.fee} {quoteAsset}</dd>
        <dt>Realized P&L</dt><dd>{fill.realized} {quoteAsset}</dd>
      </>}
    </dl>
  </section>;
}
