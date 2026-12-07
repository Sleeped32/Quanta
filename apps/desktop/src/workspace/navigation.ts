export const NAVIGATION_KEY = "quanta.workspace.navigation";

export const documents = {
  "market-explorer": { title: "Market Explorer", empty: "No historical dataset is open." },
  "strategy-studio": { title: "Strategy Studio", empty: "No strategy is open." },
  results: { title: "Results", empty: "No simulation results are open." },
  "historical-replay": { title: "Historical Replay", empty: "No historical replay is open." },
  "research-command-centre": { title: "Research Command Centre", empty: "No experiment jobs are open." },
} as const;

export type DocumentId = keyof typeof documents;

export const workspaces = {
  research: { title: "Research", documents: ["market-explorer", "strategy-studio", "historical-replay"] },
  review: { title: "Review", documents: ["results", "research-command-centre"] },
} as const satisfies Record<string, { title: string; documents: readonly DocumentId[] }>;

export const panels = {
  explorer: "workspace-explorer",
  document: "workspace-document",
  inspector: "workspace-inspector",
} as const;

export type WorkspaceId = keyof typeof workspaces;

type DocumentNavigation = { open: DocumentId[]; active: DocumentId | null };
export type Navigation = {
  version: 1;
  workspace: WorkspaceId;
  workspaces: Record<WorkspaceId, DocumentNavigation>;
};

export type NavigationAction = { type: "switch"; workspace: WorkspaceId }
  | { type: "open" | "close"; id: DocumentId };

export function initialNavigation(): Navigation {
  return {
    version: 1,
    workspace: "research",
    workspaces: {
      research: { open: ["market-explorer"], active: "market-explorer" },
      review: { open: ["results"], active: "results" },
    },
  };
}

function ownsDocument(workspace: WorkspaceId, id: unknown): id is DocumentId {
  return workspaces[workspace].documents.some((known) => known === id);
}

export function isWorkspaceId(value: unknown): value is WorkspaceId {
  return typeof value === "string" && Object.prototype.hasOwnProperty.call(workspaces, value);
}

export function navigate(state: Navigation, action: NavigationAction): Navigation {
  if (action.type === "switch") {
    return state.workspace === action.workspace ? state : { ...state, workspace: action.workspace };
  }
  const { workspace } = state;
  const { id } = action;
  const current = state.workspaces[workspace];
  if (!ownsDocument(workspace, id)) return state;

  const index = current.open.indexOf(id);
  let selection: DocumentNavigation;
  if (action.type === "open") {
    if (current.active === id) return state;
    selection = { open: index === -1 ? [...current.open, id] : current.open, active: id };
  } else {
    if (index === -1) return state;
    const open = current.open.filter((document) => document !== id);
    const active = current.active === id ? (open[index] ?? open[index - 1] ?? null) : current.active;
    selection = { open, active };
  }
  return { ...state, workspaces: { ...state.workspaces, [workspace]: selection } };
}

function record(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

function parseSelection(value: unknown, workspace: WorkspaceId): DocumentNavigation | null {
  if (!record(value)) return null;
  const { open, active } = value;
  if (!Array.isArray(open) || open.length > workspaces[workspace].documents.length ||
    !open.every((id): id is DocumentId => ownsDocument(workspace, id)) ||
    new Set(open).size !== open.length) return null;
  if (open.length === 0) return active === null ? { open, active } : null;
  return ownsDocument(workspace, active) && open.includes(active) ? { open, active } : null;
}

export function parseNavigation(raw: string): Navigation | null {
  if (raw.length > 4096) return null;
  let value: unknown;
  try {
    value = JSON.parse(raw);
  } catch {
    return null;
  }
  if (!record(value) || value.version !== 1 || !isWorkspaceId(value.workspace) ||
    !record(value.workspaces)) return null;
  const research = parseSelection(value.workspaces.research, "research");
  const review = parseSelection(value.workspaces.review, "review");
  if (!research || !review) return null;
  return { version: 1, workspace: value.workspace, workspaces: { research, review } };
}

export function readNavigation(): Navigation {
  try {
    const raw = localStorage.getItem(NAVIGATION_KEY);
    if (raw !== null) return parseNavigation(raw) ?? initialNavigation();
  } catch {
    // Navigation is still usable for the session when local storage is unavailable.
  }
  return initialNavigation();
}
