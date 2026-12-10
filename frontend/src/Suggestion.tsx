/** Matches a firm suggestion needs (the backend's NOTABLE_MIN_MATCHES). */
export const SURE_MATCHES = 20;

/**
 * A suggestion at a glance, shared by the live mulligan and the live board: a symbol in a
 * circle, green for the good move, red for the bad one, grey for no difference or few
 * data, with a dashed border when it is only a leaning.
 */
export function SuggestionSymbol({ symbol, kind, lean = false }: { symbol: string; kind: string; lean?: boolean }) {
  return <span className={`suggestion-symbol is-${kind}${lean ? " is-lean" : ""}`}>{symbol}</span>;
}

/** How many of the matches a firm suggestion needs there already are. */
export function DataMeter({ matches }: { matches: number }) {
  const now = Math.min(matches, SURE_MATCHES);
  return (
    <span
      role="meter"
      aria-label={`${now} de ${SURE_MATCHES} Partidas para estar seguro`}
      aria-valuenow={now}
      aria-valuemin={0}
      aria-valuemax={SURE_MATCHES}
      className="suggestion-meter"
    >
      <span style={{ width: `${(now / SURE_MATCHES) * 100}%` }} />
    </span>
  );
}
