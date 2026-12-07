import { invoke, isTauri } from "@tauri-apps/api/core";
import { useEffect, useState } from "react";
import { Panel, StatusMessage } from "@quanta/desktop/ui";

export function CatalogPanel() {
  const [status, setStatus] = useState<number | "unavailable">();
  const native = isTauri();
  useEffect(() => {
    if (!native) return;
    let disposed = false;
    void invoke<number>("catalog_version").then(
      (version) => { if (!disposed) setStatus(version); },
      () => { if (!disposed) setStatus("unavailable"); },
    );
    return () => { disposed = true; };
  }, [native]);

  return (
    <Panel heading="Local catalog">
      <StatusMessage tone={status === "unavailable" ? "warning" : "info"}>
        {!native ? "Open the desktop application to use the local catalog."
          : status === "unavailable" ? "Quanta could not open the local catalog. Check app data permissions or restore a verified copy."
          : status ? `SQLite catalog ready · schema ${status}` : "Opening the local catalog…"}
      </StatusMessage>
    </Panel>
  );
}
