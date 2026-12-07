import type { StrategyKind } from "./StrategyVersions";

export type WizardInput = { strategyId: string; fast: string; slow: string; quantity: string; lookback: string };
export type PythonDraft = { source: string; manifest: string; parent_id?: string };
export type StructuredExample = Record<string, unknown> & { nodes: { id: string }[] };
export type WizardDraft =
  | { kind: "structured"; draft: { definition: StructuredExample } }
  | { kind: "programmatic"; draft: PythonDraft };

export const pythonStarter = "def on_close(context):\n    return None\n";

export function pythonManifest(id: string, lookback: number): string {
  return JSON.stringify({ schema: 1, id, timeframe: "1m", lookback_bars: lookback, parameters: {} }, null, 2);
}

function positiveInteger(value: string, label: string, maximum: number): number {
  const number = Number(value);
  if (!/^\d+$/.test(value) || !Number.isSafeInteger(number) || number < 1 || number > maximum) {
    throw new Error(`${label} must be a whole number from 1 to ${maximum.toLocaleString("en-US")}.`);
  }
  return number;
}

export function buildWizardDraft(kind: StrategyKind, input: WizardInput, example: StructuredExample): WizardDraft {
  const { strategyId } = input;
  if (!/^[a-z][a-z0-9_-]{0,47}$/.test(strategyId)) {
    throw new Error("Use a lowercase strategy ID starting with a letter. Letters, digits, hyphens and underscores are allowed.");
  }
  if (kind === "programmatic") {
    const lookback = positiveInteger(input.lookback, "Lookback", 512);
    return { kind, draft: { source: pythonStarter, manifest: pythonManifest(strategyId, lookback) } };
  }
  const fast = positiveInteger(input.fast, "Short period", 512);
  const slow = positiveInteger(input.slow, "Long period", 512);
  const quantity = positiveInteger(input.quantity, "Order size", Number.MAX_SAFE_INTEGER);
  if (fast >= slow) throw new Error("The short period must be smaller than the long period.");
  const nodes = example.nodes.map(node => node.id === "short" ? { ...node, period: fast }
    : node.id === "long" ? { ...node, period: slow } : { ...node });
  return { kind, draft: { definition: { ...example, id: strategyId, allocation: { quantity_atoms: quantity }, nodes } } };
}
