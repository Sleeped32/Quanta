import { useEffect, useRef, useState } from "react";

export type MetricDefinition = {
  key: string;
  name: string;
  formula: string;
  unit: string;
  sampling: string;
  baseline: string;
  annualization: string;
  undefined_when: string | null;
};

export function MetricDefinitions({ definitions, version, quoteAsset, request }: {
  definitions: MetricDefinition[];
  version?: number | null;
  quoteAsset?: string | null;
  request?: { key: string };
}) {
  const details = useRef<HTMLDetailsElement>(null);
  const selector = useRef<HTMLSelectElement>(null);
  const [key, setKey] = useState(definitions[0]?.key ?? "");
  const metric = definitions.find(definition => definition.key === key) ?? definitions[0];

  useEffect(() => {
    if (!request || !definitions.some(definition => definition.key === request.key) || !details.current) return;
    setKey(request.key);
    details.current.open = true;
    details.current.scrollIntoView({ block: "nearest" });
    selector.current?.focus({ preventScroll: true });
  }, [definitions, request]);

  return <details ref={details}>
    <summary>Metric definitions</summary>
    {metric ? <>
      <p>{version == null ? "Legacy result definitions" : `Metric registry version ${version}`}</p>
      <label>Metric <select ref={selector} value={metric.key} onChange={event => setKey(event.currentTarget.value)}>
        {definitions.map(definition => <option key={definition.key} value={definition.key}>{definition.name}</option>)}
      </select></label>
      <dl className="workspace-inspector">
        <dt>Formula</dt><dd>{metric.formula}</dd>
        <dt>Unit</dt><dd>{metric.unit === "quote_currency" ? quoteAsset ?? "Quote currency" : metric.unit.replace(/_/g, " ")}</dd>
        <dt>Sampling</dt><dd>{metric.sampling}</dd>
        <dt>Baseline</dt><dd>{metric.baseline}</dd>
        <dt>Annualization</dt><dd>{metric.annualization}</dd>
        {metric.undefined_when && <><dt>Undefined when</dt><dd>{metric.undefined_when}</dd></>}
      </dl>
    </> : <p>Metric definitions are unavailable for this saved result.</p>}
  </details>;
}
