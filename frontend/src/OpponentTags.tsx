import { useEffect, useState, type KeyboardEvent } from "react";

import type { ApiClient, Match } from "./api";
import { describeError } from "./MatchScreen";

type Props = { api: ApiClient; match: Match; onChange: (match: Match) => void };

/** Free tags for the opponent's archetype (e.g. "Dragon rampa"), with the ones used before as suggestions. */
export function OpponentTags({ api, match, onChange }: Props) {
  const [draft, setDraft] = useState("");
  const [suggestions, setSuggestions] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.getOpponentTagSuggestions().then(setSuggestions, () => setSuggestions([]));
  }, [api]);

  async function change(action: () => Promise<Match>) {
    setError(null);
    try {
      onChange(await action());
    } catch (failure) {
      setError(describeError(failure));
    }
  }

  async function add() {
    const tag = draft.trim();
    if (!tag) return;
    setDraft("");
    await change(() => api.addOpponentTag(match.id, tag));
    if (!suggestions.some((each) => each.toLowerCase() === tag.toLowerCase())) setSuggestions([...suggestions, tag]);
  }

  function onKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === "Enter" && !event.ctrlKey && !event.metaKey) {
      event.preventDefault();
      add();
    }
  }

  return (
    <section className="panel opponent-tags" aria-label="Rival">
      <h3>Etiquetas del Rival</h3>
      <ul aria-label="Etiquetas del Rival" className="tag-list">
        {match.opponent_tags.map((tag) => (
          <li key={tag} className="chip tag">
            {tag}
            <button
              type="button"
              className="icon-button small"
              aria-label={`Quitar etiqueta ${tag}`}
              onClick={() => change(() => api.removeOpponentTag(match.id, tag))}
            >
              ×
            </button>
          </li>
        ))}
      </ul>
      <input
        aria-label="Etiquetas del Rival"
        list="opponent-tag-suggestions"
        placeholder="Arquetipo, p. ej. Dragon rampa · Enter"
        value={draft}
        onChange={(event) => setDraft(event.target.value)}
        onKeyDown={onKeyDown}
      />
      <datalist id="opponent-tag-suggestions">
        {suggestions
          .filter((tag) => !match.opponent_tags.some((each) => each.toLowerCase() === tag.toLowerCase()))
          .map((tag) => (
            <option key={tag} value={tag} data-testid="opponent-tag-suggestion" />
          ))}
      </datalist>
      {error && (
        <p role="alert" className="notice danger">
          {error}
        </p>
      )}
    </section>
  );
}
