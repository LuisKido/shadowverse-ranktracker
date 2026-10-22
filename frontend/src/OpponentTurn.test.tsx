import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { MatchScreen } from "./MatchScreen";
import { fakeMatchServer } from "./test/fakeMatchServer";

async function inOpponentsTurn(options: { opponentClassId?: number; tagSuggestions?: string[] } = {}) {
  const server = fakeMatchServer({ opponentTagSuggestions: options.tagSuggestions });
  await server.api.startMatch(7, "second");
  if (options.opponentClassId) await server.api.updateMatch(11, { opponent_class_id: options.opponentClassId });
  render(<MatchScreen api={server.api} />);
  await userEvent.click(await screen.findByRole("button", { name: "Saltar Mulligan" }));
  await screen.findByRole("heading", { name: "Turno del Rival 1" });
  return server;
}

function cardGrid() {
  return within(screen.getByRole("listbox", { name: "Cartas" }));
}

describe("The opponent's turn", () => {
  it("asks for the opponent's class before offering their cards", async () => {
    const server = await inOpponentsTurn();
    expect(screen.queryByRole("listbox", { name: "Cartas" })).not.toBeInTheDocument();

    await userEvent.click(within(screen.getByRole("group", { name: "¿Qué Clase es el Rival?" })).getByRole("button", { name: "Dragoncraft" }));

    await waitFor(() => expect(server.current?.opponent_class_id).toBe(4));
    expect(await screen.findByRole("option", { name: /Abanico de Otohime/ })).toBeInTheDocument();
  });

  it("offers the opponent's class, neutral and generated cards, not mine", async () => {
    await inOpponentsTurn({ opponentClassId: 4 });

    await screen.findByRole("option", { name: /Abanico de Otohime/ });
    expect(cardGrid().getByRole("option", { name: /Peleador Indomable/ })).toBeInTheDocument();
    await waitFor(() =>
      expect(within(screen.getByRole("group", { name: "Cartas generadas" })).getByRole("option", { name: /Cría de Dragón de Fuego/ })).toBeInTheDocument(),
    );
    expect(cardGrid().queryByRole("option", { name: /Cochera Real/ })).not.toBeInTheDocument();
  });

  it("records the opponent's card in their turn", async () => {
    const server = await inOpponentsTurn({ opponentClassId: 4 });

    await userEvent.click(await screen.findByRole("option", { name: /Abanico de Otohime/ }));

    await waitFor(() => expect(server.current?.events.map((event) => [event.player, event.card_name])).toEqual([["opponent", "Abanico de Otohime"]]));
    expect(within(screen.getByRole("list", { name: "Turno del Rival 1" })).getByText("Abanico de Otohime")).toBeInTheDocument();
    expect(screen.getByRole("combobox", { name: "Buscar Carta" })).toHaveFocus();
  });
});

describe("The opponent's cards outside their class", () => {
  it("can still be recorded through the search", async () => {
    const server = await inOpponentsTurn({ opponentClassId: 4 });
    await screen.findByRole("option", { name: /Abanico de Otohime/ });

    await userEvent.keyboard("cochera");

    expect(within(await screen.findByRole("group", { name: "Otras Cartas" })).getByRole("option", { name: /Cochera Real/ })).toBeInTheDocument();
    await userEvent.keyboard("{Enter}");
    await waitFor(() => expect(server.current?.events.map((event) => event.card_name)).toEqual(["Cochera Real"]));
  });
});

describe("Opponent tags", () => {
  it("Ctrl+Z while typing a tag edits the text, not the recorded events", async () => {
    const server = await inOpponentsTurn({ opponentClassId: 4 });
    await userEvent.click(await screen.findByRole("option", { name: /Abanico de Otohime/ }));
    await waitFor(() => expect(server.current?.events).toHaveLength(1));

    await userEvent.click(screen.getByRole("combobox", { name: "Etiquetas del Rival" }));
    await userEvent.keyboard("Aggro{Control>}z{/Control}");

    expect(server.current?.events).toHaveLength(1);
  });

  it("adds a tag with Enter and removes it", async () => {
    const server = await inOpponentsTurn({ opponentClassId: 4 });
    const input = screen.getByRole("combobox", { name: "Etiquetas del Rival" });

    await userEvent.type(input, "Dragon rampa{Enter}");

    const tags = within(screen.getByRole("list", { name: "Etiquetas del Rival" }));
    expect(await tags.findByText("Dragon rampa")).toBeInTheDocument();
    expect(server.current?.opponent_tags).toEqual(["Dragon rampa"]);
    expect(input).toHaveValue("");

    await userEvent.click(tags.getByRole("button", { name: "Quitar etiqueta Dragon rampa" }));

    await waitFor(() => expect(server.current?.opponent_tags).toEqual([]));
  });

  it("suggests the tags used before", async () => {
    await inOpponentsTurn({ opponentClassId: 4, tagSuggestions: ["Aggro", "Dragon rampa"] });

    const suggestions = await screen.findAllByTestId("opponent-tag-suggestion");

    expect(suggestions.map((option) => option.getAttribute("value"))).toEqual(["Aggro", "Dragon rampa"]);
  });
});
