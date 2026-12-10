import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { LiveMulligan, LiveMulliganSide, WinrateGroup } from "./api";
import { LiveMulliganPanel } from "./LiveMulliganPanel";

function group(n: number, wins: number): WinrateGroup {
  return { n, wins, winrate: n ? wins / n : null, ci_low: n ? 0.1 : null, ci_high: n ? 0.9 : null, small_sample: n < 10 };
}

function side(inHand: WinrateGroup, deck: WinrateGroup, suggestion: LiveMulliganSide["suggestion"], vs: LiveMulliganSide["vs_deck"], notable: boolean): LiveMulliganSide {
  return {
    base_card_id: 0,
    name: "",
    cost: 0,
    dealt: inHand.n,
    kept: inHand.n,
    keep_rate: 0.8,
    kept_winrate: group(16, 12),
    returned_winrate: group(4, 1),
    in_hand: inHand,
    not_in_hand: group(10, 2),
    deck,
    adjusted: 0.64,
    vs_deck: vs,
    notable,
    suggestion,
  };
}

function artOf(element: HTMLElement): string | null {
  return element.querySelector("img.card-art")?.getAttribute("src") ?? null;
}

const live: LiveMulligan = {
  deck_list_id: 7,
  deck_id: 3,
  deck_name: "Swordcraft Imperial",
  cards: [
    { card_id: 10103110, base_card_id: 10103110, name: "Phildau, Guardia Leonino", cost: 2, first: side(group(20, 14), group(30, 16), "keep", "above", true), second: side(group(3, 1), group(5, 2), "few_data", "below", false) },
    { card_id: 10123140, base_card_id: 10123140, name: "Amalia, Paladina Aceroluz", cost: 8, first: side(group(20, 6), group(30, 16), "return", "below", true), second: null },
    { card_id: 10022110, base_card_id: 10022110, name: "Cochera Real", cost: 1, first: side(group(30, 16), group(30, 16), "no_difference", "even", false), second: null },
    { card_id: 10103110, base_card_id: 10103110, name: "Phildau, Guardia Leonino", cost: 2, first: side(group(20, 14), group(30, 16), "keep", "above", true), second: null },
  ],
};

describe("LiveMulliganPanel", () => {
  it("shows the four cards dealt, in the order they were dealt, for the deck in play", () => {
    render(<LiveMulliganPanel mulligan={live} />);

    expect(screen.getByRole("heading", { name: "Mulligan en vivo" })).toBeInTheDocument();
    expect(screen.getByText(/Swordcraft Imperial/)).toBeInTheDocument();
    const rows = within(screen.getByRole("table", { name: "Cartas repartidas" })).getAllByRole("row").slice(1);
    expect(rows.map((row) => within(row).getByRole("rowheader").textContent)).toEqual([
      "2 Phildau, Guardia Leonino",
      "8 Amalia, Paladina Aceroluz",
      "1 Cochera Real",
      "2 Phildau, Guardia Leonino",
    ]);
  });

  it("says what to do with each card going first and second with a symbol, and the numbers behind it in its name", () => {
    render(<LiveMulliganPanel mulligan={live} />);

    const [phildau, amalia, cochera] = within(screen.getByRole("table", { name: "Cartas repartidas" })).getAllByRole("row").slice(1);
    const first = within(phildau).getByRole("cell", { name: /^Primero/ });
    expect(within(first).getByText("✓")).toBeInTheDocument();
    expect(first).toHaveTextContent("Quédatelaganaste 14 de 20");
    expect(first).toHaveAccessibleName(
      "Primero: Quédatela. Con ella en la mano ganaste 14 de 20 (70 %), ajustado 64 %, por encima del 53 % de tus Partidas con esta Carta en el Mazo. Conservada 75 %, devuelta 25 %",
    );
    expect(first).toHaveAttribute("title", expect.stringContaining("Diferencia notable"));
    expect(first).toHaveClass("is-keep");
    const second = within(phildau).getByRole("cell", { name: /^Segundo: Sin datos claros/ });
    expect(within(second).getByText("?")).toBeInTheDocument();
    expect(within(amalia).getByRole("cell", { name: /^Primero: Devuélvela/ })).toHaveTextContent("↺");
    expect(within(amalia).getByRole("cell", { name: /^Segundo/ })).toHaveTextContent("nunca en tu mano");
    expect(within(cochera).getByRole("cell", { name: /^Primero: Da igual/ })).toHaveTextContent("=");
  });

  it("marks a suggestion with few matches as a leaning", () => {
    const leaning: LiveMulligan = {
      ...live,
      cards: live.cards.map((card, index) =>
        index === 0 ? { ...card, first: side(group(5, 5), group(10, 5), "lean_keep", "above", false) } : card,
      ),
    };
    render(<LiveMulliganPanel mulligan={leaning} />);

    const first = within(within(screen.getByRole("table", { name: "Cartas repartidas" })).getAllByRole("row")[1]).getByRole("cell", {
      name: /^Primero: Quédatela/,
    });
    expect(within(first).getByText("✓")).toHaveClass("is-lean");
    expect(first).toHaveAttribute("title", expect.stringContaining("Pocas Partidas: es una tendencia"));
  });

  it("shows how far each card is from enough matches to be sure", () => {
    render(<LiveMulliganPanel mulligan={live} />);

    const [phildau] = within(screen.getByRole("table", { name: "Cartas repartidas" })).getAllByRole("row").slice(1);
    const meters = within(phildau).getAllByRole("meter");
    expect(meters.map((meter) => [meter.getAttribute("aria-valuenow"), meter.getAttribute("aria-valuemax")])).toEqual([
      ["20", "20"],
      ["3", "20"],
    ]);
    expect(meters[1]).toHaveAccessibleName("3 de 20 Partidas para estar seguro");
  });

  it("heads each turn order with how often I win with this deck, and explains the symbols", () => {
    render(<LiveMulliganPanel mulligan={live} />);

    expect(screen.getByRole("columnheader", { name: "Primero · ganas 53 %" })).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "Segundo · ganas 40 %" })).toBeInTheDocument();
    expect(screen.getByRole("list", { name: "Qué significa cada símbolo" })).toHaveTextContent("✓ quédatela");
    expect(screen.queryByRole("region", { name: "Mulligan sugerido" })).not.toBeInTheDocument();
  });

  it("shows each dealt card's art next to its name", () => {
    render(<LiveMulliganPanel mulligan={live} />);

    const rows = within(screen.getByRole("table", { name: "Cartas repartidas" })).getAllByRole("rowheader");
    expect(rows.map(artOf)).toEqual([
      "/api/cards/10103110/art?v=2",
      "/api/cards/10123140/art?v=2",
      "/api/cards/10022110/art?v=2",
      "/api/cards/10103110/art?v=2",
    ]);
  });
});
