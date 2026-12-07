import { createRoot } from "react-dom/client";
import { App } from "./App";
import "@quanta/desktop/tokens.css";
import "@quanta/desktop/controls.css";
import "./styles/shell.css";

createRoot(document.getElementById("root")!).render(<App />);
