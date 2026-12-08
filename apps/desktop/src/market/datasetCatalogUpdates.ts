import { useEffect, useState } from "react";

const catalogUpdateEvent = "quanta:dataset-catalog-update";

export function notifyDatasetCatalogUpdated() {
  window.dispatchEvent(new Event(catalogUpdateEvent));
}

export function useDatasetCatalogRevision() {
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    const onUpdate = () => setRevision(current => current + 1);
    window.addEventListener(catalogUpdateEvent, onUpdate);
    return () => window.removeEventListener(catalogUpdateEvent, onUpdate);
  }, []);
  return revision;
}
