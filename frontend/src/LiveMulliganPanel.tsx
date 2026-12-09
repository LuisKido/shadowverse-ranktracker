import type { LiveMulligan, LiveMulliganSide } from "./api";
import { CardArt } from "./CardArt";
import { percent } from "./labels";

type Suggestion = LiveMulliganSide["suggestion"];
type Order = "first" | "second";

/** What to do with the card, in a word or two. */
const VERDICT: Record<Suggestion, string> = {
  keep: "Quédatela",
  return: "Devuélvela",
  lean_keep: "Quédatela",
  lean_return: "Devuélvela",
  no_difference: "Da igual",
  few_data: "Sin datos claros",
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

/** The summary groups, in the order shown. */
const GROUPS = [
  { key: "keep", label: "Quédate con" },
  { key: "return", label: "Devuelve" },
  { key: "same", label: "Da igual" },
  { key: "decide", label: "Sin datos claros: decide tú" },
] as const;
type Group = (typeof GROUPS)[number]["key"];

function groupOf(side: LiveMulliganSide | null): Group {
  if (side === null) return "decide";
  if (side.suggestion === "keep" || side.suggestion === "lean_keep") return "keep";
  if (side.suggestion === "return" || side.suggestion === "lean_return") return "return";
  return side.suggestion === "no_difference" ? "same" : "decide";
}

/**
 * The mulligan the detector sees while I choose it: what to do with each card dealt,
 * going first and second (the turn order is not known yet), from how my hands with it
 * went in every deck of mine that carries it. A firm suggestion needs a notable
 * difference (20 matches, 5 points); with fewer matches it is only a leaning, and with
 * no difference it says so. I choose in the game: this screen only informs.
 */
export function LiveMulliganPanel({ mulligan }: { mulligan: LiveMulligan }) {
  return (
    <section className="panel live-mulligan" aria-labelledby="live-mulligan-title">
      <h2 id="live-mulligan-title">Mulligan en vivo</h2>
      <p className="muted">
        {mulligan.deck_name} · Todavía no se sabe si vas Primero o Segundo: mira la columna que te toque. Compara cuánto ganas
        con cada Carta en la mano tras el Mulligan contra lo que ganas normalmente con Mazos que la llevan. Muestra qué se
        asocia con ganar, no qué lo causa.
      </p>
      <Summary mulligan={mulligan} />
      <div className="table-scroll">
        <table className="data-table live-mulligan-table" aria-label="Cartas repartidas">
          <thead>
            <tr>
              <th scope="col">Carta</th>
              <th scope="col">Si vas Primero</th>
              <th scope="col">Si vas Segundo</th>
            </tr>
          </thead>
          <tbody>
            {mulligan.cards.map((card, index) => (
              <tr key={index}>
                <th scope="row">
                  <span className="card-cost">{card.cost}</span> <CardArt cardId={card.card_id} />{card.name}
                </th>
                <SideCell label="Primero" side={card.first} />
                <SideCell label="Segundo" side={card.second} />
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function Summary({ mulligan }: { mulligan: LiveMulligan }) {
  return (
    <section className="live-mulligan-summary" aria-labelledby="live-mulligan-summary-title">
      <h3 id="live-mulligan-summary-title">Mulligan sugerido</h3>
      <div className="live-mulligan-orders">
        {(["first", "second"] as const).map((order) => (
          <OrderSummary key={order} mulligan={mulligan} order={order} />
        ))}
      </div>
    </section>
  );
}

function OrderSummary({ mulligan, order }: { mulligan: LiveMulligan; order: Order }) {
  const label = order === "first" ? "Si vas Primero" : "Si vas Segundo";
  const names = new Map<Group, Map<string, number>>();
  for (const card of mulligan.cards) {
    const group = groupOf(card[order]);
    const counted = names.get(group) ?? new Map<string, number>();
    counted.set(card.name, (counted.get(card.name) ?? 0) + 1);
    names.set(group, counted);
  }
  return (
    <div role="group" aria-labelledby={`live-mulligan-${order}`} className="live-mulligan-order">
      <h4 id={`live-mulligan-${order}`}>{label}</h4>
      <dl>
        {GROUPS.filter((group) => names.has(group.key)).map((group) => (
          <div key={group.key} className={`live-mulligan-group is-${group.key}`}>
            <dt>{group.label}</dt>
            <dd>
              {[...names.get(group.key)!]
                .map(([name, count]) => (count > 1 ? `${name} ×${count}` : name))
                .join(", ")}
            </dd>
          </div>
        ))}
      </dl>
    </div>
  );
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

function SideCell({ label, side }: { label: string; side: LiveMulliganSide | null }) {
  if (side === null || side.in_hand.winrate === null) {
    return (
      <td aria-label={`${label}: nunca la tuviste en la mano`} className="live-side is-empty">
        <span className="verdict">Sin datos claros</span>
        <span className="muted cell-sample">Nunca la tuviste en la mano: decide tú</span>
      </td>
    );
  }
  const verdict = VERDICT[side.suggestion];
  const name = `${label}: ${verdict}. ${describeSide(side)}`;
  return (
    <td aria-label={name} title={name} className={`live-side is-${side.suggestion.replace("_", "-")}`}>
      <span className="verdict">{verdict}</span>
      <span className="confidence">{CONFIDENCE[side.suggestion]}</span>
      <span className="muted cell-sample">
        Con ella ganaste {side.in_hand.wins} de {side.in_hand.n} ({percent(side.in_hand.winrate)})
        {side.deck.winrate !== null && ` · Normalmente ${percent(side.deck.winrate)}`}
      </span>
    </td>
  );
}
