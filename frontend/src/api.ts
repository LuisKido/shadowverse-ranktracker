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
  /** Matches played with any of its lists: deleting the deck deletes them too. */
  match_count: number;
};

export type TurnOrder = "first" | "second";
export type Player = "me" | "opponent";
export type Result = "win" | "loss";
export type RecordStatus = "complete" | "incomplete" | "invalid";

export type Turn = { player: Player; number: number };

/** card_added / opponent_card_added: a card reached my / the opponent's hand by an effect,
 * in that turn (whoever's it was). attack: the card attacked other_card_id or the leader;
 * destroyed / opponent_destroyed: my / the opponent's follower was destroyed, by
 * other_card_id when an attack explains it (ticket 28). */
export type EventKind =
  | "card_play"
  | "evolve"
  | "super_evolve"
  | "card_added"
  | "opponent_card_added"
  | "attack"
  | "destroyed"
  | "opponent_destroyed";

export type MatchEvent = {
  id: number;
  player: Player;
  turn_number: number;
  kind: EventKind;
  card_id: number;
  card_name: string;
  is_token: boolean;
  recorded_at: string;
  /** Why this card play cannot be one (it costs more than the player's play points); it counts in no statistic. */
  doubt?: string | null;
  /** A card with Fusion that live saw enlarged: pending (waiting for the field), fusion
   * (not a play) or unconfirmed (could not be told). null: a play like any other. */
  fusion?: "pending" | "fusion" | "unconfirmed" | null;
  /** What my play did, deduced from card_effects.json ("robaste 1"). */
  effects?: string[];
  /** An attack's target, or the follower that destroyed this one. */
  other_card_id?: number | null;
  other_card_name?: string | null;
  /** An attack on the leader. */
  at_leader?: boolean;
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
  /** Recorded by the screen detector (Phase 2), not by hand. */
  detected: boolean;
  /** My hand at the start of my turns, as live read it (ticket 14 of phase 2). */
  hands?: TurnHand[];
  /** Both players as the VS screen showed them (ticket 32 of phase 2); null when it was not seen. */
  opponent_name: string | null;
  opponent_points: number | null;
  my_points: number | null;
};

/** My hand at the start of one of my turns, as live read it: a card with no card_id was found but
 * not told; count (the game's hand counter) beyond the cards are cards not even seen. */
export type TurnHand = {
  turn_number: number;
  count: number | null;
  cards: { card_id: number | null; card_name: string | null; cost: number | null; doubtful: boolean }[];
};

/** A row of the match history. */
export type MatchSummary = {
  id: number;
  deck_id: number;
  deck_name: string;
  deck_list_id: number;
  turn_order: TurnOrder;
  mode: string;
  format: string;
  opponent_class_id: number | null;
  result: Result | null;
  record_status: RecordStatus | null;
  detected: boolean;
  started_at: string;
  closed_at: string | null;
  turns: number;
  events: number;
  /** Both players as the VS screen showed them (ticket 32 of phase 2); null when it was not seen. */
  opponent_name: string | null;
  opponent_points: number | null;
  my_points: number | null;
};

/** A winrate with its sample size and its 95 % Wilson interval. */
export type WinrateGroup = {
  n: number;
  wins: number;
  winrate: number | null;
  ci_low: number | null;
  ci_high: number | null;
  small_sample: boolean;
};

export type WinrateStats = {
  overall: WinrateGroup;
  /** Most played first; null is the matches whose opponent class is unknown. */
  by_opponent_class: (WinrateGroup & { opponent_class_id: number | null })[];
  by_turn_order: (WinrateGroup & { turn_order: TurnOrder })[];
  /** My matchups against each opponent tag, most played first; untagged matches left out. */
  by_opponent_tag: (WinrateGroup & { tag: string })[];
};

export type Origin = "manual" | "detected";

export type StatsFilters = { turn_order?: TurnOrder; opponent_class_id?: number; deck_id?: number; origin?: Origin; opponent_tag?: string };

