import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { LiveBoard, WinrateGroup } from "./api";
import { DeckPanel, LiveBoardPanel } from "./LiveBoard";

function group(n: number, wins: number): WinrateGroup {
  return { n, wins, winrate: n ? wins / n : null, ci_low: n ? 0.1 : null, ci_high: n ? 0.9 : null, small_sample: n < 10 };
}

const board: LiveBoard = {
  match_id: 11,
  rival: null,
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
    phase: "early",
    play_points: 2,
    matches: group(24, 12),
    reached: 24,
    plays: [
      {
        base_card_id: 10143210,
        name: "Abanico de Otohime",
        cost: 1,
        seen_in_phase: 18,
        share: 0.75,
        winrate: group(18, 4),
        versus: { adjusted: 0.35, vs_deck: "below", notable: true },
        played_this_match: true,
      },
      {
        base_card_id: 10041110,
        name: "Piromorfo Abrasador",
        cost: 2,
        seen_in_phase: 3,
        share: 0.125,
        winrate: group(3, 2),
        versus: { adjusted: 0.52, vs_deck: "above", notable: false },
        played_this_match: false,
      },
    ],
  },
  mine: {
    turn_number: 3,
    phase: "early",
    play_points: 3,
    extra_play_point: false,
    mulligan_known: true,
    hand: [
      { base_card_id: 10103110, name: "Phildau, Guardia Leonino", cost: 2, copies: 2, played_then: group(20, 15), scope: "phase", score: 14, deck: group(40, 22), adjusted: 0.69, suggestion: "play", hand_chance: null, draw_chance: null },
      { base_card_id: 10124110, name: "Albert, Sable de Levin", cost: 5, copies: 1, played_then: null, scope: "phase", score: null, deck: group(40, 22), adjusted: null, suggestion: "few_data", hand_chance: null, draw_chance: null },
    ],
    playable: [
      { base_card_id: 10022110, name: "Cochera Real", cost: 1, copies: 2, played_then: group(4, 1), scope: "phase", score: -10, deck: group(40, 22), adjusted: 0.45, suggestion: "lean_hold", hand_chance: 2 / 34, draw_chance: 2 / 34 },
      { base_card_id: 10021110, name: "Bandera Real", cost: 2, copies: 3, played_then: group(25, 18), scope: "turn", score: 13, deck: group(40, 22), adjusted: 0.68, suggestion: "play", hand_chance: 3 / 34, draw_chance: 3 / 34 },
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
        { base_card_id: 10022110, name: "Cochera Real", cost: 1, copies_left: 2, draw_chance: 2 / 34, hand_chance: 2 / 34 },
        { base_card_id: 10021110, name: "Bandera Real", cost: 2, copies_left: 3, draw_chance: 3 / 34, hand_chance: 3 / 34 },
        { base_card_id: 10103110, name: "Phildau, Guardia Leonino", cost: 3, copies_left: 1, draw_chance: 1 / 34, hand_chance: 1 / 34 },
        { base_card_id: 10124110, name: "Albert, Sable de Levin", cost: 5, copies_left: 3, draw_chance: 3 / 34, hand_chance: 3 / 34 },
        { base_card_id: 10123140, name: "Amalia, Paladina Aceroluz", cost: 8, copies_left: 2, draw_chance: 2 / 34, hand_chance: 2 / 34 },
      ],
    },
    plans: [
      { cards: [{ base_card_id: 10103110, name: "Phildau, Guardia Leonino", cost: 2, known: true, hand_chance: null }], play_points: 2, chance: 1, edge: 0.14, times: 9, wins: 6 },
      {
        cards: [
          { base_card_id: 10022110, name: "Cochera Real", cost: 1, known: false, hand_chance: 2 / 34 },
          { base_card_id: 10103110, name: "Phildau, Guardia Leonino", cost: 2, known: true, hand_chance: null },
        ],
        play_points: 3,
        chance: 2 / 34,
        edge: 0.04,
        times: 3,
        wins: 2,
      },
    ],
    plans_source: "turn",
    plans_of: 16,
    hand_read: false,
    hand_age_seconds: null,
    unread: [],
  },
};

