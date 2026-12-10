"""Name the followers on the field by their art (ticket 09 of phase 2, part 1).

On the field a follower shows no name, only its art, zoomed in and cropped as a
portrait above its badges (its evolved art once it evolves). The cards' images come
from the LatAm site (ADR 0002) and are kept in a local folder, outside Git, as the
greyscale art region at a quarter of its size. A patch from the middle of the portrait is looked
for in each candidate's art at several scales (normalized correlation): the game's
crop differs per card, so the scale is not fixed.

    python -m ranktracker.vision.art     downloads the art the local catalog is missing
                                         (of every card: my hand holds spells and amulets)"""

from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from ranktracker.latam import Card
from ranktracker.vision.field import ROWS, FieldFollower
from ranktracker.vision.screen import REFERENCE_SIZE

ART_DIR = Path(__file__).resolve().parents[2] / "card_art"
FOLLOWER_TYPE = 1

ART_REGION = (60, 600, 30, 500)
"""(y0, y1, x0, x1) of a card image (530x687) that holds its art: no cost, name or badges."""
ART_SCALE = 0.25
"""Coarse is enough to tell cards apart, and 5x faster than half size."""

PORTRAIT_PATCH = (46, -115, 120, 120)
"""(dx, dy, width, height) of the patch read from a portrait, from the left edge of the
follower's attack badge and the top of its row's badges, in reference pixels."""
PATCH_SCALES = tuple(float(scale) for scale in np.linspace(0.125, 0.55, 12))
"""How much smaller than on screen the patch is in the stored art: ~0.17-0.4 measured."""
MIN_SCORE = 0.75
"""A match below this is not the follower. Unrelated art scores up to ~0.7, and so does
a follower that glows (it can attack) under its Ward shield: better unnamed than wrong."""
MIN_MARGIN = 0.05
"""How much better than any other card the best one must be (a clear match: 0.09-0.32)."""


@dataclass(frozen=True)
class IdentifiedFollower:
    card_id: int
    evolved: bool
    score: float


Candidates = Mapping[int, tuple[str, str | None]]
"""card_id -> (art hash, evolved art hash or None)."""


class ArtLibrary:
    def __init__(self, directory: Path = ART_DIR) -> None:
        self._directory = directory
        self._cache: dict[str, np.ndarray | None] = {}

    def has(self, image_hash: str) -> bool:
        return (self._directory / f"{image_hash}.png").is_file()

    def store(self, image_hash: str, card_png: bytes) -> None:
        """Keeps the art region of a card image as the site serves it."""
        image = cv2.imdecode(np.frombuffer(card_png, np.uint8), cv2.IMREAD_GRAYSCALE)
        if image is None:
            raise ValueError(f"{image_hash}: not an image")
        y0, y1, x0, x1 = ART_REGION
        art = cv2.resize(image[y0:y1, x0:x1], None, fx=ART_SCALE, fy=ART_SCALE, interpolation=cv2.INTER_AREA)
        self._directory.mkdir(parents=True, exist_ok=True)
        cv2.imencode(".png", art)[1].tofile(str(self._directory / f"{image_hash}.png"))
        self._cache.pop(image_hash, None)

    def load(self, image_hash: str) -> np.ndarray | None:
        if image_hash not in self._cache:
            path = self._directory / f"{image_hash}.png"
            self._cache[image_hash] = (
                cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_GRAYSCALE) if path.is_file() else None
            )
        return self._cache[image_hash]


def download_art(library: ArtLibrary, hashes: Iterable[str], fetch: Callable[[str], bytes]) -> int:
    """Fetches and stores the art not yet in the library. Returns how many it fetched."""
    fetched = 0
    for image_hash in dict.fromkeys(hashes):
        if not library.has(image_hash):
            library.store(image_hash, fetch(image_hash))
            fetched += 1
    return fetched


def candidates_from(cards: Iterable[Card], class_ids: Collection[int]) -> dict[int, tuple[str, str | None]]:
    """The followers of those classes (0 is neutral), generated ones included."""
    return {
        card.card_id: (card.card_image_hash, card.evo_card_image_hash)
        for card in cards
        if card.type == FOLLOWER_TYPE and card.class_id in class_ids
    }


