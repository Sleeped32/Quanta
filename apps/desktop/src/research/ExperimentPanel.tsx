import { invoke, isTauri } from "@tauri-apps/api/core";
import { useEffect, useId, useMemo, useRef, useState } from "react";
import { Button } from "@quanta/desktop/ui";
import { useInspection, type ReportInspection } from "../workspace/useInspection";
import type { Inspection } from "../workspace/inspectorSelection";
import { TradeExcursionDetails, TradeStatisticsDetails, type ExcursionSummary, type StreakSummary, type TradeMetrics, type TradeStatisticsSummary } from "./TradeStatisticsDetails";
import { ParameterSensitivityDetails } from "./ParameterSensitivityDetails";
import { ParetoStudyDetails } from "./ParetoStudyDetails";
import { CostSensitivityControls, CostSensitivityReport, type CostSensitivityRequest } from "./ExecutionCostSensitivity";
import { AblationControls, AblationReport, type AblationRequest } from "./ComponentAblation";
import { WalkForwardReport } from "./WalkForwardReport";
import { SearchSpaceDetails, type SampledSearchRequest, type WalkForwardRequest } from "./SearchSpaceDetails";
import { BatchBacktests } from "./BatchBacktests";
import { ExperimentTemplates } from "./ExperimentTemplates";
import { ExperimentLineageDetails } from "./ExperimentLineageDetails";
import { ExperimentQueueDetails, type ExperimentJob, type StudyKind } from "./ExperimentQueueDetails";
import { ResamplingDetails } from "./ResamplingDetails";
import { ReportExport } from "./ReportExport";
import { MetricDefinitions, type MetricDefinition } from "./MetricDefinitions";
import { partitionLabels, type PartitionRole } from "../market/DatasetPartitions";
import { useDatasetCatalogRevision } from "../market/datasetCatalogUpdates";
import { MarketChart, type ChartFocus } from "../market/MarketChart";
import { ResearchObservations, type Observations } from "./ResearchObservations";
import { CompareExperiments } from "./CompareExperiments";
import { ResultCharts } from "./ResultCharts";
import { BenchmarkComparison, type Benchmark, type BenchmarkMetrics } from "./BenchmarkComparison";
import { ProfitConcentrationDetails, type ProfitConcentration, type ConcentrationMetrics } from "./ProfitConcentrationDetails";
import { MarketRegimeDetails, RegimePerformanceDetails, type MarketRegimes, type RegimePerformance } from "./MarketRegimeDetails";
import { ExposureDetails, type ExposureMetrics } from "./ExposureDetails";
import { CostAttributionDetails, type CostMetrics } from "./CostAttributionDetails";
import { ReturnDistributionDetails, type ReturnDistribution } from "./ReturnDistributionDetails";
import { DrawdownDetails, type DrawdownSummary } from "./DrawdownDetails";
import { TradeInspector, describeTrade, type SavedTrade } from "./TradeInspector";
import { DecisionInspector, describeDecision, type SavedDecision, type SignalDiagnostics } from "./DecisionInspector";
import { readDraft, VersionPicker, type Version } from "./StrategyVersions";

type Dataset = {id:string; instrument:string; venue:string; rows:number; partitionRole: PartitionRole | null};
type EngineCompatibility = { compatible: boolean; message: string; referenceAllowed: boolean };
type Result = {id:string;synthetic?:boolean;engine?:string|null;observations?:Observations;metricRegistryVersion?:number|null;metricDefinitions?:MetricDefinition[];signalDiagnostics?:SignalDiagnostics;profitConcentration?:ProfitConcentration|null;marketRegimes?:MarketRegimes|null;regimePerformance?:RegimePerformance|null;tradeStatistics?:TradeStatisticsSummary|null;tradeExcursions?:ExcursionSummary|null;tradeStreaks?:StreakSummary|null;returnDistribution?:ReturnDistribution|null;drawdowns?:DrawdownSummary|null;quoteAsset?:string|null;benchmark?:Benchmark|null;config:{strategy?:string;strategy_revision_id?:string;dataset_id:string;period:number;initial_cash:string;fee_bps?:number;slippage_bps?:number};metrics:{
  realized_pnl?:string; unrealized_pnl?:string;
  risk_return_count?:number; annualized_volatility?:string|null; sharpe?:string|null; sortino?:string|null} & TradeMetrics & CostMetrics & ExposureMetrics & ConcentrationMetrics & BenchmarkMetrics;
  decisions:number;orders:number;fillCount:number;recentFills:{order_id:number;at_ms:number;side:string;price:string;quantity:string;fee?:string;slippage?:string}[]};
