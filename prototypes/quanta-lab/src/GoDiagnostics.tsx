import { Channel, invoke } from "@tauri-apps/api/core";
import { useEffect, useState, type FormEvent } from "react";
import "./goDiagnostics.css";

type Delivery = "streaming" | "complete" | "failed" | "cancelled" | "interrupted";
interface Model {
  id: string;
  effort: string[];
  structured: boolean;
}
interface Options {
  model: string;
  effort: string | null;
  demo: boolean;
  structured: boolean;
}
interface Turn {
  id: number;
  prompt: string;
  options: Options;
  answer: string;
  delivery: Delivery;
  reasoning_seen: boolean;
  error: string | null;
}
interface Snapshot {
  mock: boolean;
  configured: boolean;
  turns: Turn[];
  demo: string;
  storage_error: string | null;
}
type ChatRequest = { kind: "send"; prompt: string; options: Options } | { kind: "retry" };

export default function GoDiagnostics() {
  const [snapshot, setSnapshot] = useState<Snapshot | null>(null);
  const [turns, setTurns] = useState<Turn[]>([]);
  const [models, setModels] = useState<Model[]>([]);
  const [modelId, setModelId] = useState("");
  const [effort, setEffort] = useState("");
  const [includeDemo, setIncludeDemo] = useState(false);
  const [structured, setStructured] = useState(false);
  const [prompt, setPrompt] = useState("");
  const [discovering, setDiscovering] = useState(false);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");

  const latest = turns[turns.length - 1];
  const streaming = latest?.delivery === "streaming";
  const busy = sending || streaming;
  const model = models.find((entry) => entry.id === modelId);

  useEffect(() => {
    let cancelled = false;
    void invoke<Snapshot>("go_snapshot").then((state) => {
      if (cancelled) return;
      setSnapshot(state);
      setTurns(state.turns);
    }).catch((cause) => { if (!cancelled) setError(String(cause)); });
    return () => { cancelled = true; };
  }, []);

  useEffect(() => {
    if (!streaming || sending) return;
    const timer = window.setInterval(() => {
      void invoke<Snapshot>("go_snapshot").then((state) => setTurns(state.turns))
        .catch((cause) => setError(String(cause)));
    }, 500);
    return () => window.clearInterval(timer);
  }, [streaming, sending]);

  async function discover() {
    setDiscovering(true);
    setError("");
    try {
      const choices = await invoke<Model[]>("go_discover");
      setModels(choices);
      setModelId((old) => choices.some((item) => item.id === old) ? old : choices[0]?.id ?? "");
      setEffort("");
      setStructured(false);
      setSnapshot(await invoke<Snapshot>("go_snapshot"));
    } catch (cause) {
      setError(String(cause));
    } finally {
      setDiscovering(false);
    }
  }

  function update(turn: Turn) {
    setTurns((previous) => [...previous.filter((item) => item.id < turn.id), turn]);
  }

  async function send(request: ChatRequest) {
    setError("");
    setSending(true);
    const channel = new Channel<Turn>();
    channel.onmessage = update;
    try {
      const turn = await invoke<Turn>("go_chat", { request, progress: channel });
      update(turn);
      if (request.kind === "send") setPrompt("");
    } catch (cause) {
      setError(String(cause));
      try {
        const state = await invoke<Snapshot>("go_snapshot");
        setSnapshot(state);
        setTurns(state.turns);
      } catch {
        // Keep the visible request error if local state is also unavailable.
      }
    } finally {
      setSending(false);
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!snapshot?.configured || !model || busy || !prompt.trim()) return;
    void send({
      kind: "send", prompt,
      options: { model: model.id, effort: effort || null, demo: includeDemo, structured },
    });
  }

  return (
    <section className="validation-section go-conversation" aria-label="OpenCode Go conversation">
      <h3>OpenCode Go</h3>
      <p>{snapshot?.mock ? "Local mock · loopback only" : snapshot?.configured ? "Quanta key file available" : "Quanta key file required to send"}</p>
      <div className="button-row">
        <button type="button" className="control" disabled={busy || discovering} onClick={() => void discover()}>
          {discovering ? "Discovering…" : "Discover models"}
        </button>
        {models.length > 0 && <label>Model{" "}
          <select value={modelId} disabled={busy} onChange={(event) => {
            setModelId(event.target.value);
            setEffort("");
            setStructured(false);
          }}>
            {models.map((entry) => <option key={entry.id} value={entry.id}>{entry.id}</option>)}
          </select>
        </label>}
      </div>
      {snapshot?.storage_error && <p role="alert" className="error">{snapshot.storage_error}</p>}
      {error && <p role="alert" className="error">{error}</p>}
      {turns.length > 0 && <ol className="go-turns" aria-label="Local transcript">
        {turns.map((turn) => <li key={turn.id}>
          <p><strong>You</strong> · {turn.options.model}</p>
          <p className="go-text">{turn.prompt}</p>
          <p><strong>Go</strong> · {turn.delivery}{turn.reasoning_seen ? " · reasoning received" : ""}</p>
          {turn.answer && <p className="go-text">{turn.answer}</p>}
          {turn.error && <p className="error">{turn.error}</p>}
        </li>)}
      </ol>}
      <form onSubmit={submit}>
        {model && model.effort.length > 0 && <label>Reasoning{" "}
          <select value={effort} disabled={busy} onChange={(event) => setEffort(event.target.value)}>
            <option value="">Provider default</option>
            {model.effort.map((value) => <option key={value} value={value}>{value}</option>)}
          </select>
        </label>}
        <label className="go-option"><input type="checkbox" checked={includeDemo} disabled={busy} onChange={(event) => {
          setIncludeDemo(event.target.checked);
          if (!event.target.checked) setStructured(false);
        }} /> Include synthetic catalog summary</label>
        {includeDemo && snapshot && <p>{snapshot.demo}</p>}
        {includeDemo && model?.structured && <label className="go-option">
          <input type="checkbox" checked={structured} disabled={busy} onChange={(event) => setStructured(event.target.checked)} />
          {" "}Request a structured summary
        </label>}
        <label htmlFor="go-prompt">Message</label>
        <textarea id="go-prompt" rows={2} value={prompt} maxLength={2048} disabled={busy}
          onChange={(event) => setPrompt(event.target.value)} />
        <p>Send shares this message, completed turns in this conversation, and the synthetic summary if selected.</p>
        <div className="button-row">
          <button type="submit" className="control" disabled={!snapshot?.configured || !model || busy || !!snapshot.storage_error || !prompt.trim()}>Send</button>
          {streaming && latest && <button type="button" className="control secondary"
            onClick={() => void invoke("go_cancel", { id: latest.id }).catch((cause) => setError(String(cause)))}>Stop</button>}
          {latest && latest.delivery !== "complete" && !busy && <button type="button" className="control secondary"
            disabled={!snapshot?.configured || !models.some((entry) => entry.id === latest.options.model)}
            onClick={() => void send({ kind: "retry" })}>Retry same turn</button>}
        </div>
      </form>
    </section>
  );
}
