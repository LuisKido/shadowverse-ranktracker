import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { LiveBoard, TurnOrder } from "./api";
import { MatchScreen } from "./MatchScreen";
import { fakeApiClient } from "./test/fakeApiClient";
import { fakeMatchServer, swordcraftDeck } from "./test/fakeMatchServer";

describe("MatchScreen: starting a match", () => {
  it("preselects the last used list and starts with the chosen turn order", async () => {
    const server = fakeMatchServer({ lastUsedDeckListId: 7 });
    render(<MatchScreen api={server.api} />);

    expect(await screen.findByLabelText("Lista")).toHaveDisplayValue(/Swordcraft Imperial/);
    await userEvent.click(screen.getByLabelText("Segundo"));
    await userEvent.click(screen.getByRole("button", { name: "Empezar Partida" }));
    await userEvent.click(await screen.findByRole("button", { name: "Saltar Mulligan" }));

    expect(await screen.findByRole("heading", { name: "Turno del Rival 1" })).toBeInTheDocument();
    expect(server.current?.turn_order).toBe("second");
    expect(server.current?.deck_list.id).toBe(7);
  });

  it("remembers the list I choose, so the detector records the next match with it", async () => {
    const other = { ...swordcraftDeck, id: 4, name: "Imperial", current_list: { ...swordcraftDeck.current_list, id: 9 } };
    const chosen: number[] = [];
    const api = fakeApiClient({
      listDecks: async () => [swordcraftDeck, other],
      getMatchDefaults: async () => ({ deck_list_id: 7, mode: "ranked", format: "rotation" }),
      chooseDeckList: async (deckListId) => {
        chosen.push(deckListId);
        return { deck_list_id: deckListId, mode: "ranked", format: "rotation" };
      },
    });
    render(<MatchScreen api={api} />);

    await userEvent.selectOptions(await screen.findByLabelText("Lista"), "9");

    expect(chosen).toEqual([9]);
  });

  it("makes me choose the turn order instead of assuming one", async () => {
    const server = fakeMatchServer({ lastUsedDeckListId: 7 });
    render(<MatchScreen api={server.api} />);
    const start = await screen.findByRole("button", { name: "Empezar Partida" });

    expect(screen.getByLabelText("Primero")).not.toBeChecked();
    expect(screen.getByLabelText("Segundo")).not.toBeChecked();
    expect(start).toBeDisabled();
    await userEvent.click(screen.getByLabelText("Primero"));
    expect(start).toBeEnabled();
  });

  it("resumes the match in progress after a reload", async () => {
    const server = fakeMatchServer();
    await server.api.startMatch(7, "first");
    await server.api.recordEvent(11, 10103110);

    render(<MatchScreen api={server.api} />);

    expect(await screen.findByRole("heading", { name: "Tu Turno 1" })).toBeInTheDocument();
  });
});

async function recordingAs(turnOrder: TurnOrder = "first") {
  const server = fakeMatchServer();
  await server.api.startMatch(7, turnOrder);
  render(<MatchScreen api={server.api} />);
  await userEvent.click(await screen.findByRole("button", { name: "Saltar Mulligan" }));
  await screen.findByRole("heading", { name: /Turno/ });
  return server;
}

function searchBox() {
  return screen.getByRole("combobox", { name: "Buscar Carta" });
}

describe("MatchScreen: recording my card plays", () => {
  it("keeps the card search focused", async () => {
    await recordingAs("first");

    expect(searchBox()).toHaveFocus();
  });

  it("records the card I type with Enter and shows it in the current turn", async () => {
    const server = await recordingAs("first");

    await userEvent.keyboard("phil{Enter}");

    expect(server.current?.events.map((event) => event.card_name)).toEqual(["Phildau, Guardia Leonino"]);
    const turn = screen.getByRole("list", { name: "Tu Turno 1" });
    expect(within(turn).getByText("Phildau, Guardia Leonino")).toBeInTheDocument();
    expect(searchBox()).toHaveValue("");
    expect(searchBox()).toHaveFocus();
  });

  it("matches card names without caring about accents", async () => {
    const server = await recordingAs("first");

    await userEvent.keyboard("samurai{Enter}");

    expect(server.current?.events.map((event) => event.card_name)).toEqual(["Samurái sin Honor"]);
  });
});