/**
 * A card's winrate against its deck's: association, not cause. Notable means at least 5
 * points away over 20 matches or more.
 */
export type VersusDeck = {
  /** Pulled towards the deck's winrate while there are few matches. */
  adjusted: number | null;
  vs_deck: "above" | "below" | "even" | null;
  notable: boolean;
};

/** One of my cards (reprints together): when it was played, and played vs. not played. Complete matches only. */
export type CardStats = {
  base_card_id: number;
  name: string;
  cost: number;
  played: WinrateGroup;
  not_played: WinrateGroup;
  /** Matches of the decks that use it. */
  deck: WinrateGroup;
  played_vs_deck: VersusDeck;
  by_turn: (WinrateGroup & {
    turn_number: number;
    /** Matches where it was played, but not on this turn. */
    other_turns: WinrateGroup;
    versus: VersusDeck;
  })[];
};

/**
 * One of my cards (reprints together) in the mulligan. Complete matches with their
 * mulligan recorded only; a card dealt twice in the same hand counts once.
 */
export type MulliganCardStats = {
  base_card_id: number;
  name: string;
  cost: number;
  /** Matches where it was in the opening hand, and where at least one copy was kept. */
  dealt: number;
  kept: number;
  keep_rate: number | null;
  kept_winrate: WinrateGroup;
  /** Dealt and no copy kept. */
  returned_winrate: WinrateGroup;
  /** In the hand after the mulligan: kept, or drawn as a replacement. */
  in_hand: WinrateGroup;
  not_in_hand: WinrateGroup;
  /** Every match whose list held it. */
  deck: WinrateGroup;
  /** The in-hand winrate pulled towards the deck's while there are few matches. */
  adjusted: number | null;
  vs_deck: "above" | "below" | "even" | null;
  /** At least 5 points away from the deck, over 20 matches or more. */
  notable: boolean;
};

/** The cards the opponent of one class played, against my winrate against that class. */
export type OpponentClassCards = {
  opponent_class_id: number | null;
  matches: WinrateGroup;
  /** Most seen first. */
  cards: {
    base_card_id: number;
    name: string;
    cost: number;
    /** My winrate in the matches where they played it (once per match). */
    seen: WinrateGroup;
    seen_rate: number;
    /** vs_deck here is against my winrate against the class. */
    versus: VersusDeck;
    /** By the opponent's turn number. */
    by_turn: (WinrateGroup & { turn_number: number; versus: VersusDeck | null })[];
  }[];
};

export type MulliganStats = { matches: WinrateGroup; cards: MulliganCardStats[] };

/** A follower as live reads it: null where a number (or the name) was not read. */
export type LiveBoardFollower = { name: string | null; attack: number | null; defense: number | null };

/** A card of mine on the live board, with how playing it on this turn went. */
export type MyCardOnTurn = {
  base_card_id: number;
  name: string;
  cost: number;
  /** In the hand (known hand), or left in the deck (cards I may have drawn). */
  copies: number;
  /** Matches where I played it on this turn (scope "turn") or, with fewer than 5 of those, in this phase; null if never. */
  played_then: WinrateGroup | null;
  scope: "turn" | "phase";
  /** Points above (or below) my winrate with decks that carry it when I play it then; null if never. */
  score: number | null;
  /** Matches of decks that carry it. */
  deck: WinrateGroup | null;
  adjusted: number | null;
  suggestion: "play" | "hold" | "lean_play" | "lean_hold" | "no_difference" | "few_data";
  /** For a card I may have drawn, as its deck card says; null for the known hand. */
  hand_chance: number | null;
  draw_chance: number | null;
  /** In my hand as live read it, as the likeliest card, not clearly it. */
  doubtful?: boolean;
};

/** A card left in my deck, or among the unknown cards in my hand (tickets 13 and 24 of phase 2). */
export type DeckCard = {
  base_card_id: number;
  name: string;
  cost: number;
  copies_left: number;
  draw_chance: number | null;
  hand_chance: number | null;
};

