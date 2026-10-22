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
