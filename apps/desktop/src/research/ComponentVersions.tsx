import { useEffect, useState } from "react";
import { Button } from "@quanta/desktop/ui";
import type { ComponentMetadata } from "./ComponentExplanation";
import { library, libraryError } from "./StrategyVersions";

type PortType = "number" | "boolean";
export type Parameter = { min: number; max: number; default?: number };
export type ComponentDeclaration = {
  id: string; version: number; inputs: Record<string, PortType>; output: PortType;
  parameters: Record<string, Parameter>; warmup_bars: number;
  source_sha256: string; dependencies_sha256: string; metadata?: ComponentMetadata;
};
export type ComponentVersion = { id: string; definition: ComponentDeclaration };
const pageSize = 16;
const starter = JSON.stringify({
  id: "custom-offset", version: 1, inputs: { price: "number" }, output: "number", warmup_bars: 1,
  parameters: { amount: { min: 0, max: 100000000, default: 0 } },
}, null, 2);

export function componentVersions(offset: number): Promise<{ components: ComponentVersion[] }> {
  return library({ op: "list_component_versions", offset });
}

export function ComponentVersions({ source, edit, refresh }: {
  source: string; edit: (text: string) => void; refresh: (id: string) => void;
}) {
  const [manifest, setManifest] = useState(starter);
  const [status, setStatus] = useState("");
  const [catalog, setCatalog] = useState<ComponentVersion[]>([]);
  const [selected, setSelected] = useState("");
  const [offset, setOffset] = useState(0);
  const [published, setPublished] = useState("");
  const [expanded, setExpanded] = useState(false);
  useEffect(() => {
    if (!expanded) return;
    let active = true;
    void componentVersions(offset).then(({ components }) => {
      if (active) setCatalog(components);
    }, () => {
      if (active) setStatus("Published components unavailable.");
    });
    return () => { active = false; };
  }, [expanded, offset, published]);

  async function publish() {
    try {
      const version = await library<ComponentVersion>({ op: "publish_component", manifest, source });
      setPublished(version.id);
      setOffset(0);
      refresh(version.id);
      setStatus(`Published ${version.definition.id} v${version.definition.version}.`);
    } catch (error) { setStatus(libraryError(error, "Could not publish the component.")); }
  }

  async function load() {
    const version = catalog.find(item => item.id === selected);
    if (!version) return;
    try {
      const record = await library<ComponentVersion & { source: string }>({
        op: "load_component_version", component_id: version.definition.id, version: version.definition.version,
      });
      const manifest = { ...record.definition };
      delete (manifest as Partial<ComponentDeclaration>).source_sha256;
      delete (manifest as Partial<ComponentDeclaration>).dependencies_sha256;
      setManifest(JSON.stringify(manifest, null, 2));
      edit(record.source);
      setStatus("Component source loaded into the editor.");
    } catch (error) { setStatus(libraryError(error, "Could not load the component.")); }
  }

  function go(direction: number) {
    setSelected("");
    setOffset(page => page + direction * pageSize);
  }

  return <details onToggle={event => setExpanded(event.currentTarget.open)}>
    <summary>Python component revisions</summary>
    <label className="python-source__manifest">Component manifest
      <textarea value={manifest} rows={8} spellCheck={false} onChange={event => setManifest(event.target.value)} />
    </label>
    <Button onClick={() => void publish()}>Publish component</Button>
    <label>Published component <select value={selected} onChange={event => setSelected(event.target.value)}>
      <option value="">Choose component</option>
      {catalog.map(({ id, definition }) => <option key={id} value={id}>{definition.id} v{definition.version}</option>)}
    </select></label>
    <Button disabled={!selected} onClick={() => void load()}>Load component source</Button>
    {offset > 0 && <Button onClick={() => go(-1)}>Newer components</Button>}
    {catalog.length === pageSize && <Button onClick={() => go(1)}>Older components</Button>}
    {status && <p role="status">{status}</p>}
  </details>;
}
