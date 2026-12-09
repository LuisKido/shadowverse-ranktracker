import { useEffect } from "react";

/** Calls `load` now and every `ms` while mounted (and again whenever `load` changes). */
export function usePolling(load: () => void, ms: number): void {
  useEffect(() => {
    load();
    const timer = setInterval(load, ms);
    return () => clearInterval(timer);
  }, [load, ms]);
}
