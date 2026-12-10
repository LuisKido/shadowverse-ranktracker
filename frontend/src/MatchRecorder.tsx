import { useEffect, useMemo, useRef, useState } from "react";

import type { ApiClient, Card, EventKind, Match, MatchEvent, Turn, TurnHand, Warning } from "./api";
import { CardPicker, type ExtraRow, type PickerCard } from "./CardPicker";
import { CLASS_NAMES, classSlug } from "./classes";
import { ClosePanel } from "./ClosePanel";
import { describeError } from "./MatchScreen";
import { CardArt } from "./CardArt";
import { OpponentTags } from "./OpponentTags";

export const EVENT_KINDS: { kind: EventKind; label: string; shortcut: string }[] = [
  { kind: "card_play", label: "Carta jugada", shortcut: "Esc" },
  { kind: "evolve", label: "Evolución", shortcut: "Alt+1" },
  { kind: "super_evolve", label: "Superevolución", shortcut: "Alt+2" },
];

const KIND_PREFIX: Record<EventKind, string> = {
  card_play: "",
  evolve: "Evolución · ",
  super_evolve: "Superevolución · ",
  card_added: "A tu mano · ",
  opponent_card_added: "A la mano del Rival · ",
  attack: "Ataque · ",
  destroyed: "Destruido · ",
  opponent_destroyed: "Destruido del Rival · ",
};

/** What the detector records besides plays and evolutions, to fix by hand what it missed. */
export const DETECTED_EVENT_KINDS: { kind: EventKind; label: string }[] = [
  ...EVENT_KINDS,
  { kind: "card_added", label: "Añadida a tu mano" },
  { kind: "opponent_card_added", label: "Añadida a la mano del Rival" },
];

const NEUTRAL = 0;

/**
 * What the card grid offers for a player of the given class: their class and
 * neutral cards (or, for me, my list), the generated cards of those classes,
 * and, only while searching, every other card in the catalog.
 */
export function cardPool(catalog: Card[], classId: number, mainCards?: PickerCard[]): { cards: PickerCard[]; extras: ExtraRow[] } {
  const ofClass = (card: Card) => card.class_id === classId || card.class_id === NEUTRAL;
  const cards = mainCards ?? catalog.filter((card) => !card.is_token && ofClass(card));
  const tokens = catalog.filter((card) => card.is_token && ofClass(card));
  const offered = new Set([...cards, ...tokens].map((card) => card.card_id));
  return {
    cards,
    extras: [
      { label: "Cartas generadas", cards: tokens },
      { label: "Otras Cartas", cards: catalog.filter((card) => !offered.has(card.card_id)), onlyWhenSearching: true },
    ],
  };
}

/** Text fields where shortcuts must not fire, so Ctrl+Z / Enter keep editing text. The card search is the exception. */
function isTextField(target: EventTarget | null): boolean {
  if (target instanceof HTMLTextAreaElement) return true;
  return target instanceof HTMLInputElement && (target.type === "text" || target.type === "search") && !("cardSearch" in target.dataset);
}

export function turnLabel(turn: Turn): string {
  return turn.player === "me" ? `Tu Turno ${turn.number}` : `Turno del Rival ${turn.number}`;
}

type Props = {
  api: ApiClient;
  match: Match;
  onChange: (match: Match) => void;
  onClosed: () => void;
  onEditMulligan: () => void;
};

