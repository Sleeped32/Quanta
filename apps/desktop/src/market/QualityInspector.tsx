import { invoke } from "@tauri-apps/api/core";
import { useEffect, useState } from "react";
import { Button } from "@quanta/desktop/ui";

type Report = {rows:number; opens:number; issueCount:number; gapCount:number;
  issues:{kind:string; row:number; detail:string}[]; gaps:[number,number][]};

export function QualityInspector({id}: {id:string}) {
  const [offset, setOffset] = useState(0);
  const [report, setReport] = useState<Report>();
  const [error, setError] = useState(false);
  useEffect(() => {
    let active = true;
    setReport(undefined); setError(false);
    void invoke<Report>("dataset_quality", {id, offset}).then(
      r => { if (active) setReport(r); }, () => { if (active) setError(true); });
    return () => {active = false;};
  }, [id, offset]);
  return <details><summary>Dataset quality</summary>
    {report ? <>
      <p>{report.rows} source rows · {report.opens} distinct opens · {report.issueCount} row findings · {report.gapCount} gaps</p>
      <ul>{report.issues.map((issue,i) => <li key={i}>Source row {issue.row} (zero-based) · {issue.kind} · {issue.detail}</li>)}</ul>
      <ul>{report.gaps.map(([start,end]) => <li key={start}>Gap from {new Date(start).toISOString()} until {new Date(end).toISOString()} (exclusive)</li>)}</ul>
      {offset > 0 && <Button onClick={() => setOffset(offset-25)}>Previous findings</Button>}
      {offset + 25 < Math.max(report.issueCount, report.gapCount) && <Button onClick={() => setOffset(offset+25)}>More findings</Button>}
    </> : <p role="status">{error ? "Could not read the quality report." : "Loading quality report…"}</p>}
  </details>;
}