function cardGrid() {
  return within(screen.getByRole("listbox", { name: "Cartas" }));
}

describe("MatchScreen: card grid on my turn", () => {
  it("shows my list grouped by cost, cheapest first, with generated cards last", async () => {
    await recordingAs("first");
    await screen.findByRole("group", { name: "Cartas generadas" });

    const groups = cardGrid().getAllByRole("group").map((group) => group.getAttribute("aria-label"));

    expect(groups).toEqual(["Coste 2", "Coste 3", "Coste 4", "Coste 5", "Coste 6", "Coste 7", "Coste 8", "Cartas generadas"]);
    expect(within(screen.getByRole("group", { name: "Coste 3" })).getByRole("option", { name: /Valse/ })).toBeInTheDocument();
    expect(within(screen.getByRole("group", { name: "Cartas generadas" })).getByRole("option", { name: /Caballero de Acero/ })).toBeInTheDocument();
  });

  it("records a card with a single click and keeps the search focused", async () => {
    const server = await recordingAs("first");

    await userEvent.click(cardGrid().getByRole("option", { name: /Phildau/ }));

    expect(server.current?.events.map((event) => event.card_name)).toEqual(["Phildau, Guardia Leonino"]);
    expect(searchBox()).toHaveFocus();
  });

  it("shows how many copies of each card I have played out of the list's copies", async () => {
    await recordingAs("first");
    const phildau = () => cardGrid().getByRole("option", { name: /Phildau/ });
    expect(phildau()).toHaveTextContent("0/2");

    await userEvent.click(phildau());

    await waitFor(() => expect(phildau()).toHaveTextContent("1/2"));
  });

  it("filters the grid as I type and makes the first match active", async () => {
    await recordingAs("first");

    await userEvent.keyboard("silencioso");

    const options = cardGrid().getAllByRole("option");
    expect(options.map((option) => option.textContent)).toEqual([
      expect.stringContaining("Valse, Francotirador Silencioso"),
      expect.stringContaining("Jinete Silencioso"),
    ]);
    expect(cardGrid().getByRole("option", { selected: true })).toHaveTextContent("Valse, Francotirador Silencioso");
  });

  it("moves through the results with the arrow keys", async () => {
    const server = await recordingAs("first");

    await userEvent.keyboard("silencioso{ArrowDown}{Enter}");
    await userEvent.keyboard("silencioso{ArrowDown}{ArrowUp}{Enter}");

    expect(server.current?.events.map((event) => event.card_name)).toEqual([
      "Jinete Silencioso",
      "Valse, Francotirador Silencioso",
    ]);
  });
});

describe("MatchScreen: turn buttons", () => {
  it("has visible buttons for the next turn and undo", async () => {
    const server = await recordingAs("first");
    await userEvent.keyboard("phil{Enter}");

    await userEvent.click(screen.getByRole("button", { name: /Deshacer/ }));
    await waitFor(() => expect(server.current?.events).toEqual([]));
    await userEvent.click(screen.getByRole("button", { name: /Siguiente turno/ }));

    expect(await screen.findByRole("heading", { name: "Turno del Rival 1" })).toBeInTheDocument();
  });
});

describe("MatchScreen: keyboard shortcuts", () => {
  it("moves to the next turn with Ctrl+Enter", async () => {
    await recordingAs("first");

    await userEvent.keyboard("{Control>}{Enter}{/Control}");

    expect(await screen.findByRole("heading", { name: "Turno del Rival 1" })).toBeInTheDocument();
    await userEvent.keyboard("{Control>}{Enter}{/Control}");
    expect(await screen.findByRole("heading", { name: "Tu Turno 2" })).toBeInTheDocument();
  });

  it("undoes the last recorded card with Ctrl+Z", async () => {
    const server = await recordingAs("first");
    await userEvent.keyboard("phil{Enter}");
    await userEvent.keyboard("amalia{Enter}");

    await userEvent.keyboard("{Control>}z{/Control}");

    await waitFor(() => expect(server.current?.events.map((event) => event.card_name)).toEqual(["Phildau, Guardia Leonino"]));
    expect(within(screen.getByRole("list", { name: "Tu Turno 1" })).queryByText("Amalia, Paladina Aceroluz")).not.toBeInTheDocument();
    expect(searchBox()).toHaveFocus();
  });

  it("keeps earlier turns visible after moving on", async () => {
    await recordingAs("first");
    await userEvent.keyboard("phil{Enter}");

    await userEvent.keyboard("{Control>}{Enter}{/Control}");

    await screen.findByRole("heading", { name: "Turno del Rival 1" });
    expect(within(screen.getByRole("list", { name: "Tu Turno 1" })).getByText("Phildau, Guardia Leonino")).toBeInTheDocument();
  });
});

