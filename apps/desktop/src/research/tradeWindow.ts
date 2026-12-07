export const tradeRowHeight = 44;
export const tradeWindowSize = 24;

export function tradeWindowOffset(scrollTop: number, total: number): number {
  const first = Math.min(Math.max(0, Math.floor(scrollTop / tradeRowHeight)), Math.max(0, total - 1));
  const stride = tradeWindowSize / 2;
  return Math.floor(Math.max(0, first - 2) / stride) * stride;
}
