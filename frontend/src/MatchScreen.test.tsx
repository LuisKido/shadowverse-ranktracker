import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import type { TurnOrder } from "./api";
import { MatchScreen } from "./MatchScreen";
import { fakeMatchServer } from "./test/fakeMatchServer";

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
