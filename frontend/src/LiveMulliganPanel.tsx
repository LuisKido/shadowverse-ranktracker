import type { LiveMulligan, LiveMulliganSide } from "./api";
import { CardArt } from "./CardArt";
import { percent } from "./labels";

type Suggestion = LiveMulliganSide["suggestion"];
type Order = "first" | "second";

/** What to do with the card, in a word or two (for its tooltip and screen readers). */
const VERDICT: Record<Suggestion, string> = {
  keep: "Quédatela",
  return: "Devuélvela",
  lean_keep: "Quédatela",
  lean_return: "Devuélvela",
  no_difference: "Da igual",
  few_data: "Sin datos claros",
};
/** What to do with the card, at a glance. */
const SYMBOL: Record<Suggestion, string> = {
  keep: "✓",
  return: "↺",
  lean_keep: "✓",
  lean_return: "↺",
  no_difference: "=",
  few_data: "?",
};
/** How sure the verdict is. */
const CONFIDENCE: Record<Suggestion, string> = {
  keep: "Diferencia notable",
  return: "Diferencia notable",
  lean_keep: "Pocas Partidas: es una tendencia",
  lean_return: "Pocas Partidas: es una tendencia",
  no_difference: "Ganas lo mismo con o sin ella",
  few_data: "Pocas Partidas: decide tú",
};
const VERSUS = { above: "por encima", below: "por debajo", even: "igual" } as const;
const ORDER_LABEL: Record<Order, string> = { first: "Primero", second: "Segundo" };

/** Matches with the card in hand a firm suggestion needs (the backend's NOTABLE_MIN_MATCHES). */
const SURE_MATCHES = 20;

/**
 * The mulligan the detector sees while I choose it: what to do with each card dealt,
 * going first and second (the turn order is not known yet), from how my hands with it
 * went in every deck of mine that carries it. A firm suggestion needs a notable
 * difference (20 matches, 5 points); with fewer matches it is only a leaning, and with
 * no difference it says so. Each side shows a symbol, its numbers and how far it is from
 * 20 matches; the words behind it are in its tooltip. I choose in the game: this screen
 * only informs.
 */
export function LiveMulliganPanel({ mulligan }: { mulligan: LiveMulligan }) {
  return (
    <section className="panel live-mulligan" aria-labelledby="live-mulligan-title">
      <h2 id="live-mulligan-title">Mulligan en vivo</h2>
      <p className="muted">{mulligan.deck_name} · mira la columna de tu orden de Turno.</p>
      <ul className="live-mulligan-legend" aria-label="Qué significa cada símbolo">
        <li>
          <span className="mulligan-symbol is-keep">✓</span> quédatela
        </li>
        <li>
          <span className="mulligan-symbol is-return">↺</span> devuélvela
        </li>
        <li>
          <span className="mulligan-symbol is-no-difference">=</span> da igual
        </li>
        <li>
          <span className="mulligan-symbol is-few-data">?</span> faltan datos
        </li>
        <li>
          <span className="mulligan-symbol is-keep is-lean">✓</span> borde punteado: tendencia
        </li>
        <li>
          <span className="mulligan-meter-sample" aria-hidden="true" /> Partidas de {SURE_MATCHES} para estar seguro
        </li>
      </ul>
      <div className="table-scroll">
        <table className="data-table live-mulligan-table" aria-label="Cartas repartidas">
          <thead>
            <tr>
              <th scope="col">Carta</th>
              <OrderHeader mulligan={mulligan} order="first" />
              <OrderHeader mulligan={mulligan} order="second" />
            </tr>
          </thead>
          <tbody>
            {mulligan.cards.map((card, index) => (
              <tr key={index}>
                <th scope="row">
                  <span className="live-mulligan-card">
                    <CardArt cardId={card.card_id} />
                    <span className="card-cost">{card.cost}</span> {card.name}
                  </span>
                </th>
                <SideCell order="first" side={card.first} />
                <SideCell order="second" side={card.second} />
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

/** The turn order, with how often I win with this deck going that way. */
function OrderHeader({ mulligan, order }: { mulligan: LiveMulligan; order: Order }) {
  const deck = mulligan.cards.map((card) => card[order]?.deck.winrate).find((winrate) => winrate != null);
  return <th scope="col">{deck == null ? ORDER_LABEL[order] : `${ORDER_LABEL[order]} · ganas ${percent(deck)}`}</th>;
}

function describeSide(side: LiveMulliganSide): string {
  const { in_hand: inHand, deck } = side;
  let text = `Con ella en la mano ganaste ${inHand.wins} de ${inHand.n} (${percent(inHand.winrate ?? 0)})`;
  if (side.adjusted !== null && side.vs_deck !== null && deck.winrate !== null) {
    text += `, ajustado ${percent(side.adjusted)}, ${VERSUS[side.vs_deck]} del ${percent(deck.winrate)} de tus Partidas con esta Carta en el Mazo`;
  }
  const kept = side.kept_winrate.winrate;
  const returned = side.returned_winrate.winrate;
  if (kept !== null || returned !== null) {
    text += `. Conservada ${kept === null ? "nunca" : percent(kept)}, devuelta ${returned === null ? "nunca" : percent(returned)}`;
  }
  return text;
}

function SideCell({ order, side }: { order: Order; side: LiveMulliganSide | null }) {
  const label = ORDER_LABEL[order];
  if (side === null || side.in_hand.winrate === null) {
    const name = `${label}: Sin datos claros. Nunca la tuviste en la mano: decide tú`;
    return (
      <td aria-label={name} title={name} className="live-side is-few-data">
        <span className="live-side-body">
          <span className="mulligan-symbol is-few-data">?</span>
          <span className="live-side-numbers">
            <span className="muted">nunca en tu mano</span>
            <DataMeter matches={0} />
          </span>
        </span>
      </td>
    );
  }
  const name = `${label}: ${VERDICT[side.suggestion]}. ${describeSide(side)}`;
  const kind = side.suggestion.replace("lean_", "").replace("_", "-");
  const lean = side.suggestion.startsWith("lean_");
  return (
    <td aria-label={name} title={`${name}. ${CONFIDENCE[side.suggestion]}`} className={`live-side is-${kind}`}>
      <span className="live-side-body">
        <span className={`mulligan-symbol is-${kind}${lean ? " is-lean" : ""}`}>{SYMBOL[side.suggestion]}</span>
        <span className="live-side-numbers">
          <span>
            {side.in_hand.wins} de {side.in_hand.n} · {percent(side.in_hand.winrate)}
          </span>
          <DataMeter matches={side.in_hand.n} />
        </span>
      </span>
    </td>
  );
}

/** How many of the matches a firm suggestion needs there already are. */
function DataMeter({ matches }: { matches: number }) {
  const now = Math.min(matches, SURE_MATCHES);
  return (
    <span
      role="meter"
      aria-label={`${now} de ${SURE_MATCHES} Partidas para estar seguro`}
      aria-valuenow={now}
      aria-valuemin={0}
      aria-valuemax={SURE_MATCHES}
      className="mulligan-meter"
    >
      <span style={{ width: `${(now / SURE_MATCHES) * 100}%` }} />
    </span>
  );
}
