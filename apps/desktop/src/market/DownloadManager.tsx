import { invoke, isTauri } from "@tauri-apps/api/core";
import { useEffect, useRef, useState } from "react";
import { Button } from "@quanta/desktop/ui";

type Status = { state: "idle" | "running" | "cancelling" | "cancelled" | "failed" }
  | { state: "complete"; id: string };

export function DownloadManager({ parent, refresh }: {parent?: string; refresh: () => void}) {
  const [first, setFirst] = useState("2024-01-01");
  const [last, setLast] = useState("2024-01-01");
  const [status, setStatus] = useState<Status>({state: "idle"});
  const [error, setError] = useState("");
  const seen = useRef("");
  useEffect(() => {
    if (!isTauri()) return;
    let active = true;
    async function poll() {
      try {
        const next = await invoke<Status>("download_status");
        if (!active) return;
        setStatus(next);
        if (next.state === "complete" && seen.current !== next.id) {
          seen.current = next.id; refresh();
        }
      } catch { if (active) setError("Download manager unavailable."); }
    }
    void poll();
    const timer = window.setInterval(() => void poll(), 700);
    return () => { active = false; window.clearInterval(timer); };
  }, [refresh]);
  const busy = status.state === "running" || status.state === "cancelling";
  async function start(id: string) {
    setError("");
    try {
      await invoke("start_download", {first, last, parent: id});
      setStatus({state: "running"});
    } catch { setError("Could not start the download. Check the research interpreter and active job."); }
  }
  return <details><summary>Download BTC/USDT · 1 minute</summary>
    <label>From (UTC) <input type="date" value={first} onChange={e => setFirst(e.target.value)}/></label>
    <label>Through (UTC) <input type="date" value={last} onChange={e => setLast(e.target.value)}/></label>
    <Button disabled={busy || !first || !last || first > last} onClick={() => void start("")}>Download</Button>
    {parent && <Button disabled={busy || !last} onClick={() => void start(parent)}>Extend open version</Button>}
    {busy && <Button disabled={status.state === "cancelling"} onClick={() => {
      void invoke("cancel_download").catch(() => setError("Cancellation request failed."));
    }}>Cancel download</Button>}
    <p role="status">{error || ({idle:"", running:"Downloading…", cancelling:"Cancelling…",
      complete:"Published to dataset library.", cancelled:"Download cancelled.",
      failed:"Download failed. Check the dates, network and research interpreter."})[status.state]}</p>
  </details>;
}
