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
