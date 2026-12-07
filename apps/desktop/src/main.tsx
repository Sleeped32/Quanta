import { createRoot } from "react-dom/client";
import { App } from "./App";
import { applyAppearance, readAppearance } from "./appearance/settings";
import "@quanta/desktop/tokens.css";
import "@quanta/desktop/controls.css";
import "./styles/shell.css";

const initialAppearance = readAppearance();
applyAppearance(document.documentElement, initialAppearance);
createRoot(document.getElementById("root")!).render(<App initialAppearance={initialAppearance} />);
