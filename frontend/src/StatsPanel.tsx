import { useCallback, useEffect, useState } from "react";

import type {
  ApiClient,
  CardStats,
  Deck,
  MulliganStats,
  OpponentClassCards,
  Origin,
  StatsFilters,
  TurnOrder,
  WinrateGroup,
  WinrateStats,
} from "./api";
import { CardStatsTable } from "./CardStatsTable";
import { MulliganStatsTable } from "./MulliganStatsTable";
import { OpponentCardsTable } from "./OpponentCardsTable";
import { CLASS_NAMES, className } from "./classes";
import { percent, REFRESH_MS, TURN_ORDER_LABEL } from "./labels";
import { usePolling } from "./usePolling";

const OPPONENT_CLASSES = Object.keys(CLASS_NAMES)
  .map(Number)
  .filter((id) => id !== 0);

export function StatsPanel({ api, refreshMs = REFRESH_MS }: { api: ApiClient; refreshMs?: number }) {
  const [filters, setFilters] = useState<StatsFilters>({});
  const [decks, setDecks] = useState<Deck[]>([]);
  const [stats, setStats] = useState<WinrateStats | null>(null);
  const [cards, setCards] = useState<CardStats[] | null>(null);
  const [mulligan, setMulligan] = useState<MulliganStats | null>(null);
  const [opponentCards, setOpponentCards] = useState<OpponentClassCards[] | null>(null);
  const [tags, setTags] = useState<string[]>([]);
  const [updatedAt, setUpdatedAt] = useState<Date | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.listDecks().then(setDecks, () => setDecks([]));
    api.getOpponentTagSuggestions().then(setTags, () => setTags([]));
  }, [api]);

  const load = useCallback(() => {
    Promise.all([api.getWinrate(filters), api.getCardStats(filters), api.getMulliganStats(filters), api.getOpponentCardStats(filters)]).then(
      ([found, perCard, mulliganStats, opponent]) => {
        setStats(found);
        setCards(perCard.cards);
        setMulligan(mulliganStats);
        setOpponentCards(opponent.classes);
        setUpdatedAt(new Date());
        setError(null);
      },
      (failure) => setError(failure instanceof Error ? failure.message : String(failure)),
    );
  }, [api, filters]);
  usePolling(load, refreshMs);

  function choose<K extends keyof StatsFilters>(key: K, value: StatsFilters[K] | undefined) {
    setFilters((current) => {
      const next = { ...current };
      if (value === undefined) delete next[key];
      else next[key] = value;
      return next;
    });
  }

  return (
    <section className="stats-screen">
      <h2 className="screen-title">Estadísticas</h2>

      <div className="stats-filters panel">
        <label className="field-inline">
          Orden de turno
          <select
            value={filters.turn_order ?? ""}
            onChange={(event) => choose("turn_order", (event.target.value || undefined) as TurnOrder | undefined)}
          >
            <option value="">Todos</option>
            <option value="first">Primero</option>
            <option value="second">Segundo</option>
          </select>
        </label>
        <label className="field-inline">
          Clase rival
          <select
            value={filters.opponent_class_id ?? ""}
            onChange={(event) => choose("opponent_class_id", event.target.value ? Number(event.target.value) : undefined)}
          >
            <option value="">Todas</option>
            {OPPONENT_CLASSES.map((id) => (
              <option key={id} value={id}>
                {className(id)}
              </option>
            ))}
          </select>
        </label>
        <label className="field-inline">
          Mazo
          <select value={filters.deck_id ?? ""} onChange={(event) => choose("deck_id", event.target.value ? Number(event.target.value) : undefined)}>
            <option value="">Todos</option>
            {decks.map((deck) => (
              <option key={deck.id} value={deck.id}>
                {deck.name}
              </option>
            ))}
          </select>
        </label>
        <label className="field-inline">
          Etiqueta del Rival
          <select value={filters.opponent_tag ?? ""} onChange={(event) => choose("opponent_tag", event.target.value || undefined)}>
            <option value="">Todas</option>
            {tags.map((tag) => (
              <option key={tag} value={tag}>
                {tag}
              </option>
            ))}
          </select>
        </label>
        <label className="field-inline">
          Origen
          <select value={filters.origin ?? ""} onChange={(event) => choose("origin", (event.target.value || undefined) as Origin | undefined)}>
            <option value="">Todas</option>
            <option value="detected">Detectadas</option>
            <option value="manual">A mano</option>
          </select>
        </label>
        <p className="muted stats-updated" aria-live="polite">
          Ranked · Rotación · se actualiza solo{updatedAt && ` · ${updatedAt.toLocaleTimeString("es")}`}
        </p>
      </div>

      {error && <p role="alert" className="notice danger">{error}</p>}
      {stats && stats.overall.n === 0 && (
        <p className="muted">Todavía no hay Partidas cerradas con resultado que cumplan estos filtros.</p>
      )}
      {stats && stats.overall.n > 0 && (
        <>
          <Overall group={stats.overall} />
          <div className="stats-tables">
            <WinrateTable
              title="Por Clase rival"
              rows={stats.by_opponent_class.map((row) => ({
                label: row.opponent_class_id === null ? "Sin Clase" : className(row.opponent_class_id),
                group: row,
              }))}
            />
            <WinrateTable
              title="Por Orden de turno"
              rows={stats.by_turn_order.map((row) => ({ label: TURN_ORDER_LABEL[row.turn_order], group: row }))}
            />
            {stats.by_opponent_tag.length > 0 && (
              <WinrateTable title="Por Etiqueta del Rival" rows={stats.by_opponent_tag.map((row) => ({ label: row.tag, group: row }))} />
            )}
          </div>
        </>
      )}
      {cards && (
        <section className="panel stats-cards" aria-label="Estadísticas por Carta">
          <h3>Por Carta · Turno en que la jugaste</h3>
          <p className="muted">
            Solo Partidas Completas. Una Carta jugada dos veces en el mismo Turno cuenta una vez. "No jugada": Partidas en que
            estaba en tu Lista y no la jugaste. "Mazo": el winrate de las Partidas con un Mazo que la usa; ▲▼ comparan con él, y
            el color de cada Turno usa el winrate ajustado, que con pocas Partidas se queda cerca del Mazo. Muestra qué se asocia
            con ganar, no qué lo causa.
          </p>
          <CardStatsTable cards={cards} />
        </section>
      )}
      {mulligan && (
        <section className="panel stats-cards" aria-label="Estadísticas de Mulligan">
          <h3>Mulligan</h3>
          <p className="muted">
            {mulligan.matches.n} Partidas con Mulligan
            {mulligan.matches.winrate !== null && ` · winrate ${percent(mulligan.matches.winrate)}`}. "En la mano": la Carta
            estaba en tu mano después del Mulligan (conservada o llegada al cambiar otra), comparada con el winrate de las Partidas
            con un Mazo que la lleva. ▲▼ se destacan con 5 puntos o más de diferencia y al menos 20 Partidas.
          </p>
          <MulliganStatsTable cards={mulligan.cards} />
        </section>
      )}
      {opponentCards && (
        <section className="panel stats-cards" aria-label="Cartas del Rival">
          <h3>Cartas del Rival</h3>
          <p className="muted">
            Por Clase rival, las Cartas que jugó el Rival (una vez por Partida), en cuántas Partidas aparecieron y tu winrate
            cuando las jugó, comparado con tu winrate contra esa Clase. Cuentan las Partidas Completas e Incompletas. Cada Turno
            del Rival se colorea alrededor de ese winrate, con el winrate ajustado.
          </p>
          {opponentCards.length === 0 && <p className="muted">Todavía no hay Partidas que cumplan estos filtros.</p>}
          {opponentCards.map((entry) => (
            <section key={entry.opponent_class_id ?? "none"} className="opponent-class-cards">
              <h4>
                {entry.opponent_class_id === null ? "Sin Clase" : className(entry.opponent_class_id)} · {entry.matches.n} Partidas
                {entry.matches.winrate !== null && ` · tu winrate ${percent(entry.matches.winrate)}`}
              </h4>
              {entry.cards.length === 0 ? (
                <p className="muted">No registraste Cartas del Rival contra esta Clase.</p>
              ) : (
                <OpponentCardsTable entry={entry} />
              )}
            </section>
          ))}
        </section>
      )}
    </section>
  );
}

