import type { LiveMulligan, LiveMulliganSide } from "./api";
import { CardArt } from "./CardArt";
import { percent } from "./labels";
import { DataMeter, SuggestionSymbol, SURE_MATCHES } from "./Suggestion";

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
/** What to do with the card, in a word, beside its symbol. */
const WORD: Record<Suggestion, string> = {
  keep: "Quédatela",
  return: "Devuélvela",
  lean_keep: "Quédatela",
  lean_return: "Devuélvela",
  no_difference: "Da igual",
  few_data: "Faltan datos",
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
          <SuggestionSymbol symbol="✓" kind="keep" /> quédatela
        </li>
        <li>
          <SuggestionSymbol symbol="↺" kind="return" /> devuélvela
        </li>
        <li>
          <SuggestionSymbol symbol="=" kind="no-difference" /> da igual
        </li>
        <li>
          <SuggestionSymbol symbol="?" kind="few-data" /> faltan datos
        </li>
        <li>
          <SuggestionSymbol symbol="✓" kind="keep" lean /> borde punteado: tendencia
        </li>
        <li>
          <span className="suggestion-meter-sample" aria-hidden="true" /> Partidas de {SURE_MATCHES} para estar seguro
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

/** What I usually do with the card when it is dealt, in words and numbers. */
function habitText(side: LiveMulliganSide): string {
  const numbers = `${side.kept} de ${side.dealt}`;
  switch (side.habit) {
    case "keeps":
      return `Sueles quedártela · ${numbers}`;
    case "returns":
      return `Sueles cambiarla · ${numbers}`;
    case "mixed":
      return `A veces sí, a veces no · ${numbers}`;
    default:
      return side.dealt === 0 ? "Nunca te llegó al empezar" : `Te la quedaste ${numbers}`;
  }
}

/** The habit, for the cell's name: a sentence, not a label. */
function habitSentence(side: LiveMulliganSide): string {
  const numbers = `${side.kept} de ${side.dealt}`;
  switch (side.habit) {
    case "keeps":
      return `Sueles quedártela: ${numbers}`;
    case "returns":
      return `Sueles cambiarla: te la quedaste ${numbers}`;
    case "mixed":
      return `A veces te la quedas y a veces no: ${numbers}`;
    default:
      return side.dealt === 0 ? "Nunca te llegó al empezar" : `Te la quedaste ${numbers}`;
  }
}

/** What to notice before following the habit, or null. */
function warningText(side: LiveMulliganSide): string | null {
  if (side.warning === "against_habit") {
    return side.habit === "returns"
      ? "⚠ Sueles cambiarla, pero con ella en la mano ganas más"
      : "⚠ Sueles quedártela, pero con ella en la mano ganas menos";
  }
  if (side.warning === "never_tried") {
    return side.habit === "keeps"
      ? "Nunca la devolviste: no sabes cómo te va sin ella"
      : "Nunca te la quedaste: lo que sabes es de cuando te llegó al cambiar otra";
  }
  return null;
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
  return `${text}. ${habitSentence(side)}`;
}

function SideCell({ order, side }: { order: Order; side: LiveMulliganSide | null }) {
  const label = ORDER_LABEL[order];
  if (side === null || side.in_hand.winrate === null) {
    const name = `${label}: Sin datos claros. Nunca la tuviste en la mano: decide tú`;
    return (
      <td aria-label={name} title={name} className="live-side is-few-data">
        <span className="live-side-body">
          <SuggestionSymbol symbol="?" kind="few-data" />
          <span className="live-side-numbers">
            <strong className="suggestion-word is-few-data">Faltan datos</strong>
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
  const warning = warningText(side);
  return (
    <td aria-label={name} title={`${name}. ${CONFIDENCE[side.suggestion]}`} className={`live-side is-${kind}`}>
      <span className="live-side-body">
        <SuggestionSymbol symbol={SYMBOL[side.suggestion]} kind={kind} lean={lean} />
        <span className="live-side-numbers">
          <strong className={`suggestion-word is-${kind}`}>{WORD[side.suggestion]}</strong>
          <span className="muted">
            ganaste {side.in_hand.wins} de {side.in_hand.n}
          </span>
          <DataMeter matches={side.in_hand.n} />
          <span className="live-habit">{habitText(side)}</span>
        </span>
      </span>
      {warning && (
        <span role="note" className={`live-warning is-${side.warning?.replace("_", "-")}`}>
          {warning}
        </span>
      )}
    </td>
  );
}
