import "./componentExplanation.css";

export type ComponentMetadata = {
  title: string;
  summary: string;
  behavior: string;
  example: string;
  limitations: string;
};

export function ComponentExplanation({ metadata, output, warmup }: {
  metadata?: ComponentMetadata;
  output: string;
  warmup?: number;
}) {
  const grant = warmup === undefined ? undefined
    : `Receives ${warmup} consecutive known ${warmup === 1 ? "bar" : "bars"} per input after warm-up.`;
  return <div className="component-explanation">
    {metadata
      ? <p><strong>{metadata.title}</strong> {metadata.summary}</p>
      : <p>Approved Python supplies this component's behavior.</p>}
    <details>
      <summary>Component behavior</summary>
      <dl>
        <dt>Output</dt><dd>{output === "boolean" ? "Boolean condition" : "Number in integer units"}</dd>
        {grant && <><dt>Data grant</dt><dd>{grant}</dd></>}
        {metadata && <>
          <dt>Calculation</dt><dd>{metadata.behavior}</dd>
          <dt>Example</dt><dd>{metadata.example}</dd>
          <dt>Limitations</dt><dd>{metadata.limitations}</dd>
        </>}
      </dl>
    </details>
  </div>;
}
