import type { SerializedDockview } from "dockview-react";
import { panels, type WorkspaceId } from "./navigation.ts";

export const panelTitles = {
  [panels.explorer]: "Explorer",
  [panels.document]: "Documents",
  [panels.inspector]: "Inspector",
} as const;

export type PanelId = keyof typeof panelTitles;
type GridNode = SerializedDockview["grid"]["root"];
const panelIds = Object.values(panels);

export function layoutKey(workspace: WorkspaceId): string {
  return `quanta.workspace.layout.${workspace}`;
}

export function isPanelId(value: unknown): value is PanelId {
  return panelIds.some((id) => id === value);
}

function record(value: unknown): Record<string, unknown> {
  if (value === null || typeof value !== "object" || Array.isArray(value)) {
    throw new Error("Expected a layout object.");
  }
  return value as Record<string, unknown>;
}

function size(value: unknown): number {
  if (typeof value !== "number" || !Number.isFinite(value) || value < 0 || value > 32768) {
    throw new Error("Invalid layout size.");
  }
  return value;
}

function normalizeLayout(value: unknown): SerializedDockview {
  const layout = record(value);
  for (const collection of [layout.floatingGroups, layout.popoutGroups]) {
    if (collection !== undefined && (!Array.isArray(collection) || collection.length !== 0)) {
      throw new Error("External pane groups are unsupported.");
    }
  }
  if (layout.edgeGroups !== undefined && Object.keys(record(layout.edgeGroups)).length !== 0) {
    throw new Error("Edge pane groups are unsupported.");
  }

  const savedPanels = record(layout.panels);
  if (Object.keys(savedPanels).length !== panelIds.length) throw new Error("Incorrect pane count.");
  const trustedPanels = Object.fromEntries(panelIds.map((id) => {
    const panel = record(savedPanels[id]);
    if (panel.id !== id || panel.contentComponent !== id) throw new Error("Invalid pane identity.");
    return [id, { id, title: panelTitles[id], contentComponent: id, minimumWidth: 88, minimumHeight: 100 }];
  }));

  const grid = record(layout.grid);
  const { orientation } = grid;
  if ((orientation !== "HORIZONTAL" && orientation !== "VERTICAL") || grid.maximizedNode !== undefined) {
    throw new Error("Unsupported grid state.");
  }

  const groups = new Set<string>();
  const placed = new Set<PanelId>();
  let visited = 0;

  function visit(input: unknown, depth: number): GridNode {
    if (++visited > 16 || depth > 6) throw new Error("Layout is too complex.");
    const node = record(input);
    if (node.visible !== undefined && node.visible !== true) throw new Error("Invalid pane visibility.");
    const bounds = node.size === undefined ? {} : { size: size(node.size) };
    if (node.type === "branch") {
      if (!Array.isArray(node.data) || node.data.length < 1 || node.data.length > panelIds.length) {
        throw new Error("Invalid grid branch.");
      }
      return { type: "branch", ...bounds, data: node.data.map((child) => visit(child, depth + 1)) };
    }
    if (node.type !== "leaf") throw new Error("Invalid grid node.");

    const { id, views, activeView } = record(node.data);
    if (typeof id !== "string" || !/^[a-zA-Z0-9_-]{1,64}$/.test(id) ||
      Object.prototype.hasOwnProperty.call(Object.prototype, id) || groups.has(id)) {
      throw new Error("Invalid pane group.");
    }
    if (!Array.isArray(views) || views.length < 1 || views.length > panelIds.length) {
      throw new Error("Invalid pane group contents.");
    }
    groups.add(id);
    const tabOrder = views.map((view) => {
      if (!isPanelId(view) || placed.has(view)) throw new Error("Invalid or duplicate pane.");
      placed.add(view);
      return view;
    });
    const selected = isPanelId(activeView) && tabOrder.includes(activeView) ? activeView : undefined;
    if (activeView !== undefined && selected === undefined) {
      throw new Error("Invalid active pane.");
    }
    return { type: "leaf", ...bounds, data: { id, views: tabOrder, activeView: selected } };
  }

  const root = visit(grid.root, 0);
  if (root.type !== "branch" || placed.size !== panelIds.length) throw new Error("Layout has missing panes.");
  const { activeGroup } = layout;
  if (activeGroup !== undefined && (typeof activeGroup !== "string" || !groups.has(activeGroup))) {
    throw new Error("Invalid active group.");
  }

  return {
    grid: { width: size(grid.width), height: size(grid.height), orientation: orientation as SerializedDockview["grid"]["orientation"], root },
    panels: trustedPanels,
    activeGroup,
  };
}

export function parseLayout(raw: string): SerializedDockview {
  if (raw.length > 16384) throw new Error("Layout snapshot is too large.");
  const snapshot = record(JSON.parse(raw));
  if (snapshot.version !== 1) throw new Error("Unsupported layout version.");
  return normalizeLayout(snapshot.layout);
}

export function serializeLayout(layout: SerializedDockview): string {
  return JSON.stringify({ version: 1, layout: normalizeLayout(layout) });
}
