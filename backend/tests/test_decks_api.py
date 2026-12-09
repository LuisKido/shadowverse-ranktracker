from datetime import datetime, timedelta
from dataclasses import replace

import pytest

from tests.fakes.latam import SWORDCRAFT_HASH, SWORDCRAFT_LINK, FakeLatamSource


def test_preview_decodes_the_deck_list_with_catalog_data(client):
    client.post("/api/catalog/sync")

    response = client.post("/api/decks/import/preview", json={"link": SWORDCRAFT_LINK})

    assert response.status_code == 200
    preview = response.json()
    assert preview["class_id"] == 2
    assert preview["deck_hash"] == SWORDCRAFT_HASH
    assert sum(entry["copies"] for entry in preview["cards"]) == 40
    entries = {entry["card_id"]: entry for entry in preview["cards"]}
    assert entries[10103110]["name"] == "Phildau, Guardia Leonino"
    assert entries[10103110]["copies"] == 2
    assert entries[10103110]["cost"] == 2
    assert entries[10123140]["name"] == "Amalia, Paladina Aceroluz"
    assert entries[10123140]["copies"] == 3


@pytest.mark.parametrize(
    "link",
    [
        "esto no es un link",
        "https://latam.shadowverse-wb.com/es-419/deck/detail/?hash=2.2.nope&lang=es",
    ],
    ids=["not-a-link", "site-rejects-hash"],
)
def test_preview_rejects_an_invalid_deck_link(client, link):
    client.post("/api/catalog/sync")

    response = client.post("/api/decks/import/preview", json={"link": link})

    assert response.status_code == 422
    assert response.json()["code"] == "invalid_deck_link"


class DeckLatamSource(FakeLatamSource):
    """The recorded site, but decoding every link into the given copies."""

    def __init__(self, copies):
        self._copies = copies

    def decode_deck(self, deck_hash):
        return replace(super().decode_deck(SWORDCRAFT_HASH), copies=self._copies)


def swordcraft_copies():
    return FakeLatamSource().decode_deck(SWORDCRAFT_HASH).copies


def test_preview_rejects_a_deck_without_exactly_40_cards(make_client):
    copies = swordcraft_copies() | {10103110: 1}  # one Phildau less: 39 cards
    client = make_client(latam_source=DeckLatamSource(copies))
    client.post("/api/catalog/sync")

    response = client.post("/api/decks/import/preview", json={"link": SWORDCRAFT_LINK})

    assert response.status_code == 422
    assert response.json()["code"] == "invalid_deck_link"


def test_preview_syncs_the_catalog_when_the_deck_has_unknown_cards(client):
    response = client.post("/api/decks/import/preview", json={"link": SWORDCRAFT_LINK})

    assert response.status_code == 200
    assert client.get("/api/catalog").json()["card_count"] == 241


def test_preview_reports_cards_still_unknown_after_syncing(make_client):
    copies = swordcraft_copies() | {10103110: 1, 99999999: 1}  # a card the site doesn't list
    client = make_client(latam_source=DeckLatamSource(copies))

    response = client.post("/api/decks/import/preview", json={"link": SWORDCRAFT_LINK})

    assert response.status_code == 422
    assert response.json()["code"] == "unknown_card"


def test_confirming_an_import_creates_a_deck_with_that_list_as_current(client):
    response = client.post("/api/decks", json={"name": "Swordcraft Imperial", "link": SWORDCRAFT_LINK})

    assert response.status_code == 201
    deck = response.json()
    assert deck["name"] == "Swordcraft Imperial"
    assert deck["class_id"] == 2
    current = deck["current_list"]
    assert current["deck_hash"] == SWORDCRAFT_HASH
    assert sum(entry["copies"] for entry in current["cards"]) == 40
    assert datetime.fromisoformat(current["created_at"]).utcoffset() == timedelta(0)
    assert client.get("/api/decks").json() == [deck]


def test_a_deck_needs_a_name(client):
    response = client.post("/api/decks", json={"name": "   ", "link": SWORDCRAFT_LINK})

    assert response.status_code == 422
    assert client.get("/api/decks").json() == []


def deck_of(client, deck_list_id):
    return next(deck for deck in client.get("/api/decks").json() if deck["current_list"]["id"] == deck_list_id)


def play_and_close(client, deck_list_id):
    from tests.matches import start_match

    match = start_match(client, deck_list_id)
    client.post(f"/api/matches/{match['id']}/events", json={"card_id": 10103110})
    client.post(f"/api/matches/{match['id']}/opponent-tags", json={"tag": "Dragon rampa"})
    client.patch(f"/api/matches/{match['id']}", json={"opponent_class_id": 4})
    client.post(f"/api/matches/{match['id']}/close", json={"result": "win"})
    return match


def test_each_deck_says_how_many_matches_it_has(client, deck_list_id):
    assert deck_of(client, deck_list_id)["match_count"] == 0

    play_and_close(client, deck_list_id)

    assert deck_of(client, deck_list_id)["match_count"] == 1


def test_a_deck_can_be_deleted_with_its_matches(client, deck_list_id):
    deck = deck_of(client, deck_list_id)
    play_and_close(client, deck_list_id)

    response = client.delete(f"/api/decks/{deck['id']}")

    assert response.status_code == 204
    assert client.get("/api/decks").json() == []
    assert client.get("/api/matches/defaults").json()["deck_list_id"] is None


def test_a_deck_with_a_match_in_progress_cannot_be_deleted(client, deck_list_id):
    from tests.matches import start_match

    deck = deck_of(client, deck_list_id)
    start_match(client, deck_list_id)

    response = client.delete(f"/api/decks/{deck['id']}")

    assert response.status_code == 409
    assert response.json()["code"] == "deck_in_use"
    assert len(client.get("/api/decks").json()) == 1


def test_deleting_a_missing_deck_is_not_found(client):
    assert client.delete("/api/decks/99").status_code == 404
