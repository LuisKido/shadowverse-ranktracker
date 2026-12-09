import { useState } from "react";

import { cardArtUrl } from "./api";

/** A small thumbnail of a card's art, next to its name: decoration, so it says nothing
 * to screen readers. When the art cannot be loaded an empty slot of the same size takes
 * its place, so the lists it sits in keep their columns. */
export function CardArt({ cardId }: { cardId: number }) {
  const [failed, setFailed] = useState(false);
  if (failed) return <span className="card-art is-missing" aria-hidden="true" />;
  return <img className="card-art" src={cardArtUrl(cardId)} alt="" loading="lazy" onError={() => setFailed(true)} />;
}
