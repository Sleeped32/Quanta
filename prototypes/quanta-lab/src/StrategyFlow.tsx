import {
  Background, Controls, Handle, Position, ReactFlow, ReactFlowProvider,
  useEdgesState, useNodesInitialized, useNodesState, useReactFlow,
  type NodeProps,
} from "@xyflow/react";
import { useEffect, useRef, useState } from "react";
import { useSelection } from "./inspector";
import {
  createGraph, MAX_ZOOM, MIN_ZOOM, parseGraph, serializeGraph, wire,
  type StrategyGraph, type StrategyNode,
} from "./strategyGraph";

const GRAPH_KEY = "quanta-lab.strategy-graph";
const PADDING = { padding: 0.14 };

function Step({ data }: NodeProps<StrategyNode>) {
  const { snapshot } = useSelection();
  return (
    <div className="strategy-step" data-linked={snapshot.selectedObjectId === data.objectId}>
      <Handle type="target" position={Position.Left} />
      <strong>{data.label}</strong>
      <small>{data.objectId}</small>
      <Handle type="source" position={Position.Right} />
    </div>
  );
}

const NODE_TYPES = { strategy: Step };

function Flow({
  initial, startedAt, message, onReload,
}: {
  initial: StrategyGraph;
  startedAt: number;
  message: string;
  onReload: (graph: StrategyGraph, message?: string) => void;
}) {
  const [nodes, , onNodesChange] = useNodesState(initial.nodes);
  const [edges, setEdges, onEdgesChange] = useEdgesState(initial.edges);
  const [json, setJson] = useState<string | null>(null);
  const [feedback, setFeedback] = useState(message);
  const [error, setError] = useState("");
  const [readyMs, setReadyMs] = useState<number>();
  const [pan, setPan] = useState("");
  const [measuring, setMeasuring] = useState(false);
  const animation = useRef(0);
  const { selectObject } = useSelection();
  const flow = useReactFlow<StrategyNode>();
  const initialized = useNodesInitialized();

  useEffect(() => {
    if (initialized && readyMs === undefined) {
      const frame = requestAnimationFrame(() => setReadyMs(Math.round(performance.now() - startedAt)));
      return () => cancelAnimationFrame(frame);
    }
  }, [initialized, readyMs, startedAt]);

  useEffect(() => () => cancelAnimationFrame(animation.current), []);

  function currentGraph(): StrategyGraph {
    return { version: 1, nodes, edges, viewport: flow.getViewport() };
  }

  function save() {
    try {
      localStorage.setItem(GRAPH_KEY, serializeGraph(currentGraph()));
      setError("");
      setFeedback("Graph saved locally.");
    } catch {
      setError("The graph could not be saved.");
    }
  }

  function restore(raw: string | null, message: string) {
    try {
      if (raw === null) throw new Error("There is no saved strategy graph.");
      onReload(parseGraph(raw), message);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : String(cause));
    }
  }

  function measurePan() {
    const start = flow.getViewport();
    const intervals: number[] = [];
    let last: number | undefined;
    setMeasuring(true);

    function tick(now: number) {
      if (last !== undefined) intervals.push(now - last);
      if (intervals.length === 120) {
        void flow.setViewport(start);
        const sorted = [...intervals].sort((left, right) => left - right);
        const median = (sorted[59] + sorted[60]) / 2;
        setPan(`Pan, 120 frames · median ${median.toFixed(1)} ms · p95 ${sorted[113].toFixed(1)} ms · max ${sorted[119].toFixed(1)} ms`);
        setMeasuring(false);
        return;
      }

      last = now;
      void flow.setViewport({
        ...start,
        x: start.x + Math.sin(intervals.length / 10) * 160,
        y: start.y + Math.sin(intervals.length / 15) * 95,
      });
      animation.current = requestAnimationFrame(tick);
    }

    animation.current = requestAnimationFrame(tick);
  }

  return (
    <section className="editor-stack" aria-label="Strategy graph">
      <div className="editor-toolbar">
        <button className="control secondary" disabled={measuring} onClick={() => onReload(createGraph(3))}>3 nodes</button>
        <button className="control secondary" disabled={measuring} onClick={() => onReload(createGraph(400))}>400 nodes</button>
        <button className="control secondary" disabled={measuring} onClick={() => void flow.fitView(PADDING)}>Fit graph</button>
        <button className="control secondary" disabled={measuring} onClick={save}>Save graph</button>
        <button className="control secondary" disabled={measuring} onClick={() => {
          try {
            restore(localStorage.getItem(GRAPH_KEY), "Saved graph restored.");
          } catch {
            setError("The saved graph could not be read.");
          }
        }}>Restore graph</button>
        <button className="control secondary" disabled={measuring} onClick={() => setJson(json === null ? serializeGraph(currentGraph()) : null)}>Graph JSON</button>
        <button className="control secondary" disabled={measuring || !initialized} onClick={measurePan}>Measure pan</button>
      </div>
      <p className="editor-status" role="status">
        {nodes.length} nodes · {edges.length} {edges.length === 1 ? "edge" : "edges"}
        {readyMs !== undefined && ` · Layout ready ${readyMs} ms`}
        {measuring ? " · Measuring pan…" : pan && ` · ${pan}`}
        {feedback && ` · ${feedback}`}
      </p>
      {error && <p className="error" role="alert">{error}</p>}
      {json !== null && (
        <div className="editor-json">
          <textarea aria-label="Versioned graph JSON" value={json} onChange={(event) => setJson(event.target.value)} />
          <button className="control" disabled={measuring} onClick={() => restore(json, "Graph JSON applied.")}>Apply JSON</button>
        </div>
      )}
      <div className="flow-surface">
        <ReactFlow<StrategyNode>
          nodes={nodes}
          edges={edges}
          nodeTypes={NODE_TYPES}
          defaultViewport={initial.viewport}
          minZoom={MIN_ZOOM}
          maxZoom={MAX_ZOOM}
          onNodesChange={onNodesChange}
          onEdgesChange={onEdgesChange}
          onNodeClick={(_, node) => void selectObject(node.data.objectId)}
          onConnect={({ source, target }) => setEdges((links) => wire(links, source, target))}
        >
          <Background gap={20} size={1} />
          <Controls showInteractive={false} />
        </ReactFlow>
      </div>
    </section>
  );
}

export default function StrategyFlow() {
  const [view, setView] = useState(() => ({ key: 0, graph: createGraph(3), message: "", startedAt: performance.now() }));
  return (
    <ReactFlowProvider key={view.key}>
      <Flow initial={view.graph} startedAt={view.startedAt} message={view.message} onReload={(graph, message = "") =>
        setView({ key: view.key + 1, graph, message, startedAt: performance.now() })
      } />
    </ReactFlowProvider>
  );
}