/** The coach's board of the match in progress (ticket 12 of phase 2). */
/** The opponent as the VS screen showed them, and how I did against them before (ticket 32 of phase 2). */
export type LiveRival = {
  name: string;
  /** Their PM; null when not read. */
  points: number | null;
  my_points: number | null;
  wins: number;
  losses: number;
};

export type LiveBoard = {
  match_id: number;
  /** null when live did not see the VS screen. */
  rival: LiveRival | null;
  field: {
    opponent_leader: number | null;
    my_leader: number | null;
    opponent: LiveBoardFollower[];
    me: LiveBoardFollower[];
    /** How long ago live sent it. */
    age_seconds: number;
  } | null;
  opponent: {
    /** null until the opponent plays a card of their class. */
    opponent_class_id: number | null;
    tag: string | null;
    /** Their turn being played, or their next one. */
    turn_number: number;
    phase: Phase;
    /** The most they can spend on that turn: their likely plays cost no more. */
    play_points: number;
    matches: WinrateGroup;
    /** Of those matches, the ones where they got to this phase: what the shares are of. */
    reached: number;
    /** Most frequent in that phase first. */
    plays: {
      base_card_id: number;
      name: string;
      cost: number;
      seen_in_phase: number;
      share: number;
      winrate: WinrateGroup;
      versus: VersusDeck | null;
      played_this_match: boolean;
    }[];
  };
  mine: {
    /** My turn being played, or my next one. */
    turn_number: number;
    phase: Phase;
    /** The most I can spend on it, the extra one included. */
    play_points: number;
    /** Whether play_points counts the extra one of the player going second. */
    extra_play_point: boolean;
    /** Whether the match has its mulligan: without it, the known hand is only the cards added. */
    mulligan_known: boolean;
    /** What I hold: as live read it on the screen (cost as shown), or without a reading, mulligan + cards
     * added − cards played (ordinary draws are not detected). */
    hand: MyCardOnTurn[];
    /** The rest of my list I can pay this turn: cards I may have drawn. Best first. */
    playable: MyCardOnTurn[];
    /** My deck as far as the record shows; approximate (draws by effects are not seen). */
    deck: {
      total: number;
      draws: number;
      /** Drawn by effects, as far as it shows: more drawn cards were played than draws. */
      effect_draws: number;
      in_deck: number;
      unknown_in_hand: number;
      /** Cards played more times than the list holds: the extra plays are not counted. */
      over_copies: string[];
      /** Cards of the list card_effects.json says nothing about. */
      without_effects: string[];
      /** Copies not seen, cheapest first; draw_chance of drawing one next, hand_chance of holding one
       * among the unknown cards in my hand. */
      cards: DeckCard[];
    };
    /** The plan that spends the most play points with the cards I know I hold, then up to two that
     * spend more with one card I may hold (ticket 25 of phase 2). */
    plans: PlayPlan[];
    /** "turn": what I usually play on this turn with this deck; "phase": on my turns of the phase
     * (few matches got to this turn); "cost": no usual play fits, so by cost (ticket 26 of phase 2). */
    plans_source: "turn" | "phase" | "cost";
    /** What a usual play's times are out of; 0 for plans by cost. */
    plans_of: number;
    /** Whether hand comes from live's reading of the screen (ticket 14 of phase 2). */
    hand_read: boolean;
    /** How long ago live read it; null without a reading. */
    hand_age_seconds: number | null;
    /** The cards in my hand live could not tell, by their cost as shown (null: not read or not seen). */
    unread: (number | null)[];
  };
};

/** A phase of the match, counted per player: early is turns 1–3, mid 4–6, late 7 onwards. */
export type Phase = "early" | "mid" | "late";

/** Cards to play together this turn, within my play points and the free places on my field. */
export type PlayPlan = {
  /** Cheapest first; known: in the hand I know I hold, otherwise a card I may hold. */
  cards: { base_card_id: number; name: string; cost: number; known: boolean; hand_chance: number | null }[];
  play_points: number;
  /** 1 with the cards I know I hold; otherwise the chance I hold its one unknown card. */
  chance: number;
  /** How much better than usual playing its cards in this phase went, summed. */
  edge: number;
  /** For a usual play: the times I played exactly these cards, and the wins; null by cost. */
  times: number | null;
  wins: number | null;
};

