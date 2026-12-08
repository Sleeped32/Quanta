import { Button } from "@quanta/desktop/ui";

const regimeFields = [
  { key: "candles", label: "Candles", min: 1, max: 10_000 },
  { key: "trendBps", label: "Trend (bps)", min: -9_000, max: 20_000 },
  { key: "volatilityBps", label: "Volatility (bps)", min: 0, max: 2_500 },
  { key: "gapBefore", label: "Missing minutes before regime", min: 0, max: 1_440 },
] as const;

type RegimeField = (typeof regimeFields)[number]["key"];
export type RegimeDraft = Record<RegimeField, string> & { id: number };

export const initialRegimes: RegimeDraft[] = [
  { id: 1, candles: "120", trendBps: "1000", volatilityBps: "100", gapBefore: "0" },
  { id: 2, candles: "120", trendBps: "-1200", volatilityBps: "400", gapBefore: "0" },
];

export function prepareRegimes(regimes: RegimeDraft[]) {
  const valid = regimes.every(regime => regimeFields.every(({ key, min, max }) => {
    const value = Number(regime[key]);
    return regime[key] !== "" && Number.isInteger(value) && value >= min && value <= max;
  }));
  const candles = regimes.reduce((total, regime) => total + Number(regime.candles), 0);
  if (!valid || candles > 10_000) return;
  return {
    candles,
    regimes: regimes.map(({ candles, trendBps, volatilityBps, gapBefore }) => ({
      candles: Number(candles), trendBps: Number(trendBps),
      volatilityBps: Number(volatilityBps), gapBefore: Number(gapBefore),
    })),
  };
}

export function ScenarioRegimes({ regimes, disabled, onChange }: {
  regimes: RegimeDraft[];
  disabled: boolean;
  onChange: (regimes: RegimeDraft[]) => void;
}) {
  function remove(index: number) {
    const remaining = regimes.filter((_, row) => row !== index);
    onChange(remaining.map((regime, row) => row === 0 ? { ...regime, gapBefore: "0" } : regime));
  }

  return <div>
    {regimes.map((regime, index) => <fieldset key={regime.id}>
      <legend>Regime {index + 1}</legend>
      <div className="appearance-fields">
        {regimeFields.filter(({ key }) => index > 0 || key !== "gapBefore").map(({ key, label, min, max }) =>
          <label key={key}>{label}{" "}
            <input type="number" min={min} max={max} value={regime[key]} disabled={disabled}
              onChange={event => {
                const value = event.currentTarget.value;
                onChange(regimes.map(item => item.id === regime.id ? { ...item, [key]: value } : item));
              }} />
          </label>
        )}
        {regimes.length > 2 && <Button disabled={disabled}
          aria-label={`Remove regime ${index + 1}`} onClick={() => remove(index)}>Remove</Button>}
      </div>
    </fieldset>)}
    <Button disabled={disabled || regimes.length === 8} onClick={() => onChange([
      ...regimes, { id: regimes[regimes.length - 1].id + 1, candles: "120", trendBps: "0", volatilityBps: "200", gapBefore: "0" },
    ])}>Add regime</Button>
  </div>;
}