function interval(group: WinrateGroup): string {
  if (group.ci_low === null || group.ci_high === null) return "—";
  return `${Math.round(group.ci_low * 100)}–${percent(group.ci_high)}`;
}

function Overall({ group }: { group: WinrateGroup }) {
  return (
    <section className="panel stats-overall" aria-label="Winrate general">
      <h3>Winrate general</h3>
      <p className="stats-hero">{group.winrate === null ? "—" : percent(group.winrate)}</p>
      <p className="muted">
        {group.wins} de {group.n} · IC 95 % {interval(group)}
        {group.small_sample && <SmallSample />}
      </p>
      <IntervalBar group={group} label="Winrate general" />
    </section>
  );
}

function SmallSample() {
  return (
    <span className="badge is-small" title="Pocas Partidas: el winrate todavía puede cambiar mucho">
      Muestra chica
    </span>
  );
}

function WinrateTable({ title, rows }: { title: string; rows: { label: string; group: WinrateGroup }[] }) {
  return (
    <section className="panel">
      <h3>{title}</h3>
      <table className="data-table stats-table" aria-label={title}>
        <thead>
          <tr>
            <th scope="col">{title.replace("Por ", "")}</th>
            <th scope="col" className="numeric">Partidas</th>
            <th scope="col" className="numeric">Winrate</th>
            <th scope="col">IC 95 %</th>
          </tr>
        </thead>
        <tbody>
          {rows.map(({ label, group }) => (
            <tr key={label} className={group.small_sample ? "is-small-sample" : undefined}>
              <th scope="row">
                {label}
                {group.small_sample && <SmallSample />}
              </th>
              <td className="numeric">
                {group.wins} de {group.n}
              </td>
              <td className="numeric">{group.winrate === null ? "—" : percent(group.winrate)}</td>
              <td>
                <IntervalBar group={group} label={label} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

/** The winrate as a dot on a 0-100 % track, its 95 % interval as a band, 50 % marked. */
function IntervalBar({ group, label }: { group: WinrateGroup; label: string }) {
  if (group.winrate === null || group.ci_low === null || group.ci_high === null) return null;
  const tooltip = `${label}: ${percent(group.winrate)} (${group.wins} de ${group.n}), IC 95 % ${interval(group)}`;
  return (
    <div className="interval-bar" title={tooltip} role="img" aria-label={tooltip}>
      <span className="interval-even" />
      <span className="interval-band" style={{ left: `${group.ci_low * 100}%`, width: `${(group.ci_high - group.ci_low) * 100}%` }} />
      <span className="interval-dot" style={{ left: `${group.winrate * 100}%` }} />
    </div>
  );
}
