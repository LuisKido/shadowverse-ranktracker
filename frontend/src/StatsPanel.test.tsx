import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import type { StatsFilters, WinrateGroup, WinrateStats } from "./api";
import { StatsPanel } from "./StatsPanel";
import { fakeApiClient } from "./test/fakeApiClient";
import { swordcraftDeck } from "./test/fakeMatchServer";

function group(n: number, wins: number, small = n < 10): WinrateGroup {
  return { n, wins, winrate: n ? wins / n : null, ci_low: n ? 0.2 : null, ci_high: n ? 0.9 : null, small_sample: small };
}

const stats: WinrateStats = {
  overall: group(12, 8),
  by_opponent_class: [
    { opponent_class_id: 4, ...group(8, 6) },
    { opponent_class_id: null, ...group(4, 2) },
  ],
  by_turn_order: [
    { turn_order: "first", ...group(7, 5) },
    { turn_order: "second", ...group(5, 3) },
  ],
  by_opponent_tag: [
    { tag: "Dragon rampa", ...group(5, 2) },
    { tag: "Control", ...group(3, 3) },
  ],
};

describe("StatsPanel", () => {
  it("shows the overall winrate with its sample and interval", async () => {
    render(<StatsPanel api={fakeApiClient({ getWinrate: async () => stats })} />);

    const overall = await screen.findByRole("region", { name: "Winrate general" });
    expect(overall).toHaveTextContent("67 %");
    expect(overall).toHaveTextContent("8 de 12");
    expect(overall).toHaveTextContent("20–90 %");
  });

  it("breaks it down by opponent class and by turn order, marking small samples", async () => {
    render(<StatsPanel api={fakeApiClient({ getWinrate: async () => stats })} />);

    const byClass = await screen.findByRole("table", { name: "Por Clase rival" });
    const dragon = within(byClass).getByRole("row", { name: /Dragoncraft/ });
    expect(dragon).toHaveTextContent("75 %");
    expect(dragon).toHaveTextContent("Muestra chica");
    expect(within(byClass).getByRole("row", { name: /Sin Clase/ })).toBeInTheDocument();
    const byOrder = screen.getByRole("table", { name: "Por Orden de turno" });
    expect(within(byOrder).getByRole("row", { name: /Primero/ })).toHaveTextContent("5 de 7");
  });

  it("says when there is nothing to count yet", async () => {
    const empty: WinrateStats = { overall: group(0, 0), by_opponent_class: [], by_turn_order: [], by_opponent_tag: [] };
    render(<StatsPanel api={fakeApiClient({ getWinrate: async () => empty })} />);

    expect(await screen.findByText(/Todavía no hay Partidas cerradas/)).toBeInTheDocument();
  });

  it("asks again with the chosen filters", async () => {
    const asked: StatsFilters[] = [];
    const api = fakeApiClient({
      listDecks: async () => [swordcraftDeck],
      getWinrate: async (filters) => {
        asked.push(filters);
        return stats;
      },
    });
    render(<StatsPanel api={api} />);
    await screen.findByRole("region", { name: "Winrate general" });

    await userEvent.selectOptions(screen.getByLabelText("Orden de turno"), "second");
    await userEvent.selectOptions(screen.getByLabelText("Clase rival"), "4");
    await userEvent.selectOptions(await screen.findByLabelText("Mazo"), String(swordcraftDeck.id));

    await userEvent.selectOptions(screen.getByLabelText("Origen"), "detected");

    expect(asked.at(-1)).toEqual({ turn_order: "second", opponent_class_id: 4, deck_id: swordcraftDeck.id, origin: "detected" });
  });

  it("filters every statistic by opponent tag, and shows my matchups against each tag", async () => {
    const asked: StatsFilters[] = [];
    const api = fakeApiClient({
      getOpponentTagSuggestions: async () => ["Dragon rampa", "Control"],
      getWinrate: async (filters) => {
        asked.push(filters);
        return stats;
      },
    });
    render(<StatsPanel api={api} />);

    const byTag = await screen.findByRole("table", { name: "Por Etiqueta del Rival" });
    expect(within(byTag).getByRole("row", { name: /Dragon rampa/ })).toHaveTextContent("2 de 5");
    await userEvent.selectOptions(await screen.findByLabelText("Etiqueta del Rival"), "Dragon rampa");
    expect(asked.at(-1)).toEqual({ opponent_tag: "Dragon rampa" });
  });

  it("shows the opponent's cards by class with the same filters", async () => {
    const asked: StatsFilters[] = [];
    const api = fakeApiClient({
      getWinrate: async () => stats,
      getOpponentCardStats: async (filters) => {
        asked.push(filters);
        return {
          classes: [
            {
              opponent_class_id: 4,
              matches: group(3, 2),
              cards: [
                {
                  base_card_id: 10143210,
                  name: "Abanico de Otohime",
                  cost: 1,
                  seen: group(2, 1),
                  seen_rate: 2 / 3,
                  versus: { adjusted: 0.64, vs_deck: "below", notable: false },
                  by_turn: [{ turn_number: 2, ...group(2, 1), versus: { adjusted: 0.64, vs_deck: "below", notable: false } }],
                },
              ],
            },
          ],
        };
      },
    });
    render(<StatsPanel api={api} />);

    const section = await screen.findByRole("region", { name: "Cartas del Rival" });
    expect(await within(section).findByRole("row", { name: /Abanico de Otohime/ })).toBeInTheDocument();
    expect(within(section).getByRole("heading", { name: /Dragoncraft/ })).toHaveTextContent("3 Partidas");
    await userEvent.selectOptions(screen.getByLabelText("Clase rival"), "4");
    expect(asked.at(-1)).toEqual({ opponent_class_id: 4 });
  });

  it("shows the per-card statistics with the same filters", async () => {
    const asked: StatsFilters[] = [];
    const api = fakeApiClient({
      getWinrate: async () => stats,
      getCardStats: async (filters) => {
        asked.push(filters);
        return {
          cards: [
            {
              base_card_id: 1,
              name: "Phildau, Guardia Leonino",
              cost: 2,
              played: group(3, 2),
              not_played: group(1, 0),
              deck: group(4, 2),
              played_vs_deck: { adjusted: 0.54, vs_deck: "above", notable: false },
              by_turn: [{ turn_number: 2, ...group(3, 2), other_turns: group(0, 0), versus: { adjusted: 0.54, vs_deck: "above", notable: false } }],
            },
          ],
        };
      },
    });
    render(<StatsPanel api={api} />);

    expect(await screen.findByRole("row", { name: /Phildau/ })).toBeInTheDocument();
    await userEvent.selectOptions(screen.getByLabelText("Orden de turno"), "first");
    expect(asked.at(-1)).toEqual({ turn_order: "first" });
  });

  it("shows the mulligan statistics with the same filters", async () => {
    const asked: StatsFilters[] = [];
    const api = fakeApiClient({
      getWinrate: async () => stats,
      getMulliganStats: async (filters) => {
        asked.push(filters);
        return {
          matches: group(6, 4),
          cards: [
            {
              base_card_id: 1,
              name: "Zirconia, Guardia Coronacero",
              cost: 4,
              dealt: 3,
              kept: 2,
              keep_rate: 2 / 3,
              kept_winrate: group(2, 2),
              returned_winrate: group(1, 0),
              in_hand: group(2, 2),
              not_in_hand: group(4, 2),
              deck: group(6, 4),
              adjusted: 0.5,
              vs_deck: "above",
              notable: false,
            },
          ],
        };
      },
    });
    render(<StatsPanel api={api} />);

    const section = await screen.findByRole("region", { name: "Estadísticas de Mulligan" });
    expect(await within(section).findByRole("row", { name: /Zirconia/ })).toBeInTheDocument();
    expect(section).toHaveTextContent("6 Partidas con Mulligan");
    await userEvent.selectOptions(screen.getByLabelText("Orden de turno"), "second");
    expect(asked.at(-1)).toEqual({ turn_order: "second" });
  });

  it("updates by itself while matches are being recorded", async () => {
    let current = stats;
    render(<StatsPanel api={fakeApiClient({ getWinrate: async () => current })} refreshMs={20} />);
    const overall = await screen.findByRole("region", { name: "Winrate general" });
    expect(overall).toHaveTextContent("8 de 12");

    current = { ...stats, overall: group(13, 9) };

    await waitFor(() => expect(screen.getByRole("region", { name: "Winrate general" })).toHaveTextContent("9 de 13"));
  });
});
