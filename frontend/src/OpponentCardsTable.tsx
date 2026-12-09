import type { OpponentClassCards, VersusDeck, WinrateGroup } from "./api";
import { ARROW, describeWinrate, heat, sampleClass, VERSUS } from "./CardStatsTable";
import { className } from "./classes";
import { percent } from "./labels";

/** The opponent's turns shown at most; later ones are rare. */
const MAX_TURNS = 10;

type Card = OpponentClassCards["cards"][number];

/**
 * The cards the opponent of one class played: how often, how I did when they did
 * against my winrate against the class, and by the opponent's turn, as a heatmap
 * around that winrate coloured by the adjusted winrate (as in "Por Carta").
 */
export function OpponentCardsTable({ entry }: { entry: OpponentClassCards }) {
  const opponent = entry.opponent_class_id === null ? "Sin Clase" : className(entry.opponent_class_id);
  const lastTurn = Math.min(MAX_TURNS, Math.max(1, ...entry.cards.flatMap((card) => card.by_turn.map((turn) => turn.turn_number))));
  const turns = Array.from({ length: lastTurn }, (_, index) => index + 1);

  return (
    <div className="table-scroll">
      <table className="data-table card-stats-table" aria-label={`Cartas del Rival: ${opponent}`}>
        <thead>
          <tr>
            <th scope="col">Carta</th>
            <th scope="col" className="numeric">Apareció</th>
            <th scope="col" className="numeric">Tu winrate</th>
            {turns.map((turn) => (
              <th key={turn} scope="col" className="turn-col" title={`Jugada en el Turno ${turn} del Rival`}>
                T{turn}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {entry.cards.map((card) => (
            <tr key={card.base_card_id}>
              <th scope="row">
                <span className="card-cost">{card.cost}</span> {card.name}
              </th>
              <td aria-label={`Apareció en ${card.seen.n} de ${entry.matches.n} Partidas (${percent(card.seen_rate)})`} className="numeric">
                <strong>{percent(card.seen_rate)}</strong>
                <span className="muted cell-sample">
                  {card.seen.n} de {entry.matches.n}
                </span>
              </td>
              <MineCell card={card} baseline={entry.matches} opponent={opponent} />
              {turns.map((turn) => (
                <TurnCell
                  key={turn}
                  turn={turn}
                  entry={card.by_turn.find((each) => each.turn_number === turn)}
                  baseline={entry.matches}
                  opponent={opponent}
                />
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** ", ajustado 33 %, por debajo del 50 % contra Dragoncraft", or "". */
function againstClass(versus: VersusDeck | null, baseline: WinrateGroup, opponent: string): string {
  if (!versus || versus.vs_deck === null || versus.adjusted === null || baseline.winrate === null) return "";
  return `, ajustado ${percent(versus.adjusted)}, ${VERSUS[versus.vs_deck]} del ${percent(baseline.winrate)} contra ${opponent}`;
}

function MineCell({ card, baseline, opponent }: { card: Card; baseline: WinrateGroup; opponent: string }) {
  const { seen, versus } = card;
  const label = `Tu winrate: ${describeWinrate(seen)}${againstClass(versus, baseline, opponent)}` + (versus.notable ? ", diferencia notable" : "");
  const notable = versus.notable && versus.vs_deck !== "even" && versus.vs_deck !== null ? `is-notable-${versus.vs_deck}` : "";
  return (
    <td aria-label={label} title={label} className={`numeric ${sampleClass(seen)} ${notable}`}>
      <strong>
        {versus.vs_deck && (
          <span aria-hidden="true" className="vs-deck">
            {ARROW[versus.vs_deck]}
          </span>
        )}{" "}
        {seen.winrate === null ? "—" : percent(seen.winrate)}
      </strong>
      <span className="muted cell-sample">
        {seen.wins} de {seen.n}
      </span>
    </td>
  );
}

function TurnCell({
  turn,
  entry,
  baseline,
  opponent,
}: {
  turn: number;
  entry: Card["by_turn"][number] | undefined;
  baseline: WinrateGroup;
  opponent: string;
}) {
  if (!entry || entry.winrate === null) {
    return <td aria-label={`Turno ${turn} del Rival: sin datos`} className="turn-cell is-empty" />;
  }
  const label = `Turno ${turn} del Rival: ${describeWinrate(entry)}${againstClass(entry.versus, baseline, opponent)}`;
  const side = entry.versus?.vs_deck === "above" || entry.versus?.vs_deck === "below" ? `is-${entry.versus.vs_deck}` : "";
  return (
    <td aria-label={label} title={label} className={`turn-cell ${side} ${sampleClass(entry)}`} style={entry.versus ? heat(entry.versus, baseline) : undefined}>
      <span>{percent(entry.winrate)}</span>
      <span className="cell-sample">n {entry.n}</span>
    </td>
  );
}
