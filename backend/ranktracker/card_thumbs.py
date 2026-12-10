"""Small colour thumbnails of the cards' art, for the app to show next to their names
(ticket 23 of phase 2).

The card images come from the LatAm site (ADR 0002) the first time they are asked for
and are kept in a local folder, outside Git, as a JPEG of the top of their art: the
detector's art library (vision/art.py) is greyscale and too small to show."""

from collections.abc import Callable
from pathlib import Path

import cv2
import numpy as np

THUMBS_DIR = Path(__file__).resolve().parents[1] / "card_thumbs"

THUMB_REGION = (155, 455, 95, 455)
"""(y0, y1, x0, x1) of a card image (530x687): the upper middle of its art, below the
cost and the name banner (which end at y~150) and inside the frame (x~70-465), the
same for followers, spells and amulets."""
THUMB_WIDTH = 144
THUMB_VERSION = 2
"""Part of the file name: a new crop leaves the thumbnails of the old one unused."""
JPEG_QUALITY = 85


class CardThumbnails:
    def __init__(self, fetch_card_image: Callable[[str], bytes], directory: Path = THUMBS_DIR) -> None:
        """fetch_card_image: a card image (PNG) by its art hash; may raise LatamUnavailable."""
        self._fetch = fetch_card_image
        self._directory = directory

    def get(self, image_hash: str) -> bytes:
        """The thumbnail (JPEG) of the art with that hash."""
        path = self._directory / f"{image_hash}-v{THUMB_VERSION}.jpg"
        if path.is_file():
            return path.read_bytes()
        thumbnail = _thumbnail(self._fetch(image_hash), image_hash)
        self._directory.mkdir(parents=True, exist_ok=True)
        path.write_bytes(thumbnail)
        return thumbnail


def _thumbnail(card_png: bytes, image_hash: str) -> bytes:
    image = cv2.imdecode(np.frombuffer(card_png, np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError(f"{image_hash}: not an image")
    y0, y1, x0, x1 = THUMB_REGION
    art = image[y0:y1, x0:x1]
    scale = THUMB_WIDTH / art.shape[1]
    small = cv2.resize(art, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    return cv2.imencode(".jpg", small, [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY])[1].tobytes()
