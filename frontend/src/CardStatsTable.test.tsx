import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { CardStats, WinrateGroup } from "./api";
import { CardStatsTable } from "./CardStatsTable";

function group(n: number, wins: number): WinrateGroup {
  return { n, wins, winrate: n ? wins / n : null, ci_low: n ? 0.1 : null, ci_high: n ? 0.9 : null, small_sample: n < 10 };
}

const phildau: CardStats = {
  base_card_id: 10103110,
  name: "Phildau, Guardia Leonino",
  cost: 2,
  played: group(20, 15),
  not_played: group(10, 2),
  deck: group(30, 17),
  played_vs_deck: { adjusted: 0.69, vs_deck: "above", notable: true },
  by_turn: [
    { turn_number: 2, ...group(10, 8), other_turns: group(10, 7), versus: { adjusted: 0.68, vs_deck: "above", notable: false } },
    { turn_number: 4, ...group(3, 1), other_turns: group(17, 14), versus: { adjusted: 0.51, vs_deck: "below", notable: false } },
  ],
};
const amalia: CardStats = {
  base_card_id: 10123140,
  name: "Amalia, Paladina Aceroluz",
  cost: 8,
  played: group(0, 0),
  not_played: group(16, 10),
  deck: group(16, 10),
  played_vs_deck: { adjusted: null, vs_deck: null, notable: false },
  by_turn: [],
};

describe("CardStatsTable", () => {
  it("compares each card played and not played, and shows the deck's winrate", () => {
    render(<CardStatsTable cards={[phildau, amalia]} />);

    const row = screen.getByRole("row", { name: /Phildau/ });
    expect(within(row).getByRole("cell", { name: /^Jugada/ })).toHaveTextContent("75 %");
    expect(within(row).getByRole("cell", { name: /^Jugada/ })).toHaveTextContent("15 de 20");
    expect(within(row).getByRole("cell", { name: /^No jugada/ })).toHaveTextContent("20 %");
    expect(within(row).getByRole("cell", { name: /^Mazo/ })).toHaveTextContent("57 %");
  });

  it("marks played above or below the deck, coloured only when the difference is notable", () => {
    render(<CardStatsTable cards={[phildau, amalia]} />);

    const played = within(screen.getByRole("row", { name: /Phildau/ })).getByRole("cell", { name: /^Jugada/ });
    expect(played).toHaveTextContent("▲");
    expect(played).toHaveAccessibleName("Jugada: 75 % (15 de 20), ajustado 69 %, por encima del 57 % del Mazo, diferencia notable");
    expect(played).toHaveClass("is-notable-above");
    expect(within(screen.getByRole("row", { name: /Amalia/ })).getByRole("cell", { name: /^Jugada/ })).toHaveAccessibleName("Jugada: sin datos");
  });

  it("shows each turn against the deck and against playing it on another turn, with small samples marked", () => {
    render(<CardStatsTable cards={[phildau, amalia]} />);

    expect(screen.getAllByRole("columnheader", { name: /^T\d+$/ }).map((cell) => cell.textContent)).toEqual(["T1", "T2", "T3", "T4"]);
    const row = screen.getByRole("row", { name: /Phildau/ });
    const t2 = within(row).getByRole("cell", {
      name: "Turno 2: 80 % (8 de 10), ajustado 68 %, por encima del 57 % del Mazo; en otro Turno 70 % (7 de 10)",
    });
    expect(t2).toHaveClass("is-above");
    expect(t2).not.toHaveClass("is-small-sample");
    const t4 = within(row).getByRole("cell", { name: /^Turno 4: 33 % \(1 de 3\)/ });
    expect(t4).toHaveClass("is-below", "is-small-sample");
    expect(within(row).getByRole("cell", { name: "Turno 3: sin datos" })).toBeInTheDocument();
  });

  it("says when no complete match has been recorded yet", () => {
    render(<CardStatsTable cards={[]} />);

    expect(screen.getByText(/Todavía no hay Partidas Completas/)).toBeInTheDocument();
  });
});
