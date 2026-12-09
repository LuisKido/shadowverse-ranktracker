import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { MulliganCardStats, WinrateGroup } from "./api";
import { MulliganStatsTable } from "./MulliganStatsTable";

function group(n: number, wins: number): WinrateGroup {
  return { n, wins, winrate: n ? wins / n : null, ci_low: n ? 0.1 : null, ci_high: n ? 0.9 : null, small_sample: n < 10 };
}

const phildau: MulliganCardStats = {
  base_card_id: 10103110,
  name: "Phildau, Guardia Leonino",
  cost: 2,
  dealt: 25,
  kept: 20,
  keep_rate: 0.8,
  kept_winrate: group(20, 14),
  returned_winrate: group(5, 1),
  in_hand: group(20, 14),
  not_in_hand: group(10, 2),
  deck: group(30, 16),
  adjusted: 0.64,
  vs_deck: "above",
  notable: true,
};
const albert: MulliganCardStats = {
  base_card_id: 10124110,
  name: "Albert, Sable de Levin",
  cost: 5,
  dealt: 0,
  kept: 0,
  keep_rate: null,
  kept_winrate: group(0, 0),
  returned_winrate: group(0, 0),
  in_hand: group(3, 1),
  not_in_hand: group(27, 15),
  deck: group(30, 16),
  adjusted: 0.48,
  vs_deck: "below",
  notable: false,
};

describe("MulliganStatsTable", () => {
  it("compares the winrate with the card in hand after the mulligan with the deck's", () => {
    render(<MulliganStatsTable cards={[phildau, albert]} />);

    const row = screen.getByRole("row", { name: /Phildau/ });
    const inHand = within(row).getByRole("cell", { name: /^En la mano/ });
    expect(inHand).toHaveTextContent("▲");
    expect(inHand).toHaveTextContent("70 %");
    expect(inHand).toHaveAccessibleName("En la mano: 70 % (14 de 20), por encima del 53 % del Mazo, diferencia notable");
    expect(inHand).toHaveClass("is-notable-above");
    expect(within(row).getByRole("cell", { name: /^Sin ella/ })).toHaveTextContent("20 %");

    const albertInHand = within(screen.getByRole("row", { name: /Albert/ })).getByRole("cell", { name: /^En la mano/ });
    expect(albertInHand).toHaveTextContent("▼");
    expect(albertInHand).not.toHaveClass("is-notable-below");
    expect(albertInHand).toHaveClass("is-small-sample");
  });

  it("shows how often each card dealt is kept and the winrate kept and returned", () => {
    render(<MulliganStatsTable cards={[phildau, albert]} />);

    const row = screen.getByRole("row", { name: /Phildau/ });
    expect(within(row).getByRole("cell", { name: /^Conservada/ })).toHaveTextContent("80 %");
    expect(within(row).getByRole("cell", { name: /^Conservada/ })).toHaveTextContent("20 de 25");
    expect(within(row).getByRole("cell", { name: /^Winrate conservada/ })).toHaveTextContent("70 %");
    expect(within(row).getByRole("cell", { name: /^Winrate devuelta/ })).toHaveTextContent("20 %");
    const never = within(screen.getByRole("row", { name: /Albert/ })).getByRole("cell", { name: /^Conservada/ });
    expect(never).toHaveAccessibleName("Conservada: nunca en la Mano inicial");
  });

  it("says when no complete match with a mulligan has been recorded yet", () => {
    render(<MulliganStatsTable cards={[]} />);

    expect(screen.getByText(/Todavía no hay Partidas Completas con Mulligan/)).toBeInTheDocument();
  });
});
