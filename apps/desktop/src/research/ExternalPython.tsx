import { invoke } from "@tauri-apps/api/core";
import { useEffect, useRef, useState } from "react";
import { Button } from "@quanta/desktop/ui";

type Update = { open: boolean; source: string | null; error: string | null };

export function ExternalPython({ source, edit }: { source: string; edit: (text: string) => void }) {
  const [opening, setOpening] = useState(false);
  const [id, setId] = useState<string>();
  const [pending, setPending] = useState<string>();
  const [status, setStatus] = useState("");
  const session = useRef<string | undefined>(undefined);
  const baseline = useRef("");
  const latest = useRef(source);
  const mounted = useRef(false);

  useEffect(() => { latest.current = source; }, [source]);
  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
      if (session.current) {
        void invoke("stop_external_python", { id: session.current }).catch(() => {});
        session.current = undefined;
      }
    };
  }, []);

  useEffect(() => {
    if (!id) return;
    let active = true;
    let timer: ReturnType<typeof setTimeout>;
    async function poll() {
      try {
        const update = await invoke<Update>("update_external_python", { id });
        if (!active) return;
        if (update.source !== null) {
          const text = update.source.replace(/\r\n/g, "\n");
          const current = latest.current;
          if (text === baseline.current || text === current) {
            setPending(undefined);
            if (text === current) baseline.current = text;
          } else if (current === baseline.current) {
            baseline.current = latest.current = text;
            edit(text);
            setPending(undefined);
            setStatus("External save loaded.");
          } else {
            setPending(text);
            setStatus("Studio and the external editor both changed.");
          }
        }
        if (update.error) setStatus(update.error);
        if (update.open) {
          timer = setTimeout(() => void poll(), 350);
        } else {
          session.current = undefined;
          setId(undefined);
          if (!update.error) setStatus(update.source === null ? "External editor closed." : "External editor closed after saving.");
        }
      } catch {
        if (active) {
          setStatus("Could not read the external editor session.");
          void invoke("stop_external_python", { id }).catch(() => {});
          session.current = undefined;
          setId(undefined);
        }
      }
    }
    void poll();
    return () => { active = false; clearTimeout(timer); };
  }, [id, edit]);

  async function open() {
    setOpening(true);
    baseline.current = source;
    try {
      const nextId = await invoke<string>("start_external_python", { source });
      if (!mounted.current) {
        await invoke("stop_external_python", { id: nextId });
        return;
      }
      session.current = nextId;
      setId(nextId);
      setStatus("External editor open.");
    } catch (error) {
      if (mounted.current) setStatus(typeof error === "string" ? error : "Could not open the external editor.");
    } finally {
      if (mounted.current) setOpening(false);
    }
  }

  function resolve(useExternal: boolean) {
    if (pending === undefined) return;
    baseline.current = pending;
    if (useExternal) {
      latest.current = pending;
      edit(pending);
    }
    setPending(undefined);
    setStatus(useExternal ? "External version loaded." : "Studio version kept.");
  }

  return <>
    <Button disabled={opening || !!id || pending !== undefined} onClick={() => void open()}>Edit in Neovim</Button>
    {pending !== undefined && <>
      <Button onClick={() => resolve(true)}>Use external version</Button>
      <Button onClick={() => resolve(false)}>Keep Studio version</Button>
    </>}
    {status && <span className="python-source__external-status" role="status">{status}</span>}
  </>;
}
