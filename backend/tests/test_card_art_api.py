"""Seam: GET /api/cards/{card_id}/art -> a small colour thumbnail of the card's art,
fetched from the LatAm site the first time and kept on disk after that (ticket 23)."""

import cv2
import numpy as np

from ranktracker.latam import LatamUnavailable
from tests.fakes.latam import FakeLatamSource


def card_id(client, name: str) -> int:
    [card] = client.get("/api/cards", params={"q": name}).json()
    return card["card_id"]


def decoded(response) -> np.ndarray:
    return cv2.imdecode(np.frombuffer(response.content, np.uint8), cv2.IMREAD_COLOR)


def test_a_cards_art_is_a_small_colour_jpeg_of_its_art_only(make_client):
    client = make_client()
    client.post("/api/catalog/sync")

    response = client.get(f"/api/cards/{card_id(client, 'cañon antiguo')}/art")

    assert response.status_code == 200
    assert response.headers["content-type"] == "image/jpeg"
    assert "max-age" in response.headers["cache-control"]
    image = decoded(response)
    height, width, _ = image.shape
    assert width <= 160 and height <= 160
    blue, green, red = image.reshape(-1, 3).max(axis=0)
    assert image.reshape(-1, 3).mean(axis=0)[2] > 200  # the drawn art is red
    assert blue < 60 and green < 60  # neither the frame (blue) nor the cost and name (green)


def test_the_art_is_fetched_from_the_site_once_and_then_read_from_disk(make_client):
    source = FakeLatamSource()
    client = make_client(latam_source=source)
    client.post("/api/catalog/sync")
    cannon = card_id(client, "cañon antiguo")

    first = client.get(f"/api/cards/{cannon}/art")
    again = make_client(latam_source=source).get(f"/api/cards/{cannon}/art")  # even after a restart

    assert again.content == first.content
    assert len(source.images_fetched) == 1


def test_an_unknown_card_has_no_art(client):
    client.post("/api/catalog/sync")

    response = client.get("/api/cards/1/art")

    assert response.status_code == 404


class SiteDown(FakeLatamSource):
    def fetch_card_image(self, image_hash: str) -> bytes:
        raise LatamUnavailable(f"card image {image_hash}: 503")


def test_when_the_site_is_down_the_art_says_so(make_client):
    make_client().post("/api/catalog/sync")
    client = make_client(latam_source=SiteDown())

    response = client.get(f"/api/cards/{card_id(client, 'cañon antiguo')}/art")

    assert response.status_code == 502
    assert response.json()["code"] == "latam_unavailable"
