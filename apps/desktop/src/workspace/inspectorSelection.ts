import type { DocumentId, Navigation } from "./navigation";

export type Inspection = {
  kind: "Dataset" | "Strategy component" | "Backtest result" | "Signal decision" | "Closed trade";
  id: string;
  title: string;
  description?: string;
  fields: { label: string; value: string; code?: boolean }[];
};

export type Inspections = Partial<Record<DocumentId, Inspection>>;

export function setInspection(inspections: Inspections, source: DocumentId, selection?: Inspection): Inspections {
  if (inspections[source] === selection) return inspections;
  const next = { ...inspections };
  if (selection) next[source] = selection;
  else delete next[source];
  return next;
}

export function activeInspection(navigation: Navigation, inspections: Inspections): Inspection | undefined {
  const { active, open } = navigation.workspaces[navigation.workspace];
  return active && open.includes(active) ? inspections[active] : undefined;
}
