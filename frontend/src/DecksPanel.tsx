import { useEffect, useState, type FormEvent } from "react";

import { ApiError, type ApiClient, type Deck, type DeckListPreview } from "./api";
import { className, classSlug } from "./classes";

function describeError(error: unknown): string {
  return error instanceof ApiError ? error.message : "Ocurrió un error inesperado.";
}

function cardCount(preview: { cards: { copies: number }[] }): number {
  return preview.cards.reduce((total, entry) => total + entry.copies, 0);
}

export function DecksPanel({ api, onDecksChanged }: { api: ApiClient; onDecksChanged?: () => void }) {
  const [decks, setDecks] = useState<Deck[]>([]);
  const [link, setLink] = useState("");
  const [name, setName] = useState("");
  const [preview, setPreview] = useState<DeckListPreview | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.listDecks().then(setDecks, (failure) => setError(describeError(failure)));
  }, [api]);

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setError(null);
    try {
      await action();
    } catch (failure) {
      setError(describeError(failure));
    } finally {
      setBusy(false);
    }
  }

  function showPreview(event: FormEvent) {
    event.preventDefault();
    run(async () => setPreview(await api.previewDeckImport(link)));
  }

  function save(event: FormEvent) {
    event.preventDefault();
    run(async () => {
      await api.createDeck(name, link);
      setDecks(await api.listDecks());
      setPreview(null);
      setLink("");
      setName("");
      onDecksChanged?.();
    });
  }

  return (
    <section className="decks-screen">
      <h2 className="screen-title">Mazos</h2>

      <ul aria-label="Mis Mazos" className="deck-list">
        {decks.map((deck) => (
          <li key={deck.id} className={`deck-card class-${classSlug(deck.class_id)}`}>
            <strong>{deck.name}</strong>
            <span className="muted">
              {className(deck.class_id)} · {cardCount(deck.current_list)} Cartas
            </span>
          </li>
        ))}
      </ul>

      <form onSubmit={showPreview} className="panel inline-form">
        <label className="field">
          Link del mazo
          <input value={link} onChange={(event) => setLink(event.target.value)} placeholder="https://latam.shadowverse-wb.com/…" />
        </label>
        <button type="submit" className="button primary" disabled={busy || !link.trim()}>
          Ver Lista
        </button>
      </form>

      {error && (
        <p role="alert" className="notice danger">
          {error}
        </p>
      )}

      {preview && (
        <section aria-label="Lista a importar" className="panel">
          <h3>
            {className(preview.class_id)} · {cardCount(preview)} Cartas
          </h3>
          <table className="preview-table">
            <tbody>
              {preview.cards.map((entry) => (
                <tr key={entry.card_id}>
                  <td>{entry.cost}</td>
                  <td>{entry.name}</td>
                  <td>×{entry.copies}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <form onSubmit={save} className="inline-form" style={{ marginTop: 16 }}>
            <label className="field">
              Nombre del Mazo
              <input value={name} onChange={(event) => setName(event.target.value)} />
            </label>
            <button type="submit" className="button primary" disabled={busy || !name.trim()}>
              Guardar Mazo
            </button>
          </form>
        </section>
      )}
    </section>
  );
}
