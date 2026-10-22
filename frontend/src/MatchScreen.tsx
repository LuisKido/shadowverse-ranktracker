import { useEffect, useState, type FormEvent } from "react";

import { ApiError, type ApiClient, type Deck, type Match, type TurnOrder } from "./api";
import { className } from "./classes";
import { MatchRecorder } from "./MatchRecorder";
import { MulliganStep } from "./MulliganStep";

export function describeError(error: unknown): string {
  return error instanceof ApiError ? error.message : "Ocurrió un error inesperado.";
}

/** The mulligan comes first: a match that has not recorded anything yet opens on it. */
function startsOnMulligan(match: Match): boolean {
  return match.mulligan === null && match.events.length === 0 && match.current_turn.number === 1;
}

export function MatchScreen({ api }: { api: ApiClient }) {
  const [match, setMatch] = useState<Match | null | undefined>(undefined);
  const [error, setError] = useState<string | null>(null);
  // null: decide from the match; true/false: the player opened or left the mulligan step.
  const [mulliganOpen, setMulliganOpen] = useState<boolean | null>(null);

  useEffect(() => {
    api.getCurrentMatch().then(setMatch, (failure) => setError(describeError(failure)));
  }, [api]);

  if (error) return <p role="alert" className="notice danger">{error}</p>;
  if (match === undefined) return <p className="muted">Cargando…</p>;
  if (match === null)
    return (
      <StartMatchForm
        api={api}
        onStarted={(started) => {
          setMulliganOpen(null);
          setMatch(started);
        }}
      />
    );
  if (mulliganOpen ?? startsOnMulligan(match))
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
  return (
    <MatchRecorder
      api={api}
      match={match}
      onChange={setMatch}
      onClosed={() => setMatch(null)}
      onEditMulligan={() => setMulliganOpen(true)}
    />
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
        <select value={deckListId ?? ""} onChange={(event) => setDeckListId(Number(event.target.value))}>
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