def candidate_tiers(played: Iterable[int], cards: Iterable[Card]) -> list[Candidates]:
    """Where to look for a follower of one side, nearest first (ticket 27 of phase 2):
    the followers that side played and the ones its cards make; then the followers of
    the classes it played, and the neutrals; then every follower. Each tier holds the
    one before, so a clear match is clear against those too."""
    by_id = {card.card_id: card for card in cards}
    followers = {card_id: card for card_id, card in by_id.items() if card.type == FOLLOWER_TYPE}
    played_cards = [by_id[card_id] for card_id in dict.fromkeys(played) if card_id in by_id]
    near = {card.card_id for card in played_cards} | {related for card in played_cards for related in card.related_card_ids}
    classes = {card.class_id for card in played_cards} - {0}
    tiers: list[set[int]] = [
        {card_id for card_id in near if card_id in followers},
        ({card_id for card_id in near if card_id in followers} | {card_id for card_id, card in followers.items() if card.class_id in classes | {0}})
        if classes
        else set(),
        set(followers),
    ]
    chosen: list[Candidates] = []
    for tier in tiers:
        if tier and (not chosen or tier != set(chosen[-1])):
            chosen.append({card_id: (followers[card_id].card_image_hash, followers[card_id].evo_card_image_hash) for card_id in sorted(tier)})
    return chosen


class FollowerIdentifier:
    def __init__(self, library: ArtLibrary) -> None:
        self._library = library

    def identify(
        self, frame_bgr: np.ndarray, side: str, follower: FieldFollower, candidates: Candidates
    ) -> IdentifiedFollower | None:
        """Which candidate the follower is, from its portrait; None if none is clearly it."""
        return self.identify_first(frame_bgr, side, follower, [candidates])

    def identify_first(
        self, frame_bgr: np.ndarray, side: str, follower: FieldFollower, tiers: Sequence[Candidates]
    ) -> IdentifiedFollower | None:
        """Which candidate the follower is, looking in each tier in turn (see
        candidate_tiers) until one holds it clearly; None if none does."""
        patch = self._patch(frame_bgr, side, follower)
        if patch is None:
            return None
        scores: dict[str, float | None] = {}
        for candidates in tiers:
            found = self._best(patch, candidates, scores)
            if found is not None:
                return found
        return None

    def _best(self, patch: np.ndarray, candidates: Candidates, scores: dict[str, float | None]) -> IdentifiedFollower | None:
        scored: list[tuple[float, int, bool]] = []
        for card_id, (art_hash, evolved_hash) in candidates.items():
            for evolved, image_hash in ((False, art_hash), (True, evolved_hash)):
                if not image_hash:
                    continue
                if image_hash not in scores:
                    art = self._library.load(image_hash)
                    scores[image_hash] = None if art is None else _best_match(art, patch)
                score = scores[image_hash]
                if score is not None:
                    scored.append((score, card_id, evolved))
        if not scored:
            return None
        score, card_id, evolved = max(scored)
        runner_up = max((other for other, other_id, _ in scored if other_id != card_id), default=0.0)
        if score < MIN_SCORE or score - runner_up < MIN_MARGIN:
            return None
        return IdentifiedFollower(card_id=card_id, evolved=evolved, score=round(score, 3))

    @staticmethod
    def _patch(frame_bgr: np.ndarray, side: str, follower: FieldFollower) -> np.ndarray | None:
        height, width = frame_bgr.shape[:2]
        if (width, height) != REFERENCE_SIZE:
            frame_bgr = cv2.resize(frame_bgr, REFERENCE_SIZE, interpolation=cv2.INTER_LINEAR)
        dx, dy, patch_width, patch_height = PORTRAIT_PATCH
        x, y = follower.x + dx, ROWS[side] + dy
        if x < 0 or y < 0:
            return None
        patch = cv2.cvtColor(frame_bgr[y : y + patch_height, x : x + patch_width], cv2.COLOR_BGR2GRAY)
        return patch if patch.shape == (patch_height, patch_width) else None


def _best_match(art: np.ndarray, patch: np.ndarray) -> float:
    best = -1.0
    for scale in PATCH_SCALES:
        template = cv2.resize(patch, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        if template.shape[0] >= art.shape[0] or template.shape[1] >= art.shape[1]:
            continue
        best = max(best, float(cv2.matchTemplate(art, template, cv2.TM_CCOEFF_NORMED).max()))
    return best


def main() -> None:
    from ranktracker.latam import LatamSiteClient
    from ranktracker.vision.scan import catalog_cards

    # Every card: followers for the field, and spells and amulets too for my hand (ticket 14).
    cards = catalog_cards()
    hashes = [image_hash for card in cards for image_hash in (card.card_image_hash, card.evo_card_image_hash) if image_hash]
    library = ArtLibrary()
    print(f"Arte de {len(cards)} Cartas ({len(set(hashes))} imágenes) en {ART_DIR}...", flush=True)
    fetched = download_art(library, hashes, LatamSiteClient().fetch_card_image)
    print(f"Listo: {fetched} imágenes nuevas.")


if __name__ == "__main__":
    main()
