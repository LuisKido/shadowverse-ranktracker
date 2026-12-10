import type { ApiClient, Card, Deck, Match, LiveBoard, LiveMulligan, MatchClosing, MulliganInput, RecordedEvent, Turn, TurnOrder } from "../api";
import { fakeApiClient } from "./fakeApiClient";
import { dragoncraftCards, dragoncraftTokens, neutralCards, swordcraftPreview, swordcraftTokens } from "./fixtures";

export const swordcraftDeck: Deck = {
  id: 3,
  name: "Swordcraft Imperial",
  class_id: swordcraftPreview.class_id,
  current_list: {
    id: 7,
    deck_hash: swordcraftPreview.deck_hash,
    battle_format: swordcraftPreview.battle_format,
    created_at: "2026-10-20T12:00:00Z",
    cards: swordcraftPreview.cards,
  },
  match_count: 0,
};

function turnAt(turnOrder: TurnOrder, turnIndex: number): Turn {
  const isMine = (turnIndex % 2 === 0) === (turnOrder === "first");
  return { player: isMine ? "me" : "opponent", number: Math.floor(turnIndex / 2) + 1 };
}

/** My Swordcraft list as catalog cards (the fields the UI doesn't use are zeroed). */
const swordcraftListCards: Card[] = swordcraftPreview.cards.map((entry) => ({
  card_id: entry.card_id,
  base_card_id: entry.base_card_id,
  name: entry.name,
  cost: entry.cost,
  class_id: entry.class_id,
  type: entry.type,
  is_token: entry.is_token,
  atk: 0,
  life: 0,
  card_set_id: 10001,
  rarity: 1,
  is_include_rotation: true,
  card_image_hash: "",
}));

/** The catalog the fake searches: my list, generated and neutral cards, plus a Dragoncraft opponent's pool. */
const catalog: Card[] = [...swordcraftListCards, ...swordcraftTokens, ...neutralCards, ...dragoncraftCards, ...dragoncraftTokens].filter(
  (card, index, all) => all.findIndex((other) => other.card_id === card.card_id) === index,
);

const cardNames = new Map<number, Pick<Card, "name" | "is_token">>([
  ...swordcraftPreview.cards.map((entry) => [entry.card_id, entry] as const),
  ...catalog.map((card) => [card.card_id, card] as const),
]);

/**
 * An in-memory stand-in for the match endpoints: one deck (Swordcraft
 * Imperial), turns derived like the backend does, every call recorded.
 */
