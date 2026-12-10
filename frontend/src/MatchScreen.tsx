import { useEffect, useState, type FormEvent } from "react";

import { ApiError, type ApiClient, type Deck, type LiveBoard, type LiveMulligan, type Match, type TurnOrder } from "./api";
import { className } from "./classes";
import { DetectedMatchRecorder } from "./DetectedMatchRecorder";
import { LiveMulliganPanel } from "./LiveMulliganPanel";
import { LivePanelBoundary } from "./LivePanelBoundary";
import { MatchRecorder } from "./MatchRecorder";
import { MulliganStep } from "./MulliganStep";

export function describeError(error: unknown): string {
  return error instanceof ApiError ? error.message : "Ocurrió un error inesperado.";
}

/** The mulligan comes first: a match that has not recorded anything yet opens on it. */
function startsOnMulligan(match: Match): boolean {
  return match.mulligan === null && match.events.length === 0 && match.current_turn.number === 1;
}

/** How often the screen asks for the match in progress: the detector may be recording it. */
export const POLL_MS = 2000;

export function MatchScreen({ api, pollMs = POLL_MS }: { api: ApiClient; pollMs?: number }) {
  const [match, setMatch] = useState<Match | null | undefined>(undefined);
  const [error, setError] = useState<string | null>(null);
  // null: decide from the match; true/false: the player opened or left the mulligan step.
  const [mulliganOpen, setMulliganOpen] = useState<boolean | null>(null);
  // The mulligan the detector sees before the match exists in the app.
  const [liveMulligan, setLiveMulligan] = useState<LiveMulligan | null>(null);
  // The coach's board of a detected match.
  const [liveBoard, setLiveBoard] = useState<LiveBoard | null>(null);

  useEffect(() => {
    api.getCurrentMatch().then(setMatch, (failure) => setError(describeError(failure)));
  }, [api]);

  // The detector writes through the same API: follow its changes without a reload.
  useEffect(() => {
    const timer = window.setInterval(() => {
      api.getCurrentMatch().then(
        (latest) =>
          setMatch((shown) => {
            if (shown === undefined) return shown;
            if (latest?.id !== shown?.id) setMulliganOpen(null);
            return JSON.stringify(latest) === JSON.stringify(shown) ? shown : latest;
          }),
        () => undefined, // a missed poll is retried on the next tick
      );
      api.getLiveMulligan().then(
        (latest) => setLiveMulligan((shown) => (JSON.stringify(latest) === JSON.stringify(shown) ? shown : latest)),
        () => undefined,
      );
      api.getLiveBoard().then(
        (latest) => setLiveBoard((shown) => (JSON.stringify(latest) === JSON.stringify(shown) ? shown : latest)),
        () => undefined,
      );
    }, pollMs);
    return () => window.clearInterval(timer);
  }, [api, pollMs]);

  if (error) return <p role="alert" className="notice danger">{error}</p>;
  if (match === undefined) return <p className="muted">Cargando…</p>;
  // While the detector sees a mulligan it will start the match itself: no form meanwhile.
  if (match === null && liveMulligan)
    return (
      <LivePanelBoundary name="el Mulligan en vivo" resetKey={liveMulligan}>
        <LiveMulliganPanel mulligan={liveMulligan} />
      </LivePanelBoundary>
    );
  if (match === null)
    return (
      <>
        <WaitingForMatch />
        <StartMatchForm
          api={api}
          onStarted={(started) => {
            setMulliganOpen(null);
            setMatch(started);
          }}
        />
      </>
    );
  // A detected match does not stop on the mulligan: the detector is already recording turns.
  if (mulliganOpen ?? (!match.detected && startsOnMulligan(match)))
    return (
      <MulliganStep
        api={api}
        match={match}
        onSaved={(saved) => {
          setMatch(saved);
          setMulliganOpen(false);
        }}
        onSkip={() => setMulliganOpen(false)}
      />
    );
  const props = {
    api,
    match,
    onChange: setMatch,
    onClosed: () => setMatch(null),
    onEditMulligan: () => setMulliganOpen(true),
  };
  if (!match.detected) return <MatchRecorder {...props} />;
  return <DetectedMatchRecorder {...props} board={liveBoard?.match_id === match.id ? liveBoard : null} />;
}

/** No match yet: the detector shows the mulligan here, then the match, by itself. */
function WaitingForMatch() {
  return (
    <section role="status" aria-label="Esperando Partida" className="panel waiting-for-match">
      <span className="waiting-dot" aria-hidden="true" />
      <div>
        <p className="waiting-title">Todavía no hay una Partida detectada</p>
        <p className="muted">
          Con la detección corriendo, cuando aparezca el Mulligan en el juego lo verás aquí con tus estadísticas, y luego la
          Partida se registra sola con la Lista elegida abajo.
        </p>
      </div>
    </section>
  );
}

function StartMatchForm({ api, onStarted }: { api: ApiClient; onStarted: (match: Match) => void }) {
  const [decks, setDecks] = useState<Deck[] | null>(null);
  const [deckListId, setDeckListId] = useState<number | null>(null);
  // No default: the turn order changes every statistic, so it must be a conscious choice.
  const [turnOrder, setTurnOrder] = useState<TurnOrder | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([api.listDecks(), api.getMatchDefaults()]).then(([loaded, defaults]) => {
      setDecks(loaded);
      const lists = loaded.map((deck) => deck.current_list.id);
      setDeckListId(defaults.deck_list_id !== null && lists.includes(defaults.deck_list_id) ? defaults.deck_list_id : (lists[0] ?? null));
    }, (failure) => setError(describeError(failure)));
  }, [api]);

  /** Remembered in the app: the detector records the next match with this list. */
  function choose(id: number) {
    setDeckListId(id);
    api.chooseDeckList(id).catch((failure) => setError(describeError(failure)));
  }

  async function start(event: FormEvent) {
    event.preventDefault();
    if (deckListId === null || turnOrder === null) return;
    setError(null);
    try {
      onStarted(await api.startMatch(deckListId, turnOrder));
    } catch (failure) {
      setError(describeError(failure));
    }
  }

  if (decks === null) return error ? <p role="alert" className="notice danger">{error}</p> : <p className="muted">Cargando…</p>;
  if (decks.length === 0)
    return (
      <div className="panel start-form">
        <p>Primero importa un Mazo en la pestaña Mazos.</p>
      </div>
    );

  return (
    <form onSubmit={start} className="panel start-form">
      <h2 className="screen-title">Nueva Partida</h2>
      <label className="field">
        Lista
        <select value={deckListId ?? ""} onChange={(event) => choose(Number(event.target.value))}>
          {decks.map((deck) => (
            <option key={deck.current_list.id} value={deck.current_list.id}>
              {deck.name} · {className(deck.class_id)}
            </option>
          ))}
        </select>
      </label>
      <fieldset className="choice-group">
        <legend>Orden de turno</legend>
        <div className="segmented">
          <label className="choice">
            <input type="radio" name="turn-order" checked={turnOrder === "first"} onChange={() => setTurnOrder("first")} />
            <span>Primero</span>
          </label>
          <label className="choice">
            <input type="radio" name="turn-order" checked={turnOrder === "second"} onChange={() => setTurnOrder("second")} />
            <span>Segundo</span>
          </label>
        </div>
      </fieldset>
      <button type="submit" className="button primary large" disabled={turnOrder === null}>
        Empezar Partida
      </button>
      {error && (
        <p role="alert" className="notice danger">
          {error}
        </p>
      )}
    </form>
  );
}
