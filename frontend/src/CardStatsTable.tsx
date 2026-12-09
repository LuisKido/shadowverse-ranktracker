import type { CSSProperties } from "react";

import type { CardStats, VersusDeck, WinrateGroup } from "./api";
import { percent } from "./labels";

/** Turns shown at most; later ones are rare. */
const MAX_TURNS = 10;
/** A turn this far from its deck's winrate (adjusted) gets the strongest colour. */
const FULL_COLOUR_DIFFERENCE = 0.25;

export const ARROW = { above: "▲", below: "▼", even: "=" } as const;
export const VERSUS = { above: "por encima", below: "por debajo", even: "igual" } as const;

/**
 * Card x turn, as a coach: each card's winrate played and not played, against the
 * winrate of the decks that use it, and by the turn it was played. The turn cells are a
 * diverging heatmap around the card's deck winrate (blue above, orange below), coloured
 * by the adjusted winrate so that a few matches stay pale; each one also says how it went
 * when the card was played on another turn. Numbers and arrows are always written, so
 * colour is never the only cue. Small samples recede.
 */
export function CardStatsTable({ cards }: { cards: CardStats[] }) {
  if (cards.length === 0) {
    return <p className="muted">Todavía no hay Partidas Completas que cumplan estos filtros.</p>;
  }
  const lastTurn = Math.min(MAX_TURNS, Math.max(1, ...cards.flatMap((card) => card.by_turn.map((entry) => entry.turn_number))));
  const turns = Array.from({ length: lastTurn }, (_, index) => index + 1);

  return (
    <div className="table-scroll">
      <table className="data-table card-stats-table" aria-label="Por Carta">
        <thead>
          <tr>
            <th scope="col">Carta</th>
            <th scope="col" className="numeric">Jugada</th>
            <th scope="col" className="numeric">No jugada</th>
            <th scope="col" className="numeric" title="Winrate de las Partidas con un Mazo que usa la Carta">Mazo</th>
            {turns.map((turn) => (
              <th key={turn} scope="col" className="turn-col" title={`Jugada en tu Turno ${turn}`}>
                T{turn}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {cards.map((card) => (
            <tr key={card.base_card_id}>
              <th scope="row">
                <span className="card-cost">{card.cost}</span> {card.name}
              </th>
              <PlayedCell card={card} />
              <SummaryCell label="No jugada" group={card.not_played} />
              <SummaryCell label="Mazo" group={card.deck} />
              {turns.map((turn) => (
                <TurnCell key={turn} turn={turn} card={card} entry={card.by_turn.find((entry) => entry.turn_number === turn)} />
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function describeWinrate(group: WinrateGroup): string {
  return group.winrate === null ? "sin datos" : `${percent(group.winrate)} (${group.wins} de ${group.n})`;
}

/** ", ajustado 69 %, por encima del 57 % del Mazo", or "" when there is nothing to compare. */
function againstDeck(versus: VersusDeck, deck: WinrateGroup): string {
  if (versus.vs_deck === null || versus.adjusted === null || deck.winrate === null) return "";
  return `, ajustado ${percent(versus.adjusted)}, ${VERSUS[versus.vs_deck]} del ${percent(deck.winrate)} del Mazo`;
}

export function sampleClass(group: WinrateGroup): string {
  return group.n > 0 && group.small_sample ? "is-small-sample" : "";
}

function PlayedCell({ card }: { card: CardStats }) {
  const { played, played_vs_deck: versus } = card;
  if (played.winrate === null || versus.vs_deck === null) return <SummaryCell label="Jugada" group={played} />;
  const label = `Jugada: ${describeWinrate(played)}${againstDeck(versus, card.deck)}` + (versus.notable ? ", diferencia notable" : "");
  const notable = versus.notable && versus.vs_deck !== "even" ? `is-notable-${versus.vs_deck}` : "";
  return (
    <td aria-label={label} title={label} className={`numeric ${sampleClass(played)} ${notable}`}>
      <strong>
        <span aria-hidden="true" className="vs-deck">{ARROW[versus.vs_deck]}</span> {percent(played.winrate)}
      </strong>
      <span className="muted cell-sample">
        {played.wins} de {played.n}
      </span>
    </td>
  );
}

function SummaryCell({ label, group }: { label: string; group: WinrateGroup }) {
  return (
    <td aria-label={`${label}: ${describeWinrate(group)}`} className={`numeric ${sampleClass(group)}`}>
      {group.winrate === null ? (
        <span className="muted">—</span>
      ) : (
        <>
          <strong>{percent(group.winrate)}</strong>
          <span className="muted cell-sample">
            {group.wins} de {group.n}
          </span>
        </>
      )}
    </td>
  );
}

function TurnCell({ turn, card, entry }: { turn: number; card: CardStats; entry: CardStats["by_turn"][number] | undefined }) {
  if (!entry || entry.winrate === null) {
    return <td aria-label={`Turno ${turn}: sin datos`} className="turn-cell is-empty" />;
  }
  const { versus } = entry;
  const label =
    `Turno ${turn}: ${describeWinrate(entry)}${againstDeck(versus, card.deck)}` +
    (entry.other_turns.n > 0 ? `; en otro Turno ${describeWinrate(entry.other_turns)}` : "; nunca en otro Turno");
  const side = versus.vs_deck === "above" || versus.vs_deck === "below" ? `is-${versus.vs_deck}` : "";
  return (
    <td aria-label={label} title={label} className={`turn-cell ${side} ${sampleClass(entry)}`} style={heat(versus, card.deck)}>
      <span>{percent(entry.winrate)}</span>
      <span className="cell-sample">n {entry.n}</span>
    </td>
  );
}

/** Diverging around the deck's winrate, by the adjusted winrate: the further, the stronger. */
export function heat(versus: VersusDeck, deck: WinrateGroup): CSSProperties | undefined {
  if (versus.adjusted === null || deck.winrate === null) return undefined;
  const difference = versus.adjusted - deck.winrate;
  const strength = Math.round(Math.min(1, Math.abs(difference) / FULL_COLOUR_DIFFERENCE) * 70);
  const hue = difference >= 0 ? "var(--heat-above)" : "var(--heat-below)";
  return { background: `color-mix(in srgb, ${hue} ${strength}%, var(--surface-2))` };
}
