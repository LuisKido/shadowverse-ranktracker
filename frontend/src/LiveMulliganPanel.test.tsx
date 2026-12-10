import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { LiveMulligan, LiveMulliganSide, WinrateGroup } from "./api";
import { LiveMulliganPanel } from "./LiveMulliganPanel";

function group(n: number, wins: number): WinrateGroup {
  return { n, wins, winrate: n ? wins / n : null, ci_low: n ? 0.1 : null, ci_high: n ? 0.9 : null, small_sample: n < 10 };
}

function side(
  inHand: WinrateGroup,
  deck: WinrateGroup,
  suggestion: LiveMulliganSide["suggestion"],
  vs: LiveMulliganSide["vs_deck"],
  notable: boolean,
  habit: Pick<LiveMulliganSide, "dealt" | "kept" | "habit" | "warning"> = { dealt: inHand.n, kept: Math.round(inHand.n / 2), habit: "mixed", warning: null },
): LiveMulliganSide {
  return {
    base_card_id: 0,
    name: "",
    cost: 0,
    keep_rate: habit.dealt ? habit.kept / habit.dealt : null,
    kept_winrate: group(16, 12),
    returned_winrate: group(4, 1),
    in_hand: inHand,
    not_in_hand: group(10, 2),
    deck,
    adjusted: 0.64,
    vs_deck: vs,
    notable,
    suggestion,
    ...habit,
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
      "Primero: Quédatela. Con ella en la mano ganaste 14 de 20 (70 %), ajustado 64 %, por encima del 53 % de tus Partidas con esta Carta en el Mazo. Conservada 75 %, devuelta 25 %. A veces te la quedas y a veces no: 10 de 20",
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

  it("says what I usually do with each card, in words and numbers", () => {
    const habits: LiveMulligan = {
      ...live,
      cards: [
        { ...live.cards[0], first: side(group(13, 9), group(30, 16), "few_data", "above", false, { dealt: 13, kept: 13, habit: "keeps", warning: null }) },
        { ...live.cards[1], first: side(group(4, 2), group(30, 16), "few_data", "even", false, { dealt: 15, kept: 0, habit: "returns", warning: null }) },
        { ...live.cards[2], first: side(group(2, 1), group(30, 16), "few_data", "even", false, { dealt: 2, kept: 1, habit: "few", warning: null }) },
        { ...live.cards[3], first: side(group(3, 2), group(30, 16), "few_data", "even", false, { dealt: 0, kept: 0, habit: "few", warning: null }) },
      ],
    };
    render(<LiveMulliganPanel mulligan={habits} />);

    const cells = within(screen.getByRole("table", { name: "Cartas repartidas" }))
      .getAllByRole("row")
      .slice(1)
      .map((row) => within(row).getByRole("cell", { name: /^Primero/ }));
    expect(cells.map((cell) => cell.querySelector(".live-habit")?.textContent)).toEqual([
      "Sueles quedártela · 13 de 13",
      "Sueles cambiarla · 0 de 15",
      "Te la quedaste 1 de 2",
      "Nunca te llegó al empezar",
    ]);
  });

  it("warns when the suggestion goes against my habit, or when I never tried the other choice", () => {
    const warned: LiveMulligan = {
      ...live,
      cards: [
        { ...live.cards[0], first: side(group(5, 5), group(10, 5), "lean_keep", "above", false, { dealt: 6, kept: 0, habit: "returns", warning: "against_habit" }) },
        { ...live.cards[1], first: side(group(20, 6), group(30, 16), "return", "below", true, { dealt: 20, kept: 19, habit: "keeps", warning: "against_habit" }) },
        { ...live.cards[2], first: side(group(13, 9), group(30, 16), "few_data", "even", false, { dealt: 13, kept: 13, habit: "keeps", warning: "never_tried" }) },
        { ...live.cards[3], first: side(group(3, 2), group(30, 16), "few_data", "even", false, { dealt: 15, kept: 0, habit: "returns", warning: "never_tried" }) },
      ],
    };
    render(<LiveMulliganPanel mulligan={warned} />);

    const notes = within(screen.getByRole("table", { name: "Cartas repartidas" }))
      .getAllByRole("row")
      .slice(1)
      .map((row) => within(within(row).getByRole("cell", { name: /^Primero/ })).getByRole("note"));
    expect(notes.map((note) => note.textContent)).toEqual([
      "⚠ Sueles cambiarla, pero con ella en la mano ganas más",
      "⚠ Sueles quedártela, pero con ella en la mano ganas menos",
      "Nunca la devolviste: no sabes cómo te va sin ella",
      "Nunca te la quedaste: lo que sabes es de cuando te llegó al cambiar otra",
    ]);
    expect(notes[0]).toHaveClass("is-against-habit");
    expect(notes[2]).toHaveClass("is-never-tried");
  });
});
