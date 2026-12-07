import {
  Background, Controls, Handle, Position, ReactFlow, useNodesState,
  type Edge, type Node, type NodeProps,
} from "@xyflow/react";
import { createContext, useContext, useEffect, useState } from "react";
import { makeFixture, readWindow } from "./chartFixture";
import { useSelection, type ResearchObjectId } from "./inspector";

type CardData = {
  kind: "chart" | "note" | "table" | "experiment";
  label: string;
  objectId: ResearchObjectId;
};
type CardNode = Node<CardData, "research">;

const OpenSource = createContext<(objectId: ResearchObjectId, chart: boolean) => void>(() => {});

const CARDS = ([
  { id: "chart", type: "research", position: { x: 30, y: 35 }, data: { kind: "chart", label: "Price chart", objectId: "BTC/USDT" } },
  { id: "note", type: "research", position: { x: 320, y: 35 }, data: { kind: "note", label: "Hypothesis", objectId: "BTC/USDT" } },
  { id: "table", type: "research", position: { x: 30, y: 258 }, data: { kind: "table", label: "Sample bars", objectId: "ETH/USDT" } },
  { id: "experiment", type: "research", position: { x: 320, y: 258 }, data: { kind: "experiment", label: "EMA window check", objectId: "ETH/USDT" } },
] satisfies CardNode[]).map((card): CardNode => ({ ...card, dragHandle: ".card-heading" }));
const LINKS: Edge[] = [
  { id: "chart:note", source: "chart", target: "note" },
  { id: "table:experiment", source: "table", target: "experiment" },
];

function ChartSample() {
  const [recent, setRecent] = useState(false);
  const [samples, setSamples] = useState<number[]>([]);
  useEffect(() => {
    const controller = new AbortController();
    void makeFixture(10_000, controller.signal).then((fixture) => {
      if (!controller.signal.aborted) {
        setSamples(readWindow(fixture, fixture.count).slice(-14).map((row) => row.close));
      }
    });
    return () => controller.abort();
  }, []);

  const values = recent ? samples.slice(-7) : samples;
  const minimum = Math.min(...samples) - 0.2;
  const range = Math.max(...samples) - minimum;
  return (
    <>
      <div className="card-bars" role="img" aria-label={recent ? "Last seven synthetic samples" : "All fourteen synthetic samples"}>
        {values.map((value, index) => <i key={index} style={{ height: `${((value - minimum) / range) * 100}%` }} />)}
      </div>
      <button className="control secondary nodrag" onClick={() => setRecent(!recent)}>
        {recent ? "Show all samples" : "Show last 7"}
      </button>
    </>
  );
}

function SampleTable() {
  const [expanded, setExpanded] = useState(false);
  return (
    <>
      <table>
        <thead><tr><th>UTC hour</th><th>Close</th></tr></thead>
        <tbody>
          <tr><td>01:00</td><td>1,800</td></tr>
          {expanded && <tr><td>02:00</td><td>1,804</td></tr>}
        </tbody>
      </table>
      <button className="control secondary nodrag" onClick={() => setExpanded(!expanded)}>
        {expanded ? "Hide row" : "Show row"}
      </button>
    </>
  );
}

function Card({ data, selected }: NodeProps<CardNode>) {
  const open = useContext(OpenSource);
  const { snapshot } = useSelection();
  return (
    <article className="research-card" data-linked={data.objectId === snapshot.selectedObjectId} data-selected={selected}>
      <Handle type="target" position={Position.Left} isConnectable={false} />
      <Handle type="source" position={Position.Right} isConnectable={false} />
      <header className="card-heading"><strong>{data.label}</strong><small>{data.objectId}</small></header>
      <div className="card-content">
        {data.kind === "chart" && <ChartSample />}
        {data.kind === "note" && (
          <textarea
            className="nodrag nowheel"
            aria-label="Research note"
            defaultValue="Check how the signal behaves when the window doubles."
          />
        )}
        {data.kind === "table" && <SampleTable />}
        {data.kind === "experiment" && <p>Compare synthetic signals using 20 and 40 bars.</p>}
        <button className="control nodrag" onClick={() => open(data.objectId, data.kind === "chart")}>
          {data.kind === "chart" ? "Open chart source" : "Show in workspace"}
        </button>
      </div>
    </article>
  );
}

const NODE_TYPES = { research: Card };

export default function ResearchCanvas({ onOpen }: { onOpen: (objectId: ResearchObjectId, chart: boolean) => void }) {
  const [nodes, , onNodesChange] = useNodesState(CARDS);
  const { selectObject } = useSelection();
  return (
    <section className="editor-stack" aria-label="Research canvas">
      <p className="editor-status">Synthetic research cards · Drag a card heading to arrange</p>
      <div className="flow-surface">
        <OpenSource.Provider value={onOpen}>
          <ReactFlow<CardNode>
            nodes={nodes}
            edges={LINKS}
            nodeTypes={NODE_TYPES}
            onNodesChange={onNodesChange}
            onNodeClick={(_, node) => void selectObject(node.data.objectId)}
            fitView
            maxZoom={1.5}
            minZoom={0.3}
            nodesConnectable={false}
            edgesFocusable={false}
            deleteKeyCode={null}
          >
            <Background gap={20} size={1} />
            <Controls showInteractive={false} />
          </ReactFlow>
        </OpenSource.Provider>
      </div>
    </section>
  );
}
