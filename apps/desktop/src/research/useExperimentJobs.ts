import { invoke, isTauri } from "@tauri-apps/api/core";
import { useEffect, useState } from "react";
import type { ExperimentJob } from "./ExperimentQueueDetails";

export function useExperimentJobs(enabled: boolean) {
  const [jobs, setJobs] = useState<ExperimentJob[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!enabled || !isTauri()) return;
    let active = true;
    let inFlight = false;

    async function poll() {
      if (inFlight) return;
      inFlight = true;
      try {
        const latest = await invoke<ExperimentJob[]>("experiment_status");
        if (active) {
          setJobs(latest);
          setError("");
        }
      } catch {
        if (active) setError("Experiment queue unavailable.");
      } finally {
        inFlight = false;
      }
    }

    void poll();
    const timer = window.setInterval(() => void poll(), 750);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [enabled]);

  return { jobs, error };
}
