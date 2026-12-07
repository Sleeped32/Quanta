import { useEffect, useRef, useState } from "react";
import { Button, Panel, StatusMessage, TextField } from "@quanta/desktop/ui";
import { library, libraryError, type TemplateOrigin } from "./StrategyVersions";

type Template = TemplateOrigin & { title: string; description: string; timeframe: string; warmup: number };
export type TemplateDraft = { definition: unknown; template_origin: TemplateOrigin };

export function StrategyTemplates({ onClone, onCancel }: {
  onClone: (draft: TemplateDraft) => void;
  onCancel: () => void;
}) {
  const [templates, setTemplates] = useState<Template[]>([]);
  const [selected, setSelected] = useState("");
  const [strategyId, setStrategyId] = useState("");
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState(false);
  const active = useRef(false);

  useEffect(() => {
    active.current = true;
    void library<{ templates: Template[] }>({ op: "strategy_templates" }).then(result => {
      if (!active.current) return;
      setTemplates(result.templates);
      const first = result.templates[0];
      if (first) {
        setSelected(first.id);
        setStrategyId(first.id + "-study");
      }
    }, () => { if (active.current) setStatus("Could not load the starter templates."); });
    return () => { active.current = false; };
  }, []);

  const template = templates.find(item => item.id === selected);

  async function clone() {
    if (!template) return;
    setBusy(true);
    setStatus("");
    try {
      const { draft } = await library<{ draft: TemplateDraft }>({
        op: "clone_strategy_template", template_id: template.id, strategy_id: strategyId,
      });
      if (active.current) onClone(draft);
    } catch (error) {
      if (active.current) setStatus(libraryError(error, "Could not clone the template."));
    } finally {
      if (active.current) setBusy(false);
    }
  }

  return <Panel heading="Strategy templates" className="strategy-wizard">
    <form onSubmit={event => { event.preventDefault(); void clone(); }}>
      <div className="strategy-wizard__fields">
        <label>Research template <select className="quanta-input" value={selected} onChange={event => {
          setSelected(event.target.value);
          setStrategyId(event.target.value + "-study");
          setStatus("");
        }}>
          {templates.map(item => <option key={item.id} value={item.id}>{item.title}</option>)}
        </select></label>
        {template && <>
          <p>{template.description}</p>
          <dl className="strategy-wizard__review">
            <dt>Market data</dt><dd>Historical spot, one-minute candles</dd>
            <dt>Minimum warm-up</dt><dd>{template.warmup} contiguous bars</dd>
          </dl>
          <TextField label="Strategy ID" value={strategyId} onChange={event => setStrategyId(event.target.value)} />
        </>}
        {status && <StatusMessage tone="danger" urgent>{status}</StatusMessage>}
      </div>
      <div className="strategy-wizard__actions">
        <Button onClick={onCancel}>Cancel</Button>
        <Button disabled={!template || !strategyId} busy={busy} type="submit" tone="primary">Clone template</Button>
      </div>
    </form>
  </Panel>;
}