/** My hand as live read it on my turn 3: Phildau ×2, an Albert not clearly it, and a dear Amalia. */
const read: LiveBoard = {
  ...board,
  mine: {
    ...board.mine,
    hand_read: true,
    hand_age_seconds: 1,
    hand: [
      { ...board.mine.hand[0], doubtful: false },
      { ...board.mine.hand[1], doubtful: true },
      { base_card_id: 10123140, name: "Amalia, Paladina Aceroluz", cost: 8, copies: 1, played_then: null, scope: "phase", score: null, deck: group(40, 22), adjusted: null, suggestion: "few_data", hand_chance: null, draw_chance: null, doubtful: false },
    ],
    playable: [],
    deck: { ...board.mine.deck, unknown_in_hand: 0 },
    unread: [],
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

  it("says what the opponent tends to play in the phase of their next turn, and what they already played", () => {
    render(<LiveBoardPanel board={board} />);

    const opponent = screen.getByRole("region", { name: "El Rival en su Turno 2" });
    expect(within(opponent).getByRole("heading")).toHaveTextContent("El Rival en su Turno 2 · temprano (T1–3) · 2 PP");
    expect(opponent).toHaveTextContent("Dragoncraft · 24 de 24 Partidas llegaron a T1–3");
    const [otohime, pyromorph] = within(opponent).getAllByRole("listitem");
    expect(otohime).toHaveTextContent("75 %");
    expect(otohime).toHaveTextContent("18 de 24");
    expect(otohime).toHaveTextContent("Ya la jugó");
    expect(otohime).toHaveTextContent("▼");
    expect(pyromorph).not.toHaveTextContent("Ya la jugó");
    expect(pyromorph).not.toHaveTextContent("▲");
  });

  it("shows the cards I know I hold, each with a symbol for this turn and the numbers behind it in its tooltip", () => {
    render(<LiveBoardPanel board={board} />);

    const mine = screen.getByRole("region", { name: "Tu mano en tu Turno 3" });
    const [phildau, albert] = within(within(mine).getByRole("list", { name: "Sabes que tienes" })).getAllByRole("listitem");
    expect(phildau).toHaveTextContent("Phildau, Guardia Leonino ×2");
    expect(within(phildau).getByText("✓")).toBeInTheDocument();
    expect(phildau).toHaveTextContent("Juégala+14ganaste 15 de 20 en T1–3");
    expect(phildau).toHaveAttribute(
      "title",
      "Juégala. Jugada en T1–3 ganaste 15 de 20 (75 %) · Normalmente 55 % · +14 puntos sobre lo normal. Diferencia notable",
    );
    expect(within(phildau).getByRole("meter")).toHaveAccessibleName("20 de 20 Partidas para estar seguro");
    expect(phildau).toHaveClass("is-play");
    expect(within(albert).getByText("?")).toBeInTheDocument();
    expect(albert).toHaveTextContent("nunca en T1–3");
    expect(within(mine).getByText(/Y 1 Carta que robaste/)).toHaveAttribute("title", expect.stringContaining("Tus robos normales todavía no se detectan"));
  });

  it("lists the cards I can pay this turn, the likeliest in my hand first, each with the chance I hold one", () => {
    render(<LiveBoardPanel board={board} />);

    const payable = within(screen.getByRole("region", { name: "Tu mano en tu Turno 3" })).getByRole("list", {
      name: "Quizás tienes y puedes pagar",
    });
    const [bandera, cochera] = within(payable).getAllByRole("listitem");
    expect(bandera).toHaveTextContent("Bandera Real");
    expect(bandera).toHaveTextContent("9 %de tenerla");
    expect(cochera).toHaveTextContent("Cochera Real");
    expect(cochera).toHaveTextContent("6 %de tenerla");
    expect(within(cochera).getByText("‖")).toHaveClass("is-lean");
    expect(cochera).toHaveAttribute("title", expect.stringContaining("Mejor guárdala"));
    expect(cochera).toHaveAttribute("title", expect.stringContaining("Próximo robo 6 %"));
  });

  it("folds the dearer cards of my deck, each with the chance I hold one", () => {
    render(<LiveBoardPanel board={board} />);

    const mine = screen.getByRole("region", { name: "Tu mano en tu Turno 3" });
    const dearer = within(mine).getByRole("group", { name: "Más caras" });
    expect(dearer.tagName).toBe("DETAILS");
    expect(dearer).not.toHaveAttribute("open");
    expect(within(dearer).getAllByRole("listitem", { hidden: true }).map((item) => item.textContent)).toEqual([
      "5Albert, Sable de Levin ×39 %de tenerla",
      "8Amalia, Paladina Aceroluz ×26 %de tenerla",
    ]);
  });

  it("plans what I usually play on this turn, how often and how it went, with the chance I hold a card I may not have", () => {
    render(<LiveBoardPanel board={board} />);

    const mine = screen.getByRole("region", { name: "Tu mano en tu Turno 3" });
    expect(within(mine).getByRole("heading", { name: "Lo que sueles jugar en tu Turno 3" })).toBeInTheDocument();
    const plans = within(within(mine).getByRole("list", { name: "Plan de PP" })).getAllByRole("listitem");
    expect(plans.map((plan) => plan.textContent)).toEqual([
      "2Phildau, Guardia Leonino9 de 16 Partidasganaste 6",
      "1Cochera Real2Phildau, Guardia Leonino3 de 16 Partidasganaste 2si la tienes · 6 %",
    ]);
    expect(within(plans[1]).getByText("Cochera Real").closest(".plan-card")).toHaveClass("is-maybe");
    expect(plans[0]).toHaveAttribute("title", expect.stringContaining("La jugaste en 9 de las Partidas que llegaron a tu Turno 3 y ganaste 6"));
  });

  it("says when I usually played no card, and plans by cost without history", () => {
    const nothing = { ...board.mine.plans[0], cards: [], play_points: 0, times: 4, wins: 1 };
    render(<LiveBoardPanel board={{ ...board, mine: { ...board.mine, plans: [nothing] } }} />);
    expect(within(screen.getByRole("list", { name: "Plan de PP" })).getByRole("listitem")).toHaveTextContent("Sin jugar Cartas4 de 16 Partidasganaste 1");
  });

  it("plans by cost when no usual play fits", () => {
    const byCost = { ...board.mine.plans[0], times: null, wins: null };
    render(<LiveBoardPanel board={{ ...board, mine: { ...board.mine, plans: [byCost], plans_source: "cost", plans_of: 0 } }} />);

    expect(screen.getByRole("heading", { name: "Plan de PP por coste" })).toBeInTheDocument();
    const plan = within(screen.getByRole("list", { name: "Plan de PP" })).getByRole("listitem");
    expect(plan).toHaveTextContent("2 de 3 PP");
    expect(plan).toHaveAttribute("title", expect.stringContaining("+14 puntos"));
  });

  it("counts the extra play point when I go second", () => {
    render(<LiveBoardPanel board={{ ...board, mine: { ...board.mine, play_points: 4, extra_play_point: true } }} />);

    expect(screen.getByRole("heading", { name: "Tu mano en tu Turno 3 · 3 PP + 1 extra" })).toBeInTheDocument();
  });

  it("leaves my deck out of the board: it goes beside the turn log", () => {
    render(<LiveBoardPanel board={board} />);

    expect(screen.queryByRole("region", { name: "Tu Mazo" })).not.toBeInTheDocument();
  });

  it("shows what is left in my deck, cheapest first, with the chance of drawing each card next", () => {
    render(<DeckPanel board={board} />);

    const deck = screen.getByRole("region", { name: "Tu Mazo" });
    expect(deck).toHaveTextContent("33 en el Mazo · 1 desconocida en tu mano");
    expect(within(deck).getByText(/33 en el Mazo/)).toHaveAttribute("title", expect.stringContaining("Aproximado"));
    const cards = within(within(deck).getByRole("list", { name: "Cartas en tu Mazo" })).getAllByRole("listitem");
    expect(cards.map((card) => card.textContent)).toEqual([
      "1Cochera Real×26 %",
      "2Bandera Real×39 %",
      "3Phildau, Guardia Leonino×13 %",
      "5Albert, Sable de Levin×39 %",
      "8Amalia, Paladina Aceroluz×26 %",
    ]);
    expect(cards[2]).toHaveClass("is-this-turn");
    expect(cards.map(artOf)).toContain("/api/cards/10124110/art?v=2");
  });

  it("says when effects drew cards and which cards were played more times than my list holds", () => {
    const messy = { ...board, mine: { ...board.mine, deck: { ...board.mine.deck, effect_draws: 2, over_copies: ["Sylvia, Ejecutora del Jardín"] } } };
    render(<DeckPanel board={messy} />);

    const deck = screen.getByRole("region", { name: "Tu Mazo" });
    expect(deck).toHaveTextContent("2 robos por efectos");
    expect(deck).toHaveTextContent("Sylvia, Ejecutora del Jardín aparece jugada más veces que sus copias");
  });

  it("says how many cards of my list have no data on their effects", () => {
    const partial = { ...board, mine: { ...board.mine, deck: { ...board.mine.deck, without_effects: ["Albert, Sable de Levin", "Amalia, Paladina Aceroluz"] } } };
    render(<DeckPanel board={partial} />);

    const note = within(screen.getByRole("region", { name: "Tu Mazo" })).getByText(/2 Cartas de tu Lista sin datos de efectos/);
    expect(note).toHaveAttribute("title", "Albert, Sable de Levin, Amalia, Paladina Aceroluz");
  });

  it("shows my hand as read on the screen, with a question mark where it is not clearly the card and the dear ones dimmed", () => {
    render(<LiveBoardPanel board={read} />);

    const mine = screen.getByRole("region", { name: "Tu mano en tu Turno 3" });
    expect(within(mine).queryByRole("list", { name: "Sabes que tienes" })).not.toBeInTheDocument();
    const [phildau, albert, amalia] = within(within(mine).getByRole("list", { name: "Tu mano" })).getAllByRole("listitem");
    expect(phildau).toHaveTextContent("Phildau, Guardia Leonino ×2");
    expect(phildau).toHaveTextContent("Juégala+14ganaste 15 de 20 en T1–3");
    expect(albert).toHaveTextContent("Albert, Sable de Levin?");
    expect(albert).toHaveClass("is-doubtful");
    expect(albert).toHaveAttribute("title", expect.stringContaining("No es claramente esta Carta"));
    expect(amalia).toHaveClass("is-unpayable");
    expect(phildau).not.toHaveClass("is-unpayable");
    expect(mine).not.toHaveTextContent("robaste");
    expect(within(mine).queryByRole("list", { name: "Quizás tienes y puedes pagar" })).not.toBeInTheDocument();
  });

  it("shows the cards of my hand that could not be read, and what they may be", () => {
    render(<LiveBoardPanel board={{ ...read, mine: { ...read.mine, unread: [3, null], playable: board.mine.playable, deck: board.mine.deck } }} />);

    const mine = screen.getByRole("region", { name: "Tu mano en tu Turno 3" });
    const cards = within(within(mine).getByRole("list", { name: "Tu mano" })).getAllByRole("listitem");
    expect(cards.slice(3).map((card) => card.textContent)).toEqual(["3Carta sin leer", "Carta sin leer"]);
    expect(within(mine).getByRole("list", { name: "Quizás tienes y puedes pagar" })).toBeInTheDocument();
  });

  it("says how old the hand read is when live may have stopped", () => {
    render(<LiveBoardPanel board={{ ...read, mine: { ...read.mine, hand_age_seconds: 14 } }} />);

    expect(screen.getByText("Mano de hace 14 s")).toBeInTheDocument();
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
      opponent: { opponent_class_id: null, tag: null, turn_number: 1, phase: "early", play_points: 1, matches: group(0, 0), reached: 0, plays: [] },
      mine: { turn_number: 1, phase: "early", play_points: 1, extra_play_point: false, mulligan_known: true, hand: [], playable: [], deck: { total: 40, draws: 0, effect_draws: 0, in_deck: 36, unknown_in_hand: 0, over_copies: [], without_effects: [], cards: [] } , plans: [], plans_source: "cost", plans_of: 0, hand_read: false, hand_age_seconds: null, unread: [] },
    };
    render(<LiveBoardPanel board={early} />);

    expect(screen.getByText(/Todavía no llegó el campo/)).toBeInTheDocument();
    expect(screen.getByText(/Esperando la primera Carta del Rival/)).toBeInTheDocument();
    expect(screen.getByText(/No sabes de ninguna Carta en tu mano/)).toBeInTheDocument();
  });

  it("marks few matches against the class", () => {
    render(<LiveBoardPanel board={{ ...board, opponent: { ...board.opponent, matches: group(4, 2), reached: 4 } }} />);

    expect(within(screen.getByRole("region", { name: "El Rival en su Turno 2" })).getByText("Pocos datos")).toBeInTheDocument();
  });

  it("shows the art of the cards in my hand and of what the opponent tends to play", () => {
    render(<LiveBoardPanel board={board} />);

    const mine = screen.getByRole("region", { name: "Tu mano en tu Turno 3" });
    expect(within(within(mine).getByRole("list", { name: "Sabes que tienes" })).getAllByRole("listitem").map(artOf)).toEqual([
      "/api/cards/10103110/art?v=2",
      "/api/cards/10124110/art?v=2",
    ]);
    expect(artOf(screen.getByTitle(/^Abanico de Otohime:/))).toBe("/api/cards/10143210/art?v=2");
  });

  it("scores each card by the points it wins above normal, on this very turn when there are matches enough", () => {
    render(<LiveBoardPanel board={board} />);

    const mine = screen.getByRole("region", { name: "Tu mano en tu Turno 3" });
    const [bandera, cochera] = within(within(mine).getByRole("list", { name: "Quizás tienes y puedes pagar" })).getAllByRole("listitem");
    expect(bandera.querySelector(".live-score")).toHaveTextContent("+13");
    expect(bandera.querySelector(".live-score")).toHaveClass("is-above");
    expect(bandera).toHaveTextContent("ganaste 18 de 25 en T3");
    expect(bandera).toHaveAttribute("title", expect.stringContaining("Jugada en tu Turno 3 ganaste 18 de 25 (72 %) · Normalmente 55 % · +13 puntos sobre lo normal"));
    expect(cochera.querySelector(".live-score")).toHaveTextContent("−10");
    expect(cochera.querySelector(".live-score")).toHaveClass("is-below");
    const albert = within(within(mine).getByRole("list", { name: "Sabes que tienes" })).getAllByRole("listitem")[1];
    expect(albert.querySelector(".live-score")).toBeNull();
  });
});

