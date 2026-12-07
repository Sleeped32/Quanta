import { useEffect } from "react";
import type { Inspection } from "./inspectorSelection";

export type ReportInspection = (selection?: Inspection) => void;

export function useInspection(report: ReportInspection | undefined, selection: Inspection | undefined) {
  useEffect(() => { report?.(selection); }, [report, selection]);
  useEffect(() => () => report?.(), [report]);
}
