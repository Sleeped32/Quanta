import type { DockviewApi, SerializedDockview } from "dockview-react";

export const LAYOUT_STORAGE_KEY = "quanta-lab.workspace-layout";
export const LAYOUT_VERSION = 1;
export const PANEL_IDS = [
  "explorer",
  "preview",
  "inspector",
  "diagnostics",
] as const;

export type PanelId = (typeof PANEL_IDS)[number];

export const PANEL_TITLES: Record<PanelId, string> = {
  explorer: "Explorer",
  preview: "Preview",
  inspector: "Inspector",
  diagnostics: "Diagnostics",
};

interface LayoutEnvelope {
  version: number;
  layout: SerializedDockview;
}

export interface LayoutRestoreResult {
  recovered: boolean;
  message: string;
}

type LayoutDock = Pick<DockviewApi, "clear" | "fromJSON" | "toJSON">;
type UnknownRecord = Record<string, unknown>;

function record(value: unknown, name: string): UnknownRecord {
  if (typeof value !== "object" || value === null || Array.isArray(value)) {
    throw new Error(`Malformed layout: ${name} must be an object.`);
  }
  return value as UnknownRecord;
}

function finiteSize(value: unknown, name: string): void {
  if (typeof value !== "number" || !Number.isFinite(value) || value < 0) {
    throw new Error(`Malformed layout: ${name} must be a non-negative number.`);
  }
}

function isPanelId(value: string): value is PanelId {
  return (PANEL_IDS as readonly string[]).includes(value);
}

function validateLayout(value: unknown): SerializedDockview {
  const layout = record(value, "layout");
  for (const field of ["floatingGroups", "popoutGroups"]) {
    const groups = layout[field];
    if (
      groups !== undefined &&
      (!Array.isArray(groups) || groups.length !== 0)
    ) {
      throw new Error("Unsupported floating or popout layout state.");
    }
  }
  if (
    layout.edgeGroups !== undefined &&
    Object.keys(record(layout.edgeGroups, "edge groups")).length !== 0
  ) {
    throw new Error("Unsupported edge layout state.");
  }

  const panelStates = record(layout.panels, "panels");
  for (const id of PANEL_IDS) {
    if (!Object.prototype.hasOwnProperty.call(panelStates, id)) {
      throw new Error(`Layout has missing panel ${id}.`);
    }
  }
  for (const key of Object.keys(panelStates)) {
    if (!isPanelId(key)) {
      throw new Error(`Layout has unknown panel ${key}.`);
    }
  }
  for (const id of PANEL_IDS) {
    const panel = record(panelStates[id], `panel ${id}`);
    if (panel.id !== id || panel.contentComponent !== id) {
      throw new Error(`Layout has an invalid identity for panel ${id}.`);
    }
  }

  const grid = record(layout.grid, "grid");
  finiteSize(grid.width, "grid width");
  finiteSize(grid.height, "grid height");
  if (grid.orientation !== "HORIZONTAL" && grid.orientation !== "VERTICAL") {
    throw new Error("Malformed layout: unsupported grid orientation.");
  }

  const groups = new Set<string>();
  const placedPanels = new Set<string>();

  function visit(nodeValue: unknown, depth: number): void {
    if (depth > 32) {
      throw new Error("Malformed layout: grid nesting is too deep.");
    }
    const node = record(nodeValue, "grid node");
    if (node.size !== undefined) {
      finiteSize(node.size, "grid node size");
    }
    if (node.visible !== undefined && typeof node.visible !== "boolean") {
      throw new Error("Malformed layout: node visibility must be boolean.");
    }

    if (node.type === "branch") {
      if (!Array.isArray(node.data) || node.data.length === 0) {
        throw new Error("Malformed layout: branch children are missing.");
      }
      for (const child of node.data) {
        visit(child, depth + 1);
      }
      return;
    }
    if (node.type !== "leaf") {
      throw new Error("Malformed layout: unknown grid node type.");
    }

    const group = record(node.data, "group");
    if (typeof group.id !== "string" || group.id.length === 0) {
      throw new Error("Malformed layout: group ID is missing.");
    }
    if (groups.has(group.id)) {
      throw new Error(`Layout has duplicate group ${group.id}.`);
    }
    groups.add(group.id);
    if (!Array.isArray(group.views) || group.views.length === 0) {
      throw new Error(`Layout group ${group.id} has no panels.`);
    }
    for (const view of group.views) {
      if (typeof view !== "string" || !isPanelId(view)) {
        throw new Error(`Layout has unknown panel ${String(view)}.`);
      }
      if (placedPanels.has(view)) {
        throw new Error(`Layout has duplicate panel ${view}.`);
      }
      placedPanels.add(view);
    }
    if (
      group.activeView !== undefined &&
      (typeof group.activeView !== "string" ||
        !group.views.includes(group.activeView))
    ) {
      throw new Error(`Layout group ${group.id} has an invalid active panel.`);
    }
    if (group.tabGroups !== undefined) {
      throw new Error("Layout tab-group metadata is not supported.");
    }
  }

  visit(grid.root, 0);
  for (const id of PANEL_IDS) {
    if (!placedPanels.has(id)) {
      throw new Error(`Layout has missing panel ${id} in the grid.`);
    }
  }
  if (
    layout.activeGroup !== undefined &&
    (typeof layout.activeGroup !== "string" ||
      !groups.has(layout.activeGroup))
  ) {
    throw new Error("Layout has an unknown active group.");
  }
  if (grid.maximizedNode !== undefined) {
    const maximized = record(grid.maximizedNode, "maximized node");
    if (
      !Array.isArray(maximized.location) ||
      !maximized.location.every(
        (part) => typeof part === "number" && Number.isInteger(part) && part >= 0,
      )
    ) {
      throw new Error("Malformed layout: invalid maximized group location.");
    }
  }

  return {
    grid,
    panels: panelStates,
    activeGroup: layout.activeGroup,
  } as unknown as SerializedDockview;
}

