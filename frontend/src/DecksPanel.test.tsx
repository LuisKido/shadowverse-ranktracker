import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { ApiError, type Deck, type DeckListPreview } from "./api";
import { DecksPanel } from "./DecksPanel";
import { fakeApiClient } from "./test/fakeApiClient";
import { swordcraftPreview } from "./test/fixtures";

const LINK = "https://latam.shadowverse-wb.com/es-419/deck/detail/?hash=2.2.abc&lang=es";

function deckFrom(preview: DeckListPreview, name: string): Deck {
  return {
    id: 1,
    name,
    class_id: preview.class_id,
    current_list: { id: 1, deck_hash: preview.deck_hash, battle_format: 2, created_at: "2026-10-22T15:30:00Z", cards: preview.cards },
    match_count: 0,
  };
}

describe("DecksPanel", () => {
  it("shows the decoded deck list before saving it", async () => {
    const api = fakeApiClient({ previewDeckImport: async () => swordcraftPreview });
    render(<DecksPanel api={api} />);

    await userEvent.type(screen.getByLabelText("Link del mazo"), LINK);
    await userEvent.click(screen.getByRole("button", { name: "Ver Lista" }));

    const preview = await screen.findByRole("region", { name: "Lista a importar" });
    expect(within(preview).getByText("Swordcraft · 40 Cartas")).toBeInTheDocument();
    expect(within(preview).getByRole("row", { name: /Phildau, Guardia Leonino/ })).toHaveTextContent("×2");
  });

  it("saves the list as a new named deck", async () => {
    let decks: Deck[] = [];
    const api = fakeApiClient({
      listDecks: async () => decks,
      previewDeckImport: async () => swordcraftPreview,
      createDeck: async (name) => {
        const deck = deckFrom(swordcraftPreview, name);
        decks = [deck];
        return deck;
      },
    });
    render(<DecksPanel api={api} />);
    await userEvent.type(screen.getByLabelText("Link del mazo"), LINK);
    await userEvent.click(screen.getByRole("button", { name: "Ver Lista" }));

    await userEvent.type(await screen.findByLabelText("Nombre del Mazo"), "Swordcraft Imperial");
    await userEvent.click(screen.getByRole("button", { name: "Guardar Mazo" }));

    const saved = await screen.findByRole("list", { name: "Mis Mazos" });
    expect(within(saved).getByText("Swordcraft Imperial")).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "Lista a importar" })).not.toBeInTheDocument();
  });

  it("explains when the link is not a valid deck", async () => {
    const api = fakeApiClient({
      previewDeckImport: async () => {
        throw new ApiError("invalid_deck_link", "El link no corresponde a un mazo válido de 40 Cartas.");
      },
    });
    render(<DecksPanel api={api} />);

    await userEvent.type(screen.getByLabelText("Link del mazo"), "cualquier cosa");
    await userEvent.click(screen.getByRole("button", { name: "Ver Lista" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("El link no corresponde a un mazo válido de 40 Cartas.");
  });
});

describe("Deleting a deck", () => {
  function withDecks(initial: Deck[], deleteDeck?: (deckId: number) => Promise<void>) {
    let decks = initial;
    const deleted: number[] = [];
    const api = fakeApiClient({
      listDecks: async () => decks,
      deleteDeck:
        deleteDeck ??
        (async (deckId) => {
          deleted.push(deckId);
          decks = decks.filter((deck) => deck.id !== deckId);
        }),
    });
    return { api, deleted };
  }

  const played = { ...deckFrom(swordcraftPreview, "Prueba Sword"), match_count: 2 };

  it("asks first, saying how many matches go with it, then deletes it", async () => {
    const { api, deleted } = withDecks([played]);
    let changed = 0;
    render(<DecksPanel api={api} onDecksChanged={() => changed++} />);

    await userEvent.click(await screen.findByRole("button", { name: "Borrar Prueba Sword" }));
    expect(screen.getByRole("alert")).toHaveTextContent("¿Borrar Prueba Sword y sus 2 Partidas? No se puede deshacer.");
    await userEvent.click(screen.getByRole("button", { name: "Sí, borrar" }));

    expect(deleted).toEqual([1]);
    expect(within(screen.getByRole("list", { name: "Mis Mazos" })).queryByText("Prueba Sword")).not.toBeInTheDocument();
    expect(changed).toBe(1);
  });

  it("keeps the deck when the deletion is cancelled", async () => {
    const { api, deleted } = withDecks([played]);
    render(<DecksPanel api={api} />);

    await userEvent.click(await screen.findByRole("button", { name: "Borrar Prueba Sword" }));
    await userEvent.click(screen.getByRole("button", { name: "Cancelar" }));

    expect(deleted).toEqual([]);
    expect(within(screen.getByRole("list", { name: "Mis Mazos" })).getByText("Prueba Sword")).toBeInTheDocument();
  });

  it("explains why a deck in use cannot be deleted", async () => {
    const { api } = withDecks([played], async () => {
      throw new ApiError("deck_in_use", "Hay una Partida en curso con este Mazo: ciérrala antes de borrarlo.");
    });
    render(<DecksPanel api={api} />);

    await userEvent.click(await screen.findByRole("button", { name: "Borrar Prueba Sword" }));
    await userEvent.click(screen.getByRole("button", { name: "Sí, borrar" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Hay una Partida en curso con este Mazo");
  });
});
