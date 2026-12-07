import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import { Button, TextField } from "@quanta/desktop/ui";
import { isPaletteShortcut, matchCommands, type Command } from "./commands";
import "./palette.css";

export function CommandPalette({ run }: { run: (command: Command) => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const previousFocus = useRef<HTMLElement | null>(null);
  const [query, setQuery] = useState("");
  const [index, setIndex] = useState(0);
  const matches = matchCommands(query);
  const selected = matches[index];

  useEffect(() => {
    document.getElementById(selected ? `quanta-command-${selected.id}` : "")
      ?.scrollIntoView({ block: "nearest" });
  }, [selected]);

  function open() {
    const modal = dialog.current;
    if (!modal || modal.open) return;
    previousFocus.current = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    setQuery("");
    setIndex(0);
    modal.returnValue = "";
    modal.showModal();
    modal.querySelector("input")?.focus();
  }

  useEffect(() => {
    function invoke(event: globalThis.KeyboardEvent) {
      if (!isPaletteShortcut(event)) return;
      event.preventDefault();
      open();
    }
    window.addEventListener("keydown", invoke);
    return () => window.removeEventListener("keydown", invoke);
  }, []);

  function choose(command: Command) {
    dialog.current?.close("command");
    run(command);
  }

  function move(event: KeyboardEvent<HTMLInputElement>) {
    if (event.nativeEvent.isComposing || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
    if (event.key === "Enter" && selected) {
      event.preventDefault();
      choose(selected);
    } else if (matches.length > 0 && (event.key === "ArrowDown" || event.key === "ArrowUp")) {
      event.preventDefault();
      const direction = event.key === "ArrowDown" ? 1 : -1;
      setIndex((index + direction + matches.length) % matches.length);
    }
  }

  return (
    <>
      <Button ref={trigger} aria-haspopup="dialog" aria-keyshortcuts="Control+K" onClick={open}>
        Commands <kbd>Ctrl+K</kbd>
      </Button>
      <dialog ref={dialog} id="command-palette" className="command-palette" aria-labelledby="command-title"
        onClose={(event) => {
          if (event.currentTarget.returnValue === "command") return;
          const target = previousFocus.current;
          (target?.isConnected && target !== document.body ? target : trigger.current)?.focus();
        }}
        onCancel={(event) => { event.preventDefault(); event.currentTarget.close(); }}>
        <div className="command-palette__header">
          <h2 id="command-title">Command palette</h2>
          <Button onClick={() => dialog.current?.close()}>Close</Button>
        </div>
        <TextField label="Search commands" value={query} autoComplete="off"
          role="combobox" aria-autocomplete="list" aria-expanded={matches.length > 0}
          aria-controls="command-results" aria-activedescendant={selected && `quanta-command-${selected.id}`}
          onKeyDown={move} onChange={(event) => { setQuery(event.currentTarget.value); setIndex(0); }} />
        <ul role="listbox" aria-label="Matching commands" id="command-results" hidden={matches.length === 0}>
          {matches.map((command, row) => (
            <li key={command.id} role="option" id={`quanta-command-${command.id}`}
              aria-selected={row === index} onMouseDown={(event) => event.preventDefault()} onClick={() => choose(command)}>
              <span>{command.title}</span><span>{command.context}</span>
            </li>
          ))}
        </ul>
        {matches.length === 0 && <p role="status">No matching commands.</p>}
      </dialog>
    </>
  );
}
