import { invoke, isTauri } from "@tauri-apps/api/core";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ReactFlow, Background, Controls, Handle, Position, type NodeProps, type Node, type OnNodesChange } from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { Button } from "@quanta/desktop/ui";
import { useInspection, type ReportInspection } from "../workspace/useInspection";
import type { Inspection } from "../workspace/inspectorSelection";
import { ComponentExplanation, type ComponentMetadata } from "./ComponentExplanation";
import { componentVersions, type ComponentDeclaration, type Parameter } from "./ComponentVersions";
import { PythonSource } from "./PythonSource";
import { SignalPreview } from "./SignalPreview";
import { StrategyTemplates, type TemplateDraft } from "./StrategyTemplates";
import { StrategyVerification } from "./StrategyVerification";
import { StrategyWizard } from "./StrategyWizard";
import type { PythonDraft, WizardDraft } from "./strategyWizard";
import { BranchControls, libraryError, loadVersion, publishVersion, readDraft, VersionPicker, writeDraft, type TemplateOrigin, type Version } from "./StrategyVersions";
import example from "../../../../tests/reference/spot-strategy-v1.json";

type Rule = {id:string; op:string; version:number; [field:string]:string|number|undefined};
type Definition = {schema:number;id:string;timeframe:string;allocation:Record<string,number>;nodes:Rule[];entry:string;exit:string;python_components?:ComponentDeclaration[]};
type StructuredDraft = { definition: unknown; parent_id?: string; template_origin?: TemplateOrigin };
type Component = {
  id: string; version: number; inputs: Record<string, string>; output: string;
  parameters: Record<string, Parameter>; definition?: ComponentDeclaration; metadata?: ComponentMetadata;
};
const componentKey = (op: string, version: number) => `${op}@${version}`;
const draftKey="quanta.strategy.draft";
function definitionFor(value: unknown): Definition | undefined {
  const d = value as Partial<Definition> | null;
  if (d?.schema === 1 && typeof d.id === "string" && Array.isArray(d.nodes) &&
      d.nodes.every(r => r && typeof r.id === "string" && typeof r.op === "string")) return d as Definition;
}
const start = () => {
  try { return definitionFor(JSON.parse(localStorage.getItem(draftKey) ?? "null")) ?? example as Definition; }
  catch { return example as Definition; }
};

type VisualNode = Node<{rule:Rule; inputs:string[]}, "component">;
function GraphNode({data}:NodeProps<VisualNode>) {
  return <div style={{background:"#3b4252",color:"#eceff4",padding:12,border:"1px solid #81a1c1"}}>
    <strong>{data.rule.id}</strong><div>{data.rule.op}</div>
    {data.inputs.map((port,i)=><Handle key={port} id={port} type="target" position={Position.Left}
      style={{top:(i+1)*100/(data.inputs.length+1)+"%"}}/>)}
    <Handle type="source" position={Position.Right}/>
  </div>;
}
const types={component:GraphNode};

