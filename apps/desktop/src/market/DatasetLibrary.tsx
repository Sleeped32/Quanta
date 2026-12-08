import { QualityInspector } from "./QualityInspector";
import { MarketChart } from "./MarketChart";
import { invoke, isTauri } from "@tauri-apps/api/core";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Button } from "@quanta/desktop/ui";

import { useInspection, type ReportInspection } from "../workspace/useInspection";
import type { Inspection } from "../workspace/inspectorSelection";
import { notifyDatasetCatalogUpdated } from "./datasetCatalogUpdates";
import { SyntheticScenario, VerifyScenarioSeed } from "./SyntheticScenario";
import { DownloadManager } from "./DownloadManager";
import { DatasetPartitions, partitionLabels, type PartitionRole } from "./DatasetPartitions";

type Dataset = {
  id: string; instrument: string; venue: string; timeframeMs: number; rows: number; source: string; partitionRole: PartitionRole | null;
};

export function DatasetLibrary({ inspect }: { inspect?: ReportInspection }) {
  const [offset, setOffset] = useState(0);
  const [revision, setRevision] = useState(0);
  const [items, setItems] = useState<Dataset[]>([]);
  const [opened, setOpened] = useState<Dataset>();
  const [message, setMessage] = useState("");
  const selection = useRef(0);
  const inspection = useMemo<Inspection | undefined>(() => opened && ({
    kind: "Dataset", title: opened.instrument, id: opened.id,
    fields: [
      { label: "Venue", value: opened.venue },
      { label: "Timeframe", value: `${opened.timeframeMs / 1000} seconds` },
      { label: "Candles", value: opened.rows.toLocaleString() },
      { label: "Source", value: opened.source || "Unspecified" },
    ],
  }), [opened]);
  useInspection(inspect, inspection);
  useEffect(() => {
    if (!isTauri()) return;
    let active = true;
    setItems([]);
    setMessage("Loading dataset library…");
    void invoke<Dataset[]>("list_datasets", { offset }).then(rows => {
      if (active) { setItems(rows); setMessage(rows.length ? "" : "No dataset versions on this page."); }
    }, () => { if (active) setMessage("Could not read the dataset library."); });
    return () => { active = false; selection.current++; };
  }, [offset, revision]);

  const refresh = useCallback(() => {
    setOffset(0);
    setRevision(revision => revision + 1);
    notifyDatasetCatalogUpdated();
  }, []);

  async function open(dataset: Dataset) {
    const token = ++selection.current;
    setOpened(undefined);
    setMessage("Verifying dataset…");
    try {
      await invoke("open_dataset", { id: dataset.id });
      if (token === selection.current) { setOpened(dataset); setMessage(""); }
    } catch {
      if (token === selection.current) setMessage("Could not verify the dataset manifest and artifact.");
    }
  }

  return <section aria-label="Dataset library">
    <DownloadManager parent={opened?.source.startsWith("public-") ? opened.id : undefined} refresh={refresh}/>
    <SyntheticScenario onCreated={refresh} />
    <h4>Dataset library</h4>
    <Button onClick={() => setRevision(r => r + 1)}>Refresh library</Button>
    <p role="status">{isTauri() ? message : "Open Quanta desktop to browse local datasets."}</p>
    <ul>{items.map(d => <li key={d.id}><Button onClick={() => void open(d)}>
      {d.instrument}{d.venue === "synthetic" && " · Synthetic data"} · {d.timeframeMs / 1000}s · {d.rows.toLocaleString()} candles · {d.id.slice(0, 10)}{d.partitionRole && ` · ${partitionLabels[d.partitionRole]}`}
    </Button></li>)}</ul>
    {offset > 0 && <Button onClick={() => setOffset(n => n - 25)}>Previous versions</Button>}
    {items.length === 25 && <Button onClick={() => setOffset(n => n + 25)}>More versions</Button>}
    {opened && <section aria-label="Open dataset"><h4>{opened.instrument} · {opened.venue === "synthetic" ? "Synthetic data" : opened.venue}</h4>
      <p>{opened.rows.toLocaleString()} candles · {opened.source} · verified offline</p>
      <code style={{overflowWrap: "anywhere"}}>{opened.id}</code>
      {opened.source === "synthetic" && <VerifyScenarioSeed key={opened.id} id={opened.id} />}
      {opened.partitionRole ? <p>{partitionLabels[opened.partitionRole]} partition</p>
        : <DatasetPartitions key={opened.id} id={opened.id} timeframeMs={opened.timeframeMs} refresh={refresh} />}
      <MarketChart key={opened.id} id={opened.id} count={opened.rows}/>
      <QualityInspector key={"quality-" + opened.id} id={opened.id}/>
    </section>}
  </section>;
}
