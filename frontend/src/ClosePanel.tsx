import { useState, type FormEvent } from "react";

import type { ApiClient, Match, RecordStatus, Result } from "./api";
import { CLASS_NAMES, classSlug } from "./classes";

const OPPONENT_CLASSES = Object.entries(CLASS_NAMES)
  .map(([id, name]) => ({ id: Number(id), name }))
  .filter((entry) => entry.id !== 0);

const RECORD_STATUSES: { value: RecordStatus; label: string }[] = [
  { value: "complete", label: "Completo" },
  { value: "incomplete", label: "Incompleto" },
  { value: "invalid", label: "Inválido" },
];

type Props = {
  api: ApiClient;
  match: Match;
  onChange: (match: Match) => void;
  onClosed: () => void;
  run: (action: () => Promise<void>) => void;
};

/** Opponent class (settable any time) and the match closing form. */
export function ClosePanel({ api, match, onChange, onClosed, run }: Props) {
  const [result, setResult] = useState<Result | null>(null);
  const [concession, setConcession] = useState(false);
  const [recordStatus, setRecordStatus] = useState<RecordStatus>("complete");
  const [note, setNote] = useState(match.note);

  function setOpponentClass(opponentClassId: number) {
    run(async () => onChange(await api.updateMatch(match.id, { opponent_class_id: opponentClassId })));
  }

  function close(event: FormEvent) {
    event.preventDefault();
    if (result === null || match.opponent_class_id === null) return;
    const opponentClassId = match.opponent_class_id;
    run(async () => {
      await api.closeMatch(match.id, {
        result,
        concession,
        record_status: recordStatus,
        note,
        opponent_class_id: opponentClassId,
      });
      onClosed();
    });
  }

  return (
    <form onSubmit={close} aria-label="Cierre de Partida" className="panel close-panel">
      <fieldset className="choice-group">
        <legend>Clase rival</legend>
        <div className="class-picker">
          {OPPONENT_CLASSES.map((entry) => (
            <label key={entry.id} className={`choice class-choice class-${classSlug(entry.id)}`}>
              <input
                type="radio"
                name="opponent-class"
                checked={match.opponent_class_id === entry.id}
                onChange={() => setOpponentClass(entry.id)}
              />
              <span>{entry.name}</span>
            </label>
          ))}
        </div>
      </fieldset>

      <fieldset className="choice-group">
        <legend>Resultado</legend>
        <div className="segmented">
          <label className="choice is-win">
            <input type="radio" name="result" checked={result === "win"} onChange={() => setResult("win")} />
            <span>Victoria</span>
          </label>
          <label className="choice is-loss">
            <input type="radio" name="result" checked={result === "loss"} onChange={() => setResult("loss")} />
            <span>Derrota</span>
          </label>
        </div>
      </fieldset>

      <div className="close-row">
        <label className="checkbox">
          <input type="checkbox" checked={concession} onChange={(event) => setConcession(event.target.checked)} />
          Rendición
        </label>
        <label className="field-inline">
          Estado de registro
          <select value={recordStatus} onChange={(event) => setRecordStatus(event.target.value as RecordStatus)}>
            {RECORD_STATUSES.map((status) => (
              <option key={status.value} value={status.value}>
                {status.label}
              </option>
            ))}
          </select>
        </label>
      </div>

      <label className="field">
        Nota
        <textarea value={note} rows={2} onChange={(event) => setNote(event.target.value)} />
      </label>

      <button type="submit" className="button primary block" disabled={result === null || match.opponent_class_id === null}>
        Cerrar Partida
      </button>
    </form>
  );
}
