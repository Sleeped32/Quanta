export type PreviewValue = string | boolean | null;
export type Observation = {
  open_ms: number;
  available_ms: number;
  state: "late" | "unavailable" | "value";
  value: PreviewValue;
  inputs: Record<string, PreviewValue>;
};

const candleDurationMs = 60_000;

export function signalTrace(rows: Observation[], port?: string) {
  const values = rows.map(row => port === undefined ? row.value : row.inputs[port] ?? null);
  const points = values.map(value => value === null ? null : Number(value));
  const connects = rows.map((row, index) =>
    index > 0 && points[index - 1] !== null && points[index] !== null &&
    row.open_ms === rows[index - 1].open_ms + candleDurationMs
  );
  return {points, connects, boolean: values.some(value => typeof value === "boolean")};
}
