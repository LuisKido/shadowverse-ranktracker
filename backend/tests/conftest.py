import pytest
from fastapi.testclient import TestClient

from ranktracker.app import create_app
from tests.fakes.latam import SWORDCRAFT_LINK, FakeLatamSource


@pytest.fixture
def make_client(tmp_path):
    """Builds a test client over a temporary SQLite; the database survives
    across clients of the same test, so a test can swap the LatAm source."""
    clients = []

    def make(latam_source=None, clock=None, card_effects=None):
        app = create_app(
            database_url=f"sqlite:///{tmp_path / 'test.db'}",
            latam_source=latam_source or FakeLatamSource(),
            clock=clock,
            card_effects=card_effects or {},  # not the real card_effects.json: tests say what each card does
            card_thumbs_dir=tmp_path / "card_thumbs",
        )
        test_client = TestClient(app)
        test_client.__enter__()
        clients.append(test_client)
        return test_client

    yield make
    for test_client in clients:
        test_client.__exit__(None, None, None)


@pytest.fixture
def client(make_client):
    return make_client()


@pytest.fixture
def deck_list_id(client):
    """The Swordcraft deck from the spec, imported as a deck; its list id."""
    deck = client.post("/api/decks", json={"name": "Swordcraft Imperial", "link": SWORDCRAFT_LINK}).json()
    return deck["current_list"]["id"]