describe("MatchScreen: the opponent's turn and warnings", () => {
  it("only lets me move on during the opponent's turn", async () => {
    await recordingAs("second");

    expect(screen.queryByRole("combobox", { name: "Buscar Carta" })).not.toBeInTheDocument();
    expect(screen.getByText(/pasar a tu Turno/)).toBeInTheDocument();

    await userEvent.keyboard("{Control>}{Enter}{/Control}");

    await screen.findByRole("heading", { name: "Tu Turno 1" });
    expect(searchBox()).toHaveFocus();
  });

  it("shows the warnings the backend sends back without blocking the record", async () => {
    const server = fakeMatchServer();
    await server.api.startMatch(7, "first");
    const recordEvent = server.api.recordEvent;
    server.api.recordEvent = async (matchId, cardId) => ({
      ...(await recordEvent(matchId, cardId)),
      warnings: [{ code: "card_not_in_deck_list", message: "Goblin no está en tu Lista ni es una Carta generada." }],
    });
    render(<MatchScreen api={server.api} />);
    await userEvent.click(await screen.findByRole("button", { name: "Saltar Mulligan" }));
    await screen.findByRole("heading", { name: "Tu Turno 1" });

    await userEvent.keyboard("phil{Enter}");

    expect(await screen.findByRole("status")).toHaveTextContent("Goblin no está en tu Lista ni es una Carta generada.");
    expect(server.current?.events).toHaveLength(1);
    const recorded = within(screen.getByRole("list", { name: "Tu Turno 1" }));
    expect(recorded.getByTitle("Goblin no está en tu Lista ni es una Carta generada.")).toHaveTextContent("⚠");
  });
});

describe("MatchScreen: closing the match", () => {
  it("saves the opponent class as soon as I pick it", async () => {
    const server = await recordingAs("first");

    await userEvent.click(screen.getByRole("radio", { name: "Dragoncraft" }));

    await waitFor(() => expect(server.current?.opponent_class_id).toBe(4));
  });

  it("needs a result and the opponent class before closing", async () => {
    await recordingAs("first");
    const closeButton = screen.getByRole("button", { name: "Cerrar Partida" });

    expect(closeButton).toBeDisabled();
    await userEvent.click(screen.getByLabelText("Victoria"));
    expect(closeButton).toBeDisabled();
    await userEvent.click(screen.getByRole("radio", { name: "Dragoncraft" }));
    expect(closeButton).toBeEnabled();
  });

  it("closes with result, concession, record status and note, then offers a new match", async () => {
    const server = await recordingAs("first");
    await userEvent.click(screen.getByRole("radio", { name: "Dragoncraft" }));
    await userEvent.click(screen.getByLabelText("Derrota"));
    await userEvent.click(screen.getByLabelText("Rendición"));
    await userEvent.selectOptions(screen.getByLabelText("Estado de registro"), "Incompleto");
    await userEvent.type(screen.getByLabelText("Nota"), "Me faltó registrar el T3");

    await userEvent.click(screen.getByRole("button", { name: "Cerrar Partida" }));

    expect(await screen.findByRole("heading", { name: "Nueva Partida" })).toBeInTheDocument();
    expect(server.closings).toEqual([
      { result: "loss", concession: true, record_status: "incomplete", note: "Me faltó registrar el T3", opponent_class_id: 4 },
    ]);
  });
});

describe("MatchScreen: what has been recorded", () => {
  it("lists every turn so far, including the opponent's empty ones, newest first", async () => {
    await recordingAs("first");
    await userEvent.keyboard("phil{Enter}");
    await userEvent.keyboard("{Control>}{Enter}{/Control}");
    await screen.findByRole("heading", { name: "Turno del Rival 1" });
    await userEvent.keyboard("{Control>}{Enter}{/Control}");
    await screen.findByRole("heading", { name: "Tu Turno 2" });

    const log = within(screen.getByRole("region", { name: "Lo registrado" }));
    const turns = log.getAllByRole("list").map((list) => list.getAttribute("aria-label"));

    expect(turns).toEqual(["Tu Turno 2", "Turno del Rival 1", "Tu Turno 1"]);
  });
});

