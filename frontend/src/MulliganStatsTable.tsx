import type { MulliganCardStats, WinrateGroup } from "./api";
import { percent } from "./labels";

const ARROW = { above: "▲", below: "▼", even: "=" } as const;
const VERSUS = { above: "por encima", below: "por debajo", even: "igual" } as const;

/**
 * The mulligan by card, as Tieralis measures it: the winrate with the card in the hand
 * after the mulligan against the deck's (▲▼, highlighted only when the difference is
 * notable), then how often it is kept when dealt and the winrate kept and returned.
 * Arrows and numbers are always written, so colour is never the only cue.
 */
export function MulliganStatsTable({ cards }: { cards: MulliganCardStats[] }) {
  if (cards.length === 0) {
    return <p className="muted">Todavía no hay Partidas Completas con Mulligan que cumplan estos filtros.</p>;
  }
  return (
    <div className="table-scroll">
      <table className="data-table card-stats-table mulligan-stats-table" aria-label="Mulligan por Carta">
        <thead>
          <tr>
            <th scope="col">Carta</th>
            <th scope="col" className="numeric" title="Winrate con la Carta en tu mano después del Mulligan">En la mano</th>
            <th scope="col" className="numeric" title="Winrate sin ella en la mano, con un Mazo que la lleva">Sin ella</th>
            <th scope="col" className="numeric" title="Veces que la conservaste cuando te llegó en la Mano inicial">Conservada</th>
            <th scope="col" className="numeric">WR conservada</th>
            <th scope="col" className="numeric">WR devuelta</th>
          </tr>
        </thead>
        <tbody>
          {cards.map((card) => (
            <tr key={card.base_card_id}>
              <th scope="row">
                <span className="card-cost">{card.cost}</span> {card.name}
              </th>
              <InHandCell card={card} />
              <WinrateCell label="Sin ella" group={card.not_in_hand} />
              <KeepRateCell card={card} />
              <WinrateCell label="Winrate conservada" group={card.kept_winrate} />
              <WinrateCell label="Winrate devuelta" group={card.returned_winrate} />
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function describe(group: WinrateGroup): string {
  return group.winrate === null ? "sin datos" : `${percent(group.winrate)} (${group.wins} de ${group.n})`;
}

function sampleClass(group: WinrateGroup): string {
  return group.n > 0 && group.small_sample ? "is-small-sample" : "";
}

function InHandCell({ card }: { card: MulliganCardStats }) {
  const group = card.in_hand;
  if (group.winrate === null || card.vs_deck === null || card.deck.winrate === null) {
    return <WinrateCell label="En la mano" group={group} />;
  }
  const label =
    `En la mano: ${describe(group)}, ${VERSUS[card.vs_deck]} del ${percent(card.deck.winrate)} del Mazo` +
    (card.notable ? ", diferencia notable" : "");
  const notable = card.notable && card.vs_deck !== "even" ? `is-notable-${card.vs_deck}` : "";
  return (
    <td aria-label={label} title={label} className={`numeric ${sampleClass(group)} ${notable}`}>
      <strong>
        <span aria-hidden="true" className="vs-deck">{ARROW[card.vs_deck]}</span> {percent(group.winrate)}
      </strong>
      <span className="muted cell-sample">
        {group.wins} de {group.n}
      </span>
    </td>
  );
}

function KeepRateCell({ card }: { card: MulliganCardStats }) {
  if (card.keep_rate === null) {
    return (
      <td aria-label="Conservada: nunca en la Mano inicial" className="numeric">
        <span className="muted">—</span>
      </td>
    );
  }
  return (
    <td aria-label={`Conservada: ${percent(card.keep_rate)} (${card.kept} de ${card.dealt})`} className="numeric">
      <strong>{percent(card.keep_rate)}</strong>
      <span className="muted cell-sample">
        {card.kept} de {card.dealt}
      </span>
    </td>
  );
}

function WinrateCell({ label, group }: { label: string; group: WinrateGroup }) {
  return (
    <td aria-label={`${label}: ${describe(group)}`} className={`numeric ${sampleClass(group)}`}>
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
