import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import type { TurnOrder } from "./api";
import { MatchScreen } from "./MatchScreen";
import { fakeMatchServer } from "./test/fakeMatchServer";

async function recordingAs(turnOrder: TurnOrder, opponentClassId?: number) {
  const server = fakeMatchServer();
  await server.api.startMatch(7, turnOrder);
  if (opponentClassId) await server.api.updateMatch(11, { opponent_class_id: opponentClassId });
  render(<MatchScreen api={server.api} />);
  await userEvent.click(await screen.findByRole("button", { name: "Saltar Mulligan" }));
  await screen.findByRole("heading", { name: /Turno/ });
  return server;
}

const kinds = (server: ReturnType<typeof fakeMatchServer>) =>
  server.current?.events.map((event) => [event.player, event.kind, event.card_name]);

function eventType(name: string) {
  return within(screen.getByRole("radiogroup", { name: "Tipo de evento" })).getByRole("radio", { name: new RegExp(name) });
}

describe("Evolve and super evolve", () => {
  it("records an evolution with Alt+1 and then goes back to card plays", async () => {
    const server = await recordingAs("first");

    await userEvent.keyboard("{Alt>}1{/Alt}");
    expect(eventType("^Evolución")).toBeChecked();
    await userEvent.click(screen.getByRole("option", { name: /Phildau/ }));

    await waitFor(() => expect(kinds(server)).toEqual([["me", "evolve", "Phildau, Guardia Leonino"]]));
    expect(eventType("Carta jugada")).toBeChecked();
  });

  it("records a super evolution with Alt+2 from the keyboard", async () => {
    const server = await recordingAs("first");

    await userEvent.keyboard("{Alt>}2{/Alt}phil{Enter}");

    await waitFor(() => expect(kinds(server)).toEqual([["me", "super_evolve", "Phildau, Guardia Leonino"]]));
  });

  it("goes back to card plays with Escape", async () => {
    await recordingAs("first");
    await userEvent.keyboard("{Alt>}1{/Alt}");

    await userEvent.keyboard("{Escape}");

    expect(eventType("Carta jugada")).toBeChecked();
  });

  it("lets me pick the event type with the mouse too", async () => {
    const server = await recordingAs("first");

    await userEvent.click(eventType("Superevolución"));
    await userEvent.click(screen.getByRole("option", { name: /Phildau/ }));

    await waitFor(() => expect(kinds(server)).toEqual([["me", "super_evolve", "Phildau, Guardia Leonino"]]));
  });

  it("records the opponent's evolutions as well", async () => {
    const server = await recordingAs("second", 4);

    await userEvent.keyboard("{Alt>}1{/Alt}");
    await userEvent.click(await screen.findByRole("option", { name: /Abanico de Otohime/ }));

    await waitFor(() => expect(kinds(server)).toEqual([["opponent", "evolve", "Abanico de Otohime"]]));
  });

  it("tells evolutions apart from card plays in what has been recorded", async () => {
    await recordingAs("first");
    await userEvent.click(screen.getByRole("option", { name: /Phildau/ }));
    await userEvent.keyboard("{Alt>}1{/Alt}");
    await userEvent.click(screen.getByRole("option", { name: /Phildau/ }));
    await userEvent.keyboard("{Alt>}2{/Alt}");
    await userEvent.click(screen.getByRole("option", { name: /Phildau/ }));

    const turn = within(screen.getByRole("list", { name: "Tu Turno 1" }));
    await waitFor(() => expect(turn.getAllByRole("listitem")).toHaveLength(3));
    expect(turn.getAllByRole("listitem").map((item) => item.textContent)).toEqual([
      "Phildau, Guardia Leonino",
      "Evolución · Phildau, Guardia Leonino",
      "Superevolución · Phildau, Guardia Leonino",
    ]);
  });
});
