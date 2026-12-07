import { useEffect, useRef, useState } from "react";
import { Button, StatusMessage } from "@quanta/desktop/ui";
import { library, libraryError, type StrategyKind } from "./StrategyVersions";

const approvalText = {
  built_in: "Built-in components only",
  required: "Python source approval required",
  approved: "Source approved and isolated runtime available",
  isolation_unavailable: "Source approved. Isolated runtime unavailable.",
} as const;
const warmupText = { entry: "Entry condition", exit: "Exit condition", lookback: "Python lookback" } as const;
type Report = {
  revision: string;
  warmup: Partial<Record<keyof typeof warmupText, number>>;
  approval: keyof typeof approvalText;
  node_count?: number;
  issues: { message: string; nodes: string[] }[];
};

export function StrategyVerification({ kind, draft }: { kind: StrategyKind; draft: object }) {
  const [report, setReport] = useState<Report>();
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState(false);
  const generation = useRef(0);

  useEffect(() => {
    generation.current++;
    setReport(undefined);
    setStatus("");
    setBusy(false);
    return () => { generation.current++; };
  }, [draft, kind]);

  async function verify() {
    setBusy(true);
    setStatus("");
    setReport(undefined);
    const current = ++generation.current;
    try {
      const result = await library<Report>({ op: "verify_strategy", kind, draft });
      if (current === generation.current) setReport(result);
    } catch (error) {
      if (current === generation.current) setStatus(libraryError(error, "Could not verify the strategy draft."));
    } finally {
      if (current === generation.current) setBusy(false);
    }
  }
  return <details className="strategy-verification">
    <summary>Strategy verification</summary>
    <Button busy={busy} onClick={() => void verify()}>Run preflight</Button>
    {status && <StatusMessage urgent tone="danger">{status}</StatusMessage>}
    {report && <div role="status">
      <dl className="workspace-inspector">
        <dt>Compiler revision</dt><dd><code>{report.revision}</code></dd>
        <dt>Runtime approval</dt><dd>{approvalText[report.approval]}</dd>
        {report.node_count !== undefined && <><dt>Validated components</dt><dd>{report.node_count}</dd></>}
        {Object.entries(warmupText).map(([key, label]) => {
          const bars = report.warmup[key as keyof typeof warmupText];
          return bars === undefined ? null : <div key={key}>
            <dt>{label}</dt><dd>{bars} contiguous {bars === 1 ? "bar" : "bars"} minimum</dd>
          </div>;
        })}
      </dl>
      {report.issues.map(issue => <p key={issue.message}>{issue.message} <code>{issue.nodes.join(", ")}</code></p>)}
    </div>}
  </details>;
}
