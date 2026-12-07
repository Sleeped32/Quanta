import { getCurrentWindow } from "@tauri-apps/api/window";
import { Component, type ReactNode } from "react";
import Workspace, { DetachedInspector } from "./Workspace";

interface ErrorBoundaryState {
  error: Error | null;
}

class ViewErrorBoundary extends Component<
  { children: ReactNode },
  ErrorBoundaryState
> {
  state: ErrorBoundaryState = { error: null };

  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return { error };
  }

  render() {
    if (this.state.error) {
      return (
        <main className="fatal-screen">
          <p className="eyebrow">QUANTA LAB</p>
          <h1>View unavailable</h1>
          <p role="alert" className="error">
            {this.state.error.message}
          </p>
          <p>Restart the native application to rebuild the workspace.</p>
        </main>
      );
    }
    return this.props.children;
  }
}

function WindowView() {
  const label = getCurrentWindow().label;
  if (label === "inspector") {
    return <DetachedInspector />;
  }
  if (label === "main") {
    return <Workspace />;
  }
  return (
    <main className="fatal-screen">
      <h1>Unsupported window</h1>
      <p role="alert" className="error">
        Quanta Lab does not provide a view for the window label “{label}”.
      </p>
    </main>
  );
}

export default function App() {
  return (
    <ViewErrorBoundary>
      <WindowView />
    </ViewErrorBoundary>
  );
}