/** A card's mulligan statistics going first or second, and what they suggest. */
export type LiveMulliganSide = MulliganCardStats & {
  /** Keep or return only on a notable difference; few_data under 20 matches in hand. */
  /** keep/return: notable difference; lean_*: fewer than 20 matches, but the adjusted winrate still differs by 5 points. */
  suggestion: "keep" | "return" | "lean_keep" | "lean_return" | "no_difference" | "few_data";
  /** What I usually do with it when dealt: kept 80 % or more, 20 % or less, in between, or under 3 hands. */
  habit: "keeps" | "returns" | "mixed" | "few";
  /** The suggestion goes against the habit, or the habit never tried the other choice. */
  warning: "against_habit" | "never_tried" | null;
};

/** The mulligan the detector sees while it is chosen, for the deck in play. */
export type LiveMulligan = {
  deck_list_id: number;
  deck_id: number;
  deck_name: string;
  /** In the order they were dealt; a side is null when the card was never in a hand. */
  cards: { card_id: number; base_card_id: number; name: string; cost: number; first: LiveMulliganSide | null; second: LiveMulliganSide | null }[];
};

export type Warning = { code: string; message: string };

export type RecordedEvent = { match: Match; warnings: Warning[] };

export type NewMatchDefaults = { deck_list_id: number | null; mode: string; format: string };

export type CardQuery = { q?: string; class_id?: number[]; is_token?: boolean };

export type MatchChanges = { opponent_class_id?: number | null; note?: string; deck_list_id?: number };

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
  /** Deletes the deck, its lists and its matches. */
  deleteDeck(deckId: number): Promise<void>;
  searchCards(query: CardQuery): Promise<Card[]>;
  getMatchDefaults(): Promise<NewMatchDefaults>;
  /** The list new matches use from now on, the detector's included. */
  chooseDeckList(deckListId: number): Promise<NewMatchDefaults>;
  getCurrentMatch(): Promise<Match | null>;
  startMatch(deckListId: number, turnOrder: TurnOrder): Promise<Match>;
  /** For an evolution or super evolution the card is the target follower. */
  /** In `turn` (an earlier one, to correct), or by default in the current turn. */
  recordEvent(matchId: number, cardId: number, kind?: EventKind, turn?: Turn): Promise<RecordedEvent>;
  removeEvent(matchId: number, eventId: number): Promise<Match>;
  setMulligan(matchId: number, mulligan: MulliganInput): Promise<Match>;
  addOpponentTag(matchId: number, tag: string): Promise<Match>;
  removeOpponentTag(matchId: number, tag: string): Promise<Match>;
  getOpponentTagSuggestions(): Promise<string[]>;
  nextTurn(matchId: number): Promise<Match>;
  undoLastEvent(matchId: number): Promise<Match>;
  updateMatch(matchId: number, changes: MatchChanges): Promise<Match>;
  closeMatch(matchId: number, closing: MatchClosing): Promise<Match>;
  /** Every match, newest first. */
  listMatches(): Promise<MatchSummary[]>;
  getMatch(matchId: number): Promise<Match>;
  /** Deletes the match with its events, mulligan and tags. */
  deleteMatch(matchId: number): Promise<void>;
  /** Closed, non-invalid matches with a result; ranked rotation. */
  getWinrate(filters: StatsFilters): Promise<WinrateStats>;
  /** Most played first. */
  getCardStats(filters: StatsFilters): Promise<{ cards: CardStats[] }>;
  /** By cost, then name. */
  getMulliganStats(filters: StatsFilters): Promise<MulliganStats>;
  /** The class I faced most first; complete and incomplete matches. */
  getOpponentCardStats(filters: StatsFilters): Promise<{ classes: OpponentClassCards[] }>;
  /** The mulligan being chosen, as the detector sees it, or null. */
  getLiveMulligan(): Promise<LiveMulligan | null>;
  /** The live board of the match in progress, or null. */
  getLiveBoard(): Promise<LiveBoard | null>;
}

