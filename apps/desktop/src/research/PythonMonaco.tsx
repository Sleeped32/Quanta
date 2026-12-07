import { useEffect, useRef } from "react";
import * as monaco from "monaco-editor/editor/editor.api.js";
import "monaco-editor/features/codicon/register.js";
import "monaco-editor/features/find/register.js";
import "monaco-editor/languages/definitions/python/register.js";
import EditorWorker from "monaco-editor/editor/editor.worker.js?worker&inline";

self.MonacoEnvironment = {
  getWorker: () => new EditorWorker({ name: "quanta-python-editor" }),
};

export type SourceDiagnostic = { error: string; line: number; column: number };

export default function PythonMonaco({ source, onChange, diagnostic }: {
  source: string;
  onChange: (value: string) => void;
  diagnostic?: SourceDiagnostic;
}) {
  const host = useRef<HTMLDivElement>(null);
  const model = useRef<monaco.editor.ITextModel | null>(null);
  const initialSource = useRef(source);
  const applyingUpdate = useRef(false);

  useEffect(() => {
    if (!host.current) return;
    const text = monaco.editor.createModel(initialSource.current, "python");
    const editor = monaco.editor.create(host.current, {
      model: text,
      automaticLayout: true,
      ariaLabel: "Python strategy source",
      theme: "vs-dark",
      minimap: { enabled: false },
      wordWrap: "on",
      tabSize: 4,
      insertSpaces: true,
      scrollBeyondLastLine: false,
      unusualLineTerminators: "off",
    });
    const changes = text.onDidChangeContent(() => {
      if (!applyingUpdate.current) onChange(text.getValue());
    });
    model.current = text;
    return () => {
      changes.dispose();
      editor.dispose();
      text.dispose();
      model.current = null;
    };
  }, [onChange]);

  useEffect(() => {
    if (model.current && model.current.getValue() !== source) {
      applyingUpdate.current = true;
      try { model.current.setValue(source); } finally { applyingUpdate.current = false; }
    }
  }, [source]);

  useEffect(() => {
    const text = model.current;
    if (!text) return;
    const position = diagnostic && text.validatePosition({
      lineNumber: diagnostic.line,
      column: diagnostic.column,
    });
    monaco.editor.setModelMarkers(text, "quanta-python", !position || !diagnostic ? [] : [{
      severity: monaco.MarkerSeverity.Error,
      message: diagnostic.error,
      startLineNumber: position.lineNumber,
      endLineNumber: position.lineNumber,
      startColumn: position.column,
      endColumn: Math.min(position.column + 1, text.getLineMaxColumn(position.lineNumber)),
    }]);
  }, [diagnostic]);

  return <div className="python-source__editor" ref={host} />;
}
