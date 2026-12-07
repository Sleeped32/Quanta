import { useState } from "react";
import { createRoot } from "react-dom/client";
import { Button, CheckboxField, Panel, StatusMessage, TextField } from "@quanta/desktop/ui";
import "@quanta/desktop/tokens.css";
import "@quanta/desktop/controls.css";
import "./fixture.css";

function Fixture() {
  const [submissions, setSubmissions] = useState(0);
  const [checked, setChecked] = useState(false);
  const [name, setName] = useState("");
  const invalid = name.trim() === "";

  return (
    <Panel heading="Research settings">
      <form className="fixture-form" onSubmit={(event) => {
        event.preventDefault();
        setSubmissions((count) => count + 1);
      }}>
        <Button id="apply" type="submit" busy={submissions > 0} tone="primary">Apply</Button>
        <Button id="disabled" disabled>Unavailable</Button>
        <TextField
          id="name"
          label="Workspace name"
          hint="Used in the workspace list."
          error={invalid ? "Enter a workspace name." : undefined}
          value={name}
          onChange={(event) => setName(event.currentTarget.value)}
        />
        <CheckboxField
          id="remember"
          label="Remember layout"
          checked={checked}
          onChange={(event) => setChecked(event.currentTarget.checked)}
        />
        <StatusMessage tone={invalid ? "danger" : "success"}>
          {invalid ? "Workspace name is missing." : "Workspace name is valid."}
        </StatusMessage>
        <output id="submission-count" aria-live="off">{submissions}</output>
      </form>
    </Panel>
  );
}

createRoot(document.getElementById("root")!).render(<Fixture />);
