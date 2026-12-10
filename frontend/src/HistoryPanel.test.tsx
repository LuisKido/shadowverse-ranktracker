import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import type { Match, MatchSummary } from "./api";
import { HistoryPanel } from "./HistoryPanel";
import { fakeApiClient } from "./test/fakeApiClient";
import { swordcraftDeck } from "./test/fakeMatchServer";

function summary(overrides: Partial<MatchSummary> = {}): MatchSummary {
  return {
    id: 1,
    deck_id: 3,
    deck_name: "Swordcraft Imperial",
    deck_list_id: 7,
    turn_order: "first",
    mode: "ranked",
    format: "rotation",
    opponent_class_id: 4,
    result: "win",
    record_status: "complete",
    detected: true,
    started_at: "2026-12-08T22:36:00Z",
    closed_at: "2026-12-08T22:48:00Z",
    turns: 13,
    events: 19,
    opponent_name: null,
    opponent_points: null,
    my_points: null,
    ...overrides,
  };
}

const detail: Match = {
  id: 1,
  deck_list: { ...swordcraftDeck.current_list, deck_id: 3, deck_name: "Swordcraft Imperial", class_id: 2 },
  turn_order: "first",
  mode: "ranked",
  format: "rotation",
  opponent_class_id: 4,
  current_turn: { player: "opponent", number: 1 },
  turns: [
    { player: "me", number: 1 },
    { player: "opponent", number: 1 },
  ],
  result: "win",
  concession: false,
  record_status: "complete",
  note: "",
  started_at: "2026-12-08T22:36:00Z",
  closed_at: "2026-12-08T22:48:00Z",
  events: [
    { id: 10, player: "me", turn_number: 1, kind: "card_play", card_id: 10103110, card_name: "Phildau, Guardia Leonino", is_token: false, recorded_at: "2026-12-08T22:37:00Z" },
    { id: 12, player: "opponent", turn_number: 1, kind: "opponent_card_added", card_id: 90051110, card_name: "Esqueleto", is_token: true, recorded_at: "2026-12-08T22:38:30Z" },
    { id: 11, player: "opponent", turn_number: 1, kind: "card_added", card_id: 90023110, card_name: "Nonia, Sirvienta Sigilosa", is_token: true, recorded_at: "2026-12-08T22:38:00Z" },
  ],
  mulligan: {
    opening_hand: [
      { card_id: 1, card_name: "Majestad de Coronacero", kept: true },
      { card_id: 2, card_name: "Amalia, Paladina Aceroluz", kept: false },
      { card_id: 3, card_name: "Phildau, Guardia Leonino", kept: true },
      { card_id: 4, card_name: "Maga Luminosa", kept: true },
    ],
    replacements: [{ card_id: 5, card_name: "Apolo, Emisario del Cielo", kept: null }],
  },
  opponent_tags: [],
  detected: true,
  opponent_name: "MrDeath",
  opponent_points: 49461,
  my_points: 16773,
};

describe("HistoryPanel", () => {
  it("lists the matches with their summary", async () => {
    const api = fakeApiClient({
      listMatches: async () => [summary({ id: 2, result: null, closed_at: null, record_status: null, detected: false, opponent_class_id: null }), summary()],
    });
    render(<HistoryPanel api={api} />);

    const rows = await screen.findAllByRole("row", { name: /Swordcraft Imperial/ });
    expect(rows).toHaveLength(2);
    expect(rows[0]).toHaveTextContent("En curso");
    expect(rows[0]).toHaveTextContent("Manual");
    expect(rows[1]).toHaveTextContent("Dragoncraft");
    expect(rows[1]).toHaveTextContent("Primero");
    expect(rows[1]).toHaveTextContent("Victoria");
    expect(rows[1]).toHaveTextContent("Completa");
    expect(rows[1]).toHaveTextContent("Detectada");
  });

  it("shows who I played and our points, as the VS screen showed them (ticket 32)", async () => {
    const api = fakeApiClient({
      listMatches: async () => [
        summary({ id: 2, opponent_name: "MrDeath", opponent_points: 49461, my_points: 16773 }),
        summary({ id: 1, opponent_name: "Kennn", opponent_points: null, my_points: null }),
        summary({ id: 0 }),
      ],
    });
    render(<HistoryPanel api={api} />);

    const [mrDeath, kennn, unknown] = await screen.findAllByRole("row", { name: /Swordcraft Imperial/ });
    expect(within(mrDeath).getByText("MrDeath", { exact: false })).toHaveTextContent("MrDeath 49461 PM");
    expect(within(mrDeath).getByRole("cell", { name: "16773" })).toBeInTheDocument();
    expect(within(kennn).getByRole("cell", { name: "Kennn" })).toBeInTheDocument();
    expect(within(unknown).getAllByRole("cell", { name: "—" }).length).toBeGreaterThanOrEqual(2);
  });

  it("says when there are no matches yet", async () => {
    render(<HistoryPanel api={fakeApiClient({ listMatches: async () => [] })} />);

    expect(await screen.findByText("Todavía no hay Partidas registradas.")).toBeInTheDocument();
  });

  it("picks up new matches by itself", async () => {
    let matches: MatchSummary[] = [];
    const api = fakeApiClient({ listMatches: async () => matches });
    render(<HistoryPanel api={api} refreshMs={20} />);
    await screen.findByText("Todavía no hay Partidas registradas.");

    matches = [summary()];

    expect(await screen.findByRole("row", { name: /Swordcraft Imperial/ })).toBeInTheDocument();
  });

  it("opens a match with its mulligan and its turns", async () => {
    const api = fakeApiClient({ listMatches: async () => [summary()], getMatch: async () => detail });
    render(<HistoryPanel api={api} />);

    await userEvent.click(await screen.findByRole("button", { name: "Ver Partida #1" }));

    const mulligan = await screen.findByRole("region", { name: "Mulligan" });
    expect(within(mulligan).getByText("Amalia, Paladina Aceroluz").closest("li")).toHaveTextContent("Devuelta");
    expect(within(mulligan).getByText("Apolo, Emisario del Cielo")).toBeInTheDocument();
    expect(within(screen.getByRole("list", { name: "Tu Turno 1" })).getByText("Phildau, Guardia Leonino")).toBeInTheDocument();
    const added = within(screen.getByRole("list", { name: "Turno del Rival 1" })).getByText("Nonia, Sirvienta Sigilosa");
    expect(added.closest("li")).toHaveTextContent("A tu mano");
    const theirs = within(screen.getByRole("list", { name: "Turno del Rival 1" })).getByText("Esqueleto");
    expect(theirs.closest("li")).toHaveTextContent("A la mano del Rival");
    expect(screen.getByText(/Rival:/)).toHaveTextContent("Rival: Dragoncraft · MrDeath (49461 PM) · Tus PM: 16773");
  });

  it("deletes a match after confirming", async () => {
    let matches = [summary()];
    const deleted: number[] = [];
    const api = fakeApiClient({
      listMatches: async () => matches,
      getMatch: async () => detail,
      deleteMatch: async (id) => {
        deleted.push(id);
        matches = [];
      },
    });
    render(<HistoryPanel api={api} />);
    await userEvent.click(await screen.findByRole("button", { name: "Ver Partida #1" }));

    await userEvent.click(await screen.findByRole("button", { name: "Borrar Partida" }));
    expect(deleted).toEqual([]);
    await userEvent.click(screen.getByRole("button", { name: "Sí, borrar" }));

    expect(deleted).toEqual([1]);
    expect(await screen.findByText("Todavía no hay Partidas registradas.")).toBeInTheDocument();
  });
});
