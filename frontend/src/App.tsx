import { useEffect, useState } from "react";

import type { ApiClient } from "./api";
import { CatalogPanel } from "./CatalogPanel";
import { DecksPanel } from "./DecksPanel";
import { HistoryPanel } from "./HistoryPanel";
import { MatchScreen } from "./MatchScreen";
import { StatsPanel } from "./StatsPanel";

type BackendStatus = "checking" | "connected" | "unreachable";

const STATUS_TEXT: Record<BackendStatus, string> = {
  checking: "Conectando con el backend…",
  connected: "Backend conectado",
  unreachable: "No se pudo conectar con el backend",
};

const SCREENS = [
  { id: "match", label: "Partida" },
  { id: "history", label: "Historial" },
  { id: "stats", label: "Estadísticas" },
  { id: "decks", label: "Mazos" },
  { id: "catalog", label: "Catálogo" },
] as const;

type ScreenId = (typeof SCREENS)[number]["id"];

export function App({ api }: { api: ApiClient }) {
  const [status, setStatus] = useState<BackendStatus>("checking");
  const [screen, setScreen] = useState<ScreenId>("match");

  useEffect(() => {
    api.getHealth().then(
      () => setStatus("connected"),
      () => setStatus("unreachable"),
    );
  }, [api]);

  return (
    <main className="app">
      <header className="app-header">
        <h1 className="app-title">Shadowverse RankTracker</h1>
        <nav className="tabs">
          {SCREENS.map((entry) => (
            <button
              key={entry.id}
              type="button"
              aria-current={screen === entry.id ? "page" : undefined}
              onClick={() => setScreen(entry.id)}
            >
              {entry.label}
            </button>
          ))}
        </nav>
        <p role={status === "unreachable" ? "alert" : undefined} className={`backend-status is-${status}`}>
          {STATUS_TEXT[status]}
        </p>
      </header>

      {screen === "match" && <MatchScreen api={api} />}
      {screen === "history" && <HistoryPanel api={api} />}
      {screen === "stats" && <StatsPanel api={api} />}
      {screen === "decks" && <DecksPanel api={api} />}
      {screen === "catalog" && <CatalogPanel api={api} />}
    </main>
  );
}
