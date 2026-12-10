import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { LiveBoard, WinrateGroup } from "./api";
import { LiveBoardPanel } from "./LiveBoard";

function group(n: number, wins: number): WinrateGroup {
  return { n, wins, winrate: n ? wins / n : null, ci_low: n ? 0.1 : null, ci_high: n ? 0.9 : null, small_sample: n < 10 };
}

const board: LiveBoard = {
  match_id: 11,
  field: {
    opponent_leader: 18,
    my_leader: null,
    opponent: [{ name: "Abanico de Otohime", attack: 2, defense: 2 }],
    me: [{ name: null, attack: 1, defense: null }],
    age_seconds: 1.5,
  },
  opponent: {
    opponent_class_id: 4,
    tag: null,
    turn_number: 2,
    matches: group(24, 12),
    plays: [
      {
        base_card_id: 10143210,
        name: "Abanico de Otohime",
        cost: 1,
        seen_on_turn: 18,
        share: 0.75,
        winrate: group(18, 4),
        versus: { adjusted: 0.35, vs_deck: "below", notable: true },
        played_this_match: true,
      },
      {
        base_card_id: 10041110,
        name: "Piromorfo Abrasador",
        cost: 2,
        seen_on_turn: 3,
        share: 0.125,
        winrate: group(3, 2),
        versus: { adjusted: 0.52, vs_deck: "above", notable: false },
        played_this_match: false,
      },
    ],
  },
  mine: {
    turn_number: 3,
    play_points: 3,
    extra_play_point: false,
    mulligan_known: true,
    hand: [
      { base_card_id: 10103110, name: "Phildau, Guardia Leonino", cost: 2, copies: 2, on_turn: group(20, 15), deck: group(40, 22), adjusted: 0.69, suggestion: "play" },
      { base_card_id: 10124110, name: "Albert, Sable de Levin", cost: 5, copies: 1, on_turn: null, deck: group(40, 22), adjusted: null, suggestion: "few_data" },
    ],
    playable: [
      { base_card_id: 10022110, name: "Cochera Real", cost: 1, copies: 2, on_turn: group(4, 1), deck: group(40, 22), adjusted: 0.45, suggestion: "lean_hold" },
    ],
    deck: {
      total: 40,
      draws: 2,
      effect_draws: 0,
      in_deck: 33,
      unknown_in_hand: 1,
      over_copies: [],
      without_effects: [],
      cards: [
        { base_card_id: 10022110, name: "Cochera Real", cost: 1, copies_left: 2, draw_chance: 2 / 34 },
        { base_card_id: 10103110, name: "Phildau, Guardia Leonino", cost: 3, copies_left: 1, draw_chance: 1 / 34 },
        { base_card_id: 10124110, name: "Albert, Sable de Levin", cost: 5, copies_left: 3, draw_chance: 3 / 34 },
      ],
    },
  },
};

