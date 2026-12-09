"""Port to the LatAm official site (ADR 0002) and parsing of its JSON responses.

Only this module knows the site's payload shapes; the rest of the system
depends on the LatamSource protocol.
"""

from dataclasses import dataclass
from typing import Any, Iterable, Protocol
from urllib.parse import parse_qs, urlsplit

import httpx2

SITE_URL = "https://latam.shadowverse-wb.com"
CARD_LIST_PAGE_SIZE = 30


class InvalidDeckLink(Exception):
    """The pasted text is not a Deck Portal link to a valid deck."""


class InvalidDeckHash(InvalidDeckLink):
    """The site says the hash does not correspond to a valid deck."""


class LatamUnavailable(Exception):
    """The site could not be reached or answered with something unexpected."""


@dataclass(frozen=True)
class Card:
    card_id: int
    base_card_id: int
    name: str
    cost: int
    atk: int
    life: int
    class_id: int  # 0 is neutral
    type: int
    card_set_id: int
    rarity: int
    is_token: bool
    is_include_rotation: bool
    card_image_hash: str
    evo_card_image_hash: str | None = None
    """The evolved art (followers only): how an evolved follower looks on the field."""
    skill_text: str = ""
    """The effect text, free text with the site's markup: keywords come as
    <color=Keyword>…</color> (ranktracker.card_effects reads them)."""
    related_card_ids: tuple[int, ...] = ()
    """The cards it refers to, such as the generated cards it creates."""


@dataclass(frozen=True)
class DeckList:
    class_id: int
    battle_format: int
    copies: dict[int, int]  # card_id -> number of copies


class LatamSource(Protocol):
    def fetch_cards(self) -> list[Card]: ...

    def decode_deck(self, deck_hash: str) -> DeckList: ...

    def fetch_card_image(self, image_hash: str) -> bytes: ...


def extract_deck_hash(link: str) -> str:
    """The deck hash in a Deck Portal link (its "hash" query parameter)."""
    url = urlsplit(link.strip())
    if url.scheme != "https" or url.hostname != urlsplit(SITE_URL).hostname:
        raise InvalidDeckLink(link)
    hashes = parse_qs(url.query).get("hash")
    if not hashes:
        raise InvalidDeckLink(link)
    return hashes[0]


def parse_card_list_pages(pages: Iterable[dict[str, Any]]) -> list[Card]:
    """Merge cardList pages into one catalog.

    A page's own cards are listed in sort_card_id_list. Its card_details also
    carries related cards (e.g. the tokens a card generates), so the same
    card's details show up on several pages.
    """
    cards: dict[int, Card] = {}
    for page in pages:
        data = page["data"]
        for card_id in data["sort_card_id_list"]:
            related = (data.get("cards") or {}).get(str(card_id)) or {}
            cards[card_id] = _parse_card(data["card_details"][str(card_id)], related.get("related_card_ids") or [])
    return list(cards.values())


def _parse_card(details: dict[str, Any], related_card_ids: list[int]) -> Card:
    common = details["common"]
    evo = details.get("evo") or {}  # an empty list for cards that do not evolve
    return Card(
        card_id=common["card_id"],
        base_card_id=common["base_card_id"],
        name=common["name"],
        cost=common["cost"],
        atk=common["atk"],
        life=common["life"],
        class_id=common["class"],
        type=common["type"],
        card_set_id=common["card_set_id"],
        rarity=common["rarity"],
        is_token=common["is_token"],
        is_include_rotation=common["is_include_rotation"],
        card_image_hash=common["card_image_hash"],
        evo_card_image_hash=evo.get("card_image_hash"),
        skill_text=common.get("skill_text") or "",
        related_card_ids=tuple(related_card_ids),
    )


def parse_deck_hash_detail(payload: dict[str, Any]) -> DeckList:
    if payload["data_headers"]["result_code"] != 1:
        raise InvalidDeckHash()
    data = payload["data"]
    return DeckList(
        class_id=data["class_id"],
        battle_format=data["battle_format"],
        copies={int(card_id): count for card_id, count in data["deck_card_num"].items()},
    )


class LatamSiteClient:
    """LatamSource over the site's undocumented JSON endpoints (ADR 0002).

    GET /web/CardList/cardList?offset=N&include_token=1  (pages of 30, up to data.count)
    GET /web/DeckBuilder/deckHashDetail?hash=H           (result_code != 1: not a deck)
    Both need the "Lang: es" header to answer in Latin American Spanish.
    """

    def __init__(self, http: httpx2.Client | None = None, timeout: float = 15.0) -> None:
        self._http = http or httpx2.Client(timeout=timeout)

    def fetch_cards(self) -> list[Card]:
        pages = []
        offset, count = 0, 1
        while offset < count:
            page = self._get("/web/CardList/cardList", {"offset": offset, "include_token": 1})
            pages.append(page)
            count = page["data"]["count"]
            offset += CARD_LIST_PAGE_SIZE
        return parse_card_list_pages(pages)

    def decode_deck(self, deck_hash: str) -> DeckList:
        return parse_deck_hash_detail(self._get("/web/DeckBuilder/deckHashDetail", {"hash": deck_hash}))

    def fetch_card_image(self, image_hash: str) -> bytes:
        """A card's image (PNG, 530x687), by its art hash or its evolved art hash."""
        try:
            response = self._http.get(f"{SITE_URL}/uploads/card_image/es419/card/{image_hash}.png")
            response.raise_for_status()
            return response.content
        except httpx2.HTTPError as error:
            raise LatamUnavailable(f"card image {image_hash}: {error}") from error

    def _get(self, path: str, params: dict[str, Any]) -> dict[str, Any]:
        try:
            response = self._http.get(f"{SITE_URL}{path}", params=params, headers={"Lang": "es"})
            response.raise_for_status()
            return response.json()
        except (httpx2.HTTPError, ValueError) as error:
            raise LatamUnavailable(f"{path}: {error}") from error
