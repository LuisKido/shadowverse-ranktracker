import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { MatchScreen } from "./MatchScreen";
import { fakeMatchServer } from "./test/fakeMatchServer";

const PHILDAU = 10103110;
const AMALIA = 10123140;
const COCHERA = 10022110;
const VALSE = 10123120;
const LANCERA = 10122130;

async function atMulliganStep() {
  const server = fakeMatchServer();
  await server.api.startMatch(7, "first");
  render(<MatchScreen api={server.api} />);
  await screen.findByRole("heading", { name: "Mulligan" });
  return server;
}

function pick(name: RegExp) {
  return userEvent.click(within(screen.getByRole("listbox", { name: "Cartas" })).getByRole("option", { name }));
}

function hand() {
  return within(screen.getByRole("list", { name: "Mano inicial" }));
}

describe("Mulligan step", () => {
  it("opens before turn 1 and can be skipped", async () => {
    const server = await atMulliganStep();

    await userEvent.click(screen.getByRole("button", { name: "Saltar Mulligan" }));

    expect(await screen.findByRole("heading", { name: "Tu Turno 1" })).toBeInTheDocument();
    expect(server.mulligans).toEqual([]);
  });

  it("records the opening hand, the returned cards and their replacements", async () => {
    const server = await atMulliganStep();
    await pick(/Phildau/);
    await pick(/Amalia/);
    await pick(/Cochera Real/);
    await pick(/Valse/);
    await userEvent.click(hand().getByRole("button", { name: "Devolver Amalia, Paladina Aceroluz" }));
    const save = screen.getByRole("button", { name: "Guardar Mulligan" });
    expect(save).toBeDisabled();

    await pick(/Lancera/);
    expect(within(screen.getByRole("list", { name: "Reemplazos" })).getByText("Lancera Luminosa")).toBeInTheDocument();
    await userEvent.click(save);

    expect(await screen.findByRole("heading", { name: "Tu Turno 1" })).toBeInTheDocument();
    expect(server.mulligans).toEqual([
      {
        opening_hand: [
          { card_id: PHILDAU, kept: true },
          { card_id: AMALIA, kept: false },
          { card_id: COCHERA, kept: true },
          { card_id: VALSE, kept: true },
        ],
        replacements: [LANCERA],
      },
    ]);
  });

  it("can pick opening hand cards from the keyboard", async () => {
    await atMulliganStep();

    await userEvent.keyboard("phil{Enter}");

    expect(hand().getByText("Phildau, Guardia Leonino")).toBeInTheDocument();
  });

  it("lets me take a card back out of the hand", async () => {
    await atMulliganStep();
    await pick(/Phildau/);
    await pick(/Amalia/);

    await userEvent.click(hand().getByRole("button", { name: "Quitar Phildau, Guardia Leonino" }));

    expect(hand().queryByText("Phildau, Guardia Leonino")).not.toBeInTheDocument();
    expect(hand().getByText("Amalia, Paladina Aceroluz")).toBeInTheDocument();
  });

  it("can be reopened from the match to edit it", async () => {
    const server = await atMulliganStep();
    await userEvent.click(screen.getByRole("button", { name: "Saltar Mulligan" }));
    await screen.findByRole("heading", { name: "Tu Turno 1" });

    await userEvent.click(screen.getByRole("button", { name: /Mulligan/ }));
    await screen.findByRole("heading", { name: "Mulligan" });
    for (const name of [/Phildau/, /Amalia/, /Cochera Real/, /Valse/]) await pick(name);
    await userEvent.click(screen.getByRole("button", { name: "Guardar Mulligan" }));

    await screen.findByRole("heading", { name: "Tu Turno 1" });
    await waitFor(() => expect(server.mulligans).toHaveLength(1));
    expect(server.current?.mulligan?.opening_hand.map((card) => card.card_id)).toEqual([PHILDAU, AMALIA, COCHERA, VALSE]);
  });
});
