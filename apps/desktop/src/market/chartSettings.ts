export const periods = [3, 5, 10, 20, 50, 100, 200];
export type View = "Candles" | "OHLC" | "Line" | "Area";
export const metricLabels = {
  sma: "Simple moving average",
  highest: "Highest close",
  lowest: "Lowest close",
  bollinger_upper: "Upper Bollinger band",
  bollinger_lower: "Lower Bollinger band",
};
export type Metric = keyof typeof metricLabels;
export type ChartSettings = {view: View; metric: Metric; period: number; volume: boolean; overlay: boolean};
export const defaults: ChartSettings = {view: "Candles", metric: "sma", period: 20, volume: true, overlay: true};

export function readSettings(key: string): ChartSettings | undefined {
  try {
    const data = JSON.parse(localStorage.getItem(key) ?? "null");
    if (data?.version === 1 && ["Candles","OHLC","Line","Area"].includes(data.view) &&
        Object.keys(metricLabels).includes(data.metric) && periods.includes(data.period) &&
        typeof data.volume === "boolean" && typeof data.overlay === "boolean") return data;
  } catch { /* A missing or unreadable preference falls back to defaults. */ }
}

export function saveSettings(key: string, settings: ChartSettings) {
  localStorage.setItem(key, JSON.stringify({...settings, version: 1}));
}
