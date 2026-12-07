import { Button, Panel, StatusMessage } from "@quanta/desktop/ui";
import { defaultAppearance, densities, isDensity, isTheme, themes, type Appearance } from "./settings";

type AppearancePanelProps = {
  hidden: boolean;
  appearance: Appearance;
  saveFailed: boolean;
  onChange: (appearance: Appearance) => void;
};

export function AppearancePanel({ hidden, appearance, saveFailed, onChange }: AppearancePanelProps) {
  return (
    <Panel heading="Appearance" id="appearance-settings" tabIndex={-1} hidden={hidden}>
      <div className="appearance-fields">
        <div className="quanta-field">
          <label htmlFor="appearance-theme">Theme</label>
          <select id="appearance-theme" className="quanta-input" value={appearance.theme} onChange={(event) => {
            const theme = event.currentTarget.value;
            if (isTheme(theme)) onChange({ ...appearance, theme });
          }}>
            {Object.entries(themes).map(([id, label]) => <option key={id} value={id}>{label}</option>)}
          </select>
        </div>
        <div className="quanta-field">
          <label htmlFor="appearance-density">Density</label>
          <select id="appearance-density" className="quanta-input" value={appearance.density} onChange={(event) => {
            const density = event.currentTarget.value;
            if (isDensity(density)) onChange({ ...appearance, density });
          }}>
            {Object.entries(densities).map(([id, label]) => <option key={id} value={id}>{label}</option>)}
          </select>
        </div>
        <Button onClick={() => onChange(defaultAppearance)}>Reset appearance</Button>
      </div>
      {saveFailed && <StatusMessage tone="warning">Appearance changed for this session. Preferences could not be saved.</StatusMessage>}
    </Panel>
  );
}