function artOf(element: HTMLElement): string | null {
  return element.querySelector("img.card-art")?.getAttribute("src") ?? null;
}

describe("LiveBoardPanel: the opponent from the VS screen (ticket 32)", () => {
  const kennn = { name: "Kennn", points: 8279, my_points: 15911, wins: 2, losses: 1 };

  it("names the opponent with their points and how I did against them", () => {
    render(<LiveBoardPanel board={{ ...board, rival: kennn }} />);

    const rival = screen.getByRole("region", { name: "Rival de esta Partida" });
    expect(rival).toHaveTextContent("Kennn");
    expect(rival).toHaveTextContent("8279 PM");
    expect(rival).toHaveTextContent("Ya jugaste 3 veces contra Kennn: 2–1");
    expect(rival).toHaveTextContent("Tú: 15911 PM");
    expect(within(rival).getByText("Contra")).toBeInTheDocument();
  });

  it("colors my record by whether I am ahead or behind against them", () => {
    const { rerender } = render(<LiveBoardPanel board={{ ...board, rival: kennn }} />);
    expect(screen.getByText(/Ya jugaste/)).toHaveClass("is-ahead");

    rerender(<LiveBoardPanel board={{ ...board, rival: { ...kennn, wins: 1, losses: 2 } }} />);
    expect(screen.getByText(/Ya jugaste/)).toHaveClass("is-behind");

    rerender(<LiveBoardPanel board={{ ...board, rival: { ...kennn, wins: 1, losses: 1 } }} />);
    expect(screen.getByText(/Ya jugaste/)).toHaveClass("is-even");
  });

  it("says so the first time against them", () => {
    render(<LiveBoardPanel board={{ ...board, rival: { ...kennn, wins: 0, losses: 0 } }} />);

    expect(screen.getByRole("region", { name: "Rival de esta Partida" })).toHaveTextContent("Primera vez contra Kennn");
  });

  it("counts a single match in the singular", () => {
    render(<LiveBoardPanel board={{ ...board, rival: { ...kennn, wins: 0, losses: 1 } }} />);

    expect(screen.getByRole("region", { name: "Rival de esta Partida" })).toHaveTextContent("Ya jugaste 1 vez contra Kennn: 0–1");
  });

  it("leaves out points that were not read", () => {
    render(<LiveBoardPanel board={{ ...board, rival: { ...kennn, points: null, my_points: null } }} />);

    const rival = screen.getByRole("region", { name: "Rival de esta Partida" });
    expect(rival).not.toHaveTextContent("PM");
  });

  it("shows no opponent line when live did not see the VS screen", () => {
    render(<LiveBoardPanel board={board} />);

    expect(screen.queryByRole("region", { name: "Rival de esta Partida" })).toBeNull();
  });
});
