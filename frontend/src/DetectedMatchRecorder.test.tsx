import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { TurnLog } from "./MatchRecorder";
import { MatchScreen } from "./MatchScreen";
import { fakeMatchServer } from "./test/fakeMatchServer";

const PHILDAU = 10103110;

/** A detected match where I went first and the detector has reached my turn 2. */
async function detectedAtMyTurn2() {
  const server = fakeMatchServer();
  await server.detectorStarts("first");
  await server.api.nextTurn(11);
  await server.api.nextTurn(11);
  render(<MatchScreen api={server.api} />);
  await screen.findByRole("heading", { name: "Tu Turno 2" });
  await userEvent.click(screen.getByRole("button", { name: "Corregir" }));
  return server;
}

function events(server: ReturnType<typeof fakeMatchServer>) {
  return server.current?.events.map((event) => [event.player, event.turn_number, event.card_id, event.kind]);
}

describe("TurnLog", () => {
  it("shows who attacked whom and which followers were destroyed, and by whom", async () => {
    const server = fakeMatchServer();
    await server.detectorStarts("first");
    await server.api.recordEvent(server.current!.id, PHILDAU);
    const [base] = server.current!.events;
    const match = {
      ...server.current!,
      events: [
        { ...base, id: 1, kind: "attack" as const, card_name: "Lishenna", other_card_id: 2, other_card_name: "Devota del Lazo", at_leader: false },
        { ...base, id: 2, kind: "attack" as const, card_name: "Odin", other_card_id: null, other_card_name: null, at_leader: true },
        { ...base, id: 3, kind: "opponent_destroyed" as const, card_name: "Devota del Lazo", other_card_id: 1, other_card_name: "Lishenna", at_leader: false },
        { ...base, id: 4, kind: "destroyed" as const, card_name: "Lancero", other_card_id: null, other_card_name: null, at_leader: false },
      ],
    };

    render(<TurnLog match={match} warnings={new Map()} />);

    const chips = within(screen.getByRole("list", { name: "Tu Turno 1" })).getAllByRole("listitem");
    expect(chips.map((chip) => chip.textContent)).toEqual([
      "Ataque · Lishenna → Devota del Lazo",
      "Ataque · Odin → líder",
      "Destruido del Rival · Devota del Lazo (por Lishenna)",
      "Destruido · Lancero",
    ]);
    expect(chips[0]).toHaveClass("is-attack");
  });

  it("shows my hand at the start of each of my turns, as live read it", async () => {
    const server = fakeMatchServer();
    await server.detectorStarts("first");
    const match = {
      ...server.current!,
      hands: [
        {
          turn_number: 1,
          count: 4,
          cards: [
            { card_id: PHILDAU, card_name: "Phildau, Guardia Leonino", cost: 2, doubtful: false },
            { card_id: 10123130, card_name: "Zirconia, Guardia Coronacero", cost: 4, doubtful: true },
            { card_id: null, card_name: null, cost: 3, doubtful: false },
          ],
        },
      ],
    };

    render(<TurnLog match={match} warnings={new Map()} />);

    const hand = screen.getByRole("list", { name: "Tu mano en Tu Turno 1" });
    expect(within(hand).getAllByRole("listitem").map((card) => card.textContent)).toEqual([
      "2Phildau, Guardia Leonino",
      "4Zirconia, Guardia Coronacero?",
      "3Carta sin leer",
      "Carta sin ver",
    ]);
    expect(within(hand).getAllByRole("listitem")[1]).toHaveClass("is-doubtful");
  });

  it("flags a play that costs more than the player's play points, with why", async () => {
    const server = fakeMatchServer();
    await server.detectorStarts("first");
    await server.api.recordEvent(server.current!.id, PHILDAU);
    const doubt = "Phildau, Guardia Leonino cuesta 2 y en tu Turno 1 tienes como mucho 1 PP: pudo ser una Fusión.";
    const match = { ...server.current!, events: server.current!.events.map((event) => ({ ...event, doubt })) };

    render(<TurnLog match={match} warnings={new Map()} />);

    const chip = within(screen.getByRole("list", { name: "Tu Turno 1" })).getByRole("listitem");
    expect(chip).toHaveClass("is-doubtful");
    expect(within(chip).getByTitle(doubt)).toBeInTheDocument();
  });

  it("shows a Fusion as a Fusion, not as a play, and a play still waiting for the field", async () => {
    const server = fakeMatchServer();
    await server.detectorStarts("first");
    await server.api.recordEvent(server.current!.id, PHILDAU);
    await server.api.recordEvent(server.current!.id, PHILDAU);
    const [fused, waiting] = server.current!.events;
    const match = {
      ...server.current!,
      events: [
        { ...fused, fusion: "fusion" as const, doubt: "no entró al campo" },
        { ...waiting, fusion: "pending" as const, doubt: "espero el campo" },
      ],
    };

    render(<TurnLog match={match} warnings={new Map()} />);

    const [fusionChip, pendingChip] = within(screen.getByRole("list", { name: "Tu Turno 1" })).getAllByRole("listitem");
    expect(fusionChip).toHaveTextContent("Fusión");
    expect(fusionChip).toHaveClass("is-fusion");
    expect(pendingChip).toHaveTextContent("…");
    expect(within(pendingChip).getByTitle("espero el campo")).toBeInTheDocument();
  });

  it("shows under a play what its effects did, as deduced", async () => {
    const server = fakeMatchServer();
    await server.detectorStarts("first");
    await server.api.recordEvent(server.current!.id, PHILDAU);
    const match = {
      ...server.current!,
      events: server.current!.events.map((event) => ({ ...event, effects: ["robaste 1", "a tu mano: Caballero"] })),
    };

    render(<TurnLog match={match} warnings={new Map()} />);

    const chip = within(screen.getByRole("list", { name: "Tu Turno 1" })).getByRole("listitem");
    expect(chip).toHaveTextContent("→ robaste 1 · a tu mano: Caballero");
    expect(within(chip).getByTitle("Deducido de lo que hace la Carta (card_effects.json)")).toBeInTheDocument();
  });

  it("shows each recorded card's art next to its name", async () => {
    const server = fakeMatchServer();
    await server.detectorStarts("first");
    await server.api.recordEvent(server.current!.id, PHILDAU);

    render(<TurnLog match={server.current!} warnings={new Map()} />);

    const chip = within(screen.getByRole("list", { name: "Tu Turno 1" })).getByRole("listitem");
    expect(chip.querySelector("img.card-art")?.getAttribute("src")).toBe(`/api/cards/${PHILDAU}/art?v=2`);
  });
});

