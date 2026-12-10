import type { DeckCard, LiveBoard, LiveBoardFollower, LiveRival, MyCardOnTurn, Phase, PlayPlan, VersusDeck } from "./api";
import { className } from "./classes";
import { CardArt } from "./CardArt";
import { percent } from "./labels";
import { DataMeter, SuggestionSymbol } from "./Suggestion";

/** Fewer matches against the class than this: the opponent's plays are a small sample. */
const FEW_MATCHES = 10;
/** A field older than this is shown with its age: live may have stopped. */
const STALE_SECONDS = 10;

const ARROW = { above: "▲", below: "▼" } as const;

/** The phases of a match (ticket 25 of phase 2): each player's own turns. */
const PHASE: Record<Phase, { name: string; turns: string }> = {
  early: { name: "temprano", turns: "T1–3" },
  mid: { name: "medio", turns: "T4–6" },
  late: { name: "tarde", turns: "T7+" },
};

/**
 * The coach's board during a detected match (ticket 12 of phase 2): both leaders and the
 * field as live reads them ("?" where a number was not read, never a guess), what this
 * opponent tends to play on their next turn in my history, and my cards whose play on my
 * turn goes notably with winning or losing. It informs; the game is played in the game.
 * My deck (DeckPanel) goes beside the turn log, not here.
 */
export function LiveBoardPanel({ board }: { board: LiveBoard }) {
  return (
    <div className="live-board">
      {board.rival && <RivalLine rival={board.rival} />}
      <FieldPanel board={board} />
      <div className="live-board-columns">
        <OpponentPanel board={board} />
        <MinePanel board={board} />
      </div>
    </div>
  );
}

function RivalLine({ rival }: { rival: LiveRival }) {
  const played = rival.wins + rival.losses;
  const standing = played === 0 ? "is-first" : rival.wins > rival.losses ? "is-ahead" : rival.wins < rival.losses ? "is-behind" : "is-even";
  return (
    <section className="panel live-rival" aria-labelledby="live-rival-title">
      <h3 id="live-rival-title" className="visually-hidden">
        Rival de esta Partida
      </h3>
      <span className="live-rival-label">Contra</span>
      <strong className="live-rival-name">{rival.name}</strong>
      {rival.points !== null && <span>{rival.points} PM</span>}
      <span className={`live-rival-record ${standing}`}>
        {played === 0
          ? `Primera vez contra ${rival.name}`
          : `Ya jugaste ${played} ${played === 1 ? "vez" : "veces"} contra ${rival.name}: ${rival.wins}–${rival.losses}`}
      </span>
      {rival.my_points !== null && <span className="muted">Tú: {rival.my_points} PM</span>}
    </section>
  );
}

function leader(value: number | null): string {
  return value === null ? "?" : String(value);
}

function FieldPanel({ board }: { board: LiveBoard }) {
  const { field } = board;
  return (
    <section className="panel live-field" aria-labelledby="live-leaders-title">
      <h3 id="live-leaders-title" className="visually-hidden">
        Líderes
      </h3>
      {field === null ? (
        <p className="muted">Todavía no llegó el campo: aparece cuando la detección lee el primer Turno (con --campo).</p>
      ) : (
        <>
          <div className="live-sides">
            <Side
              side="theirs"
              title="Rival"
              leaderLabel="Líder del Rival"
              leaderValue={field.opponent_leader}
              rowLabel="Campo del Rival"
              followers={field.opponent}
            />
            <Side side="mine" title="Tú" leaderLabel="Tu líder" leaderValue={field.my_leader} rowLabel="Tu campo" followers={field.me} />
          </div>
          {field.age_seconds > STALE_SECONDS && (
            <p className="muted live-stale">Campo de hace {Math.round(field.age_seconds)} s: ¿sigue corriendo la detección?</p>
          )}
        </>
      )}
    </section>
  );
}

type SideProps = {
  side: "theirs" | "mine";
  title: string;
  leaderLabel: string;
  leaderValue: number | null;
  rowLabel: string;
  followers: LiveBoardFollower[];
};

