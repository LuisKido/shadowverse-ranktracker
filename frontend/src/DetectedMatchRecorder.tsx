import { useEffect, useMemo, useRef, useState } from "react";

import type { ApiClient, Card, EventKind, LiveBoard, Match, MatchEvent, Player, Turn, Warning } from "./api";
import { CardPicker, type PickerCard } from "./CardPicker";
import { classSlug } from "./classes";
import { ClosePanel } from "./ClosePanel";
import { cardPool, DETECTED_EVENT_KINDS, TurnLog, turnLabel } from "./MatchRecorder";
import { DeckPanel, LiveBoardPanel } from "./LiveBoard";
import { LivePanelBoundary } from "./LivePanelBoundary";
import { describeError } from "./MatchScreen";
import { OpponentTags } from "./OpponentTags";

type Props = {
  api: ApiClient;
  match: Match;
  onChange: (match: Match) => void;
  onClosed: () => void;
  onEditMulligan: () => void;
  /** The coach's board, once the app has computed it. */
  board?: LiveBoard | null;
};

/**
 * A match the screen detector is recording (Phase 2). The detector advances the
 * turns and records the cards; this screen only corrects it: add what it missed,
 * in any turn reached so far, and remove what did not happen.
 */
export function DetectedMatchRecorder({ api, match, onChange, onClosed, onEditMulligan, board = null }: Props) {
  // The live board leads; correcting what the detector missed is one click away.
  const [correcting, setCorrecting] = useState(false);
  const [catalog, setCatalog] = useState<Card[]>([]);
  const [warnings, setWarnings] = useState<Warning[]>([]);
  const [eventWarnings, setEventWarnings] = useState<Map<number, string>>(new Map());
  const [error, setError] = useState<string | null>(null);
  // null: follow the current turn, which the detector keeps moving.
  const [chosenTurn, setChosenTurn] = useState<Turn | null>(null);
  const [kind, setKind] = useState<EventKind>("card_play");
  const search = useRef<HTMLInputElement>(null);
  const isMyTurn = match.current_turn.player === "me";
  const target = chosenTurn ?? match.current_turn;

  useEffect(() => {
    api.searchCards({}).then(setCatalog, () => setCatalog([]));
  }, [api]);

  const pool = useMemo(() => {
    if (target.player === "me") return cardPool(catalog, match.deck_list.class_id, match.deck_list.cards);
    if (match.opponent_class_id !== null) return cardPool(catalog, match.opponent_class_id);
    return { cards: catalog, extras: [] };
  }, [catalog, target.player, match.deck_list, match.opponent_class_id]);

  // How many copies of each card of my list are already recorded, as the manual screen shows.
  const playedByMe = useMemo(() => {
    const counts = new Map<number, number>();
    for (const event of match.events) {
      if (event.player === "me" && event.kind === "card_play") counts.set(event.card_id, (counts.get(event.card_id) ?? 0) + 1);
    }
    return counts;
  }, [match.events]);

  const turnsOf = (player: Player) => match.turns.filter((turn) => turn.player === player);

  async function run(action: () => Promise<void>) {
    setError(null);
    try {
      await action();
    } catch (failure) {
      setError(describeError(failure));
    }
  }

  function record(card: PickerCard) {
    run(async () => {
      const recorded = await api.recordEvent(match.id, card.card_id, kind, target);
      setKind("card_play");
      setWarnings(recorded.warnings);
      const recordedEvent = recorded.match.events.at(-1);
      if (recordedEvent && recorded.warnings.length > 0)
        setEventWarnings(new Map(eventWarnings).set(recordedEvent.id, recorded.warnings.map((each) => each.message).join(" ")));
      onChange(recorded.match);
      search.current?.focus();
    });
  }

  function remove(event: MatchEvent) {
    run(async () => {
      setWarnings([]);
      onChange(await api.removeEvent(match.id, event.id));
    });
  }

  function choosePlayer(player: Player) {
    const latest = turnsOf(player).at(-1);
    setChosenTurn(latest ?? null);
  }

  function chooseTurn(number: number) {
    const turn = { player: target.player, number };
    const isCurrent = turn.player === match.current_turn.player && turn.number === match.current_turn.number;
    setChosenTurn(isCurrent ? null : turn);
  }

  return (
    <div className="match-layout">
      <section className="match-main" aria-label="Registro de Partida">
        <header className={`turn-banner ${isMyTurn ? "is-mine" : "is-theirs"}`}>
          <div>
            <p className="turn-banner-deck">
              <span className={`class-dot class-${classSlug(match.deck_list.class_id)}`} aria-hidden="true" />
              {match.deck_list.deck_name} · {match.turn_order === "first" ? "Primero" : "Segundo"}
              <span className="badge detected">Detectada</span>
            </p>
            <h2>{turnLabel(match.current_turn)}</h2>
          </div>
        </header>
        <p className="muted turn-hint">
          El detector avanza los Turnos y registra las Cartas. En "Corregir" agregas lo que faltó; con ✕ en "Lo registrado"
          quitas lo que no pasó.
        </p>

        {board && (
          <LivePanelBoundary name="el tablero" resetKey={board}>
            <LiveBoardPanel board={board} />
          </LivePanelBoundary>
        )}

        <button
          type="button"
          className="button ghost corregir-toggle"
          aria-expanded={correcting}
          onClick={() => setCorrecting((open) => !open)}
        >
          {correcting ? "Ocultar Corregir" : "Corregir"}
        </button>

        {error && (
          <p role="alert" className="notice danger">
            {error}
          </p>
        )}
        {warnings.map((warning) => (
          <p key={warning.code} role="status" className="notice warning">
            {warning.message}
          </p>
        ))}

        {correcting && (
          <section className="panel detector-fix" aria-label="Faltó una Carta">
            <h3>Faltó una Carta</h3>
            <div className="detector-fix-fields">
              <div role="radiogroup" aria-label="Quién la jugó" className="segmented">
                {(["me", "opponent"] as const).map((player) => (
                  <label key={player} className="choice">
                    <input type="radio" name="missed-player" checked={target.player === player} onChange={() => choosePlayer(player)} />
                    <span>{player === "me" ? "Yo" : "Rival"}</span>
                  </label>
                ))}
              </div>
              <label className="field">
                <span>Turno</span>
                <select value={target.number} onChange={(event) => chooseTurn(Number(event.target.value))}>
                  {turnsOf(target.player).map((turn) => (
                    <option key={turn.number} value={turn.number}>
                      {turnLabel(turn)}
                    </option>
                  ))}
                </select>
              </label>
              <label className="field">
                <span>Tipo</span>
                <select value={kind} onChange={(event) => setKind(event.target.value as EventKind)}>
                  {DETECTED_EVENT_KINDS.map((each) => (
                    <option key={each.kind} value={each.kind}>
                      {each.label}
                    </option>
                  ))}
                </select>
              </label>
            </div>
            <CardPicker
              key={target.player}
              cards={pool.cards}
              extras={pool.extras}
              used={target.player === "me" ? playedByMe : undefined}
              onPick={record}
              inputRef={search}
              placeholder={`Carta que faltó en ${turnLabel(target)} · clic o Enter para registrar`}
            />
          </section>
        )}
      </section>

      <aside className="match-side">
        <button type="button" className="button ghost block" onClick={onEditMulligan}>
          {match.mulligan ? "✓ Mulligan registrado · editar" : "Registrar Mulligan"}
        </button>
        {board && (
          <LivePanelBoundary name="tu Mazo" resetKey={board}>
            <DeckPanel board={board} />
          </LivePanelBoundary>
        )}
        <TurnLog match={match} warnings={eventWarnings} onRemove={remove} />
        <OpponentTags api={api} match={match} onChange={onChange} />
        <ClosePanel api={api} match={match} onChange={onChange} onClosed={onClosed} run={run} />
      </aside>
    </div>
  );
}
