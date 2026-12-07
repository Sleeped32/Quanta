import { useEffect, useState, type ChangeEvent } from "react";
import { getCurrentWindow } from "@tauri-apps/api/window";

interface FileSelection {
  name: string;
  size: number;
}

interface ViewportState {
  width: number;
  height: number;
  dpr: number;
}

function readViewport(): ViewportState {
  return {
    width: window.innerWidth,
    height: window.innerHeight,
    dpr: window.devicePixelRatio,
  };
}

function App() {
  const [viewport, setViewport] = useState(readViewport);
  const [focused, setFocused] = useState(() => document.hasFocus());
  const [fileSelection, setFileSelection] = useState<FileSelection | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const updateViewport = () => setViewport(readViewport());
    const handleFocus = () => setFocused(true);
    const handleBlur = () => setFocused(false);
    const currentResolution = () =>
      window.matchMedia(`(resolution: ${window.devicePixelRatio}dppx)`);
    let resolution = currentResolution();

    function handleResolutionChange() {
      // A Wayland scale change can leave the viewport's CSS size unchanged.
      resolution.removeEventListener("change", handleResolutionChange);
      resolution = currentResolution();
      resolution.addEventListener("change", handleResolutionChange);
      updateViewport();
    }

    window.addEventListener("resize", updateViewport);
    window.addEventListener("focus", handleFocus);
    window.addEventListener("blur", handleBlur);
    resolution.addEventListener("change", handleResolutionChange);

    return () => {
      window.removeEventListener("resize", updateViewport);
      window.removeEventListener("focus", handleFocus);
      window.removeEventListener("blur", handleBlur);
      resolution.removeEventListener("change", handleResolutionChange);
    };
  }, []);

  const requestFullscreen = async (fullscreen: boolean) => {
    try {
      await getCurrentWindow().setFullscreen(fullscreen);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  };

  const handleFileChange = (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (file) {
      setFileSelection({ name: file.name, size: file.size });
    }
    // Cancelling the chooser leaves the previous selection intact.
  };

  return (
    <main className="screen">
      <h1>Quanta Lab</h1>
      <p className="subtitle">P0-02 &mdash; Tauri window &amp; Wayland validation</p>

      {error && (
        <p role="alert" className="error">
          Error: {error}
        </p>
      )}

      <section className="panel" aria-label="Window controls">
        <div className="window-actions">
          <button
            type="button"
            className="control"
            onClick={() => requestFullscreen(true)}
          >
            Enter fullscreen
          </button>
          <button
            type="button"
            className="control"
            onClick={() => requestFullscreen(false)}
          >
            Exit fullscreen
          </button>
        </div>

        <label className="field" htmlFor="clipboard-source">
          <span className="field-label">Clipboard source</span>
          <input
            id="clipboard-source"
            type="text"
            defaultValue="Select this text and press Ctrl+C"
          />
        </label>

        <label className="field" htmlFor="clipboard-destination">
          <span className="field-label">Clipboard destination</span>
          <input
            id="clipboard-destination"
            type="text"
            placeholder="Focus here and press Ctrl+V"
          />
        </label>

        <label className="field" htmlFor="file-input">
          <span className="field-label">Choose file</span>
          <input
            id="file-input"
            type="file"
            onChange={handleFileChange}
          />
        </label>
      </section>

      <section className="panel" aria-label="Window state">
        <dl className="state">
          <div className="state-row">
            <dt>Viewport width</dt>
            <dd>{viewport.width}px</dd>
          </div>
          <div className="state-row">
            <dt>Viewport height</dt>
            <dd>{viewport.height}px</dd>
          </div>
          <div className="state-row">
            <dt>Device pixel ratio</dt>
            <dd>{viewport.dpr}</dd>
          </div>
          <div className="state-row">
            <dt>Webview focus</dt>
            <dd>{focused ? "Focused" : "Unfocused"}</dd>
          </div>
        </dl>
      </section>

      <section className="panel" aria-label="Selected file">
        <p className="file-result">
          {fileSelection
            ? `Selected: ${fileSelection.name} (${fileSelection.size} bytes)`
            : "No file selected."}
        </p>
      </section>
    </main>
  );
}

export default App;