/** One side of the board: its leader, and below it its followers. */
function Side({ side, title, leaderLabel, leaderValue, rowLabel, followers }: SideProps) {
  return (
    <div role="group" aria-label={title} className={`live-side-column is-${side}`}>
      <p className={`live-leader is-${side}`} aria-label={`${leaderLabel}: ${leaderValue === null ? "sin leer" : leaderValue}`}>
        <span className="muted">{title}</span>
        <strong>{leader(leaderValue)}</strong>
      </p>
      <Row label={rowLabel} side={side} followers={followers} />
    </div>
  );
}

function Row({ label, side, followers }: { label: string; side: "theirs" | "mine"; followers: LiveBoardFollower[] }) {
  if (followers.length === 0) {
    return (
      <p className="live-row-empty muted" aria-label={label}>
        Sin Seguidores
      </p>
    );
  }
  return (
    <ul className={`live-row is-${side}`} aria-label={label}>
      {followers.map((follower, index) => (
        <li key={index} className="live-follower">
          <span className="live-follower-name">{follower.name ?? "Seguidor"}</span>{" "}
          <span className="live-follower-stats">
            {leader(follower.attack)}/{leader(follower.defense)}
          </span>
        </li>
      ))}
    </ul>
  );
}

function Arrow({ versus }: { versus: VersusDeck | null }) {
  if (!versus || !versus.notable || (versus.vs_deck !== "above" && versus.vs_deck !== "below")) return null;
  return <span className={`vs-deck is-${versus.vs_deck}`}>{ARROW[versus.vs_deck]}</span>;
}

function OpponentPanel({ board }: { board: LiveBoard }) {
  const { opponent } = board;
  const title = `El Rival en su Turno ${opponent.turn_number}`;
  const known = opponent.opponent_class_id !== null;
  const { name, turns } = PHASE[opponent.phase];
  return (
    <section className="panel live-opponent" aria-label={title}>
      <h3>
        {title}{" "}
        <span className="muted">
          · {name} ({turns}) · {opponent.play_points} PP
        </span>
      </h3>
      {!known ? (
        <p className="muted">Esperando la primera Carta del Rival para saber su Clase.</p>
      ) : (
        <>
          <p className="muted">
            {className(opponent.opponent_class_id!)}
            {opponent.tag && ` · ${opponent.tag}`} · {opponent.reached} de {opponent.matches.n} Partidas llegaron a {turns}
            {opponent.reached > 0 && opponent.reached < FEW_MATCHES && <span className="badge is-small">Pocos datos</span>}
          </p>
          {opponent.matches.n === 0 ? (
            <p className="muted">Todavía no tienes Partidas contra esta Clase.</p>
          ) : opponent.plays.length === 0 ? (
            <p className="muted">
              En tus Partidas, el Rival no jugó en {turns} nada registrado que pueda pagar con {opponent.play_points} PP.
            </p>
          ) : (
            <ul className="live-list">
              {opponent.plays.map((play) => {
                const label =
                  `${play.name}: la jugó en ${turns} en ${play.seen_in_phase} de las ${opponent.reached} Partidas que llegaron; ` +
                  `tu winrate entonces ${play.winrate.winrate === null ? "sin datos" : percent(play.winrate.winrate)}`;
                return (
                  <li key={play.base_card_id} title={label} className={play.played_this_match ? "is-played" : undefined}>
                    <span className="card-cost">{play.cost}</span>
                    <CardArt cardId={play.base_card_id} />
                    <span className="live-list-name">
                      <Arrow versus={play.versus} /> {play.name}
                      {play.played_this_match && <span className="badge is-small">Ya la jugó</span>}
                    </span>
                    <span className="live-list-number">
                      <strong>{percent(play.share)}</strong>
                      <span className="muted cell-sample">
                        {play.seen_in_phase} de {opponent.reached}
                      </span>
                    </span>
                  </li>
                );
              })}
            </ul>
          )}
        </>
      )}
    </section>
  );
}

