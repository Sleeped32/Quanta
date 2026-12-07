export const APPEARANCE_KEY = "quanta.desktop.appearance";

export const themes = {
  "nord-research": "Nord Research",
  "nord-research-light": "Nord Research Light",
} as const;

export const densities = {
  comfortable: "Comfortable",
  compact: "Compact",
} as const;

type Theme = keyof typeof themes;
type Density = keyof typeof densities;
export type Appearance = Readonly<{ version: 1; theme: Theme; density: Density }>;

export const defaultAppearance: Appearance = Object.freeze({
  version: 1,
  theme: "nord-research",
  density: "comfortable",
});

export function isTheme(value: unknown): value is Theme {
  return typeof value === "string" && Object.prototype.hasOwnProperty.call(themes, value);
}

export function isDensity(value: unknown): value is Density {
  return typeof value === "string" && Object.prototype.hasOwnProperty.call(densities, value);
}

function browserStorage(): Storage | null {
  try {
    return globalThis.localStorage ?? null;
  } catch {
    return null;
  }
}

export function readAppearance(storage: Pick<Storage, "getItem"> | null = browserStorage()): Appearance {
  try {
    const raw = storage?.getItem(APPEARANCE_KEY);
    if (!raw || raw.length > 2048) return defaultAppearance;
    const value: unknown = JSON.parse(raw);
    if (typeof value !== "object" || value === null || Array.isArray(value) ||
      !("version" in value) || value.version !== 1) return defaultAppearance;
    const theme = "theme" in value ? value.theme : undefined;
    const density = "density" in value ? value.density : undefined;
    return {
      version: 1,
      theme: isTheme(theme) ? theme : defaultAppearance.theme,
      density: isDensity(density) ? density : defaultAppearance.density,
    };
  } catch {
    return defaultAppearance;
  }
}

export function writeAppearance(
  appearance: Appearance,
  storage: Pick<Storage, "setItem"> | null = browserStorage(),
): boolean {
  if (!storage) return false;
  try {
    storage.setItem(APPEARANCE_KEY, JSON.stringify(appearance));
    return true;
  } catch {
    return false;
  }
}

export function applyAppearance(root: Pick<HTMLElement, "dataset">, appearance: Appearance): void {
  root.dataset.theme = appearance.theme;
  root.dataset.density = appearance.density;
}
