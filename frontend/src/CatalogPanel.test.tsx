import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { ApiError } from "./api";
import { CatalogPanel } from "./CatalogPanel";
import { fakeApiClient } from "./test/fakeApiClient";

describe("CatalogPanel", () => {
  it("shows how many cards the local catalog has", async () => {
    const api = fakeApiClient({
      getCatalog: async () => ({ card_count: 0, last_synced_at: null }),
    });

    render(<CatalogPanel api={api} />);

    expect(await screen.findByText("0 Cartas")).toBeInTheDocument();
    expect(screen.getByText("Nunca actualizado")).toBeInTheDocument();
  });

  it("updates the catalog from the official site on demand", async () => {
    const api = fakeApiClient({
      getCatalog: async () => ({ card_count: 0, last_synced_at: null }),
      syncCatalog: async () => ({ card_count: 241, last_synced_at: "2026-10-22T15:30:00Z" }),
    });
    render(<CatalogPanel api={api} />);
    await screen.findByText("0 Cartas");

    await userEvent.click(screen.getByRole("button", { name: "Actualizar catálogo" }));

    expect(await screen.findByText("241 Cartas")).toBeInTheDocument();
    expect(screen.queryByText("Nunca actualizado")).not.toBeInTheDocument();
  });

  it("explains why the update failed and keeps the previous count", async () => {
    const api = fakeApiClient({
      getCatalog: async () => ({ card_count: 241, last_synced_at: "2026-10-21T10:00:00Z" }),
      syncCatalog: async () => {
        throw new ApiError("latam_unavailable", "El sitio de Shadowverse LatAm no respondió. Intenta más tarde.");
      },
    });
    render(<CatalogPanel api={api} />);
    await screen.findByText("241 Cartas");

    await userEvent.click(screen.getByRole("button", { name: "Actualizar catálogo" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "El sitio de Shadowverse LatAm no respondió. Intenta más tarde.",
    );
    expect(screen.getByText("241 Cartas")).toBeInTheDocument();
  });
});
