import { useMemo, useState, type KeyboardEvent, type RefObject } from "react";

export type PickerCard = { card_id: number; name: string; cost: number; copies?: number };

/** Lowercase without accents, so "angel" finds "Ángel". */
function normalize(text: string): string {
  return text.normalize("NFD").replace(/\p{Diacritic}/gu, "").toLowerCase();
}

function matchesQuery(name: string, query: string): boolean {
  const normalizedName = normalize(name);
  return normalize(query)
    .split(/\s+/)
    .filter(Boolean)
    .every((word) => normalizedName.includes(word));
}

/** A row after the cost rows. onlyWhenSearching rows stay hidden until something is typed. */
export type ExtraRow = { label: string; cards: PickerCard[]; onlyWhenSearching?: boolean };

type Props = {
  /** Shown as tiles grouped in rows by cost, cheapest first. */
  cards: PickerCard[];
  /** Rows after the cost rows, e.g. the generated cards. */
  extras?: ExtraRow[];
  /** How many of each card are already used; shown as "used/copies" when the card has copies. */
  used?: Map<number, number>;
  onPick: (card: PickerCard) => void;
  inputRef: RefObject<HTMLInputElement | null>;
  placeholder?: string;
};

/**
 * Card search plus clickable card grid. The search filters the grid; the first
 * visible card is active, arrows move it and Enter picks it.
 */
export function CardPicker({ cards, extras = [], used, onPick, inputRef, placeholder }: Props) {
  const [query, setQuery] = useState("");
  const [active, setActive] = useState(0);

  const shown = useMemo(() => cards.filter((card) => matchesQuery(card.name, query)), [cards, query]);
  const shownExtras = useMemo(() => {
    const searching = query.trim() !== "";
    return extras
      .filter((row) => searching || !row.onlyWhenSearching)
      .map((row) => ({ label: row.label, cards: row.cards.filter((card) => matchesQuery(card.name, query)) }))
      .filter((row) => row.cards.length > 0);
  }, [extras, query]);
  const options = [...shown, ...shownExtras.flatMap((row) => row.cards)];
  const activeIndex = Math.min(active, Math.max(options.length - 1, 0));

  const costRows = useMemo(() => {
    const rows = new Map<number, PickerCard[]>();
    for (const card of shown) rows.set(card.cost, [...(rows.get(card.cost) ?? []), card]);
    return [...rows.entries()].sort(([a], [b]) => a - b);
  }, [shown]);

  function pick(card: PickerCard | undefined) {
    if (!card) return;
    setQuery("");
    setActive(0);
    onPick(card);
  }

  function onKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.ctrlKey || event.metaKey || event.altKey) return;
    if (event.key === "ArrowDown" || event.key === "ArrowRight") {
      event.preventDefault();
      setActive(Math.min(activeIndex + 1, options.length - 1));
    } else if (event.key === "ArrowUp" || event.key === "ArrowLeft") {
      event.preventDefault();
      setActive(Math.max(activeIndex - 1, 0));
    } else if (event.key === "Enter") {
      event.preventDefault();
      pick(options[activeIndex]);
    } else if (event.key === "Escape") {
      setQuery("");
      setActive(0);
    }
  }

  function renderTile(card: PickerCard) {
    const index = options.indexOf(card);
    const count = used?.get(card.card_id) ?? 0;
    return (
      <div
        key={card.card_id}
        id={`card-option-${card.card_id}`}
        role="option"
        aria-selected={index === activeIndex}
        className="tile"
        data-played={count > 0 || undefined}
        data-exhausted={card.copies !== undefined && count >= card.copies ? true : undefined}
        data-over={card.copies !== undefined && count > card.copies ? true : undefined}
        onMouseDown={(event) => event.preventDefault()}
        onClick={() => pick(card)}
      >
        <span className="tile-name">{card.name}</span>
        {card.copies !== undefined && (
          <span className="tile-count">
            {" "}
            {count}/{card.copies}
          </span>
        )}
      </div>
    );
  }

  return (
    <>
      <div className="search">
        <input
          ref={inputRef}
          role="combobox"
          aria-label="Buscar Carta"
          data-card-search
          aria-expanded="true"
          aria-controls="card-options"
          aria-activedescendant={options[activeIndex] ? `card-option-${options[activeIndex].card_id}` : undefined}
          autoFocus
          autoComplete="off"
          placeholder={placeholder ?? "Escribe para filtrar · clic o Enter para elegir"}
          value={query}
          onChange={(event) => {
            setQuery(event.target.value);
            setActive(0);
          }}
          onKeyDown={onKeyDown}
        />
      </div>

      <div id="card-options" role="listbox" aria-label="Cartas" className="card-grid">
        {costRows.map(([cost, row]) => (
          <div key={cost} role="group" aria-label={`Coste ${cost}`} className="cost-row">
            <span className="cost-gem" aria-hidden="true">
              {cost}
            </span>
            <div className="tiles">{row.map(renderTile)}</div>
          </div>
        ))}
        {shownExtras.map((row) => (
          <div key={row.label} role="group" aria-label={row.label} className="cost-row is-extra">
            <span className="cost-gem" aria-hidden="true" title={row.label}>
              ✦
            </span>
            <div className="tiles">{row.cards.map(renderTile)}</div>
          </div>
        ))}
        {options.length === 0 && <p className="empty">Ninguna Carta coincide con “{query}”.</p>}
      </div>
    </>
  );
}
