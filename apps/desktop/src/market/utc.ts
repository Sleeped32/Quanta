export function readUtc(input: string): number {
  const value = input.trim().replace(" ", "T");
  if (!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2})?$/.test(value)) return NaN;
  const timestamp = value.length === 16 ? `${value}:00` : value;
  const ms = Date.parse(`${timestamp}Z`);
  return Number.isFinite(ms) && new Date(ms).toISOString().startsWith(timestamp) ? ms : NaN;
}
