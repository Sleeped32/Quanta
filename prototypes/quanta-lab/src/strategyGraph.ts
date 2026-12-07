import type { Edge, Node, Viewport } from "@xyflow/react";
import type { ResearchObjectId } from "./inspector";

type StrategyData = { label: string; objectId: ResearchObjectId };
export type StrategyNode = Node<StrategyData, "strategy">;

export interface StrategyGraph {
  version: 1;
  nodes: StrategyNode[];
  edges: Edge[];
  viewport: Viewport;
}

export const MIN_ZOOM = 0.08;
export const MAX_ZOOM = 2;
const MAX_NODES = 600;
const MAX_EDGES = 2400;

function edge(source: string, target: string): Edge {
  return { id: `${source}:${target}`, source, target };
}

export function wire(edges: Edge[], source: string, target: string): Edge[] {
  if (
    source === target ||
    edges.length >= MAX_EDGES ||
    edges.some((link) => link.source === source && link.target === target)
  ) {
    return edges;
  }
  return [...edges, edge(source, target)];
}

export function createGraph(count: 3 | 400): StrategyGraph {
  const labels = ["Read BTC candles", "Calculate ETH signal", "Record BTC decision"];
  const nodes = Array.from<unknown, StrategyNode>({ length: count }, (_, index) => ({
    id: `step-${index + 1}`,
    type: "strategy",
    data: {
      label: count === 3 ? labels[index] : `Strategy step ${index + 1}`,
      objectId: index % 2 === 0 ? "BTC/USDT" : "ETH/USDT",
    },
    position: { x: 40 + (index % 20) * 208, y: 80 + Math.floor(index / 20) * 108 },
  }));
  return {
    version: 1,
    nodes,
    edges: nodes.slice(1, count === 3 ? 2 : count).map((node, index) =>
      edge(nodes[index].id, node.id),
    ),
    viewport: { x: 0, y: 0, zoom: 1 },
  };
}

export function serializeGraph(graph: StrategyGraph): string {
  const { version, nodes, edges, viewport } = graph;
  return JSON.stringify({
    version,
    nodes: nodes.map(({ id, type, data, position }) => ({ id, type, data, position })),
    edges: edges.map(({ id, source, target }) => ({ id, source, target })),
    viewport,
  });
}

function record(value: unknown): Record<string, unknown> {
  if (!value || typeof value !== "object" || Array.isArray(value)) {
    throw new Error("Graph contains an invalid object.");
  }
  return value as Record<string, unknown>;
}

function coordinate(value: unknown): number {
  if (typeof value !== "number" || !Number.isFinite(value) || Math.abs(value) > 1e6) {
    throw new Error("Graph contains an invalid coordinate.");
  }
  return value;
}

export function parseGraph(raw: string): StrategyGraph {
  if (raw.length > 1_000_000) throw new Error("Graph exceeds the import limit.");
  const graph = record(JSON.parse(raw));
  if (graph.version !== 1 || !Array.isArray(graph.nodes) || !Array.isArray(graph.edges)) {
    throw new Error("Graph must contain version 1 nodes and edges.");
  }
  if (graph.nodes.length > MAX_NODES || graph.edges.length > MAX_EDGES) {
    throw new Error("Graph exceeds the node or edge limit.");
  }

  const nodeIds = new Set<string>();
  const nodes = graph.nodes.map((value): StrategyNode => {
    const { id, type, data, position } = record(value);
    const { label, objectId } = record(data);
    const { x, y } = record(position);
    if (
      typeof id !== "string" || !/^[a-zA-Z0-9_-]{1,48}$/.test(id) ||
      nodeIds.has(id) || type !== "strategy" || typeof label !== "string" ||
      label.length > 100 || (objectId !== "BTC/USDT" && objectId !== "ETH/USDT")
    ) {
      throw new Error("Graph contains an invalid or repeated node.");
    }
    nodeIds.add(id);
    return { id, type, data: { label, objectId }, position: { x: coordinate(x), y: coordinate(y) } };
  });

  const edgeIds = new Set<string>();
  const edges = graph.edges.map((value) => {
    const { id, source, target } = record(value);
    if (
      typeof source !== "string" || typeof target !== "string" ||
      !nodeIds.has(source) || !nodeIds.has(target) || source === target ||
      id !== `${source}:${target}` || edgeIds.has(id)
    ) {
      throw new Error("Graph contains an invalid or repeated edge.");
    }
    edgeIds.add(id);
    return edge(source, target);
  });

  const { x, y, zoom } = record(graph.viewport);
  if (typeof zoom !== "number" || !Number.isFinite(zoom) || zoom < MIN_ZOOM || zoom > MAX_ZOOM) {
    throw new Error("Graph contains an invalid zoom.");
  }
  return { version: 1, nodes, edges, viewport: { x: coordinate(x), y: coordinate(y), zoom } };
}
