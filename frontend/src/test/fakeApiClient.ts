import type { ApiClient } from "../api";
import { swordcraftPreview } from "./fixtures";

function notStubbed(name: string) {
  return async (): Promise<never> => {
    throw new Error(`fakeApiClient: ${name} not stubbed`);
  };
}

export function fakeApiClient(overrides: Partial<ApiClient> = {}): ApiClient {
  return {
    getHealth: async () => ({ status: "ok", schema_version: "0004" }),
    getCatalog: async () => ({ card_count: 241, last_synced_at: "2026-10-22T15:30:00Z" }),
    syncCatalog: async () => ({ card_count: 241, last_synced_at: "2026-10-22T15:30:00Z" }),
    listDecks: async () => [],
    previewDeckImport: async () => swordcraftPreview,
    createDeck: notStubbed("createDeck"),
    deleteDeck: notStubbed("deleteDeck"),
    searchCards: async () => [],
    getMatchDefaults: async () => ({ deck_list_id: null, mode: "ranked", format: "rotation" }),
    getCurrentMatch: async () => null,
    chooseDeckList: async (deckListId) => ({ deck_list_id: deckListId, mode: "ranked", format: "rotation" }),
    startMatch: notStubbed("startMatch"),
    recordEvent: notStubbed("recordEvent"),
    setMulligan: notStubbed("setMulligan"),
    addOpponentTag: notStubbed("addOpponentTag"),
    removeOpponentTag: notStubbed("removeOpponentTag"),
    getOpponentTagSuggestions: async () => [],
    nextTurn: notStubbed("nextTurn"),
    undoLastEvent: notStubbed("undoLastEvent"),
    removeEvent: notStubbed("removeEvent"),
    updateMatch: notStubbed("updateMatch"),
    closeMatch: notStubbed("closeMatch"),
    listMatches: async () => [],
    getMatch: notStubbed("getMatch"),
    deleteMatch: notStubbed("deleteMatch"),
    getWinrate: async () => ({
      overall: { n: 0, wins: 0, winrate: null, ci_low: null, ci_high: null, small_sample: true },
      by_opponent_class: [],
      by_turn_order: [],
      by_opponent_tag: [],
    }),
    getOpponentCardStats: async () => ({ classes: [] }),
    getCardStats: async () => ({ cards: [] }),
    getLiveMulligan: async () => null,
    getLiveBoard: async () => null,
    getMulliganStats: async () => ({
      matches: { n: 0, wins: 0, winrate: null, ci_low: null, ci_high: null, small_sample: true },
      cards: [],
    }),
    ...overrides,
  };
}
