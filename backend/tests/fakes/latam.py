import json
from pathlib import Path

import cv2
import httpx2
import numpy as np

from ranktracker.latam import Card, DeckList, parse_card_list_pages, parse_deck_hash_detail

FIXTURES_DIR = Path(__file__).parent.parent / "fixtures" / "latam"

# The user's Swordcraft deck, recorded in deckhashdetail_valid_swordcraft.json.
SWORDCRAFT_HASH = (
    "2.2.cEpU.cEpU.cYLU.cYLU.cYb6.cYb6.cYqk.cYqk.cc-q.cc-q.cc-q.cc--.cc--.cc--"
    ".cdE8.cdE8.cdEI.cdEI.cdEI.cdTc.cdTc.cdTc.cdTm.cdTm.cdTm.cdTw.cdTw.cdTw"
    ".cdU4.cdU4.cdU4.cdWk.cdjE.cdjE.cdjE.cdjO.cdjO.cdjO.cdjY.cdjY"
)
SWORDCRAFT_LINK = f"https://latam.shadowverse-wb.com/es-419/deck/detail/?hash={SWORDCRAFT_HASH}&lang=es"


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


class FakeLatamSource:
    """LatamSource backed by responses recorded from the real site. Card images are
    drawn instead: the art area red, the rest (cost, name, text) blue."""

    def __init__(self) -> None:
        self.images_fetched: list[str] = []

    def fetch_cards(self) -> list[Card]:
        pages = sorted(
            FIXTURES_DIR.glob("cardlist_es_tokens_offset_*.json"),
            key=lambda path: int(path.stem.rsplit("_", 1)[1]),
        )
        return parse_card_list_pages(_load(page) for page in pages)

    def decode_deck(self, deck_hash: str) -> DeckList:
        """Answers SWORDCRAFT_HASH; any other hash gets the site's invalid-deck response."""
        recorded = (
            "deckhashdetail_valid_swordcraft.json"
            if deck_hash == SWORDCRAFT_HASH
            else "deckhashdetail_invalid.json"
        )
        return parse_deck_hash_detail(_load(FIXTURES_DIR / recorded))

    def fetch_card_image(self, image_hash: str) -> bytes:
        self.images_fetched.append(image_hash)
        return drawn_card_image()


def drawn_card_image() -> bytes:
    """A 530x687 card image laid out like the site's: the frame blue, the art red, and
    over the top of the art the cost (top left) and the name banner in green."""
    image = np.zeros((687, 530, 3), np.uint8)
    image[:] = (255, 0, 0)  # BGR blue
    image[140:560, 70:465] = (0, 0, 255)  # BGR red: the art
    image[60:135, 110:480] = (0, 255, 0)  # BGR green: the name banner
    image[20:150, 0:125] = (0, 255, 0)  # the cost
    return cv2.imencode(".png", image)[1].tobytes()


def recorded_site_transport() -> httpx2.MockTransport:
    """Serves the recorded responses the way the LatAm site does.

    Only well-formed requests (Spanish, tokens included) get a recorded
    response; anything else is a 404, so a client that builds requests
    wrongly fails the contract.
    """

    def handle(request: httpx2.Request) -> httpx2.Response:
        if request.headers.get("Lang") != "es":
            return httpx2.Response(404)
        params = request.url.params
        if request.url.path == "/web/CardList/cardList" and params.get("include_token") == "1":
            page = FIXTURES_DIR / f"cardlist_es_tokens_offset_{params.get('offset')}.json"
            if page.exists():
                return httpx2.Response(200, json=_load(page))
        if request.url.path == "/web/DeckBuilder/deckHashDetail" and "hash" in params:
            recorded = (
                "deckhashdetail_valid_swordcraft.json"
                if params["hash"] == SWORDCRAFT_HASH
                else "deckhashdetail_invalid.json"
            )
            return httpx2.Response(200, json=_load(FIXTURES_DIR / recorded))
        return httpx2.Response(404)

    return httpx2.MockTransport(handle)