/** What to do with a card of mine this turn, in a word or two (for its tooltip). */
const PLAY_VERDICT: Record<MyCardOnTurn["suggestion"], string> = {
  play: "Juégala",
  hold: "Mejor guárdala",
  lean_play: "Juégala",
  lean_hold: "Mejor guárdala",
  no_difference: "Da igual",
  few_data: "Sin datos claros",
};
/** What to do with a card of mine this turn, in a word, beside its symbol. */
const PLAY_WORD: Record<MyCardOnTurn["suggestion"], string> = {
  play: "Juégala",
  hold: "Guárdala",
  lean_play: "Juégala",
  lean_hold: "Guárdala",
  no_difference: "Da igual",
  few_data: "Faltan datos",
};
/** What to do with a card of mine this turn, at a glance. */
const PLAY_SYMBOL: Record<MyCardOnTurn["suggestion"], string> = {
  play: "✓",
  hold: "‖",
  lean_play: "✓",
  lean_hold: "‖",
  no_difference: "=",
  few_data: "?",
};
const PLAY_CONFIDENCE: Record<MyCardOnTurn["suggestion"], string> = {
  play: "Diferencia notable",
  hold: "Diferencia notable",
  lean_play: "Pocas Partidas: es una tendencia",
  lean_hold: "Pocas Partidas: es una tendencia",
  no_difference: "Ganas lo mismo",
  few_data: "Pocas Partidas: decide tú",
};

function chance(value: number | null | undefined): string {
  return value == null ? "—" : percent(value);
}

/**
 * My hand on my turn, compact like the live mulligan. With live reading it on the screen
 * (ticket 14 of phase 2), my hand as read: by cost, the ones I cannot pay this turn dimmed,
 * "?" where it is not clearly the card, and the cards it could not tell. Without a reading,
 * what I know I hold (the hand after the mulligan, plus the cards added to it, minus the
 * ones played: ordinary draws are not detected). Then the cards of my deck I can pay this
 * turn that I may hold, the likeliest first, and folded, the dearer ones. Each card I can
 * pay says how likely I hold one among the unknown cards in my hand (ticket 24 of phase 2)
 * and whether playing it on this turn went with winning; the sentences behind the symbols
 * are in the tooltips.
 */
function MinePanel({ board }: { board: LiveBoard }) {
  const { mine } = board;
  const turn = mine.turn_number;
  const title = `Tu mano en tu Turno ${turn}`;
  const payable = [...mine.playable].sort((a, b) => (b.hand_chance ?? 0) - (a.hand_chance ?? 0));
  const dearer = mine.deck.cards.filter((card) => card.cost > mine.play_points);
  const phase = PHASE[mine.phase].turns;
  return (
    <section className="panel live-mine" aria-label={title}>
      <h3>
        {title}{" "}
        <span className="muted">
          · {mine.extra_play_point ? `${mine.play_points - 1} PP + 1 extra` : `${mine.play_points} PP`}
        </span>
      </h3>
      {mine.plans.length > 0 && (
        <>
          <h4 className="live-subtitle">
            {mine.plans_source === "turn"
              ? `Lo que sueles jugar en tu Turno ${turn}`
              : mine.plans_source === "phase"
                ? `Lo que sueles jugar en ${phase}`
                : "Plan de PP por coste"}
          </h4>
          <ul className="live-plans" aria-label="Plan de PP">
            {mine.plans.map((plan, index) => (
              <Plan key={index} plan={plan} playPoints={mine.play_points} phase={phase} of={mine.plans_of} source={mine.plans_source} turn={turn} />
            ))}
          </ul>
        </>
      )}
      {mine.hand_read ? (
        <ReadHand board={board} phase={phase} />
      ) : (
        <KnownHand board={board} phase={phase} />
      )}
      {payable.length > 0 && (
        <>
          <h4 className="live-subtitle" title={mine.hand_read ? "Cartas de tu Lista que pagas este Turno y que podrían ser las de tu mano sin leer, con la probabilidad de que tengas alguna." : "Cartas de tu Lista que pagas este Turno y que podrías tener entre las que robaste sin saber cuáles, con la probabilidad de que tengas alguna."}>Quizás tienes y puedes pagar</h4>
          <ul className="live-list live-drawn" aria-label="Quizás tienes y puedes pagar">
            {payable.map((card) => (
              <MyCard key={card.base_card_id} card={card} phase={phase} turn={turn} mayHold />
            ))}
          </ul>
        </>
      )}
      {dearer.length > 0 && (
        <details className="live-dearer" aria-label="Más caras">
          <summary>Más caras ({dearer.length})</summary>
          <ul className="live-list live-dearer-list">
            {dearer.map((card) => (
              <DearerCard key={card.base_card_id} card={card} />
            ))}
          </ul>
        </details>
      )}
    </section>
  );
}

