import { createRoot } from "react-dom/client";
import { App } from "./App";
import { applyAppearance, readAppearance } from "./appearance/settings";
import "@quanta/desktop/tokens.css";
import "@quanta/desktop/controls.css";
import "./styles/shell.css";

const initialAppearance = readAppearance();
applyAppearance(document.documentElement, initialAppearance);
// The recovery boundary reports allowlisted codes instead of raw render errors.
createRoot(document.getElementById("root")!, { onCaughtError: () => {} })
  .render(<App initialAppearance={initialAppearance} />);