function cardQueryString(query: CardQuery): string {
  const params = new URLSearchParams();
  if (query.q) params.set("q", query.q);
  for (const classId of query.class_id ?? []) params.append("class_id", String(classId));
  if (query.is_token !== undefined) params.set("is_token", String(query.is_token));
  return params.toString();
}

function statsQueryString(filters: StatsFilters): string {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(filters)) if (value !== undefined) params.set(key, String(value));
  return params.toString();
}

/** The thumbnail of a card's art (any card of the catalog, by its card_id). */
export function cardArtUrl(cardId: number): string {
  return `/api/cards/${cardId}/art?v=2`; // v: the backend's THUMB_VERSION, so a new crop is not hidden by the browser's cache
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
    if (response.status === 204) return undefined as T;
    return (await response.json()) as T;
  }

  return {
    getHealth: () => request("GET", "/api/health"),
    getCatalog: () => request("GET", "/api/catalog"),
    syncCatalog: () => request("POST", "/api/catalog/sync"),
    listDecks: () => request("GET", "/api/decks"),
    previewDeckImport: (link) => request("POST", "/api/decks/import/preview", { link }),
    createDeck: (name, link) => request("POST", "/api/decks", { name, link }),
    deleteDeck: (deckId) => request("DELETE", `/api/decks/${deckId}`),
    searchCards: (query) => request("GET", `/api/cards?${cardQueryString(query)}`),
    getMatchDefaults: () => request("GET", "/api/matches/defaults"),
    chooseDeckList: (deckListId) => request("PUT", "/api/matches/defaults", { deck_list_id: deckListId }),
    getCurrentMatch: () => request("GET", "/api/matches/current"),
    startMatch: (deckListId, turnOrder) =>
      request("POST", "/api/matches", { deck_list_id: deckListId, turn_order: turnOrder }),
    recordEvent: (matchId, cardId, kind = "card_play", turn) =>
      request("POST", `/api/matches/${matchId}/events`, { card_id: cardId, kind, ...(turn ? { turn } : {}) }),
    removeEvent: (matchId, eventId) => request("DELETE", `/api/matches/${matchId}/events/${eventId}`),
    setMulligan: (matchId, mulligan) => request("PUT", `/api/matches/${matchId}/mulligan`, mulligan),
    addOpponentTag: (matchId, tag) => request("POST", `/api/matches/${matchId}/opponent-tags`, { tag }),
    removeOpponentTag: (matchId, tag) =>
      request("DELETE", `/api/matches/${matchId}/opponent-tags?${new URLSearchParams({ tag })}`),
    getOpponentTagSuggestions: () => request("GET", "/api/opponent-tags"),
    nextTurn: (matchId) => request("POST", `/api/matches/${matchId}/turns/next`),
    undoLastEvent: (matchId) => request("DELETE", `/api/matches/${matchId}/events/last`),
    updateMatch: (matchId, changes) => request("PATCH", `/api/matches/${matchId}`, changes),
    closeMatch: (matchId, closing) => request("POST", `/api/matches/${matchId}/close`, closing),
    listMatches: () => request("GET", "/api/matches"),
    getMatch: (matchId) => request("GET", `/api/matches/${matchId}`),
    deleteMatch: (matchId) => request("DELETE", `/api/matches/${matchId}`),
    getWinrate: (filters) => request("GET", `/api/stats/winrate?${statsQueryString(filters)}`),
    getCardStats: (filters) => request("GET", `/api/stats/cards?${statsQueryString(filters)}`),
    getMulliganStats: (filters) => request("GET", `/api/stats/mulligan?${statsQueryString(filters)}`),
    getLiveMulligan: () => request("GET", "/api/live/mulligan"),
    getLiveBoard: () => request("GET", "/api/live/board"),
    getOpponentCardStats: (filters) => request("GET", `/api/stats/opponent-cards?${statsQueryString(filters)}`),
  };
}
