import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { App } from "./App";
import { fakeApiClient } from "./test/fakeApiClient";

describe("App", () => {
  it("shows that the backend is connected when it answers the health check", async () => {
    render(<App api={fakeApiClient()} />);

    expect(await screen.findByText("Backend conectado")).toBeInTheDocument();
  });

  it("shows an error when the backend cannot be reached", async () => {
    const api = fakeApiClient({
      getHealth: async () => {
        throw new Error("Failed to fetch");
      },
    });

    render(<App api={api} />);

    expect(await screen.findByText("No se pudo conectar con el backend")).toBeInTheDocument();
  });

  it("opens on the match screen and switches between screens", async () => {
    render(<App api={fakeApiClient()} />);

    expect(await screen.findByText("Primero importa un Mazo en la pestaña Mazos.")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Mazos" }));
    expect(screen.getByRole("heading", { name: "Mazos" })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Catálogo" }));
    expect(screen.getByRole("heading", { name: "Catálogo" })).toBeInTheDocument();
  });
});