/** My hand as live read it on the screen; how old the reading is when live may have stopped. */
function ReadHand({ board, phase }: { board: LiveBoard; phase: string }) {
  const { mine } = board;
  return (
    <>
      <h4 className="live-subtitle" title="Leída en la pantalla. ? : no es claramente esa Carta, es la que más se parece.">
        Tu mano
      </h4>
      {mine.hand_age_seconds !== null && mine.hand_age_seconds > STALE_SECONDS && (
        <p className="muted live-stale">Mano de hace {Math.round(mine.hand_age_seconds)} s</p>
      )}
      {mine.hand.length === 0 && mine.unread.length === 0 ? (
        <p className="muted">Tu mano está vacía.</p>
      ) : (
        <ul className="live-list live-hand" aria-label="Tu mano">
          {mine.hand.map((card) => (
            <MyCard
              key={`${card.base_card_id}-${card.cost}-${card.doubtful ? "?" : ""}`}
              card={card}
              phase={phase}
              turn={mine.turn_number}
              unpayable={card.cost > mine.play_points}
            />
          ))}
          {mine.unread.map((cost, index) => (
            <li key={`unread-${index}`} className="live-my-card is-unread" title="No se pudo leer qué Carta es">
              {cost !== null && <span className="card-cost">{cost}</span>}
              <span className="live-list-name muted">Carta sin leer</span>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}

/** What I know I hold without a reading of the screen, and how many cards I drew without knowing which. */
function KnownHand({ board, phase }: { board: LiveBoard; phase: string }) {
  const { mine } = board;
  const unknown = mine.deck.unknown_in_hand;
  return (
    <>
      <h4 className="live-subtitle">Sabes que tienes</h4>
      {!mine.mulligan_known && (
        <p className="muted">Sin Mulligan registrado: solo ves las Cartas que te llegaron por efectos. Regístralo para ver tu mano.</p>
      )}
      {mine.hand.length === 0 ? (
        <p className="muted">No sabes de ninguna Carta en tu mano.</p>
      ) : (
        <ul className="live-list live-hand" aria-label="Sabes que tienes">
          {mine.hand.map((card) => (
            <MyCard key={card.base_card_id} card={card} phase={phase} turn={mine.turn_number} />
          ))}
        </ul>
      )}
      {unknown > 0 && (
        <p className="live-unknown" title="Tus robos normales todavía no se detectan: lo que robaste puede estar abajo, con la probabilidad de que lo tengas.">
          {unknown === 1 ? "Y 1 Carta que robaste y no sabes cuál." : `Y ${unknown} Cartas que robaste y no sabes cuáles.`}
        </p>
      )}
    </>
  );
}

/** The chance of holding the card among the unknown cards in my hand. */
function HandChance({ value }: { value: number | null | undefined }) {
  return (
    <span className="live-chance">
      <strong>{chance(value)}</strong>
      <span className="muted">de tenerla</span>
    </span>
  );
}

type MyCardProps = {
  card: MyCardOnTurn;
  phase: string;
  /** My turn number now. */
  turn: number;
  /** A card of my deck I can pay, not one I know I hold. */
  mayHold?: boolean;
  /** A card in my hand that costs more than my play points this turn. */
  unpayable?: boolean;
};

/** A score in points, signed: +12, −5, ±0. */
function signedPoints(score: number): string {
  if (score === 0) return "±0";
  return score > 0 ? `+${score}` : `−${-score}`;
}

function MyCard({ card, phase, turn, mayHold = false, unpayable = false }: MyCardProps) {
  const then = card.played_then;
  const known = !mayHold;
  // Ticket 30: on this very turn when there are matches enough, else in its phase.
  const when = card.scope === "turn" ? `T${turn}` : phase;
  const whenLong = card.scope === "turn" ? `tu Turno ${turn}` : phase;
  const numbers =
    then === null || then.winrate === null
      ? `Nunca la jugaste en ${whenLong}`
      : `Jugada en ${whenLong} ganaste ${then.wins} de ${then.n} (${percent(then.winrate)})` +
        (card.deck?.winrate != null ? ` · Normalmente ${percent(card.deck.winrate)}` : "") +
        (card.score !== null ? ` · ${signedPoints(card.score)} puntos sobre lo normal` : "");
  const title =
    (card.doubtful ? "No es claramente esta Carta: es la que más se parece. " : "") +
    `${PLAY_VERDICT[card.suggestion]}. ${numbers}. ${PLAY_CONFIDENCE[card.suggestion]}` +
    (known ? "" : `. En tu mano ${chance(card.hand_chance)} · Próximo robo ${chance(card.draw_chance)}`) +
    (unpayable ? ". No la pagas este Turno" : "");
  const kind = card.suggestion.replace("lean_", "").replace("_", "-");
  const classes = ["live-my-card", `is-${card.suggestion.replace("_", "-")}`, card.doubtful && "is-doubtful", unpayable && "is-unpayable"];
  return (
    <li className={classes.filter(Boolean).join(" ")} title={title}>
      <span className="card-cost">{card.cost}</span>
      <CardArt cardId={card.base_card_id} />
      <span className="live-list-name">
        {card.name}
        {card.doubtful && "?"}
        {known && card.copies > 1 && ` ×${card.copies}`}
      </span>
      {!known && <HandChance value={card.hand_chance} />}
      <span className="live-side-body">
        <SuggestionSymbol symbol={PLAY_SYMBOL[card.suggestion]} kind={kind} lean={card.suggestion.startsWith("lean_")} />
        <span className="live-side-numbers">
          <span className="live-verdict">
            <strong className={`suggestion-word is-${kind}`}>{PLAY_WORD[card.suggestion]}</strong>
            {card.score !== null && (
              <span className={`live-score is-${card.score > 0 ? "above" : card.score < 0 ? "below" : "even"}`}>{signedPoints(card.score)}</span>
            )}
          </span>
          {then === null || then.winrate === null ? (
            <span className="muted">nunca en {when}</span>
          ) : (
            <span className="muted">
              ganaste {then.wins} de {then.n} en {when}
            </span>
          )}
          <DataMeter matches={then?.n ?? 0} />
        </span>
      </span>
    </li>
  );
}

type PlanProps = { plan: PlayPlan; playPoints: number; phase: string; of: number; source: LiveBoard["mine"]["plans_source"]; turn: number };

/**
 * Cards to play together this turn: what I usually play (how often, and how many of those
 * matches I won), or by cost without history. A card I may not hold is dashed, with the
 * chance I hold it.
 */
function Plan({ plan, playPoints, phase, of, source, turn }: PlanProps) {
  const usual = plan.times !== null;
  const where = source === "turn" ? `de las Partidas que llegaron a tu Turno ${turn}` : `de tus Turnos en ${phase} en que jugaste algo`;
  const edge = Math.round(plan.edge * 100);
  const title = usual
    ? `La jugaste en ${plan.times} ${where} y ganaste ${plan.wins}. Usa ${plan.play_points} de ${playPoints} PP.`
    : `Usa ${plan.play_points} de ${playPoints} PP. ` +
      (edge === 0 ? `Sin ventaja conocida en ${phase}` : `Ventaja en ${phase}: ${edge > 0 ? "+" : ""}${edge} puntos sobre lo normal`) +
      ". Solo cuenta el coste base y los lugares libres de tu campo.";
  return (
    <li className={`live-plan${plan.chance < 1 ? " is-maybe" : ""}`} title={title}>
      <span className="live-plan-cards">
        {plan.cards.length === 0 && <span className="plan-card is-nothing">Sin jugar Cartas</span>}
        {plan.cards.map((card, index) => (
          <span key={index} className={`plan-card${card.known ? "" : " is-maybe"}`}>
            <span className="card-cost">{card.cost}</span>
            <CardArt cardId={card.base_card_id} />
            <span>{card.name}</span>
          </span>
        ))}
      </span>
      <span className="live-plan-numbers">
        {usual ? (
          <>
            <strong>
              {plan.times} de {of} {source === "turn" ? "Partidas" : "Turnos"}
            </strong>
            <span className="muted">ganaste {plan.wins}</span>
          </>
        ) : (
          <strong>
            {plan.play_points} de {playPoints} PP
          </strong>
        )}
        {plan.chance < 1 && <span className="muted">si la tienes · {percent(plan.chance)}</span>}
      </span>
    </li>
  );
}

function DearerCard({ card }: { card: DeckCard }) {
  return (
    <li title={`En tu mano ${chance(card.hand_chance)} · Próximo robo ${chance(card.draw_chance)}`}>
      <span className="card-cost">{card.cost}</span>
      <CardArt cardId={card.base_card_id} />
      <span className="live-list-name">
        {card.name} ×{card.copies_left}
      </span>
      <HandChance value={card.hand_chance} />
    </li>
  );
}

/**
 * My deck as far as the record shows (tickets 13 and 21 of phase 2), beside the turn log:
 * the copies not seen, cheapest first, each with the chance of drawing one next, the cost
 * I can pay this turn highlighted. Draws by effects are only noticed when what they drew
 * is played, so the numbers are approximate (said in the tooltip); plays beyond a card's
 * copies are named and not counted.
 */
export function DeckPanel({ board }: { board: LiveBoard }) {
  const { deck } = board.mine;
  const thisTurn = board.mine.play_points - (board.mine.extra_play_point ? 1 : 0);
  const approximate =
    `${deck.draws} ${deck.draws === 1 ? "robo" : "robos"} de Turno. Aproximado: los robos por efectos solo se notan ` +
    "cuando juegas lo que robaste. El % es el de robarla en tu próximo robo.";
  return (
    <section className="panel live-deck" aria-labelledby="live-deck-title">
      <h3 id="live-deck-title">Tu Mazo</h3>
      <p className="muted live-deck-summary" title={approximate}>
        {deck.in_deck} en el Mazo · {deck.unknown_in_hand} {deck.unknown_in_hand === 1 ? "desconocida" : "desconocidas"} en tu mano
        {deck.effect_draws > 0 && ` · ${deck.effect_draws} ${deck.effect_draws === 1 ? "robo" : "robos"} por efectos`}
      </p>
      {deck.without_effects.length > 0 && (
        <p className="muted live-note" title={deck.without_effects.join(", ")}>
          {deck.without_effects.length} {deck.without_effects.length === 1 ? "Carta" : "Cartas"} de tu Lista sin datos de efectos: lo que
          roban solo se nota cuando juegas lo robado.
        </p>
      )}
      {deck.over_copies.length > 0 && (
        <p className="notice warning">
          {deck.over_copies.join(", ")} {deck.over_copies.length === 1 ? "aparece jugada" : "aparecen jugadas"} más veces que sus copias: las
          de más no cuentan (puede ser una Fusión u otro efecto que la muestra en grande).
        </p>
      )}
      <ul className="live-deck-list" aria-label="Cartas en tu Mazo">
        {deck.cards.map((card) => (
          <li key={card.base_card_id} className={card.cost === thisTurn ? "is-this-turn" : undefined}>
            <span className="card-cost">{card.cost}</span>
            <CardArt cardId={card.base_card_id} />
            <span className="live-deck-name">{card.name}</span>
            <span className="muted">×{card.copies_left}</span>
            <span className="live-deck-chance">{chance(card.draw_chance)}</span>
          </li>
        ))}
      </ul>
    </section>
  );
}