export function StrategyEditor({ inspect }: { inspect?: ReportInspection }){
  const [spec,setSpec]=useState<Definition>(start);
  const [builtIns, setBuiltIns] = useState<Component[]>([]);
  const [reusable, setReusable] = useState<ComponentDeclaration[]>([]);
  const [componentOffset, setComponentOffset] = useState(0);
  const [componentRefresh, setComponentRefresh] = useState("");
  const [selected,setSelected]=useState(spec.nodes[0]?.id??"");
  const [view, setView] = useState<"rules" | "graph" | "python">("rules");
  const [pythonOpened, setPythonOpened] = useState(false);
  const [creation, setCreation] = useState<"wizard" | "templates" | null>(null);
  const [pythonDraft, setPythonDraft] = useState<PythonDraft>();
  const [pythonDraftKey, setPythonDraftKey] = useState(0);
  const [operation,setOperation]=useState("sma@1");
  const [status,setStatus]=useState("");
  const [published, setPublished] = useState("");
  const [parentId, setParentId] = useState<string>();
  const [templateOrigin, setTemplateOrigin] = useState<TemplateOrigin>();
  const [saving, setSaving] = useState(false);
  const [version, setVersion] = useState<Version>();
  const [layout, setLayout] = useState<Record<string, Partial<Pick<VisualNode, "position" | "measured">>>>({});
  const onNodesChange = useCallback<OnNodesChange<VisualNode>>(changes => {
    setLayout(previous => {
      let next = previous;
      for (const change of changes) {
        if (change.type !== "position" && change.type !== "dimensions") continue;
        const node = next[change.id] ?? {};
        if (change.type === "position" && change.position &&
            (node.position?.x !== change.position.x || node.position?.y !== change.position.y)) {
          next = {...next, [change.id]: {...node, position: change.position}};
        } else if (change.type === "dimensions" && change.dimensions &&
            (node.measured?.width !== change.dimensions.width || node.measured?.height !== change.dimensions.height)) {
          next = {...next, [change.id]: {...node, measured: change.dimensions}};
        }
      }
      return next;
    });
  }, []);
  const generation=useRef(0);
  useEffect(() => {
    if (!isTauri()) return;
    let active = true;
    void readDraft<StructuredDraft>("structured").then(draft => {
      if (!active || generation.current || !draft) return;
      const definition = definitionFor(draft.definition);
      if (definition) {
        setSpec(definition);
        setParentId(draft.parent_id);
        setTemplateOrigin(draft.template_origin);
        setSelected(definition.nodes[0]?.id ?? "");
      }
    }, () => { if (active) setStatus("Saved strategy draft unavailable."); });
    return () => { active = false; };
  }, []);
  useEffect(()=>{let active=true;void invoke<Component[]>("strategy_editor",{request:{op:"catalog"}})
    .then(c=>{if(active)setBuiltIns(c);},()=>{if(active)setStatus("Research component catalog unavailable.");});
    return ()=>{active=false;};},[]);
  useEffect(() => {
    if (!isTauri()) return;
    let active = true;
    void componentVersions(componentOffset).then(({ components }) => {
      if (active) setReusable(components.map(item => item.definition));
    }, () => {
      if (active) setReusable([]);
    });
    return () => { active = false; };
  }, [componentOffset, componentRefresh]);
  const catalog = useMemo(() => {
    const entries = new Map(builtIns.map(item => [componentKey(item.id, item.version), item]));
    const pinned = Array.isArray(spec.python_components) ? spec.python_components : [];
    for (const definition of [...reusable, ...pinned]) {
      if (!definition || typeof definition.id !== "string" || typeof definition.version !== "number" ||
          !definition.inputs || !definition.parameters) continue;
      const key = componentKey(definition.id, definition.version);
      if (!entries.has(key) || entries.get(key)?.definition) entries.set(key, { ...definition, definition });
    }
    return entries;
  }, [builtIns, reusable, spec.python_components]);
  const schema = ({ op, version }: Rule) => catalog.get(componentKey(op, version));
  const rule=spec.nodes.find(n=>n.id===selected);
  const component=rule&&schema(rule);
  const inspection = useMemo<Inspection | undefined>(() => {
    if (!rule || creation || view === "python") return undefined;
    const inputs = Object.keys(component?.inputs ?? {});
    const parameters = Object.keys(component?.parameters ?? {});
    return {
      kind: "Strategy component", title: component?.metadata?.title ?? rule.op, id: rule.id,
      description: component?.metadata?.summary,
      fields: [
        { label: "Component", value: `${rule.op} v${rule.version}`, code: true },
        ...(component ? [{ label: "Output", value: component.output }] : []),
        ...inputs.map(name => ({ label: `Input · ${name}`, value: String(rule[name] || "Unbound"), code: true })),
        ...parameters.map(name => ({ label: `Parameter · ${name}`, value: String(rule[name] ?? "Unset") })),
      ],
    };
  }, [component, rule, view, creation]);
  useInspection(inspect, inspection);
  function change(d:Definition){generation.current++;setSpec(d);setStatus("Draft changed.");}
  function edit(id:string,field:string,value:string|number){change({...spec,nodes:spec.nodes.map(n=>n.id===id?{...n,[field]:value}:n)});}
  function add(){
    const c = catalog.get(operation);
    if (!c || spec.nodes.length >= 64) return;
    let updated = spec;
    if (c.definition) {
      const declarations = Array.isArray(spec.python_components) ? spec.python_components : [];
      if (!declarations.some(item => item.id === c.id && item.version === c.version)) {
        if (declarations.length >= 16) {
          setStatus("A strategy can pin up to 16 Python component versions.");
          return;
        }
        updated = { ...spec, python_components: [...declarations, c.definition] };
      }
    }
    const stem = c.id.slice(0, 44);
    let i = 1;
    while (spec.nodes.some(n => n.id === stem + i)) i++;
    const n: Rule = { id: stem + i, op: c.id, version: c.version };
    for (const [port, type] of Object.entries(c.inputs)) n[port] = spec.nodes.find(x => schema(x)?.output === type)?.id ?? "";
    for (const [key, bounds] of Object.entries(c.parameters)) n[key] = bounds.default ?? (key === "period" ? 3 : 0);
    change({ ...updated, nodes: [...spec.nodes, n] });
    setSelected(n.id);
  }
  async function validate(){
    const token=generation.current;
    try{const r=await invoke<{error?:string;revision?:string}>("strategy_editor",{request:{op:"validate",definition:spec}});
      if(token===generation.current)setStatus(r.error??"Verified revision "+r.revision);
    }catch{if(token===generation.current)setStatus("Could not validate the definition.");}
  }
  async function save() {
    const token = generation.current;
    setSaving(true);
    try {
      if (isTauri()) await writeDraft("structured", { definition: spec, parent_id: parentId, template_origin: templateOrigin });
      else localStorage.setItem(draftKey, JSON.stringify(spec));
      if (token === generation.current) setStatus("Draft saved.");
    } catch (error) {
      if (token === generation.current) setStatus(libraryError(error, "Could not save the strategy draft."));
    } finally {
      setSaving(false);
    }
  }
  async function publish() {
    const token = generation.current;
    try {
      const result = await publishVersion("structured", { definition: spec, parent_id: parentId, template_origin: templateOrigin });
      setPublished(result.id);
      if (generation.current === token) {
        setParentId(result.id);
        setStatus("Published revision " + result.id);
      }
    } catch (error) { setStatus(libraryError(error, "Could not publish the strategy.")); }
  }
  async function restore() {
    if (!version) return;
    const token = ++generation.current;
    try {
      const record = await loadVersion(version.id);
      if (generation.current !== token) return;
      applyDraft({ definition: record.definition, parent_id: record.id, template_origin: record.template_origin });
      setStatus("Revision loaded into the editor.");
    } catch (error) { setStatus(libraryError(error, "Could not load the revision.")); }
  }
  function applyDraft(draft: StructuredDraft) {
    const definition = definitionFor(draft.definition);
    if (!definition) throw new Error("Invalid stored strategy definition.");
    change(definition);
    setParentId(draft.parent_id);
    setTemplateOrigin(draft.template_origin);
    setSelected(definition.nodes[0]?.id ?? "");
    setLayout({});
  }
  function createDraft(result: WizardDraft) {
    if (result.kind === "structured") {
      applyDraft(result.draft);
      setView("rules");
      setStatus("New structured draft.");
    } else {
      setPythonDraft(result.draft);
      setPythonDraftKey(key => key + 1);
      setPythonOpened(true);
      setView("python");
    }
    setCreation(null);
  }
  function cloneDraft(draft: TemplateDraft) {
    applyDraft(draft);
    setStatus("Template cloned into a working draft.");
    setView("rules");
    setCreation(null);
  }
  const graphNodes = useMemo<VisualNode[]>(() => spec.nodes.map((node, index) => ({
    id: node.id,
    type: "component",
    data: {rule: node, inputs: Object.keys(catalog.get(componentKey(node.op, node.version))?.inputs ?? {})},
    position: layout[node.id]?.position ?? {x: index % 3 * 175, y: Math.floor(index / 3) * 95},
    measured: layout[node.id]?.measured,
    selected: node.id === selected,
  })), [spec.nodes, catalog, layout, selected]);
  const graphEdges = useMemo(() => spec.nodes.flatMap(node =>
    Object.keys(catalog.get(componentKey(node.op, node.version))?.inputs ?? {}).filter(port => node[port]).map(port => ({
      id: node.id + "-" + port, source: String(node[port]), target: node.id, targetHandle: port, label: port,
    }))), [spec.nodes, catalog]);
  const predicates=spec.nodes.filter(n=>schema(n)?.output==="boolean");
  return <section aria-label="Strategy Studio editor">
    <Button onClick={() => { setCreation(null); setView("rules"); }} aria-pressed={!creation && view === "rules"}>Rules</Button>
    <Button onClick={() => { setCreation(null); setView("graph"); }} aria-pressed={!creation && view === "graph"}>Graph</Button>
    <Button onClick={() => { setCreation(null); setPythonOpened(true); setView("python"); }} aria-pressed={!creation && view === "python"}>Python</Button>
    <Button onClick={() => setCreation("wizard")} aria-pressed={creation === "wizard"}>New strategy</Button>
    <Button onClick={() => setCreation("templates")} aria-pressed={creation === "templates"}>Templates</Button>
    {creation === "wizard" && <StrategyWizard example={example} onCancel={() => setCreation(null)} onCreate={createDraft} />}
    {creation === "templates" && <StrategyTemplates onCancel={() => setCreation(null)} onClone={cloneDraft} />}
    {pythonOpened && <PythonSource key={pythonDraftKey} initialDraft={pythonDraft} hidden={creation !== null || view !== "python"} onComponentPublished={id => {
      setComponentOffset(0);
      setComponentRefresh(id);
    }} />}
    {!creation && view !== "python" && <div>
    <label>Strategy ID <input value={spec.id} onChange={e=>change({...spec,id:e.target.value})}/></label>
    <Button disabled={saving} onClick={() => void save()}>Save draft</Button>
    <Button onClick={() => void validate()}>Validate</Button>
    <Button onClick={() => void publish()}>Publish revision</Button>
    <VersionPicker kind="structured" selected={version} onSelect={setVersion} refresh={published} />
    <Button disabled={!version} onClick={() => void restore()}>Load into editor</Button>
    {version && <BranchControls<StructuredDraft> key={version.id} version={version} onBranch={applyDraft} />}
    {parentId && <p>Based on revision <code title={parentId}>{parentId.slice(0, 12)}</code></p>}
    {templateOrigin && <p>Template <code>{templateOrigin.id} v{templateOrigin.version}</code></p>}
    <p role="status" style={{overflowWrap:"anywhere"}}>{status}</p>
    {view === "graph"?<div style={{height:320,background:"#2e3440"}}><ReactFlow<VisualNode> fitView nodeTypes={types}
      nodes={graphNodes} edges={graphEdges} deleteKeyCode={null}
      onNodeClick={(_, node) => setSelected(node.id)} onNodesChange={onNodesChange}
      onConnect={c=>{if(c.target&&c.source&&c.targetHandle)edit(c.target,c.targetHandle,c.source);}}>
      <Background/><Controls/></ReactFlow></div>:
      <label>Rule <select value={selected} onChange={e=>setSelected(e.target.value)}>
        {spec.nodes.map(n=><option key={n.id} value={n.id}>{n.id} · {n.op}</option>)}</select></label>}
    <label>Component <select value={operation} onChange={e=>setOperation(e.target.value)}>{Array.from(catalog, ([key, c]) =>
      <option key={key} value={key}>{c.definition ? `${c.id} v${c.version}` : c.id}</option>)}</select></label>
    <Button onClick={add}>Add component</Button>
    {componentOffset > 0 && <Button onClick={() => { setOperation("sma@1"); setComponentOffset(offset => offset - 16); }}>Newer custom components</Button>}
    {reusable.length === 16 && <Button onClick={() => { setOperation("sma@1"); setComponentOffset(offset => offset + 16); }}>Older custom components</Button>}
    {rule&&component&&<fieldset><legend>{rule.id} · {rule.op} v{rule.version}</legend>
      <ComponentExplanation key={rule.id} metadata={component.metadata} output={component.output}
        warmup={component.definition?.warmup_bars} />
      {Object.entries(component.inputs).map(([port,type])=><label key={port}>{port} <select value={rule[port]}
        onChange={e=>edit(rule.id,port,e.target.value)}><option value="">Choose input</option>
        {spec.nodes.filter(n=>n.id!==rule.id&&schema(n)?.output===type).map(n=><option key={n.id}>{n.id}</option>)}</select></label>)}
      {Object.entries(component.parameters).map(([key,p])=><label key={key}>{key} <input type="number" min={p.min} max={p.max} value={rule[key]}
        onChange={e=>edit(rule.id,key,Number(e.target.value))}/></label>)}
      <Button onClick={() => {
        const nodes = spec.nodes.filter(node => node.id !== rule.id);
        const next = { ...spec, nodes };
        if (component.definition && !nodes.some(node => node.op === rule.op && node.version === rule.version)) {
          next.python_components = spec.python_components?.filter(item => item.id !== rule.op || item.version !== rule.version);
        }
        change(next);
        setSelected(nodes[0]?.id ?? "");
      }}>Remove component</Button>
    </fieldset>}
    {rule && component && <SignalPreview definition={spec} nodeId={rule.id} />}
    <StrategyVerification kind="structured" draft={spec} />
    {(["entry","exit"] as const).map(action=><label key={action}>{action} <select value={spec[action]}
      onChange={e=>change({...spec,[action]:e.target.value})}><option value="">Choose condition</option>
      {predicates.map(n=><option key={n.id}>{n.id}</option>)}</select></label>)}
    </div>}
  </section>;
}
