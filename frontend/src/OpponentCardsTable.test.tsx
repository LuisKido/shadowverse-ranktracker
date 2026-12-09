import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { OpponentClassCards, WinrateGroup } from "./api";
import { OpponentCardsTable } from "./OpponentCardsTable";

function group(n: number, wins: number): WinrateGroup {
  return { n, wins, winrate: n ? wins / n : null, ci_low: n ? 0.1 : null, ci_high: n ? 0.9 : null, small_sample: n < 10 };
}

const dragon: OpponentClassCards = {
  opponent_class_id: 4,
  matches: group(30, 15),
  cards: [
    {
      base_card_id: 10041110,
      name: "Piromorfo Abrasador",
      cost: 2,
      seen: group(20, 5),
      seen_rate: 20 / 30,
      versus: { adjusted: 1 / 3, vs_deck: "below", notable: true },
      by_turn: [
        { turn_number: 2, ...group(12, 2), versus: { adjusted: 0.32, vs_deck: "below", notable: false } },
        { turn_number: 4, ...group(3, 2), versus: { adjusted: 0.54, vs_deck: "above", notable: false } },
      ],
    },
  ],
};

describe("OpponentCardsTable", () => {
  it("shows how often the opponent played each card and how I did when they did", () => {
    render(<OpponentCardsTable entry={dragon} />);

    const row = within(screen.getByRole("table", { name: "Cartas del Rival: Dragoncraft" })).getByRole("row", { name: /Piromorfo/ });
    expect(within(row).getByRole("cell", { name: /^Apareció/ })).toHaveAccessibleName("Apareció en 20 de 30 Partidas (67 %)");
    const mine = within(row).getByRole("cell", { name: /^Tu winrate/ });
    expect(mine).toHaveTextContent("▼");
    expect(mine).toHaveAccessibleName("Tu winrate: 25 % (5 de 20), ajustado 33 %, por debajo del 50 % contra Dragoncraft, diferencia notable");
    expect(mine).toHaveClass("is-notable-below");
  });

  it("breaks it down by the opponent's turn, against my winrate against the class", () => {
    render(<OpponentCardsTable entry={dragon} />);

    const row = screen.getByRole("row", { name: /Piromorfo/ });
    const t2 = within(row).getByRole("cell", { name: /^Turno 2 del Rival/ });
    expect(t2).toHaveAccessibleName("Turno 2 del Rival: 17 % (2 de 12), ajustado 32 %, por debajo del 50 % contra Dragoncraft");
    expect(t2).toHaveClass("is-below");
    expect(within(row).getByRole("cell", { name: /^Turno 4 del Rival/ })).toHaveClass("is-above", "is-small-sample");
    expect(within(row).getByRole("cell", { name: "Turno 3 del Rival: sin datos" })).toBeInTheDocument();
  });
});