export function readStoredLayout(
  storage: Pick<Storage, "getItem">,
): string | null {
  try {
    return storage.getItem(LAYOUT_STORAGE_KEY);
  } catch {
    throw new Error("Local storage is unavailable for reading.");
  }
}

export function writeStoredLayout(
  storage: Pick<Storage, "setItem">,
  raw: string,
): void {
  try {
    storage.setItem(LAYOUT_STORAGE_KEY, raw);
  } catch {
    throw new Error("Local storage is unavailable for writing.");
  }
}

export function parseLayoutEnvelope(raw: string): SerializedDockview {
  let parsed: unknown;
  try {
    parsed = JSON.parse(raw);
  } catch {
    throw new Error("Malformed layout JSON.");
  }

  const envelope = record(parsed, "storage envelope");
  if (envelope.version !== LAYOUT_VERSION) {
    throw new Error(`Unsupported layout version ${String(envelope.version)}.`);
  }
  return validateLayout(envelope.layout);
}

export function serializeLayoutEnvelope(layout: SerializedDockview): string {
  const envelope: LayoutEnvelope = {
    version: LAYOUT_VERSION,
    layout: validateLayout(layout),
  };
  return JSON.stringify(envelope);
}

export function restoreDockviewLayout(
  api: LayoutDock,
  raw: string | null,
  reset: () => void,
): LayoutRestoreResult {
  const restoreDefaults = () => {
    api.clear();
    reset();
  };

  if (raw === null) {
    restoreDefaults();
    return { recovered: false, message: "Default layout ready." };
  }

  try {
    api.fromJSON(parseLayoutEnvelope(raw));
    validateLayout(api.toJSON());
    return { recovered: false, message: "Layout restored from local storage." };
  } catch (error) {
    restoreDefaults();
    const reason =
      error instanceof Error ? error.message : "Dockview rejected the layout.";
    return {
      recovered: true,
      message: `Recovered default layout: ${reason}`,
    };
  }
}
