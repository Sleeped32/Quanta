const sources = {
  signals: "Signal decisions",
  drawdown: "Drawdown analysis",
  concentration: "Profit concentration",
  benchmark: "Benchmark comparison",
} as const;

export type Observations = {
  version: number;
  items: { target: keyof typeof sources; title: string; message: string }[];
};

export function ResearchObservations({ observations, evidencePrefix }: {
  observations: Observations; evidencePrefix: string;
}) {
  return <details>
    <summary>Research observations</summary>
    {observations.items.length === 0 ? <p>No observation rules matched this result.</p> : <ul>
      {observations.items.map(item => {
        const id = `${evidencePrefix}-${item.target}`;
        return <li key={item.target}>
          <strong>{item.title}</strong>
          <p>{item.message} <a href={`#${id}`} onClick={event => {
            const evidence = document.getElementById(id);
            if (!(evidence instanceof HTMLDetailsElement)) return;
            event.preventDefault();
            evidence.open = true;
            evidence.querySelector("summary")?.focus({ preventScroll: true });
            evidence.scrollIntoView({ block: "start" });
          }}>{sources[item.target]}</a></p>
        </li>;
      })}
    </ul>}
  </details>;
}
