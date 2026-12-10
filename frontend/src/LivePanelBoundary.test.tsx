import { render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { LivePanelBoundary } from "./LivePanelBoundary";

function Panel({ data }: { data: { value?: { text: string } } }) {
  return <p>{data.value!.text}</p>;
}

describe("LivePanelBoundary", () => {
  beforeEach(() => {
    vi.spyOn(console, "error").mockImplementation(() => {}); // React logs every caught error
  });
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("shows the panel when it renders", () => {
    render(
      <LivePanelBoundary name="el tablero" resetKey={1}>
        <Panel data={{ value: { text: "Tu mano" } }} />
      </LivePanelBoundary>,
    );

    expect(screen.getByText("Tu mano")).toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("shows a notice in the panel's place when it fails, and leaves the rest of the screen alone", () => {
    render(
      <>
        <h2>Tu Turno 5</h2>
        <LivePanelBoundary name="el tablero" resetKey={1}>
          <Panel data={{}} />
        </LivePanelBoundary>
      </>,
    );

    expect(screen.getByRole("heading", { name: "Tu Turno 5" })).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent("No pude mostrar el tablero. Lo reintento con los próximos datos.");
  });

  it("tries again with the next data", () => {
    const { rerender } = render(
      <LivePanelBoundary name="el tablero" resetKey={1}>
        <Panel data={{}} />
      </LivePanelBoundary>,
    );
    expect(screen.getByRole("alert")).toBeInTheDocument();

    rerender(
      <LivePanelBoundary name="el tablero" resetKey={2}>
        <Panel data={{ value: { text: "Tu mano" } }} />
      </LivePanelBoundary>,
    );

    expect(screen.getByText("Tu mano")).toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });
});