describe("MatchScreen: cards outside my list", () => {
  it("shows other cards only while searching, so a card outside my list can still be recorded", async () => {
    const server = await recordingAs("first");
    expect(screen.queryByRole("group", { name: "Otras Cartas" })).not.toBeInTheDocument();

    await userEvent.keyboard("otohime");

    const others = within(await screen.findByRole("group", { name: "Otras Cartas" }));
    expect(others.getByRole("option", { name: /Abanico de Otohime/ })).toBeInTheDocument();
    await userEvent.keyboard("{Enter}");
    await waitFor(() => expect(server.current?.events.map((event) => event.card_name)).toEqual(["Abanico de Otohime"]));
  });

  it("reaches generated cards of any class through the search", async () => {
    await recordingAs("first");

    await userEvent.keyboard("cria de dragon");

    expect(within(await screen.findByRole("group", { name: "Otras Cartas" })).getByRole("option", { name: /Cría de Dragón de Fuego/ })).toBeInTheDocument();
  });
});

describe("MatchScreen: a match the detector is recording", () => {
  const PHILDAU = 10103110;
  const POLL_MS = 20;

  it("shows the match the detector starts, marked as detected, without reloading", async () => {
    const server = fakeMatchServer({ lastUsedDeckListId: 7 });
    render(<MatchScreen api={server.api} pollMs={POLL_MS} />);
    await screen.findByRole("button", { name: "Empezar Partida" });

    await server.detectorStarts("first");
    await server.api.recordEvent(11, PHILDAU);

    expect(await screen.findByRole("heading", { name: "Tu Turno 1" })).toBeInTheDocument();
    expect(screen.getByText("Detectada")).toBeInTheDocument();
  });

  it("follows the turns the detector advances", async () => {
    const server = fakeMatchServer();
    await server.detectorStarts("first");
    await server.api.recordEvent(11, PHILDAU);
    render(<MatchScreen api={server.api} pollMs={POLL_MS} />);
    await screen.findByRole("heading", { name: "Tu Turno 1" });

    await server.api.nextTurn(11);

    expect(await screen.findByRole("heading", { name: "Turno del Rival 1" })).toBeInTheDocument();
  });

  it("goes back to the start screen when the detector closes the match", async () => {
    const server = fakeMatchServer({ lastUsedDeckListId: 7 });
    await server.detectorStarts("first");
    await server.api.recordEvent(11, PHILDAU);
    render(<MatchScreen api={server.api} pollMs={POLL_MS} />);
    await screen.findByRole("heading", { name: "Tu Turno 1" });

    await server.api.closeMatch(11, { result: "win", concession: false, record_status: "complete" });

    expect(await screen.findByRole("button", { name: "Empezar Partida" })).toBeInTheDocument();
  });

  it("shows the live board of the detected match", async () => {
    const server = fakeMatchServer({ lastUsedDeckListId: 7 });
    await server.detectorStarts("first");
    render(<MatchScreen api={server.api} pollMs={POLL_MS} />);
    await screen.findByRole("heading", { name: "Tu Turno 1" });

    server.liveBoard({
      match_id: 11,
      rival: null,
      field: { opponent_leader: 20, my_leader: 20, opponent: [], me: [], age_seconds: 0 },
      opponent: { opponent_class_id: null, tag: null, turn_number: 1, phase: "early", play_points: 1, matches: { n: 0, wins: 0, winrate: null, ci_low: null, ci_high: null, small_sample: true }, reached: 0, plays: [] },
      mine: { turn_number: 1, phase: "early", play_points: 1, extra_play_point: false, mulligan_known: false, hand: [], playable: [], deck: { total: 40, draws: 0, effect_draws: 0, in_deck: 36, unknown_in_hand: 0, over_copies: [], without_effects: [], cards: [] } , plans: [], plans_source: "cost", plans_of: 0, hand_read: false, hand_age_seconds: null, unread: [] },
    });

    const leaders = await screen.findByRole("region", { name: "Líderes" });
    expect(within(leaders).getByLabelText("Líder del Rival: 20")).toBeInTheDocument();
  });

  it("keeps the match on screen when the live board cannot be shown", async () => {
    vi.spyOn(console, "error").mockImplementation(() => {}); // React logs the caught error
    const server = fakeMatchServer({ lastUsedDeckListId: 7 });
    await server.detectorStarts("first");
    render(<MatchScreen api={server.api} pollMs={POLL_MS} />);
    await screen.findByRole("heading", { name: "Tu Turno 1" });

    // A board missing what the screen expects, as from a backend older than the front.
    server.liveBoard({ match_id: 11, field: null } as unknown as LiveBoard);

    expect(await screen.findByText(/No pude mostrar el tablero/)).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Tu Turno 1" })).toBeInTheDocument();
    expect(screen.getByText("Lo registrado")).toBeInTheDocument();
    vi.restoreAllMocks();
  });

  it("puts my deck in the side column, above what was recorded", async () => {
    const server = fakeMatchServer({ lastUsedDeckListId: 7 });
    await server.detectorStarts("first");
    render(<MatchScreen api={server.api} pollMs={POLL_MS} />);
    await screen.findByRole("heading", { name: "Tu Turno 1" });

    server.liveBoard({
      match_id: 11,
      rival: null,
      field: null,
      opponent: { opponent_class_id: null, tag: null, turn_number: 1, phase: "early", play_points: 1, matches: { n: 0, wins: 0, winrate: null, ci_low: null, ci_high: null, small_sample: true }, reached: 0, plays: [] },
      mine: { turn_number: 1, phase: "early", play_points: 1, extra_play_point: false, mulligan_known: true, hand: [], playable: [], deck: { total: 40, draws: 0, effect_draws: 0, in_deck: 36, unknown_in_hand: 0, over_copies: [], without_effects: [], cards: [{ base_card_id: 10022110, name: "Cochera Real", cost: 1, copies_left: 2, draw_chance: 2 / 36, hand_chance: 0 }] } , plans: [], plans_source: "cost", plans_of: 0, hand_read: false, hand_age_seconds: null, unread: [] },
    });

    const deck = await screen.findByRole("region", { name: "Tu Mazo" });
    const side = screen.getByRole("complementary");
    expect(side).toContainElement(deck);
    expect(deck.compareDocumentPosition(within(side).getByText("Lo registrado")) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it("does not mark a match recorded by hand as detected", async () => {
    await recordingAs("first");

    expect(screen.queryByText("Detectada")).not.toBeInTheDocument();
  });
});

describe("MatchScreen: the mulligan the detector sees", () => {
  const POLL_MS = 20;

  it("says no match has been detected yet while waiting for one", async () => {
    const server = fakeMatchServer({ lastUsedDeckListId: 7 });
    render(<MatchScreen api={server.api} pollMs={POLL_MS} />);

    const waiting = await screen.findByRole("status", { name: "Esperando Partida" });
    expect(waiting).toHaveTextContent("Todavía no hay una Partida detectada");

    await server.detectorStarts("first");

    await waitFor(() => expect(screen.queryByRole("status", { name: "Esperando Partida" })).not.toBeInTheDocument());
  });

  it("shows the cards dealt with their statistics while choosing, until the match starts", async () => {
    const server = fakeMatchServer({ lastUsedDeckListId: 7 });
    render(<MatchScreen api={server.api} pollMs={POLL_MS} />);
    await screen.findByRole("button", { name: "Empezar Partida" });

    server.detectorDeals(["Phildau, Guardia Leonino", "Amalia, Paladina Aceroluz", "Cochera Real", "Zirconia, Guardia Coronacero"]);

    const table = await screen.findByRole("table", { name: "Cartas repartidas" });
    expect(within(table).getAllByRole("row")).toHaveLength(5);
    // The detector starts the match: no form to start it by hand meanwhile.
    expect(screen.queryByRole("button", { name: "Empezar Partida" })).not.toBeInTheDocument();

    await server.detectorStarts("first");

    await waitFor(() => expect(screen.queryByRole("table", { name: "Cartas repartidas" })).not.toBeInTheDocument());
  });
});
