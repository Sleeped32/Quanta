export const fixtureSizes = [10_000, 100_000, 500_000, 1_000_000] as const;
export type FixtureSize = (typeof fixtureSizes)[number];
export const windowLimit = 2_000;
export const firstTime = 1_704_067_200;
export const stepSeconds = 60;

const stride = 7;
const chunkSize = 32_768;

export async function makeFixture(count: FixtureSize, signal: AbortSignal) {
  const values = new Float64Array(count * stride);
  let seed = 0xc0ffee;
  let close = 100;
  let ema = close;
  let peak = close;
  const random = () => {
    seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
    return seed / 4294967296;
  };

  for (let start = 0; start < count; start += chunkSize) {
    signal.throwIfAborted();
    const end = Math.min(start + chunkSize, count);
    for (let index = start; index < end; index++) {
      const open = close;
      close = 100 + 11 * Math.sin(index / 263) + 5 * Math.sin(index / 31) + random() * 3;
      ema += (close - ema) * (2 / 21);
      peak = Math.max(peak, close);
      const offset = index * stride;
      values[offset] = open;
      values[offset + 1] = Math.max(open, close) + random();
      values[offset + 2] = Math.min(open, close) - random();
      values[offset + 3] = close;
      values[offset + 4] = 25 + random() * 175;
      values[offset + 5] = ema;
      values[offset + 6] = (close / peak - 1) * 100;
    }
    if (end < count) {
      await new Promise<void>((resolve) => setTimeout(resolve, 0));
    }
  }
  return { count, values, fingerprint: seed.toString(16).padStart(8, "0") };
}

export type ChartFixture = Awaited<ReturnType<typeof makeFixture>>;

export function readWindow(fixture: ChartFixture, end: number) {
  const stop = Math.max(0, Math.min(end, fixture.count));
  const start = Math.max(0, stop - windowLimit);
  return Array.from({ length: stop - start }, (_, position) => {
    const index = start + position;
    const offset = index * stride;
    const values = fixture.values;
    return {
      time: firstTime + index * stepSeconds,
      open: values[offset],
      high: values[offset + 1],
      low: values[offset + 2],
      close: values[offset + 3],
      volume: values[offset + 4],
      ema: values[offset + 5],
      drawdown: values[offset + 6],
    };
  });
}
