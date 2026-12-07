import { Channel, invoke, isTauri } from "@tauri-apps/api/core";
import { useEffect, useState, type FormEvent } from "react";
import { Button, CheckboxField, Panel, StatusMessage } from "@quanta/desktop/ui";

type Config = { configured: boolean; mock: boolean; model: string; modelName: string; fixture: string };
type Delivery = "streaming" | "complete" | "failed" | "cancelled" | "interrupted";
type Turn = {
  id: number;
  prompt: string;
  answer: string;
  delivery: Delivery;
  includedFixture: boolean;
  error: string | null;
};
type Update = { kind: "started"; turn: Turn } | { kind: "text"; id: number; text: string };

const labels: Record<Delivery, string> = {
  streaming: "Streaming", complete: "Complete", failed: "Failed",
  cancelled: "Stopped", interrupted: "Interrupted",
};

export function MentorPanel() {
  const native = isTauri();
  const [config, setConfig] = useState<Config>();
  const [available, setAvailable] = useState(false);
  const [turns, setTurns] = useState<Turn[]>([]);
  const [prompt, setPrompt] = useState("");
  const [fixture, setFixture] = useState(false);
  const [querying, setQuerying] = useState(false);
  const [active, setActive] = useState(false);
  const [canStop, setCanStop] = useState(false);
  const [message, setMessage] = useState("");
  const [historyUnavailable, setHistoryUnavailable] = useState(false);

  useEffect(() => {
    if (!native) return;
    let disposed = false;
    void invoke<Config>("go_config").then(
      (settings) => { if (!disposed) setConfig(settings); },
      () => { if (!disposed) setMessage("OpenCode Go settings are unavailable. Relaunch Quanta to try again."); },
    );
    void invoke<Turn[]>("mentor_snapshot").then(
      (entries) => { if (!disposed) setTurns(entries); },
      () => { if (!disposed) setHistoryUnavailable(true); },
    );
    return () => { disposed = true; };
  }, [native]);

  async function discover() {
    setQuerying(true);
    setMessage("");
    try {
      const [settings, models] = await Promise.all([
        invoke<Config>("go_config"),
        invoke<{ id: string }[]>("go_models"),
      ]);
      setConfig(settings);
      const matched = models.some(({ id }) => id === settings.model);
      setAvailable(matched);
      if (!matched) setMessage(`${settings.modelName} is unavailable in this Go catalog. Check your account, then reload models.`);
    } catch {
      setAvailable(false);
      setMessage("Quanta could not load Go models. Check your connection and key file, then try again.");
    } finally {
      setQuerying(false);
    }
  }

  function put(turn: Turn) {
    setTurns((previous) => [...previous.filter(({ id }) => id !== turn.id), turn].slice(-24));
  }

  async function send(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (active || !prompt.trim() || !available || !config?.configured) return;
    setActive(true);
    setMessage("");
    const onUpdate = new Channel<Update>((change) => {
      if (change.kind === "started") {
        put(change.turn);
        setPrompt("");
        setCanStop(true);
      } else {
        setTurns((previous) => previous.map((turn) => (
          turn.id === change.id && turn.delivery === "streaming"
            ? { ...turn, answer: turn.answer + change.text } : turn
        )));
      }
    });
    try {
      const turn = await invoke<Turn>("mentor_send", { prompt, includeFixture: fixture, onUpdate });
      put(turn);
    } catch {
      setMessage("Quanta could not complete the request. Check the model, key and local catalog, then try again.");
      try {
        setTurns(await invoke<Turn[]>("mentor_snapshot"));
      } catch {
        setHistoryUnavailable(true);
      }
    } finally {
      setCanStop(false);
      setActive(false);
    }
  }

  async function stop() {
    try {
      await invoke("mentor_stop");
      setCanStop(false);
    } catch {
      setMessage("Quanta could not stop the current request. Try again.");
    }
  }

  return (
    <Panel heading="Trading Mentor" className="mentor">
      {!native && <p>Open the desktop application to use the mentor.</p>}
      {native && (
        <>
          <div className="mentor__provider">
            <span>OpenCode Go · {config?.modelName ?? "GLM-5.3"}{config?.mock ? " · Loopback test" : ""}</span>
            <Button busy={querying} disabled={active} onClick={() => void discover()}>Load models</Button>
            {available && <span role="status">Model available</span>}
          </div>
          {config && !config.configured && (
            <StatusMessage tone="info">Configure a private Quanta OpenCode Go key before sending.</StatusMessage>
          )}
          {historyUnavailable && (
            <StatusMessage tone="warning">The local conversation is unavailable. Check Diagnostics or relaunch Quanta.</StatusMessage>
          )}
          {message && <StatusMessage tone="warning" urgent>{message}</StatusMessage>}
          {turns.length > 0 && (
            <ol className="mentor__turns" aria-label="Conversation">
              {turns.map((turn) => (
                <li key={turn.id}>
                  <strong>You</strong>
                  <p>{turn.prompt}</p>
                  {turn.includedFixture && <small>Synthetic sample job context included</small>}
                  <header><strong>Mentor</strong> <span>{labels[turn.delivery]}</span></header>
                  {turn.answer && <p>{turn.answer}</p>}
                  {turn.error && <StatusMessage tone="warning">{turn.error}</StatusMessage>}
                </li>
              ))}
            </ol>
          )}
          <form onSubmit={(event) => void send(event)} className="mentor__form">
            <label htmlFor="mentor-question">Research coding question</label>
            <textarea id="mentor-question" className="quanta-input" rows={3} value={prompt}
              maxLength={2048} disabled={active} onChange={(event) => setPrompt(event.currentTarget.value)} />
            <p>Send shares your question and up to four completed exchanges with OpenCode Go.</p>
            <CheckboxField label="Include synthetic sample job context" checked={fixture} disabled={active}
              onChange={(event) => setFixture(event.currentTarget.checked)} />
            {fixture && <p>{config?.fixture}</p>}
            <div className="mentor__provider">
              <Button type="submit" tone="primary" busy={active}
                disabled={historyUnavailable || !available || !config?.configured || !prompt.trim() || new TextEncoder().encode(prompt.trim()).length > 2048}>
                Send
              </Button>
              {active && <Button disabled={!canStop} onClick={() => void stop()}>Stop</Button>}
            </div>
          </form>
        </>
      )}
    </Panel>
  );
}
