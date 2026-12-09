from datetime import datetime, timedelta
from dataclasses import replace

from ranktracker.latam import LatamUnavailable
from tests.fakes.latam import FakeLatamSource


def test_catalog_starts_empty(client):
    response = client.get("/api/catalog")

    assert response.status_code == 200
    assert response.json() == {"card_count": 0, "last_synced_at": None}


def test_sync_stores_every_card_from_the_latam_source(client):
    response = client.post("/api/catalog/sync")

    assert response.status_code == 200
    assert response.json()["card_count"] == 241
    assert response.json()["last_synced_at"] is not None
    assert client.get("/api/catalog").json() == response.json()


def card_ids(response):
    assert response.status_code == 200
    return {card["card_id"] for card in response.json()}


def test_search_ignores_case_and_accents(client):
    client.post("/api/catalog/sync")

    found = card_ids(client.get("/api/cards", params={"q": "ANGEL"}))

    assert found == {
        10001120,  # Leah, Ángel de las Campanas
        10104110,  # Olivia, Ángel Oscuro Heroico
        10161110,  # Sacerdotisa Prismática Angelical
        10161130,  # Ángel Guardián Radiante
    }


def test_search_results_describe_each_card(client):
    client.post("/api/catalog/sync")

    [card] = client.get("/api/cards", params={"q": "tesoro del bosque"}).json()

    assert card == {
        "card_id": 90011310,
        "base_card_id": 90011310,
        "name": "Tesoro del Bosque",
        "cost": 0,
        "atk": 0,
        "life": 0,
        "class_id": 1,
        "type": 4,
        "card_set_id": 90000,
        "rarity": 1,
        "is_token": True,
        "is_include_rotation": False,
        "card_image_hash": "29363ee5f306471a917b84d1563823c6",
        "evo_card_image_hash": None,
        "skill_text": "Restaura 1 de defensa a tu líder.",
        "related_card_ids": [],
        "has_fusion": False,
    }


def test_search_results_tell_the_effect_text_the_cards_generated_and_fusion(client):
    client.post("/api/catalog/sync")

    [cannon] = client.get("/api/cards", params={"q": "cañon antiguo"}).json()
    [gear] = client.get("/api/cards", params={"q": "engranaje de ambicion"}).json()

    assert cannon["skill_text"].startswith("<b><color=Keyword>Aparición</color></b>: Agrega un")
    assert cannon["related_card_ids"][0] == 90071210
    assert (cannon["has_fusion"], gear["has_fusion"]) == (False, True)


def test_search_filters_by_class_where_zero_means_neutral(client):
    client.post("/api/catalog/sync")

    swordcraft = client.get("/api/cards", params={"class_id": 2}).json()
    swordcraft_and_neutral = client.get("/api/cards", params={"class_id": [2, 0]}).json()

    assert len(swordcraft) == 28
    assert {card["class_id"] for card in swordcraft} == {2}
    assert len(swordcraft_and_neutral) == 49
    assert {card["class_id"] for card in swordcraft_and_neutral} == {0, 2}


def test_search_filters_generated_cards(client):
    client.post("/api/catalog/sync")

    generated = client.get("/api/cards", params={"is_token": True}).json()
    playable = client.get("/api/cards", params={"is_token": False}).json()

    assert len(generated) == 43
    assert all(card["is_token"] for card in generated)
    assert len(playable) == 198


class UnreachableLatamSource:
    def fetch_cards(self):
        raise LatamUnavailable("site down for maintenance")

    def decode_deck(self, deck_hash):
        raise LatamUnavailable("site down for maintenance")


def test_failed_sync_reports_the_source_as_unavailable_and_keeps_the_catalog(make_client):
    synced = make_client().post("/api/catalog/sync").json()
    client = make_client(latam_source=UnreachableLatamSource())

    response = client.post("/api/catalog/sync")

    assert response.status_code == 502
    assert response.json()["code"] == "latam_unavailable"
    assert client.get("/api/catalog").json() == synced


class SingleCardLatamSource:
    """The site after renaming one card and dropping every other."""

    def fetch_cards(self):
        [may] = [card for card in FakeLatamSource().fetch_cards() if card.card_id == 10012110]
        return [replace(may, name="May, Elfa Renombrada")]

    def decode_deck(self, deck_hash):
        raise NotImplementedError


def test_sync_updates_existing_cards_and_never_deletes_any(make_client):
    make_client().post("/api/catalog/sync")
    client = make_client(latam_source=SingleCardLatamSource())

    response = client.post("/api/catalog/sync")

    assert response.json()["card_count"] == 241
    assert card_ids(client.get("/api/cards", params={"q": "renombrada"})) == {10012110}


def test_sync_time_carries_its_timezone(client):
    synced_at = client.post("/api/catalog/sync").json()["last_synced_at"]

    assert datetime.fromisoformat(synced_at).utcoffset() == timedelta(0)