const lastKey = "quanta.experiment.last";
const percent = (ratio:[number,number]|null) => ratio ? (100*ratio[0]/ratio[1]).toFixed(2)+"%" : "Undefined";

function riskValue(value: string | null | undefined, percentage = false): string {
  if (value === null || value === undefined) return "Unavailable";
  const number = Number(value);
  return percentage ? (number * 100).toFixed(2) + "%" : number.toFixed(2);
}

export type ResultSelection = { id: string; workflow?: StudyKind };

export function ExperimentPanel({ inspect, jobs, queueError, selectionRequest }: {
  inspect?: ReportInspection;
  jobs: ExperimentJob[];
  queueError: string;
  selectionRequest?: ResultSelection;
}) {
  const evidencePrefix = useId();
  const [datasets,setDatasets]=useState<Dataset[]>([]);
  const catalogRevision = useDatasetCatalogRevision();
  const [offset,setOffset]=useState(0);
  const [id,setId]=useState("");
  const [strategy,setStrategy]=useState("close-mean");
  const [version, setVersion] = useState<Version>();
  const [period,setPeriod]=useState(20);
  const [engine, setEngine] = useState<"reference" | "fast">("reference");
  const [checkingEngine, setCheckingEngine] = useState(false);
  const [compatibility, setCompatibility] = useState<{ signature: string; result: EngineCompatibility }>();
  const [cash,setCash]=useState("1000");
  const [fee,setFee]=useState(0);
  const [slip,setSlip]=useState(0);
  const [wallSeconds, setWallSeconds] = useState("900");
  const [addressSpaceMib, setAddressSpaceMib] = useState("4096");
  const [submitting, setSubmitting] = useState(false);
  const [pendingJob, setPendingJob] = useState<number>();
  const [walkForwardId, setWalkForwardId] = useState<string>();
  const [ablationId, setAblationId] = useState<string>();
  const [costStudyId, setCostStudyId] = useState<string>();
  const [message,setMessage]=useState("");
  const [result,setResult]=useState<Result>();
  const [metricHelp, setMetricHelp] = useState<{ key: string }>();
  const [chartFocus, setChartFocus] = useState<ChartFocus>();
  const historicalChart = useRef<HTMLElement>(null);
  useEffect(() => {
    if (!chartFocus) return;
    historicalChart.current?.focus({ preventScroll: true });
    historicalChart.current?.scrollIntoView({ block: "start" });
  }, [chartFocus]);
  const [key,setKey]=useState(() => {try {return localStorage.getItem(lastKey) ?? "";} catch {return "";}});
  const [requested,setRequested]=useState(key);
  const [selection, setSelection] = useState<
    { id: string; kind: "decision"; row: SavedDecision } | { id: string; kind: "trade"; row: SavedTrade }
  >();
  const inspection = useMemo<Inspection | undefined>(() => {
    if (!result) return undefined;
    if (selection?.id === result.id) {
      return selection.kind === "trade" ? describeTrade(result.id, selection.row, result.quoteAsset)
        : describeDecision(result.id, selection.row);
    }
    return {
      kind: "Backtest result", title: "Verified historical replay", id: result.id,
      fields: [
        { label: "Dataset", value: result.config.dataset_id, code: true },
        ...(result.config.strategy_revision_id ? [{ label: "Strategy revision", value: result.config.strategy_revision_id, code: true }] : []),
        { label: "Decisions", value: result.decisions.toLocaleString() },
        { label: "Fills", value: result.fillCount.toLocaleString() },
        { label: "Final equity", value: result.metrics.final_equity },
      ],
    };
  }, [result, selection]);
  useInspection(inspect, inspection);
  useEffect(() => {
    if (!isTauri()) return;
    let active = true;
    void invoke<Dataset[]>("list_datasets", { offset }).then(rows => {
      if (!active) return;
      setDatasets(rows);
      setId(current => rows.some(row => row.id === current) ? current : rows[0]?.id ?? "");
    }, () => { if (active) setMessage("Dataset catalog unavailable."); });
    return () => { active = false; };
  }, [offset, catalogRevision]);
  useEffect(() => {
    if (!selectionRequest) return;
    if (selectionRequest.workflow) openStudy(selectionRequest.workflow, selectionRequest.id);
    else openSavedResult(selectionRequest.id);
  }, [selectionRequest]);
  const awaited = jobs.find(job => job.id === pendingJob);
  useEffect(() => {
    if (awaited?.resultId) {
      if (awaited.workflow) openStudy(awaited.workflow, awaited.resultId);
      else {
        setKey(awaited.resultId);
        setRequested(awaited.resultId);
      }
      setPendingJob(undefined);
    } else if (awaited && ["failed", "cancelled", "interrupted"].includes(awaited.state)) {
      setMessage(`Experiment ${awaited.id} ${awaited.state}.`);
      setPendingJob(undefined);
    }
  }, [awaited?.id, awaited?.resultId, awaited?.state, awaited?.workflow]);
  function openStudy(kind: StudyKind, id: string) {
    const open = { walk_forward: setWalkForwardId, component_ablation: setAblationId, execution_cost: setCostStudyId };
    open[kind](id);
  }
  function openSavedResult(id: string) {
    setPendingJob(undefined);
    setKey(id);
    setRequested(id);
  }
  useEffect(()=>{
    if(!requested||!isTauri())return;
    let active=true;setResult(undefined);setSelection(undefined);setMetricHelp(undefined);setChartFocus(undefined);
    void invoke<Result>("experiment_result",{id:requested}).then(r=>{
      if(active){setResult(r);setMessage("");try{localStorage.setItem(lastKey,r.id);}catch{/* optional preference */}}
    },()=>{if(active)setMessage("Could not verify the saved result.");});
    return ()=>{active=false;};
  },[requested]);
  const canExplain = (key: string) => result?.metricDefinitions?.some(definition => definition.key === key);
  const configuration = JSON.stringify([id, strategy, version?.id, engine, period, cash, fee, slip, wallSeconds, addressSpaceMib]);
  const configurationRef = useRef(configuration);
  configurationRef.current = configuration;
  const activeDataset = datasets.find(dataset => dataset.id === id);
  const partitionRole = activeDataset?.partitionRole;
  const heldOut = partitionRole === "validation" || partitionRole === "test";
  const currentCompatibility = compatibility?.signature === configuration ? compatibility.result : undefined;
  async function prepareBacktest(run: boolean, options?: { kind: "batch"; datasets: string[] } | { kind: "search"; space: string; sample?: SampledSearchRequest } | { kind: "walkForward"; space: string; request: WalkForwardRequest } | { kind: "ablation"; request: AblationRequest } | { kind: "costStudy"; request: CostSensitivityRequest }) {
    const batch = options?.kind === "batch" ? options.datasets : undefined;
    setMessage("");
    setCompatibility(undefined);
    setSubmitting(true);
    if (engine === "fast") setCheckingEngine(true);
    try {
      if (strategy === "published" && !version) return;
      const draft = strategy === "structured" ? await readDraft<{definition: unknown}>("structured") : undefined;
      const definition = strategy === "structured"
        ? draft?.definition ?? JSON.parse(localStorage.getItem("quanta.strategy.draft") ?? "null")
        : undefined;
      if (strategy === "structured" && !definition) throw new Error("Missing draft.");
      const config = {
        strategy: strategy === "published" ? version?.kind : strategy,
        strategy_revision_id: strategy === "published" ? version?.id : undefined,
        definition,dataset_id:id,initial_cash:cash,
        period,fee_bps:fee,slippage_bps:slip,engine,
      };
      if (engine === "fast" && options?.kind !== "walkForward" && options?.kind !== "ablation" && options?.kind !== "costStudy") {
        for (const datasetId of batch ?? [id]) {
          const preflight = await invoke<EngineCompatibility>("experiment_compatibility", {
            config: { ...config, dataset_id: datasetId },
          });
          if (configurationRef.current !== configuration) return;
          if (!preflight.compatible || !run) {
            setCompatibility({ signature: configuration, result: batch
              ? { ...preflight, message: `Dataset ${datasetId.slice(0, 10)} · ${preflight.message}` } : preflight });
            return;
          }
        }
      }
      const budget = { wallSeconds: Number(wallSeconds), addressSpaceMib: Number(addressSpaceMib) };
      if (options?.kind === "costStudy") {
        const jobId = await invoke<number>("start_experiment", {
          config: { workflow: "execution_cost", base: config, ...options.request },
          budget,
        });
        setPendingJob(jobId);
        setMessage(`Execution-cost study ${jobId} queued.`);
        return;
      }
      if (options?.kind === "ablation") {
        const jobId = await invoke<number>("start_experiment", {
          config: { workflow: "component_ablation", base: config, ...options.request },
          budget,
        });
        setPendingJob(jobId);
        setMessage(`Ablation study ${jobId} queued.`);
        return;
      }
      if (options?.kind === "walkForward") {
        const jobId = await invoke<number>("start_experiment", {
          config: { workflow: "walk_forward", base: config, space: JSON.parse(options.space), ...options.request },
          budget,
        });
        setPendingJob(jobId);
        setMessage(`Walk-forward experiment ${jobId} queued.`);
        return;
      }
      if (batch) {
        const response = await invoke<{ id: number; jobIds: number[] }>("start_experiment_batch", {
          config, datasets: batch, budget,
        });
        setPendingJob(undefined);
        setMessage(`Batch ${response.id} queued · ${response.jobIds.length} backtests.`);
        return;
      }
      if (options?.kind === "search") {
        const response = await invoke<{ id: number; jobIds: number[] }>("start_experiment_search", {
          config, input: options.space, budget,
          random: options.sample?.method === "random" ? options.sample : undefined,
          intelligent: options.sample?.method === "optuna" ? options.sample : undefined,
        });
        setPendingJob(undefined);
        setMessage(`${options.sample?.method === "optuna" ? "Optuna search" : options.sample ? "Random search" : "Grid"} ${response.id} queued · ${response.jobIds.length} trials.`);
        return;
      }
      const jobId = await invoke<number>("start_experiment", { config, budget });
      setPendingJob(jobId);
      setMessage(`Experiment ${jobId} queued.`);
    } catch (error) {
      setMessage(run ? typeof error === "string" ? error : "Could not queue the experiment. Check the selected inputs and configuration."
        : "Could not verify fast replay compatibility. Check the selected dataset and strategy.");
    } finally {
      setCheckingEngine(false);
      setSubmitting(false);
    }
  }
  const cannotStart = !id || submitting || (strategy === "published" && !version);
  return <section aria-label="Historical backtest">
    <h4>Configure backtest</h4>
    <label>Dataset <select value={id} onChange={e=>setId(e.target.value)}>{datasets.map(d=>
      <option key={d.id} value={d.id}>{d.instrument}{d.venue === "synthetic" && " · Synthetic data"} · {d.rows} candles · {d.id.slice(0,10)}{d.partitionRole && ` · ${partitionLabels[d.partitionRole]}`}</option>)}</select></label>
    {offset>0 && <Button onClick={()=>setOffset(offset-25)}>Previous datasets</Button>}
    {datasets.length===25 && <Button onClick={()=>setOffset(offset+25)}>More datasets</Button>}
    <label>Strategy <select value={strategy} onChange={e=>setStrategy(e.target.value)}>
      <option value="close-mean">Close versus moving average</option><option value="buy-hold">Buy and hold</option><option value="structured">Saved Strategy Studio draft</option>
      <option value="published">Published strategy revision</option></select></label>
    {strategy === "published" && <VersionPicker selected={version} onSelect={setVersion} />}
    <p>Long-only · next-open execution</p>
    <label>Engine <select value={engine} disabled={checkingEngine} onChange={event => {
      setEngine(event.currentTarget.value as typeof engine);
      setMessage("");
    }}>
      <option value="reference">Event-driven reference</option>
      <option value="fast">Fast contiguous replay</option>
    </select></label>
    <label>Mean period <input type="number" min="1" max="500" value={period} onChange={e=>setPeriod(Number(e.target.value))}/></label>
    <label>Starting quote cash <input value={cash} onChange={e=>setCash(e.target.value)}/></label>
    <label>Fee (bps) <input type="number" min="0" max="9999" value={fee} onChange={e=>setFee(Number(e.target.value))}/></label>
    <label>Slippage (bps) <input type="number" min="0" max="9999" value={slip} onChange={e=>setSlip(Number(e.target.value))}/></label>
    <details>
      <summary>Worker budget</summary>
      <label>Wall time (seconds) <input type="number" min={1} max={3600} value={wallSeconds}
        onChange={event => setWallSeconds(event.currentTarget.value)}/></label>
      <label>Address space (MiB) <input type="number" min={256} max={16384} value={addressSpaceMib}
        onChange={event => setAddressSpaceMib(event.currentTarget.value)}/></label>
    </details>
    <Button disabled={cannotStart} onClick={()=>void prepareBacktest(true)}>Queue backtest</Button>
    {engine === "fast" && <Button disabled={cannotStart} onClick={() => void prepareBacktest(false)}>Check fast compatibility</Button>}
    {currentCompatibility?.compatible === false && currentCompatibility.referenceAllowed && <Button onClick={() => {
      setEngine("reference");
      setMessage("");
    }}>Use event-driven reference</Button>}
    {(checkingEngine || message || queueError || currentCompatibility)
      && <p role="status">{checkingEngine ? "Checking fast replay compatibility…"
        : message || queueError || currentCompatibility?.message}</p>}
    <BatchBacktests datasets={datasets} disabled={submitting || (strategy === "published" && !version)}
      onRun={datasets => void prepareBacktest(true, { kind: "batch", datasets })} />
    {heldOut ? <p>Parameter search uses the training partition. You can queue a fixed backtest on this dataset.</p>
      : <SearchSpaceDetails disabled={cannotStart} sourceRows={activeDataset?.rows ?? 0}
        onSearch={(space, sample) => void prepareBacktest(true, { kind: "search", space, sample })}
        onWalkForward={(space, request) => void prepareBacktest(true, { kind: "walkForward", space, request })} />}
    <CostSensitivityControls disabled={cannotStart} baseFee={fee} baseSlippage={slip}
      onRun={request => void prepareBacktest(true, { kind: "costStudy", request })} />
    {(strategy === "structured" || (strategy === "published" && version?.kind === "structured"))
      && <AblationControls key={version?.id ?? strategy} disabled={cannotStart}
        onRun={request => void prepareBacktest(true, { kind: "ablation", request })} />}
    <ParetoStudyDetails jobs={jobs} onOpen={openSavedResult} />
    <ParameterSensitivityDetails jobs={jobs} onOpen={openSavedResult} />
    <ExperimentQueueDetails jobs={jobs} onOpen={openSavedResult} onOpenStudy={openStudy}
      onCancel={id => void invoke("cancel_experiment", { id }).catch(() => setMessage("Cancellation failed."))}
      onRetry={id => void invoke<number>("retry_experiment", { id }).then(newId => {
        setPendingJob(newId);
        setMessage(`Experiment ${newId} queued.`);
      }, error => setMessage(typeof error === "string" ? error : "Could not retry the experiment."))}
      onRecover={id => void invoke<number>("recover_experiment", { id }).then(newId => {
        setPendingJob(newId);
        setMessage(`Recovery ${newId} queued for experiment ${id}.`);
      }, error => setMessage(typeof error === "string" ? error : "Could not recover the experiment."))} />
    <ExperimentLineageDetails jobs={jobs} onOpen={openSavedResult} onOpenStudy={openStudy} />
    <ExperimentTemplates jobs={jobs} datasetId={id} onQueued={setPendingJob} />
    {walkForwardId && <WalkForwardReport key={walkForwardId} id={walkForwardId} onOpen={openSavedResult} />}
    {ablationId && <AblationReport key={ablationId} id={ablationId} onOpen={openSavedResult} />}
    {costStudyId && <CostSensitivityReport key={costStudyId} id={costStudyId} onOpen={openSavedResult} />}
    <label>Saved result ID <input value={key} onChange={e=>setKey(e.target.value)}/></label>
    <Button disabled={!/^[0-9a-f]{64}$/.test(key)} onClick={()=>openSavedResult(key)}>Open result</Button>
    <CompareExperiments current={result} onOpen={openSavedResult} />
    {result&&<section><h4>Backtest results</h4>{result.synthetic && <p>Synthetic market data</p>}{result.engine && <p>{result.engine === "spot-fast-v1" ? "Fast contiguous replay" : "Event-driven reference"}</p>}<p>{result.decisions} decisions · {result.orders} orders · {result.fillCount} fills</p>
      <ResamplingDetails key={result.id} id={result.id} markCount={result.decisions} />
      <p>Final equity {result.metrics.final_equity} · Fees {result.metrics.fees} · Return {percent(result.metrics.net_return)} · Max drawdown {percent(result.metrics.max_drawdown)}</p>
      <p>Dataset {result.config.dataset_id.slice(0,12)} · {result.config.strategy_revision_id ? "Revision " + result.config.strategy_revision_id.slice(0, 12)
        : result.config.strategy === "buy-hold" ? "Buy and hold"
        : result.config.strategy === "structured" ? "Structured draft" : "SMA " + result.config.period} · Starting cash {result.config.initial_cash}</p>
      {result.metrics.net_pnl !== undefined && <p>
        Net P&amp;L {result.metrics.net_pnl}{result.quoteAsset ? " " + result.quoteAsset : ""}
        {result.metrics.realized_pnl !== undefined && <> · Realized {result.metrics.realized_pnl}</>}
        {result.metrics.unrealized_pnl !== undefined && <> · Unrealized {result.metrics.unrealized_pnl}</>}
      </p>}
      <div aria-label="Metric help">
        {canExplain("net_return") && <Button onClick={() => setMetricHelp({ key: "net_return" })}>Net return definition</Button>}
        {canExplain("max_drawdown") && <Button onClick={() => setMetricHelp({ key: "max_drawdown" })}>Drawdown definition</Button>}
      </div>
      <ReportExport key={result.id + "-report"} id={result.id} />
      <MetricDefinitions key={result.id + "-metrics"} definitions={result.metricDefinitions ?? []}
        version={result.metricRegistryVersion} quoteAsset={result.quoteAsset} request={metricHelp} />
      {result.observations && <ResearchObservations observations={result.observations} evidencePrefix={evidencePrefix} />}
      {result.metrics.risk_return_count !== undefined && <details>
        <summary>Risk-adjusted performance</summary>
        <p>Annualized over 365 days with a zero risk-free return.</p>
        <dl className="workspace-inspector">
          <dt>Annualized volatility</dt><dd>{riskValue(result.metrics.annualized_volatility, true)}</dd>
          <dt>Sharpe</dt><dd>{riskValue(result.metrics.sharpe)}</dd>
          <dt>Sortino</dt><dd>{riskValue(result.metrics.sortino)}</dd>
          <dt>Eligible bar returns</dt><dd>{result.metrics.risk_return_count.toLocaleString()}</dd>
        </dl>
      </details>}
      <ResultCharts key={result.id + "-charts"} id={result.id} quoteAsset={result.quoteAsset} />
      {chartFocus && <section aria-label="Historical chart evidence" tabIndex={-1} ref={historicalChart}>
        <h5>{chartFocus.label} · {new Date(chartFocus.openMs).toISOString()}</h5>
        <Button onClick={() => setChartFocus(undefined)}>Close historical evidence</Button>
        <MarketChart key={`${result.config.dataset_id}/${chartFocus.openMs}/${chartFocus.label}`}
          id={result.config.dataset_id} focus={chartFocus} />
      </section>}
      {result.drawdowns && <DrawdownDetails summary={result.drawdowns} evidenceId={`${evidencePrefix}-drawdown`}
        onChart={setChartFocus} />}
      {result.returnDistribution && <ReturnDistributionDetails key={result.id + "-distribution"} distribution={result.returnDistribution} />}
      {result.tradeStatistics && <TradeStatisticsDetails summary={result.tradeStatistics} streaks={result.tradeStreaks} metrics={result.metrics} quoteAsset={result.quoteAsset} />}
      {result.tradeExcursions && <TradeExcursionDetails summary={result.tradeExcursions} metrics={result.metrics} quoteAsset={result.quoteAsset} />}
      <CostAttributionDetails metrics={result.metrics} quoteAsset={result.quoteAsset} />
      <ExposureDetails metrics={result.metrics} />
      {result.marketRegimes && <MarketRegimeDetails regimes={result.marketRegimes} />}
      {result.regimePerformance && <RegimePerformanceDetails performance={result.regimePerformance} quoteAsset={result.quoteAsset} />}
      {result.profitConcentration && <ProfitConcentrationDetails evidenceId={`${evidencePrefix}-concentration`} summary={result.profitConcentration} metrics={result.metrics} quoteAsset={result.quoteAsset} />}
      {result.benchmark && <BenchmarkComparison evidenceId={`${evidencePrefix}-benchmark`} benchmark={result.benchmark} metrics={result.metrics}
        quoteAsset={result.quoteAsset} strategyFills={result.fillCount} strategyFees={result.metrics.fees} />}
      {result.tradeStatistics && <TradeInspector key={result.id + "-trades"} id={result.id} count={result.metrics.closed_trade_count ?? 0} quoteAsset={result.quoteAsset}
        onChart={setChartFocus}
        onSelect={row => setSelection(current => row ? { id: result.id, row, kind: "trade" }
          : current?.kind === "trade" ? undefined : current)} />}
      <DecisionInspector evidenceId={`${evidencePrefix}-signals`} key={result.id + "-decisions"} id={result.id} diagnostics={result.signalDiagnostics}
        onSelect={row => setSelection(current => row ? { id: result.id, row, kind: "decision" }
          : current?.kind === "decision" ? undefined : current)} />
      <h5>Recent fills</h5><ol>{result.recentFills.map(f=><li key={f.order_id}>{new Date(f.at_ms).toISOString()} · {f.side} {f.quantity} at {f.price}{result.metrics.total_execution_cost !== undefined && <> · Fee {f.fee} · Slippage {f.slippage}</>}</li>)}</ol>
    </section>}
  </section>;
}