describe("Detected match: the detector drives, I correct", () => {
  it("has no manual turn controls, since the detector advances the turns", async () => {
    await detectedAtMyTurn2();

    expect(screen.queryByRole("button", { name: /Siguiente turno/ })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Deshacer/ })).not.toBeInTheDocument();
    expect(screen.queryByRole("radiogroup", { name: "Tipo de evento" })).not.toBeInTheDocument();
    expect(screen.getByText(/El detector avanza los Turnos/)).toBeInTheDocument();
  });

  it("folds the correction tools under Corregir, so the live board leads", async () => {
    const server = fakeMatchServer();
    await server.detectorStarts("first");
    render(<MatchScreen api={server.api} />);
    await screen.findByRole("heading", { name: "Tu Turno 1" });

    expect(screen.queryByRole("region", { name: "Faltó una Carta" })).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Corregir" }));
    expect(screen.getByRole("region", { name: "Faltó una Carta" })).toBeInTheDocument();
  });

  it("does not open the mulligan step by itself", async () => {
    const server = fakeMatchServer();
    await server.detectorStarts("second");
    render(<MatchScreen api={server.api} />);

    expect(await screen.findByRole("heading", { name: "Turno del Rival 1" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Registrar Mulligan" })).toBeInTheDocument();
  });

  it("records a card the detector missed in the current turn by default", async () => {
    const server = await detectedAtMyTurn2();
    const missed = screen.getByRole("region", { name: "Faltó una Carta" });

    await userEvent.type(within(missed).getByRole("combobox", { name: "Buscar Carta" }), "Phildau{Enter}");

    expect(events(server)).toEqual([["me", 2, PHILDAU, "card_play"]]);
    expect(await within(screen.getByRole("list", { name: "Tu Turno 2" })).findByText("Phildau, Guardia Leonino")).toBeInTheDocument();
  });

  it("records a missed card in an earlier turn, with its kind", async () => {
    const server = await detectedAtMyTurn2();
    const missed = screen.getByRole("region", { name: "Faltó una Carta" });

    await userEvent.selectOptions(within(missed).getByLabelText("Turno"), "Tu Turno 1");
    await userEvent.selectOptions(within(missed).getByLabelText("Tipo"), "Evolución");
    await userEvent.type(within(missed).getByRole("combobox", { name: "Buscar Carta" }), "Phildau{Enter}");

    expect(events(server)).toEqual([["me", 1, PHILDAU, "evolve"]]);
  });

  it("records a card that reached my hand and the detector missed", async () => {
    const server = await detectedAtMyTurn2();
    const missed = screen.getByRole("region", { name: "Faltó una Carta" });

    await userEvent.selectOptions(within(missed).getByLabelText("Tipo"), "Añadida a tu mano");
    await userEvent.type(within(missed).getByRole("combobox", { name: "Buscar Carta" }), "Phildau{Enter}");

    expect(events(server)).toEqual([["me", 2, PHILDAU, "card_added"]]);
  });

  it("records a card that reached the opponent's hand and the detector missed", async () => {
    const server = await detectedAtMyTurn2();
    const missed = screen.getByRole("region", { name: "Faltó una Carta" });

    await userEvent.selectOptions(within(missed).getByLabelText("Tipo"), "Añadida a la mano del Rival");
    await userEvent.type(within(missed).getByRole("combobox", { name: "Buscar Carta" }), "Phildau{Enter}");

    expect(events(server)).toEqual([["me", 2, PHILDAU, "opponent_card_added"]]);
  });

  it("offers only the turns of the chosen player", async () => {
    await detectedAtMyTurn2();
    const missed = screen.getByRole("region", { name: "Faltó una Carta" });

    await userEvent.click(within(missed).getByLabelText("Rival"));

    const options = within(within(missed).getByLabelText("Turno")).getAllByRole("option");
    expect(options.map((option) => option.textContent)).toEqual(["Turno del Rival 1"]);
  });

  it("removes an event that did not happen", async () => {
    const server = fakeMatchServer();
    await server.detectorStarts("first");
    await server.api.recordEvent(11, PHILDAU);
    render(<MatchScreen api={server.api} />);

    await userEvent.click(await screen.findByRole("button", { name: "No pasó: Phildau, Guardia Leonino" }));

    expect(events(server)).toEqual([]);
    expect(within(screen.getByRole("list", { name: "Tu Turno 1" })).queryByText("Phildau, Guardia Leonino")).not.toBeInTheDocument();
  });
});
