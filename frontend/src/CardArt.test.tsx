import { fireEvent, render } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { CardArt } from "./CardArt";

describe("CardArt", () => {
  it("shows the thumbnail of the card's art the backend serves, as decoration next to its name", () => {
    const { container } = render(<CardArt cardId={10103110} />);

    const image = container.querySelector("img")!;
    expect(image.getAttribute("src")).toBe("/api/cards/10103110/art?v=2");
    expect(image.getAttribute("alt")).toBe("");
    expect(image.getAttribute("loading")).toBe("lazy");
  });

  it("leaves an empty slot when the art cannot be loaded, instead of a broken image", () => {
    const { container } = render(<CardArt cardId={10103110} />);

    fireEvent.error(container.querySelector("img")!);

    expect(container.querySelector("img")).toBeNull();
    expect(container.querySelector(".card-art.is-missing")).not.toBeNull();
  });
});