describe("LiveBoardPanel", () => {
  it("shows both leaders and the followers, with a question mark for what was not read", () => {
    render(<LiveBoardPanel board={board} />);

    const leaders = screen.getByRole("region", { name: "Líderes" });
    expect(within(leaders).getByLabelText("Líder del Rival: 18")).toBeInTheDocument();
    expect(within(leaders).getByLabelText("Tu líder: sin leer")).toBeInTheDocument();
    expect(within(screen.getByRole("list", { name: "Campo del Rival" })).getByRole("listitem")).toHaveTextContent("Abanico de Otohime 2/2");
    expect(within(screen.getByRole("list", { name: "Tu campo" })).getByRole("listitem")).toHaveTextContent("Seguidor 1/?");
  });

  it("puts each side's followers under that side's leader, so an empty side is not mistaken for the other", () => {
    render(<LiveBoardPanel board={{ ...board, field: { ...board.field!, opponent: [] } }} />);

    const theirs = screen.getByRole("group", { name: "Rival" });
    const mine = screen.getByRole("group", { name: "Tú" });
    expect(within(theirs).getByLabelText("Líder del Rival: 18")).toBeInTheDocument();
    expect(theirs).toHaveTextContent("Sin Seguidores");
    expect(within(mine).getByRole("list", { name: "Tu campo" })).toHaveTextContent("Seguidor 1/?");
  });

  it("says what the opponent tends to play on their next turn, and what they already played", () => {
    render(<LiveBoardPanel board={board} />);

    const opponent = screen.getByRole("region", { name: "El Rival en su Turno 2" });
    expect(opponent).toHaveTextContent("Dragoncraft · 24 Partidas");
    const [otohime, pyromorph] = within(opponent).getAllByRole("listitem");
    expect(otohime).toHaveTextContent("75 %");
    expect(otohime).toHaveTextContent("18 de 24");
    expect(otohime).toHaveTextContent("Ya la jugó");
    expect(otohime).toHaveTextContent("▼");
    expect(pyromorph).not.toHaveTextContent("Ya la jugó");
    expect(pyromorph).not.toHaveTextContent("▲");
  });

  it("shows the cards I know I hold, each with what to do this turn and the numbers behind it", () => {
    render(<LiveBoardPanel board={board} />);

    const mine = screen.getByRole("region", { name: "Tu mano en tu Turno 3" });
    const [phildau, albert] = within(within(mine).getByRole("list", { name: "Sabes que tienes" })).getAllByRole("listitem");
    expect(phildau).toHaveTextContent("Phildau, Guardia Leonino ×2");
    expect(phildau).toHaveTextContent("Juégala");
    expect(phildau).toHaveTextContent("Jugada en tu Turno 3 ganaste 15 de 20 (75 %) · Normalmente 55 %");
    expect(phildau).toHaveClass("is-play");
    expect(albert).toHaveTextContent("Sin datos claros");
    expect(albert).toHaveTextContent("Nunca la jugaste en tu Turno 3");
    expect(mine).toHaveTextContent("Tus robos normales todavía no se detectan");
  });

  it("lists the rest of my list I can pay this turn as cards I may have drawn", () => {
    render(<LiveBoardPanel board={board} />);

    const drawn = within(screen.getByRole("region", { name: "Tu mano en tu Turno 3" })).getByRole("list", {
      name: "Puede que la hayas robado",
    });
    const cochera = within(drawn).getByRole("listitem");
    expect(cochera).toHaveTextContent("Cochera Real");
    expect(cochera).toHaveTextContent("Mejor guárdala");
    expect(cochera).toHaveTextContent("Pocas Partidas");
  });

  it("counts the extra play point when I go second", () => {
    render(<LiveBoardPanel board={{ ...board, mine: { ...board.mine, play_points: 4, extra_play_point: true } }} />);

    expect(screen.getByRole("heading", { name: "Tu mano en tu Turno 3 · 3 PP + 1 extra" })).toBeInTheDocument();
  });

  it("shows what is left in my deck by cost, with the chance of drawing each card next", () => {
    render(<LiveBoardPanel board={board} />);

    const deck = screen.getByRole("region", { name: "Tu Mazo" });
    expect(deck).toHaveTextContent("33 Cartas en el Mazo");
    expect(deck).toHaveTextContent("1 desconocida en tu mano");
    expect(deck).toHaveTextContent("Aproximado");
    const three = within(deck).getByRole("group", { name: "Coste 3" });
    expect(three).toHaveClass("is-this-turn");
    expect(three).toHaveTextContent("Phildau, Guardia Leonino ×1 · 3 %");
    expect(within(deck).getByRole("group", { name: "Coste 5" })).toHaveTextContent("Albert, Sable de Levin ×3 · 9 %");
  });

  it("says when effects drew cards and which cards were played more times than my list holds", () => {
    const messy = { ...board, mine: { ...board.mine, deck: { ...board.mine.deck, effect_draws: 2, over_copies: ["Sylvia, Ejecutora del Jardín"] } } };
    render(<LiveBoardPanel board={messy} />);

    const deck = screen.getByRole("region", { name: "Tu Mazo" });
    expect(deck).toHaveTextContent("2 robos por efectos");
    expect(deck).toHaveTextContent("Sylvia, Ejecutora del Jardín aparece jugada más veces que sus copias");
  });

  it("says how many cards of my list have no data on their effects", () => {
    const partial = { ...board, mine: { ...board.mine, deck: { ...board.mine.deck, without_effects: ["Albert, Sable de Levin", "Amalia, Paladina Aceroluz"] } } };
    render(<LiveBoardPanel board={partial} />);

    const note = within(screen.getByRole("region", { name: "Tu Mazo" })).getByText(/2 Cartas de tu Lista sin datos de efectos/);
    expect(note).toHaveAttribute("title", "Albert, Sable de Levin, Amalia, Paladina Aceroluz");
  });

  it("says how many cards of my hand are unknown", () => {
    render(<LiveBoardPanel board={board} />);

    expect(screen.getByRole("region", { name: "Tu mano en tu Turno 3" })).toHaveTextContent("Y 1 Carta que robaste y no sabes cuál");
  });

  it("says the known hand needs the mulligan when it was not registered", () => {
    render(<LiveBoardPanel board={{ ...board, mine: { ...board.mine, mulligan_known: false, hand: [] } }} />);

    expect(screen.getByText(/Sin Mulligan registrado/)).toBeInTheDocument();
  });

  it("explains what is missing instead of showing empty boxes", () => {
    const early: LiveBoard = {
      ...board,
      field: null,
      opponent: { opponent_class_id: null, tag: null, turn_number: 1, matches: group(0, 0), plays: [] },
      mine: { turn_number: 1, play_points: 1, extra_play_point: false, mulligan_known: true, hand: [], playable: [], deck: { total: 40, draws: 0, effect_draws: 0, in_deck: 36, unknown_in_hand: 0, over_copies: [], without_effects: [], cards: [] } },
    };
    render(<LiveBoardPanel board={early} />);

    expect(screen.getByText(/Todavía no llegó el campo/)).toBeInTheDocument();
    expect(screen.getByText(/Esperando la primera Carta del Rival/)).toBeInTheDocument();
    expect(screen.getByText(/No sabes de ninguna Carta en tu mano/)).toBeInTheDocument();
  });

  it("marks few matches against the class", () => {
    render(<LiveBoardPanel board={{ ...board, opponent: { ...board.opponent, matches: group(4, 2) } }} />);

    expect(within(screen.getByRole("region", { name: "El Rival en su Turno 2" })).getByText("Pocos datos")).toBeInTheDocument();
  });

  it("shows the art of the cards in my hand, in my deck and of what the opponent tends to play", () => {
    render(<LiveBoardPanel board={board} />);

    const mine = screen.getByRole("region", { name: "Tu mano en tu Turno 3" });
    expect(within(within(mine).getByRole("list", { name: "Sabes que tienes" })).getAllByRole("listitem").map(artOf)).toEqual([
      "/api/cards/10103110/art?v=2",
      "/api/cards/10124110/art?v=2",
    ]);
    const deck = screen.getByRole("region", { name: "Tu Mazo" });
    expect(within(within(deck).getByRole("group", { name: "Coste 5" })).getAllByRole("listitem").map(artOf)).toEqual([
      "/api/cards/10124110/art?v=2",
    ]);
    expect(artOf(screen.getByTitle(/^Abanico de Otohime:/))).toBe("/api/cards/10143210/art?v=2");
  });
});

function artOf(element: HTMLElement): string | null {
  return element.querySelector("img.card-art")?.getAttribute("src") ?? null;
}
