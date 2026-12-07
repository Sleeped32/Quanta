import { invoke } from "@tauri-apps/api/core";
import { listen, type UnlistenFn } from "@tauri-apps/api/event";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
} from "react";

export const RESEARCH_OBJECTS = [
  {
    id: "BTC/USDT",
    market: "Synthetic spot fixture A",
    timeframe: "1h",
  },
  {
    id: "ETH/USDT",
    market: "Synthetic spot fixture B",
    timeframe: "1h",
  },
] as const;

export type ResearchObjectId = (typeof RESEARCH_OBJECTS)[number]["id"];

export interface SelectionSnapshot {
  version: 1;
  revision: number;
  selectedObjectId: ResearchObjectId;
  inspectorDetached: boolean;
}

export interface SelectionController {
  snapshot: SelectionSnapshot;
  error: string | null;
  selectObject: (objectId: ResearchObjectId) => Promise<void>;
  detach: () => Promise<void>;
  returnToWorkspace: () => Promise<void>;
}

const DEFAULT_SNAPSHOT: SelectionSnapshot = {
  version: 1,
  revision: 0,
  selectedObjectId: "BTC/USDT",
  inspectorDetached: false,
};
const SNAPSHOT_EVENT = "quanta://snapshot-changed";

export const SelectionContext = createContext<SelectionController | null>(null);

export function isSelectionSnapshot(value: unknown): value is SelectionSnapshot {
  if (typeof value !== "object" || value === null) {
    return false;
  }
  const candidate = value as Record<string, unknown>;
  return (
    candidate.version === 1 &&
    typeof candidate.revision === "number" &&
    Number.isInteger(candidate.revision) &&
    candidate.revision >= 0 &&
    (candidate.selectedObjectId === "BTC/USDT" ||
      candidate.selectedObjectId === "ETH/USDT") &&
    typeof candidate.inspectorDetached === "boolean"
  );
}

export function shouldApplySnapshot(
  value: unknown,
  currentRevision: number,
): value is SelectionSnapshot {
  return isSelectionSnapshot(value) && value.revision >= currentRevision;
}

function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}

export function useSelectionController(): SelectionController {
  const [snapshot, setSnapshot] = useState(DEFAULT_SNAPSHOT);
  const [error, setError] = useState<string | null>(null);
  const revision = useRef(0);
  const mounted = useRef(true);

  const applySnapshot = useCallback((candidate: unknown) => {
    if (!isSelectionSnapshot(candidate)) {
      setError("Rust returned an invalid selection snapshot.");
      return;
    }
    if (!shouldApplySnapshot(candidate, revision.current)) {
      return;
    }
    revision.current = candidate.revision;
    setSnapshot({ ...candidate });
    setError(null);
  }, []);

  useEffect(() => {
    let active = true;
    let unlisten: UnlistenFn | undefined;
    mounted.current = true;

    const bootstrap = async () => {
      try {
        const listener = await listen<SelectionSnapshot>(
          SNAPSHOT_EVENT,
          (event) => {
            if (active) {
              applySnapshot(event.payload);
            }
          },
        );
        if (!active) {
          void listener();
          return;
        }
        unlisten = listener;

        const initial = await invoke<SelectionSnapshot>(
          "read_selection_snapshot",
        );
        if (active) {
          applySnapshot(initial);
        }
      } catch (cause) {
        if (active) {
          setError(errorMessage(cause));
        }
      }
    };

    void bootstrap();
    return () => {
      active = false;
      mounted.current = false;
      if (unlisten) {
        void unlisten();
      }
    };
  }, [applySnapshot]);

  const runSnapshotCommand = useCallback(
    async (
      command: "update_selection" | "detach_inspector",
      args?: Record<string, unknown>,
    ) => {
      try {
        const next = await invoke<SelectionSnapshot>(command, args);
        if (mounted.current) {
          applySnapshot(next);
        }
      } catch (cause) {
        if (mounted.current) {
          setError(errorMessage(cause));
        }
      }
    },
    [applySnapshot],
  );

  const selectObject = useCallback(
    async (objectId: ResearchObjectId) => {
      await runSnapshotCommand("update_selection", { objectId });
    },
    [runSnapshotCommand],
  );

  const detach = useCallback(async () => {
    await runSnapshotCommand("detach_inspector");
  }, [runSnapshotCommand]);

  const returnToWorkspace = useCallback(async () => {
    try {
      await invoke<void>("return_inspector");
    } catch (cause) {
      if (mounted.current) {
        setError(errorMessage(cause));
      }
    }
  }, []);

  return { snapshot, error, selectObject, detach, returnToWorkspace };
}

export function useSelection(): SelectionController {
  const controller = useContext(SelectionContext);
  if (!controller) {
    throw new Error("Selection controller is missing.");
  }
  return controller;
}