export function fakeMatchServer(options: { lastUsedDeckListId?: number | null; opponentTagSuggestions?: string[] } = {}) {
  let current: Match | null = null;
  let turnIndex = 0;
  let nextEventId = 1;
  const closings: MatchClosing[] = [];
  const mulligans: MulliganInput[] = [];
  let live: LiveMulligan | null = null;
  let board: LiveBoard | null = null;

  function withTurn(match: Match): Match {
    return {
      ...match,
      current_turn: turnAt(match.turn_order, turnIndex),
      turns: Array.from({ length: turnIndex + 1 }, (_, index) => turnAt(match.turn_order, index)),
    };
  }

  function requireCurrent(): Match {
    if (!current) throw new Error("fakeMatchServer: no match in progress");
    return current;
  }

  const api: ApiClient = fakeApiClient({
    listDecks: async () => [swordcraftDeck],
    getMatchDefaults: async () => ({
      deck_list_id: options.lastUsedDeckListId ?? null,
      mode: "ranked",
      format: "rotation",
    }),
    getCurrentMatch: async () => current,
    searchCards: async (query) =>
      catalog.filter(
        (card) =>
          (query.is_token === undefined || card.is_token === query.is_token) &&
          (!query.class_id?.length || query.class_id.includes(card.class_id)),
      ),
    getLiveMulligan: async () => live,
    getLiveBoard: async () => board,
    startMatch: async (deckListId, turnOrder) => {
      live = null;
      turnIndex = 0;
      current = withTurn({
        id: 11,
        deck_list: { ...swordcraftDeck.current_list, id: deckListId, deck_id: 3, deck_name: swordcraftDeck.name, class_id: 2 },
        turn_order: turnOrder,
        mode: "ranked",
        format: "rotation",
        opponent_class_id: null,
        current_turn: turnAt(turnOrder, 0),
        turns: [turnAt(turnOrder, 0)],
        result: null,
        concession: false,
        record_status: null,
        note: "",
        started_at: "2026-10-22T15:00:00Z",
        closed_at: null,
        events: [],
        mulligan: null,
        opponent_tags: [],
        detected: false,
        opponent_name: null,
        opponent_points: null,
        my_points: null,
      });
      return current;
    },
    recordEvent: async (_matchId, cardId, kind = "card_play", turn?: Turn): Promise<RecordedEvent> => {
      const match = requireCurrent();
      const target = turn ?? match.current_turn;
      const card = cardNames.get(cardId);
      if (!card) throw new Error(`fakeMatchServer: unknown card ${cardId}`);
      current = {
        ...match,
        events: [
          ...match.events,
          {
            id: nextEventId++,
            player: target.player,
            turn_number: target.number,
            kind,
            card_id: cardId,
            card_name: card.name,
            is_token: card.is_token,
            recorded_at: new Date().toISOString(),
          },
        ],
      };
      return { match: current, warnings: [] };
    },
    setMulligan: async (_matchId, mulligan) => {
      mulligans.push(mulligan);
      const nameOf = (cardId: number) => cardNames.get(cardId)?.name ?? String(cardId);
      current = {
        ...requireCurrent(),
        mulligan: {
          opening_hand: mulligan.opening_hand.map((card) => ({ ...card, card_name: nameOf(card.card_id) })),
          replacements: mulligan.replacements.map((cardId) => ({ card_id: cardId, card_name: nameOf(cardId), kept: null })),
        },
      };
      return current;
    },
    addOpponentTag: async (_matchId, tag) => {
      const match = requireCurrent();
      current = { ...match, opponent_tags: [...match.opponent_tags, tag.trim()] };
      return current;
    },
    removeOpponentTag: async (_matchId, tag) => {
      const match = requireCurrent();
      current = { ...match, opponent_tags: match.opponent_tags.filter((each) => each !== tag) };
      return current;
    },
    getOpponentTagSuggestions: async () => options.opponentTagSuggestions ?? [],
    nextTurn: async () => {
      turnIndex += 1;
      current = withTurn(requireCurrent());
      return current;
    },
    removeEvent: async (_matchId, eventId) => {
      const match = requireCurrent();
      current = { ...match, events: match.events.filter((event) => event.id !== eventId) };
      return current;
    },
    undoLastEvent: async () => {
      const match = requireCurrent();
      current = { ...match, events: match.events.slice(0, -1) };
      return current;
    },
    updateMatch: async (_matchId, changes) => {
      current = { ...requireCurrent(), ...changes };
      return current;
    },
    closeMatch: async (_matchId, closing) => {
      closings.push(closing);
      const closed = { ...requireCurrent(), ...closing, closed_at: "2026-10-22T15:20:00Z" } as Match;
      current = null;
      return closed;
    },
  });

  return {
    api,
    /** What the screen detector does through the API: start a detected match. */
    /** What the app computes for the match in progress, with the field live reads. */
    liveBoard(next: LiveBoard | null) {
      board = next;
    },
    /** What live does through the API while the mulligan is chosen: show the cards dealt. */
    detectorDeals(names: string[]) {
      live = {
        deck_list_id: 7,
        deck_id: 3,
        deck_name: swordcraftDeck.name,
        cards: names.map((name, index) => ({ card_id: index + 1, base_card_id: index + 1, name, cost: 2, first: null, second: null })),
      };
    },
    async detectorStarts(turnOrder: TurnOrder) {
      await api.startMatch(7, turnOrder);
      current = { ...requireCurrent(), detected: true };
    },
    closings,
    mulligans,
    get current() {
      return current;
    },
  };
}
