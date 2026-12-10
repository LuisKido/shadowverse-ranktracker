import { useCallback, useState } from "react";

import type { ApiClient, Match, MatchSummary, Mulligan } from "./api";
import { className } from "./classes";
import { dateTime, RECORD_STATUS_LABEL, REFRESH_MS, RESULT_LABEL, TURN_ORDER_LABEL } from "./labels";
import { TurnLog } from "./MatchRecorder";
import { usePolling } from "./usePolling";

const NO_WARNINGS = new Map<number, string>();

export function HistoryPanel({ api, refreshMs = REFRESH_MS }: { api: ApiClient; refreshMs?: number }) {
  const [matches, setMatches] = useState<MatchSummary[] | null>(null);
  const [open, setOpen] = useState<Match | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    api.listMatches().then(
      (found) => {
        setMatches(found);
        setError(null);
      },
      (failure) => setError(failure instanceof Error ? failure.message : String(failure)),
    );
  }, [api]);
  usePolling(load, refreshMs);

  async function show(id: number) {
    try {
      setOpen(await api.getMatch(id));
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : String(failure));
    }
  }

  async function remove(match: Match) {
    await api.deleteMatch(match.id);
    setOpen(null);
    load();
  }

  if (open) return <MatchDetail match={open} onBack={() => setOpen(null)} onDelete={remove} />;

  return (
    <section className="history-screen">
      <h2 className="screen-title">Historial</h2>
      {error && <p role="alert" className="notice danger">{error}</p>}
      {matches?.length === 0 && <p className="muted">Todavía no hay Partidas registradas.</p>}
      {matches && matches.length > 0 && (
        <div className="panel table-scroll">
          <table className="data-table" aria-label="Partidas">
            <thead>
              <tr>
                <th scope="col">Fecha</th>
                <th scope="col">Mazo</th>
                <th scope="col">Rival</th>
                <th scope="col">Jugador</th>
                <th scope="col" className="numeric">Tus PM</th>
                <th scope="col">Orden</th>
                <th scope="col">Resultado</th>
                <th scope="col">Estado</th>
                <th scope="col">Origen</th>
                <th scope="col" className="numeric">Turnos</th>
                <th scope="col" className="numeric">Cartas</th>
                <th scope="col"><span className="visually-hidden">Abrir</span></th>
              </tr>
            </thead>
            <tbody>
              {matches.map((match) => (
                <tr key={match.id}>
                  <td>{dateTime(match.started_at)}</td>
                  <td>{match.deck_name}</td>
                  <td>{match.opponent_class_id === null ? "—" : className(match.opponent_class_id)}</td>
                  <td>
                    {match.opponent_name === null ? (
                      "—"
                    ) : (
                      <>
                        {match.opponent_name}
                        {match.opponent_points !== null && <span className="muted">{` ${match.opponent_points} PM`}</span>}
                      </>
                    )}
                  </td>
                  <td className="numeric">{match.my_points ?? "—"}</td>
                  <td>{TURN_ORDER_LABEL[match.turn_order]}</td>
                  <td>
                    <ResultBadge match={match} />
                  </td>
                  <td>{match.record_status ? RECORD_STATUS_LABEL[match.record_status] : "—"}</td>
                  <td>{match.detected ? "Detectada" : "Manual"}</td>
                  <td className="numeric">{match.turns}</td>
                  <td className="numeric">{match.events}</td>
                  <td>
                    <button type="button" className="button ghost compact" aria-label={`Ver Partida #${match.id}`} onClick={() => show(match.id)}>
                      Ver
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

function ResultBadge({ match }: { match: Pick<MatchSummary, "closed_at" | "result"> }) {
  if (match.closed_at === null) return <span className="badge is-live">En curso</span>;
  if (match.result === null) return <span className="muted">Sin resultado</span>;
  return <span className={`badge is-${match.result}`}>{RESULT_LABEL[match.result]}</span>;
}

function MatchDetail({ match, onBack, onDelete }: { match: Match; onBack: () => void; onDelete: (match: Match) => Promise<void> }) {
  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);

  async function remove() {
    setBusy(true);
    try {
      await onDelete(match);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="history-screen">
      <button type="button" className="button ghost compact" onClick={onBack}>
        ← Historial
      </button>
      <h2 className="screen-title">Partida #{match.id}</h2>
      <p className="muted">
        {dateTime(match.started_at)} · {match.deck_list.deck_name} · {TURN_ORDER_LABEL[match.turn_order]} · Rival:{" "}
        {match.opponent_class_id === null ? "—" : className(match.opponent_class_id)}
        {match.opponent_name !== null && ` · ${match.opponent_name}${match.opponent_points !== null ? ` (${match.opponent_points} PM)` : ""}`}
        {match.my_points !== null && ` · Tus PM: ${match.my_points}`} · {match.detected ? "Detectada" : "Manual"}
        {match.record_status && ` · ${RECORD_STATUS_LABEL[match.record_status]}`} · <ResultBadge match={match} />
      </p>
      {match.note && <p>{match.note}</p>}

      <div className="history-detail">
        <MulliganView mulligan={match.mulligan} />
        <TurnLog match={match} warnings={NO_WARNINGS} />
      </div>

      {confirming ? (
        <div className="deck-delete-confirm">
          <p role="alert">¿Borrar la Partida #{match.id}? Se borran también su Mulligan y sus eventos.</p>
          <button type="button" className="button danger" disabled={busy} onClick={remove}>
            Sí, borrar
          </button>
          <button type="button" className="button ghost" onClick={() => setConfirming(false)}>
            Cancelar
          </button>
        </div>
      ) : (
        <button type="button" className="button ghost deck-delete" onClick={() => setConfirming(true)}>
          Borrar Partida
        </button>
      )}
    </section>
  );
}

function MulliganView({ mulligan }: { mulligan: Mulligan | null }) {
  return (
    <section className="panel" aria-label="Mulligan">
      <h3>Mulligan</h3>
      {mulligan === null ? (
        <p className="muted">Sin Mulligan registrado.</p>
      ) : (
        <>
          <ul className="mulligan-cards">
            {mulligan.opening_hand.map((card, index) => (
              <li key={index} className={card.kept ? "chip" : "chip is-returned"}>
                <span>{card.card_name}</span>
                <span className="chip-kind">{card.kept ? "Conservada" : "Devuelta"}</span>
              </li>
            ))}
          </ul>
          {mulligan.replacements.length > 0 && (
            <>
              <p className="muted">Reemplazos</p>
              <ul className="mulligan-cards">
                {mulligan.replacements.map((card, index) => (
                  <li key={index} className="chip">
                    {card.card_name}
                  </li>
                ))}
              </ul>
            </>
          )}
        </>
      )}
    </section>
  );
}
