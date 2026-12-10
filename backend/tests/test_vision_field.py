"""Seam: a frame -> the followers on each side of the field, with their attack and
defense (ticket 09 of phase 2, part 1).

Real frames live in samples/fixtures/campo/*.png (ignored by Git), labeled here by
eye; the tests are skipped without them."""

import os
from pathlib import Path

import cv2
import numpy as np
import pytest

from ranktracker.vision.field import DigitReader, FieldReader, number_features

FIELD_DIR = Path(
    os.environ.get("RANKTRACKER_SAMPLE_FIELD", Path(__file__).resolve().parents[2] / "samples" / "fixtures" / "campo")
)

EXPECTED = {
    # frame: (opponent's followers, mine), left to right, as (attack, defense)
    "vivo_0912_08m20": ([(5, 5), (6, 4), (6, 6), (6, 5)], [(8, 7), (2, 2)]),  # damaged, buffed, evolved
    "v2_t0945": ([(2, 2)], [(2, 2), (2, 1)]),  # an amulet next to the opponent's follower
    "v2_t1170": ([], [(8, 8), (1, 6), (3, 3), (3, 3)]),
    "v2_t1620": ([(3, 3), (4, 4)], [(1, 1)]),
    "v2_t1770": ([(2, 2), (5, 5)], []),  # red board, an amulet between them
    "v2_t1845": ([(5, 5), (7, 7)], []),
    "v2_t2145": ([(1, 1)] * 5, [(2, 3)]),  # blue board
}
AVAILABLE = [name for name in EXPECTED if (FIELD_DIR / f"{name}.png").is_file()]


def load(name: str) -> np.ndarray:
    return cv2.imdecode(np.fromfile(FIELD_DIR / f"{name}.png", dtype=np.uint8), cv2.IMREAD_COLOR)


@pytest.fixture(scope="module")
def reader() -> FieldReader:
    return FieldReader()


@pytest.mark.skipif(not AVAILABLE, reason=f"no field frames in {FIELD_DIR}")
@pytest.mark.parametrize("name", AVAILABLE)
def test_real_frames_show_the_followers_on_each_side(reader, name):
    field = reader.read(load(name))

    opponent, mine = EXPECTED[name]
    assert [(follower.attack, follower.defense) for follower in field.opponent] == opponent
    assert [(follower.attack, follower.defense) for follower in field.me] == mine


LEADERS = {
    # frame: (opponent's leader defense, mine)
    "vivo_0912_08m20": (8, 7),
    "v2_t0945": (18, 20),
    "v2_t1170": (None, 20),  # the opponent's leader is behind an effect
    "v2_t1620": (18, 15),
    "v2_t1770": (16, 16),
    "v2_t1845": (14, 10),
    "v2_t2145": (20, 16),  # my leader's portrait sits lower in this board
    "vivo_1210_21m30": (3, 18),  # live read the opponent's 3 as unknown and kept a stale 14
}
LEADERS_AVAILABLE = [name for name in LEADERS if (FIELD_DIR / f"{name}.png").is_file()]


@pytest.mark.skipif(not LEADERS_AVAILABLE, reason=f"no field frames in {FIELD_DIR}")
@pytest.mark.parametrize("name", LEADERS_AVAILABLE)
def test_real_frames_show_each_leaders_defense(reader, name):
    field = reader.read(load(name))

    assert (field.opponent_leader, field.my_leader) == LEADERS[name]


def test_an_empty_board_has_no_followers(reader):
    field = reader.read(np.zeros((1080, 1920, 3), dtype=np.uint8))

    assert (field.opponent, field.me) == ([], [])
    assert (field.opponent_leader, field.my_leader) == (None, None)


def test_frames_of_another_resolution_are_read_at_the_reference_size(reader):
    if "vivo_0912_08m20" not in AVAILABLE:
        pytest.skip("needs the live frame")
    small = cv2.resize(load("vivo_0912_08m20"), (1280, 720), interpolation=cv2.INTER_AREA)

    field = reader.read(small)

    assert len(field.opponent) == 4 and len(field.me) == 2


def badge(text: str, digit_bgr=(255, 255, 255), fill_bgr=(200, 90, 30)) -> np.ndarray:
    image = np.full((84, 69, 3), fill_bgr, np.uint8)
    cv2.putText(image, text, (34 - 13 * len(text), 62), cv2.FONT_HERSHEY_SIMPLEX, 1.6, digit_bgr, 5)
    return image


def test_a_number_reads_the_same_whatever_its_colour():
    """White (base), green (buffed) or light red on the red shield (damaged)."""
    samples = np.array([number_features(badge("1")), number_features(badge("7"))])
    digits = DigitReader(samples, np.array([1, 7]))

    assert digits.read(badge("7", digit_bgr=(60, 220, 120))) == 7
    assert digits.read(badge("1", digit_bgr=(140, 140, 255), fill_bgr=(40, 40, 170))) == 1


def test_a_badge_without_a_number_or_with_two_digits_is_unknown():
    """No samples of two-digit numbers yet: better unknown than a wrong number."""
    digits = DigitReader(np.array([number_features(badge("1"))]), np.array([1]))

    assert digits.read(badge("")) is None
    assert digits.read(badge("11")) is None
