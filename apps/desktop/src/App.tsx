import { useState } from "react";
import { Button, Panel } from "@quanta/desktop/ui";

export function App() {
  const [aboutOpen, setAboutOpen] = useState(false);

  return (
    <div className="shell">
      <a className="shell__skip" href="#workspace">Skip to workspace</a>
      <header className="shell__header">
        <span className="shell__brand">Quanta</span>
        <Button aria-controls="about-quanta" aria-expanded={aboutOpen}
          onClick={() => setAboutOpen((open) => !open)}>
          About Quanta
        </Button>
      </header>
      <main className="shell__workspace" id="workspace" tabIndex={-1} aria-labelledby="workspace-heading">
        <h1 id="workspace-heading">Workspace</h1>
        <Panel heading="Research session">
          <p>No research is open.</p>
        </Panel>
        <Panel heading="About Quanta" id="about-quanta" hidden={!aboutOpen}>
          <p>Quanta is a local workstation for historical spot market research and simulated orders.</p>
        </Panel>
      </main>
    </div>
  );
}