export function MatchRecorder({ api, match, onChange, onClosed, onEditMulligan }: Props) {
  const [catalog, setCatalog] = useState<Card[]>([]);
  const [warnings, setWarnings] = useState<Warning[]>([]);
  // Evolutions are rare, so the type applies to one record and then goes back to card plays.
  const [kind, setKind] = useState<EventKind>("card_play");
  // Warnings are not stored by the backend: keep them by event for this session, to show them in the log.
  const [eventWarnings, setEventWarnings] = useState<Map<number, string>>(new Map());
  const [error, setError] = useState<string | null>(null);
  const search = useRef<HTMLInputElement>(null);
  const isMyTurn = match.current_turn.player === "me";

  // The whole catalog is small (~250 cards): load it once and filter locally.
  useEffect(() => {
    api.searchCards({}).then(setCatalog, () => setCatalog([]));
  }, [api]);

  const opponentClassId = match.opponent_class_id;
  const myPool = useMemo(() => cardPool(catalog, match.deck_list.class_id, match.deck_list.cards), [catalog, match.deck_list]);
  const opponentPool = useMemo(
    () => (opponentClassId === null ? null : cardPool(catalog, opponentClassId)),
    [catalog, opponentClassId],
  );

  const playedByMe = useMemo(() => {
    const counts = new Map<number, number>();
    for (const event of match.events) {
      if (event.player === "me" && event.kind === "card_play") counts.set(event.card_id, (counts.get(event.card_id) ?? 0) + 1);
    }
    return counts;
  }, [match.events]);

  function focusSearch() {
    search.current?.focus();
  }

  async function run(action: () => Promise<void>) {
    setError(null);
    try {
      await action();
    } catch (failure) {
      setError(describeError(failure));
    } finally {
      focusSearch();
    }
  }

  function record(card: PickerCard) {
    run(async () => {
      const recorded = await api.recordEvent(match.id, card.card_id, kind);
      setKind("card_play");
      setWarnings(recorded.warnings);
      const recordedEvent = recorded.match.events.at(-1);
      if (recordedEvent && recorded.warnings.length > 0)
        setEventWarnings(new Map(eventWarnings).set(recordedEvent.id, recorded.warnings.map((each) => each.message).join(" ")));
      onChange(recorded.match);
    });
  }

  function setOpponentClass(classId: number) {
    run(async () => onChange(await api.updateMatch(match.id, { opponent_class_id: classId })));
  }

  function nextTurn() {
    run(async () => {
      setWarnings([]);
      onChange(await api.nextTurn(match.id));
    });
  }

  function undo() {
    run(async () => {
      setWarnings([]);
      onChange(await api.undoLastEvent(match.id));
    });
  }

  // Shortcuts work wherever the focus is, except while typing in a text field other than the card search.
  const shortcuts = useRef({ nextTurn, undo, setKind });
  shortcuts.current = { nextTurn, undo, setKind };
  useEffect(() => {
    function onKeyDown(event: globalThis.KeyboardEvent) {
      if (isTextField(event.target)) return;
      if (event.key === "Escape") {
        shortcuts.current.setKind("card_play");
        return;
      }
      if (event.altKey && !event.ctrlKey && (event.code === "Digit1" || event.key === "1")) {
        event.preventDefault();
        shortcuts.current.setKind("evolve");
        return;
      }
      if (event.altKey && !event.ctrlKey && (event.code === "Digit2" || event.key === "2")) {
        event.preventDefault();
        shortcuts.current.setKind("super_evolve");
        return;
      }
      if (!(event.ctrlKey || event.metaKey)) return;
      if (event.key === "Enter") {
        event.preventDefault();
        shortcuts.current.nextTurn();
      } else if (event.key.toLowerCase() === "z") {
        event.preventDefault();
        shortcuts.current.undo();
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  return (
    <div className="match-layout">
      <section className="match-main" aria-label="Registro de Partida" data-kind={kind}>
        <header className={`turn-banner ${isMyTurn ? "is-mine" : "is-theirs"}`}>
          <div>
            <p className="turn-banner-deck">
              <span className={`class-dot class-${classSlug(match.deck_list.class_id)}`} aria-hidden="true" />
              {match.deck_list.deck_name} · {match.turn_order === "first" ? "Primero" : "Segundo"}
              {match.detected && <span className="badge detected">Detectada</span>}
            </p>
            <h2>{turnLabel(match.current_turn)}</h2>
          </div>
          <div className="turn-actions">
            <button type="button" className="button ghost" onMouseDown={(event) => event.preventDefault()} onClick={undo}>
              ↶ Deshacer <kbd>Ctrl+Z</kbd>
            </button>
            <button type="button" className="button primary" onMouseDown={(event) => event.preventDefault()} onClick={nextTurn}>
              Siguiente turno <kbd>Ctrl+Enter</kbd>
            </button>
          </div>
        </header>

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

        <div role="radiogroup" aria-label="Tipo de evento" className="segmented event-kinds">
          {EVENT_KINDS.map((each) => (
            <label key={each.kind} className={`choice kind-${each.kind}`} onMouseDown={(event) => event.preventDefault()}>
              <input
                type="radio"
                name="event-kind"
                checked={kind === each.kind}
                onChange={() => {
                  setKind(each.kind);
                  focusSearch();
                }}
              />
              <span>
                {each.label} <kbd>{each.shortcut}</kbd>
              </span>
            </label>
          ))}
        </div>

        {isMyTurn ? (
          <CardPicker
            key="mine"
            cards={myPool.cards}
            extras={myPool.extras}
            used={playedByMe}
            onPick={record}
            inputRef={search}
            placeholder="Escribe para filtrar · clic o Enter para registrar"
          />
        ) : (
          <>
            <p className="muted turn-hint">Registrar sus Cartas es opcional. Cuando termine, pulsa Ctrl+Enter para pasar a tu Turno.</p>
            {opponentPool === null ? (
              <div role="group" aria-label="¿Qué Clase es el Rival?" className="opponent-turn">
                <p>¿Qué Clase es el Rival?</p>
                <div className="class-picker">
                  {Object.entries(CLASS_NAMES)
                    .filter(([id]) => id !== "0")
                    .map(([id, name]) => (
                      <button key={id} type="button" className={`button class-button class-${classSlug(Number(id))}`} onClick={() => setOpponentClass(Number(id))}>
                        {name}
                      </button>
                    ))}
                </div>
              </div>
            ) : (
              <CardPicker
                key="opponent"
                cards={opponentPool.cards}
                extras={opponentPool.extras}
                onPick={record}
                inputRef={search}
                placeholder="Carta del Rival · clic o Enter para registrar"
              />
            )}
          </>
        )}
      </section>

      <aside className="match-side">
        <button type="button" className="button ghost block" onClick={onEditMulligan}>
          {match.mulligan ? "✓ Mulligan registrado · editar" : "Registrar Mulligan"}
        </button>
        <TurnLog match={match} warnings={eventWarnings} />
        <OpponentTags api={api} match={match} onChange={onChange} />
        <ClosePanel api={api} match={match} onChange={onChange} onClosed={onClosed} run={run} />
      </aside>
    </div>
  );
}

/** What was recorded, turn by turn, newest first. With onRemove, each event can be removed ("did not happen"). */
export function TurnLog({
  match,
  warnings,
  onRemove,
}: {
  match: Match;
  warnings: Map<number, string>;
  onRemove?: (event: MatchEvent) => void;
}) {
  const turns = [...match.turns].reverse();
  const eventsOf = (turn: Turn) =>
    match.events.filter((event) => event.player === turn.player && event.turn_number === turn.number);

  return (
    <section className="panel turn-log" aria-label="Lo registrado">
      <h3>Lo registrado</h3>
      {turns.map((turn) => {
        const label = turnLabel(turn);
        const events = eventsOf(turn);
        const hand = turn.player === "me" ? match.hands?.find((each) => each.turn_number === turn.number) : undefined;
        return (
          <div key={label} className={`turn-log-entry ${turn.player === "me" ? "is-mine" : "is-theirs"}`}>
            <span className="turn-log-label">{label}</span>
            {hand && <HandLine hand={hand} label={label} />}
            <ul aria-label={label}>
              {events.length === 0 && <li className="muted">—</li>}
              {events.map((event) => {
                // A play the player could not pay is doubtful whoever recorded it (a Fusion shows the card too).
                const warning = warnings.get(event.id) ?? event.doubt ?? undefined;
                return (
                  <li
                    key={event.id}
                    className={`${chipClass(event)}${event.fusion === "fusion" ? " is-fusion" : event.doubt ? " is-doubtful" : ""}`}
                  >
                    {event.kind !== "card_play" && <span className="chip-kind">{KIND_PREFIX[event.kind]}</span>}
                    {event.fusion === "fusion" && <span className="chip-kind">Fusión · </span>}
                    <CardArt cardId={event.card_id} />
                    {event.card_name}
                    {event.kind === "attack" && <span className="chip-target"> → {event.at_leader ? "líder" : event.other_card_name}</span>}
                    {(event.kind === "destroyed" || event.kind === "opponent_destroyed") && event.other_card_name && (
                      <span className="muted"> (por {event.other_card_name})</span>
                    )}
                    {event.fusion === "pending" && <span className="muted"> …</span>}
                    {event.effects && event.effects.length > 0 && (
                      <span className="chip-effects muted" title="Deducido de lo que hace la Carta (card_effects.json)">
                        {" → "}
                        {event.effects.join(" · ")}
                      </span>
                    )}
                    {warning && (
                      <span className="chip-warning" title={warning}>
                        {" "}
                        ⚠
                      </span>
                    )}
                    {onRemove && (
                      <button type="button" className="chip-remove" aria-label={`No pasó: ${event.card_name}`} title="No pasó" onClick={() => onRemove(event)}>
                        ✕
                      </button>
                    )}
                  </li>
                );
              })}
            </ul>
          </div>
        );
      })}
    </section>
  );
}

/** My hand at the start of a turn of mine, as live read it: "?" where it was not clearly the card. */
function HandLine({ hand, label }: { hand: TurnHand; label: string }) {
  const unseen = Math.max((hand.count ?? 0) - hand.cards.length, 0);
  return (
    <div className="turn-log-hand">
      <span className="muted">Tu mano:</span>
      <ul aria-label={`Tu mano en ${label}`}>
        {hand.cards.map((card, index) => (
          <li
            key={index}
            className={`hand-card${card.doubtful ? " is-doubtful" : ""}${card.card_id === null ? " is-unread" : ""}`}
            title={card.doubtful ? "No es claramente esta Carta: es la que más se parece" : undefined}
          >
            {card.cost !== null && <span className="card-cost">{card.cost}</span>}
            {card.card_id === null ? "Carta sin leer" : card.card_name}
            {card.doubtful && "?"}
          </li>
        ))}
        {Array.from({ length: unseen }, (_, index) => (
          <li key={`unseen-${index}`} className="hand-card is-unread" title="El contador de tu mano decía más Cartas de las que se vieron">
            Carta sin ver
          </li>
        ))}
      </ul>
    </div>
  );
}

function chipClass(event: MatchEvent): string {
  return ["chip", event.is_token && "is-token", event.kind !== "card_play" && `is-${event.kind}`].filter(Boolean).join(" ");
}
