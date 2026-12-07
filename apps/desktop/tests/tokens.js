const rootElement = document.documentElement;
const darkPanel = getComputedStyle(rootElement).getPropertyValue("--quanta-surface-panel").trim();
const light = new URLSearchParams(location.search).get("theme") === "light";
if (light) rootElement.dataset.theme = "nord-research-light";
const root = getComputedStyle(rootElement);
const value = (name) => root.getPropertyValue(`--quanta-${name}`).trim();
const node = (id) => document.getElementById(id);

function check(condition, message) {
  if (!condition) throw new Error(message);
}

function luminance(color) {
  check(/^#[\da-f]{6}$/i.test(color), `Expected a hex color, received ${color || "missing token"}`);
  const channels = color.slice(1).match(/../g).map((hex) => {
    const channel = parseInt(hex, 16) / 255;
    return channel <= 0.04045 ? channel / 12.92 : ((channel + 0.055) / 1.055) ** 2.4;
  });
  return channels[0] * 0.2126 + channels[1] * 0.7152 + channels[2] * 0.0722;
}

function contrast(foreground, background, minimum) {
  const pair = [luminance(value(foreground)), luminance(value(background))].sort((a, b) => b - a);
  const ratio = (pair[0] + 0.05) / (pair[1] + 0.05);
  check(ratio >= minimum, `${foreground} on ${background}: ${ratio.toFixed(2)} < ${minimum}`);
  return ratio;
}

try {
  const surfaces = ["surface-canvas", "surface-panel", "surface-raised", "surface-hover", "surface-selected"];
  const text = ["text", "text-muted", "text-disabled", "success", "warning", "danger", "info"];
  const charts = ["chart-up", "chart-down", "chart-series-1", "chart-series-2", "chart-series-3", "chart-series-4", "chart-axis"];
  const textRatios = [];
  const graphicsRatios = [];
  for (const surface of surfaces) {
    textRatios.push(...text.map((foreground) => contrast(foreground, surface, 4.5)));
    graphicsRatios.push(...["focus-ring", "border-control"].map((foreground) => contrast(foreground, surface, 3)));
  }
  for (const background of ["accent", "accent-hover", "accent-active"]) {
    textRatios.push(contrast("accent-text", background, 4.5));
  }
  graphicsRatios.push(...charts.map((series) => contrast(series, "surface-panel", 3)));
  check(root.colorScheme === (light ? "light" : "dark"), "The document color scheme does not match the theme");
  for (const [id, height, padding] of [["normal", 32, 16], ["compact", 28, 12], ["comfortable", 32, 16]]) {
    const element = node(id);
    element.style.minBlockSize = "var(--quanta-control-height)";
    element.style.blockSize = "var(--quanta-row-height)";
    element.style.padding = "var(--quanta-panel-padding)";
    element.style.fontFamily = "var(--quanta-font-ui)";
    element.style.fontSize = "var(--quanta-font-body)";
    element.style.fontVariantNumeric = "var(--quanta-numeric-variant)";
    element.style.outline = "var(--quanta-focus-width) solid var(--quanta-focus-ring)";
    element.style.outlineOffset = "var(--quanta-focus-offset)";
    const style = getComputedStyle(element);
    check(style.minBlockSize === `${height}px` && style.blockSize === `${height}px`,
      `Unexpected density for ${id}`);
    check(style.paddingTop === `${padding}px`, `Unexpected panel padding for ${id}`);
    check(style.fontSize === "14px" && style.fontFamily.includes("system-ui"), "Expected the default UI typography");
    check(style.fontVariantNumeric.includes("tabular-nums"), "Expected tabular numbers");
    check(style.outlineWidth === "2px" && style.outlineOffset === "2px", "Unexpected focus ring dimensions");
  }
  check(getComputedStyle(node("compact")).getPropertyValue("--quanta-surface-panel").trim() === darkPanel,
    "Explicit theme scope did not restore the Nord Research palette");
  const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
  for (const property of ["duration-fast", "duration-normal"]) {
    check(reduced ? value(property) === "0ms" : parseFloat(value(property)) > 0, `Unexpected motion token: ${property}`);
  }
  document.title = "Nord Research tokens passed";
  node("result").textContent = `PASS motion=${reduced ? "reduced" : "normal"} theme=${light ? "light" : "dark"} text≥${Math.min(...textRatios).toFixed(2)} graphics≥${Math.min(...graphicsRatios).toFixed(2)}`;
} catch (error) {
  document.title = "Nord Research tokens failed";
  node("result").textContent = `FAIL ${error.message}`;
}
