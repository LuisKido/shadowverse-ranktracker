export type Health = {
  status: "ok";
  schema_version: string | null;
};

export type CatalogSummary = {
  card_count: number;
  last_synced_at: string | null;
};

export type Card = {
  card_id: number;
  base_card_id: number;
  name: string;
  cost: number;
  atk: number;
  life: number;
  class_id: number;
  type: number;
  card_set_id: number;
  rarity: number;
  is_token: boolean;
  is_include_rotation: boolean;
  card_image_hash: string;
};

export type DeckListEntry = Pick<Card, "card_id" | "base_card_id" | "name" | "cost" | "class_id" | "type" | "is_token"> & {
  copies: number;
};

export type DeckListPreview = {
  deck_hash: string;
  class_id: number;
  battle_format: number;
  cards: DeckListEntry[];
};

export type DeckList = {
  id: number;
  deck_hash: string;
  battle_format: number;
  created_at: string;
  cards: DeckListEntry[];
};

export type Deck = {
  id: number;
  name: string;
  class_id: number;
  current_list: DeckList;
};

export type TurnOrder = "first" | "second";
export type Player = "me" | "opponent";
export type Result = "win" | "loss";
export type RecordStatus = "complete" | "incomplete" | "invalid";

export type Turn = { player: Player; number: number };

export type EventKind = "card_play" | "evolve" | "super_evolve";

export type MatchEvent = {
  id: number;
  player: Player;
  turn_number: number;
  kind: EventKind;
  card_id: number;
  card_name: string;
  is_token: boolean;
  recorded_at: string;
};

export type MulliganCard = { card_id: number; card_name: string; kept: boolean | null };

export type Mulligan = { opening_hand: MulliganCard[]; replacements: MulliganCard[] };

export type MulliganInput = {
  opening_hand: { card_id: number; kept: boolean }[];
  replacements: number[];
};

export type MatchDeckList = DeckList & { deck_id: number; deck_name: string; class_id: number };

export type Match = {
  id: number;
  deck_list: MatchDeckList;
  turn_order: TurnOrder;
  mode: string;
  format: string;
  opponent_class_id: number | null;
  current_turn: Turn;
  /** Every turn so far, in play order; the last one is current_turn. */
  turns: Turn[];
  result: Result | null;
  concession: boolean;
  record_status: RecordStatus | null;
  note: string;
  started_at: string;
  closed_at: string | null;
  events: MatchEvent[];
  mulligan: Mulligan | null;
  opponent_tags: string[];
};

export type Warning = { code: string; message: string };

export type RecordedEvent = { match: Match; warnings: Warning[] };

export type NewMatchDefaults = { deck_list_id: number | null; mode: string; format: string };

export type CardQuery = { q?: string; class_id?: number[]; is_token?: boolean };

export type MatchChanges = { opponent_class_id?: number | null; note?: string };

export type MatchClosing = {
  result: Result;
  concession: boolean;
  record_status: RecordStatus;
  note?: string;
  opponent_class_id?: number;
};

/** A domain error from the backend: a stable code plus a message in Spanish. */
export class ApiError extends Error {
  constructor(
    readonly code: string,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

/** The frontend's only door to the backend; tests swap it for a fake. */
export interface ApiClient {
  getHealth(): Promise<Health>;
  getCatalog(): Promise<CatalogSummary>;
  syncCatalog(): Promise<CatalogSummary>;
  listDecks(): Promise<Deck[]>;
  previewDeckImport(link: string): Promise<DeckListPreview>;
  createDeck(name: string, link: string): Promise<Deck>;
  searchCards(query: CardQuery): Promise<Card[]>;
  getMatchDefaults(): Promise<NewMatchDefaults>;
  getCurrentMatch(): Promise<Match | null>;
  startMatch(deckListId: number, turnOrder: TurnOrder): Promise<Match>;
  /** For an evolution or super evolution the card is the target follower. */
  recordEvent(matchId: number, cardId: number, kind?: EventKind): Promise<RecordedEvent>;
  setMulligan(matchId: number, mulligan: MulliganInput): Promise<Match>;
  addOpponentTag(matchId: number, tag: string): Promise<Match>;
  removeOpponentTag(matchId: number, tag: string): Promise<Match>;
  getOpponentTagSuggestions(): Promise<string[]>;
  nextTurn(matchId: number): Promise<Match>;
  undoLastEvent(matchId: number): Promise<Match>;
  updateMatch(matchId: number, changes: MatchChanges): Promise<Match>;
  closeMatch(matchId: number, closing: MatchClosing): Promise<Match>;
}

function cardQueryString(query: CardQuery): string {
  const params = new URLSearchParams();
  if (query.q) params.set("q", query.q);
  for (const classId of query.class_id ?? []) params.append("class_id", String(classId));
  if (query.is_token !== undefined) params.set("is_token", String(query.is_token));
  return params.toString();
}

export function createHttpApiClient(baseUrl = ""): ApiClient {
  async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
    let response: Response;
    try {
      response = await fetch(`${baseUrl}${path}`, {
        method,
        headers: body === undefined ? undefined : { "Content-Type": "application/json" },
        body: body === undefined ? undefined : JSON.stringify(body),
      });
    } catch {
      throw new ApiError("backend_unreachable", "No se pudo conectar con el backend.");
    }
    if (!response.ok) {
      const error = await response.json().catch(() => null);
      throw new ApiError(
        error?.code ?? `http_${response.status}`,
        error?.message ?? `El backend respondió ${response.status}.`,
      );
    }
    return (await response.json()) as T;
  }

  return {
    getHealth: () => request("GET", "/api/health"),
    getCatalog: () => request("GET", "/api/catalog"),
    syncCatalog: () => request("POST", "/api/catalog/sync"),
    listDecks: () => request("GET", "/api/decks"),
    previewDeckImport: (link) => request("POST", "/api/decks/import/preview", { link }),
    createDeck: (name, link) => request("POST", "/api/decks", { name, link }),
    searchCards: (query) => request("GET", `/api/cards?${cardQueryString(query)}`),
    getMatchDefaults: () => request("GET", "/api/matches/defaults"),
    getCurrentMatch: () => request("GET", "/api/matches/current"),
    startMatch: (deckListId, turnOrder) =>
      request("POST", "/api/matches", { deck_list_id: deckListId, turn_order: turnOrder }),
    recordEvent: (matchId, cardId, kind = "card_play") =>
      request("POST", `/api/matches/${matchId}/events`, { card_id: cardId, kind }),
    setMulligan: (matchId, mulligan) => request("PUT", `/api/matches/${matchId}/mulligan`, mulligan),
    addOpponentTag: (matchId, tag) => request("POST", `/api/matches/${matchId}/opponent-tags`, { tag }),
    removeOpponentTag: (matchId, tag) =>
      request("DELETE", `/api/matches/${matchId}/opponent-tags?${new URLSearchParams({ tag })}`),
    getOpponentTagSuggestions: () => request("GET", "/api/opponent-tags"),
    nextTurn: (matchId) => request("POST", `/api/matches/${matchId}/turns/next`),
    undoLastEvent: (matchId) => request("DELETE", `/api/matches/${matchId}/events/last`),
    updateMatch: (matchId, changes) => request("PATCH", `/api/matches/${matchId}`, changes),
    closeMatch: (matchId, closing) => request("POST", `/api/matches/${matchId}/close`, closing),
  };
}
