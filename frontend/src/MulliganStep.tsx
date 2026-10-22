import { useMemo, useRef, useState } from "react";

import type { ApiClient, Match } from "./api";
import { CardPicker, type PickerCard } from "./CardPicker";
import { describeError } from "./MatchScreen";

const OPENING_HAND_SIZE = 4;

type HandCard = { card_id: number; name: string; kept: boolean };
type Replacement = { card_id: number; name: string };

type Props = {
  api: ApiClient;
  match: Match;
  onSaved: (match: Match) => void;
  onSkip: () => void;
};

/** Opening hand (4 cards, kept or returned) and one replacement per returned card. */
export function MulliganStep({ api, match, onSaved, onSkip }: Props) {
  const nameOf = useMemo(() => new Map(match.deck_list.cards.map((entry) => [entry.card_id, entry.name])), [match.deck_list.cards]);
  const [hand, setHand] = useState<HandCard[]>(
    () =>
      match.mulligan?.opening_hand.map((card) => ({ card_id: card.card_id, name: card.card_name, kept: card.kept ?? true })) ?? [],
  );
  const [replacements, setReplacements] = useState<Replacement[]>(
    () => match.mulligan?.replacements.map((card) => ({ card_id: card.card_id, name: card.card_name })) ?? [],
  );
  const [error, setError] = useState<string | null>(null);
  const search = useRef<HTMLInputElement>(null);

  const returned = hand.filter((card) => !card.kept).length;
  const handIsFull = hand.length === OPENING_HAND_SIZE;
  const isConsistent = handIsFull && replacements.length === returned;

  const used = useMemo(() => {
    const counts = new Map<number, number>();
    for (const card of [...hand, ...replacements]) counts.set(card.card_id, (counts.get(card.card_id) ?? 0) + 1);
    return counts;
  }, [hand, replacements]);

  function pick(card: PickerCard) {
    const name = nameOf.get(card.card_id) ?? card.name;
    if (!handIsFull) setHand([...hand, { card_id: card.card_id, name, kept: true }]);
    else if (replacements.length < returned) setReplacements([...replacements, { card_id: card.card_id, name }]);
  }

  function toggleKept(index: number) {
    const next = hand.map((card, i) => (i === index ? { ...card, kept: !card.kept } : card));
    setHand(next);
    const stillReturned = next.filter((card) => !card.kept).length;
    if (replacements.length > stillReturned) setReplacements(replacements.slice(0, stillReturned));
  }

  function removeFromHand(index: number) {
    const next = hand.filter((_, i) => i !== index);
    setHand(next);
    setReplacements(replacements.slice(0, next.filter((card) => !card.kept).length));
  }

  async function save() {
    setError(null);
    try {
      onSaved(
        await api.setMulligan(match.id, {
          opening_hand: hand.map((card) => ({ card_id: card.card_id, kept: card.kept })),
          replacements: replacements.map((card) => card.card_id),
        }),
      );
    } catch (failure) {
      setError(describeError(failure));
      search.current?.focus();
    }
  }

  const instruction = !handIsFull
    ? `Elige las ${OPENING_HAND_SIZE} Cartas de tu Mano inicial (${hand.length}/${OPENING_HAND_SIZE}).`
    : replacements.length < returned
      ? `Elige los Reemplazos de las Cartas Devueltas (${replacements.length}/${returned}).`
      : "Listo. Revisa y guarda.";

  return (
    <div className="match-layout">
      <section className="match-main" aria-label="Mulligan">
        <header className="turn-banner is-mulligan">
          <div>
            <p className="turn-banner-deck">{match.deck_list.deck_name} · antes del Turno 1</p>
            <h2>Mulligan</h2>
          </div>
          <div className="turn-actions">
            <button type="button" className="button ghost" onClick={onSkip}>
              Saltar Mulligan
            </button>
            <button type="button" className="button primary" disabled={!isConsistent} onClick={save}>
              Guardar Mulligan
            </button>
          </div>
        </header>

        <p className="muted">{instruction}</p>
        {error && (
          <p role="alert" className="notice danger">
            {error}
          </p>
        )}

        <CardPicker cards={match.deck_list.cards} used={used} onPick={pick} inputRef={search} />
      </section>

      <aside className="match-side">
        <section className="panel mulligan-panel" aria-label="Mano">
          <h3>Mano inicial</h3>
          <ul aria-label="Mano inicial" className="hand">
            {hand.map((card, index) => (
              <li key={index} className={card.kept ? "hand-card" : "hand-card is-returned"}>
                <span className="hand-card-name">{card.name}</span>
                <button
                  type="button"
                  className={card.kept ? "pill is-kept" : "pill is-returned"}
                  aria-label={`${card.kept ? "Devolver" : "Conservar"} ${card.name}`}
                  onClick={() => toggleKept(index)}
                >
                  {card.kept ? "Conservada" : "Devuelta"}
                </button>
                <button type="button" className="icon-button" aria-label={`Quitar ${card.name}`} onClick={() => removeFromHand(index)}>
                  ×
                </button>
              </li>
            ))}
            {Array.from({ length: OPENING_HAND_SIZE - hand.length }, (_, index) => (
              <li key={`empty-${index}`} className="hand-card is-empty" aria-hidden="true">
                —
              </li>
            ))}
          </ul>

          {returned > 0 && (
            <>
              <h3>
                Reemplazos {replacements.length}/{returned}
              </h3>
              <ul aria-label="Reemplazos" className="hand">
                {replacements.map((card, index) => (
                  <li key={index} className="hand-card">
                    <span className="hand-card-name">{card.name}</span>
                    <button
                      type="button"
                      className="icon-button"
                      aria-label={`Quitar Reemplazo ${card.name}`}
                      onClick={() => setReplacements(replacements.filter((_, i) => i !== index))}
                    >
                      ×
                    </button>
                  </li>
                ))}
              </ul>
            </>
          )}
        </section>
      </aside>
    </div>
  );
}
