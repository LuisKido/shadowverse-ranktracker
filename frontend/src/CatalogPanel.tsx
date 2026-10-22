import { useEffect, useState } from "react";

import { ApiError, type ApiClient, type CatalogSummary } from "./api";

function describeError(error: unknown): string {
  return error instanceof ApiError ? error.message : "Ocurrió un error inesperado.";
}

export function CatalogPanel({ api }: { api: ApiClient }) {
  const [summary, setSummary] = useState<CatalogSummary | null>(null);
  const [syncing, setSyncing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.getCatalog().then(setSummary, (failure) => setError(describeError(failure)));
  }, [api]);

  async function sync() {
    setSyncing(true);
    setError(null);
    try {
      setSummary(await api.syncCatalog());
    } catch (failure) {
      setError(describeError(failure));
    } finally {
      setSyncing(false);
    }
  }

  return (
    <section className="catalog-screen">
      <h2 className="screen-title">Catálogo</h2>
      <div className="panel">
      {summary && (
        <p className="catalog-summary">
          <span className="count">{summary.card_count} Cartas</span>
          <span className="muted">
            {summary.last_synced_at
              ? `Actualizado el ${new Date(summary.last_synced_at).toLocaleString("es-419")}`
              : "Nunca actualizado"}
          </span>
        </p>
      )}
      <button type="button" className="button primary" onClick={sync} disabled={syncing}>
        {syncing ? "Actualizando…" : "Actualizar catálogo"}
      </button>
      </div>
      {error && (
        <p role="alert" className="notice danger">
          {error}
        </p>
      )}
    </section>
  );
}
