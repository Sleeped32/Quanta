import { invoke, isTauri } from "@tauri-apps/api/core";
import { Component, useEffect, useRef, useState, type ReactNode } from "react";
import { Button, Panel, StatusMessage } from "@quanta/desktop/ui";
import { failureFor, type Failure } from "./failures";

async function record(code: Failure): Promise<number | undefined> {
  if (!isTauri()) return;
  try {
    return await invoke<number>("report_ui_failure", { code });
  } catch {
    return undefined;
  }
}

function FailureMessage({ code, id }: { code: Failure; id?: number }) {
  const failure = failureFor(code);
  return (
    <StatusMessage tone="danger" urgent>
      <strong>{failure.title}</strong> {failure.recovery}
      {id !== undefined && <> Diagnostic #{id}.</>}
    </StatusMessage>
  );
}

export function UnexpectedFailure() {
  const [notice, setNotice] = useState<{ id?: number }>();
  const active = useRef(false);
  const noticeVersion = useRef(0);
  useEffect(() => {
    function notify(event: Event) {
      event.preventDefault();
      if (event instanceof PromiseRejectionEvent && event.reason instanceof Error &&
          event.reason.name === "Canceled" && event.reason.message === "Canceled") return;
      if (active.current) return;
      active.current = true;
      const version = ++noticeVersion.current;
      setNotice({});
      void record("uiOperationFailed").then((id) => {
        if (version === noticeVersion.current && id !== undefined) setNotice({ id });
      });
    }
    window.addEventListener("error", notify);
    window.addEventListener("unhandledrejection", notify);
    return () => {
      noticeVersion.current++;
      window.removeEventListener("error", notify);
      window.removeEventListener("unhandledrejection", notify);
    };
  }, []);

  if (!notice) return null;
  return (
    <div className="shell__failure">
      <FailureMessage code="uiOperationFailed" id={notice.id} />
      <Button onClick={() => {
        noticeVersion.current++;
        active.current = false;
        setNotice(undefined);
      }}>Dismiss</Button>
    </div>
  );
}

export class AppRecovery extends Component<{ children: ReactNode }, { failed: boolean; id?: number }> {
  state: { failed: boolean; id?: number } = { failed: false };
  private failure = 0;

  static getDerivedStateFromError() {
    return { failed: true, id: undefined };
  }

  componentDidCatch() {
    const version = ++this.failure;
    void record("uiRenderFailed").then((id) => {
      if (version === this.failure && id !== undefined) this.setState({ id });
    });
  }

  render() {
    if (!this.state.failed) return this.props.children;
    return (
      <main className="shell__workspace">
        <Panel heading="Workspace recovery">
          <FailureMessage code="uiRenderFailed" id={this.state.id} />
          <Button autoFocus onClick={() => {
            this.failure++;
            this.setState({ failed: false, id: undefined });
          }}>Restore workspace</Button>
        </Panel>
      </main>
    );
  }
}
