import assert from "node:assert/strict";
import { test } from "node:test";
import { createGraph, parseGraph, serializeGraph, wire } from "../src/strategyGraph.ts";

test("round-trips positions, edges, stable fixture IDs and viewport for both layouts", () => {
  for (const count of [3, 400]) {
    const graph = createGraph(count);
    graph.nodes[0].position = { x: 155, y: 64 };
    graph.viewport = { x: -120, y: 180, zoom: 1.25 };
    assert.equal(graph.nodes.length, count);
    assert.equal(graph.edges.length, count === 3 ? 1 : 399);
    assert.deepEqual(parseGraph(serializeGraph(graph)), graph);
  }
});

test("rejects unsupported versions, non-finite positions, duplicate IDs and dangling edges", () => {
  const corruptions = [
    (graph) => { graph.version = 2; },
    (graph) => { graph.nodes[0].position.x = null; },
    (graph) => { graph.nodes[1].id = graph.nodes[0].id; },
    (graph) => { graph.nodes[0].data.objectId = "unknown"; },
    (graph) => { graph.edges[0].target = "missing"; },
    (graph) => { graph.edges.push({ ...graph.edges[0], id: "duplicate" }); },
    (graph) => { graph.viewport.zoom = 0; },
  ];
  for (const corrupt of corruptions) {
    const graph = createGraph(3);
    corrupt(graph);
    assert.throws(() => parseGraph(JSON.stringify(graph)), /Graph/);
  }
});

test("exports the strategy layout without transient React Flow fields", () => {
  const graph = createGraph(3);
  graph.nodes[0].selected = true;
  graph.nodes[0].measured = { width: 100, height: 40 };
  graph.edges[0].selected = true;
  assert.deepEqual(parseGraph(serializeGraph(graph)), createGraph(3));
});

test("wires a new edge once and refuses self-links", () => {
  const graph = createGraph(3);
  const edges = wire(graph.edges, "step-2", "step-3");
  assert.equal(edges.length, 2);
  assert.equal(wire(edges, "step-2", "step-3"), edges);
  assert.equal(wire(edges, "step-2", "step-2"), edges);
  assert.deepEqual(parseGraph(serializeGraph({ ...graph, edges })).edges, edges);
});
