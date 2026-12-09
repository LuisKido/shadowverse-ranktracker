"""Read the field from a frame: the followers on each side, with their attack and defense,
and each leader's defense.

Each follower shows its attack in a blue badge (bottom left) and its defense in a red
shield (bottom right). Their numbers change colour (white: base; green: buffed; light
red: damaged) but not their shape, so the badges are found by masked template matching
of their fill and golden rim, and each number by its shape (see number_features),
compared with labeled samples (k nearest neighbours).

The two rows sit at fixed heights at 1920x1080: the attack badges of the opponent's
followers start at y=379 and mine at y=633, wherever they are along the row. Amulets
have no badges, so they are not followers here.

Each leader's defense is in a larger defense shield (x1.15) next to its portrait. Its
number (1-20) is read whole, against labeled leader shields: their digits are drawn
apart from the badges' and do not read like them."""

import argparse
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from ranktracker.vision.screen import REFERENCE_SIZE

TEMPLATES_DIR = Path(__file__).parent / "templates"
DIGITS_MODEL = TEMPLATES_DIR / "badge_digits.npz"
LEADER_MODEL = TEMPLATES_DIR / "leader_numbers.npz"

ROWS = {"opponent": 379, "me": 633}
"""Top of the attack badges of each side's followers, in reference y."""
ROW_TOLERANCE = 3
"""Badges sit at their row's height to the pixel; things a bit off it are not badges."""
SEARCH_X = (380, 1560)
"""Where followers can be, in reference x (the effect boxes and hand are outside)."""
BADGE_MIN_SCORE = 0.88
"""Masked normalized correlation of an attack badge. A follower that glows (it can
attack) scores ~0.89; other things along a row stay below ~0.875, and a follower also
needs its defense shield next to it."""
DEFENSE_MIN_SCORE = 0.9
SAME_BADGE_X = 100
"""Two badges of a row closer than this are the same one (followers are ~224 px apart)."""
DEFENSE_SEARCH_X = (110, 220)
"""Where the defense shield starts, right of the attack badge's left edge: ~141 for a
follower, ~172 for an evolved one (larger frame)."""

LEADER_SHIELD_SCALE = 1.15
"""A leader's defense shield is the follower's, this much larger."""
LEADER_ZONES = {"opponent": (1050, 20, 1210, 180), "me": (1090, 715, 1250, 940)}
"""(x0, y0, x1, y1) where each leader's shield can be. Mine sits at y~750, or ~860 on
boards whose leader portrait is lower."""
LEADER_MIN_SCORE = 0.9
LEADER_FEATURE_SIZE = (40, 40)
LEADER_MAX_DISTANCE = 0.55
"""A leader's number farther than this from every labeled one is unknown. Numbers with no
samples yet (3, 4 and 9) land ~0.57-0.87 away; read ones, ~0.4 at most."""

NUMBER_REGION = (0.18, 0.82, 0.15, 0.88)
"""(x0, x1, y0, y1) of a badge, as fractions of its size, where its number is."""
GLYPH_MIN_DIFFERENCE = 45.0
"""Lab distance from the badge's fill above which a pixel belongs to the number."""
GLYPH_MIN_AREA = 25
"""Fewer pixels than this differing from the fill: there is no number."""
FILL_DIFFERENCE_CAP = 120.0
FEATURE_SIZE = (32, 40)
"""(width, height) the number's region is resized to before describing its shape."""
CELL = 8
ORIENTATIONS = 9
TWO_DIGITS_MIN_ASPECT = 0.85
"""A number at least this wide for its height has two digits (one is ~0.55-0.75)."""
NEIGHBOURS = 3
MAX_DISTANCE = 1.0
"""Distance (between unit vectors) to the nearest sample above which a shape is not a
number. Samples of the same digit are ~0.03-0.4 apart, up to ~0.8 for an evolved
follower's shield, so this only rules out shapes unlike any digit: the vote of the
nearest samples decides which one it is."""


@dataclass(frozen=True)
class FieldFollower:
    x: int
    """Left edge of its attack badge, in reference x: where it is along the row."""
    attack: int | None
    defense: int | None
    """None when the number could not be read."""


@dataclass(frozen=True)
class Field:
    opponent: list[FieldFollower]
    me: list[FieldFollower]
    """Left to right."""
    opponent_leader: int | None = None
    my_leader: int | None = None
    """Each leader's defense; None when hidden or unreadable."""


def number_features(badge_bgr: np.ndarray) -> np.ndarray | None:
    """How the number in a badge is drawn, whatever its colour: a histogram of the
    gradients of each pixel's colour distance to the badge's fill (HOG). Trained on
    attack badges alone, it reads 99% of the defense shields. None if there is no
    number or it has two digits (no samples of those yet)."""
    distance = _fill_distance(badge_bgr)
    mask = distance > GLYPH_MIN_DIFFERENCE
    if mask.sum() < GLYPH_MIN_AREA:
        return None
    ys, xs = np.nonzero(mask)
    if xs.max() - xs.min() + 1 >= TWO_DIGITS_MIN_ASPECT * (ys.max() - ys.min() + 1):
        return None
    image = cv2.resize(np.clip(distance, 0, FILL_DIFFERENCE_CAP) / FILL_DIFFERENCE_CAP, FEATURE_SIZE)
    return _gradient_histograms(image)


def leader_features(shield_bgr: np.ndarray) -> np.ndarray | None:
    """How a leader's number is drawn (one or two digits), as number_features does it."""
    distance = _fill_distance(shield_bgr)
    if (distance > GLYPH_MIN_DIFFERENCE).sum() < GLYPH_MIN_AREA:
        return None
    image = cv2.resize(np.clip(distance, 0, FILL_DIFFERENCE_CAP) / FILL_DIFFERENCE_CAP, LEADER_FEATURE_SIZE)
    return _gradient_histograms(image)


def _fill_distance(badge_bgr: np.ndarray) -> np.ndarray:
    """Lab distance of each pixel of the number's region to the badge's fill (its median)."""
    height, width = badge_bgr.shape[:2]
    x0, x1, y0, y1 = NUMBER_REGION
    region = badge_bgr[int(height * y0) : int(height * y1), int(width * x0) : int(width * x1)]
    lab = cv2.cvtColor(region, cv2.COLOR_BGR2LAB).astype(np.float32)
    fill = np.median(lab.reshape(-1, 3), axis=0)
    return np.linalg.norm(lab - fill, axis=2)


def _gradient_histograms(image: np.ndarray) -> np.ndarray:
    gx = cv2.Sobel(image, cv2.CV_32F, 1, 0)
    gy = cv2.Sobel(image, cv2.CV_32F, 0, 1)
    magnitude = np.hypot(gx, gy)
    bins = np.clip((np.degrees(np.arctan2(gy, gx)) % 180 // (180 / ORIENTATIONS)).astype(int), 0, ORIENTATIONS - 1)
    height, width = image.shape
    histograms = [
        np.bincount(bins[y : y + CELL, x : x + CELL].ravel(), magnitude[y : y + CELL, x : x + CELL].ravel(), ORIENTATIONS)
        for y in range(0, height, CELL)
        for x in range(0, width, CELL)
    ]
    vector = np.concatenate(histograms).astype(np.float32)
    return vector / (np.linalg.norm(vector) + 1e-6)


Features = Callable[[np.ndarray], np.ndarray | None]


class DigitReader:
    """Reads numbers by their nearest labeled samples: the badges' digits by default."""

    def __init__(
        self,
        samples: np.ndarray,
        digits: np.ndarray,
        features: Features = number_features,
        max_distance: float = MAX_DISTANCE,
    ) -> None:
        """samples: features of labeled crops, one per row; digits: their numbers."""
        self._samples = samples.astype(np.float32)
        self._digits = np.asarray(digits)
        self._features = features
        self._max_distance = max_distance

    @classmethod
    def load(cls, path: Path = DIGITS_MODEL) -> "DigitReader":
        model = np.load(path)
        return cls(model["samples"], model["digits"])

    @classmethod
    def load_leaders(cls, path: Path = LEADER_MODEL) -> "DigitReader":
        model = np.load(path)
        return cls(model["samples"], model["digits"], leader_features, LEADER_MAX_DISTANCE)

    def read(self, badge_bgr: np.ndarray) -> int | None:
        """The number in a badge; None if unreadable."""
        features = self._features(badge_bgr)
        return None if features is None else self.classify(features)

    def classify(self, features: np.ndarray) -> int | None:
        distances = np.linalg.norm(self._samples - features.ravel(), axis=1)
        nearest = np.argsort(distances)[:NEIGHBOURS]
        if distances[nearest[0]] > self._max_distance:
            return None
        votes, counts = np.unique(self._digits[nearest], return_counts=True)
        return int(votes[np.argmax(counts)] if counts.max() > 1 else self._digits[nearest[0]])


class FieldReader:
    def __init__(self, digits: DigitReader | None = None, leader_numbers: DigitReader | None = None) -> None:
        self._attack, self._attack_mask = _template("badge_attack")
        self._defense, self._defense_mask = _template("badge_defense")
        self._leader_shield = cv2.resize(self._defense, None, fx=LEADER_SHIELD_SCALE, fy=LEADER_SHIELD_SCALE)
        self._leader_mask = cv2.resize(
            self._defense_mask, None, fx=LEADER_SHIELD_SCALE, fy=LEADER_SHIELD_SCALE, interpolation=cv2.INTER_NEAREST
        )
        self._digits = digits or DigitReader.load()
        self._leader_numbers = leader_numbers or DigitReader.load_leaders()

    def read(self, frame_bgr: np.ndarray) -> Field:
        frame_bgr = _reference_size(frame_bgr)
        return Field(
            opponent=self._row(frame_bgr, ROWS["opponent"]),
            me=self._row(frame_bgr, ROWS["me"]),
            opponent_leader=self._leader(frame_bgr, "opponent"),
            my_leader=self._leader(frame_bgr, "me"),
        )

    def _leader(self, frame_bgr: np.ndarray, side: str) -> int | None:
        x0, y0, x1, y1 = LEADER_ZONES[side]
        height, width = self._leader_shield.shape[:2]
        zone = frame_bgr[y0:y1, x0:x1]
        scores = cv2.matchTemplate(zone, self._leader_shield, cv2.TM_CCORR_NORMED, mask=self._leader_mask)
        _, score, _, (x, y) = cv2.minMaxLoc(np.nan_to_num(scores, nan=0.0, posinf=0.0, neginf=0.0))
        if score < LEADER_MIN_SCORE:
            return None
        return self._leader_numbers.read(zone[y : y + height, x : x + width])

    def _row(self, frame_bgr: np.ndarray, top: int) -> list[FieldFollower]:
        height, width = self._attack.shape[:2]
        y0, x0 = top - ROW_TOLERANCE, SEARCH_X[0]
        strip = frame_bgr[y0 : top + height + ROW_TOLERANCE, x0 : SEARCH_X[1]]
        scores = cv2.matchTemplate(strip, self._attack, cv2.TM_CCORR_NORMED, mask=self._attack_mask)
        scores = np.nan_to_num(scores, nan=0.0, posinf=0.0, neginf=0.0)
        followers = []
        for x, y in _peaks(scores, BADGE_MIN_SCORE, SAME_BADGE_X):
            left, badge_top = x0 + x, y0 + y
            shield = self._defense_shield(frame_bgr, left, badge_top)
            if shield is None:
                continue
            attack = self._digits.read(frame_bgr[badge_top : badge_top + height, left : left + width])
            defense = self._digits.read(shield)
            if attack is None and defense is None:
                continue  # board decorations and animations can look like a pair of badges
            followers.append(FieldFollower(x=left, attack=attack, defense=defense))
        return sorted(followers, key=lambda follower: follower.x)

    def _defense_shield(self, frame_bgr: np.ndarray, left: int, top: int) -> np.ndarray | None:
        """The defense shield of the follower whose attack badge is at (left, top)."""
        height, width = self._defense.shape[:2]
        y0, x0 = top - ROW_TOLERANCE, left + DEFENSE_SEARCH_X[0]
        zone = frame_bgr[y0 : top + height + ROW_TOLERANCE, x0 : left + DEFENSE_SEARCH_X[1] + width]
        if zone.shape[0] < height or zone.shape[1] < width:
            return None
        scores = cv2.matchTemplate(zone, self._defense, cv2.TM_CCORR_NORMED, mask=self._defense_mask)
        _, score, _, (x, y) = cv2.minMaxLoc(np.nan_to_num(scores, nan=0.0, posinf=0.0, neginf=0.0))
        return zone[y : y + height, x : x + width] if score >= DEFENSE_MIN_SCORE else None


def _peaks(scores: np.ndarray, threshold: float, min_gap: int) -> Iterable[tuple[int, int]]:
    scores = scores.copy()
    while True:
        _, value, _, (x, y) = cv2.minMaxLoc(scores)
        if value < threshold:
            return
        yield x, y
        scores[:, max(0, x - min_gap) : x + min_gap] = 0


def _template(name: str) -> tuple[np.ndarray, np.ndarray]:
    image = cv2.imread(str(TEMPLATES_DIR / f"{name}.png"), cv2.IMREAD_COLOR)
    mask = cv2.imread(str(TEMPLATES_DIR / f"{name}_mask.png"), cv2.IMREAD_GRAYSCALE)
    if image is None or mask is None:
        raise FileNotFoundError(TEMPLATES_DIR / f"{name}.png")
    return image, mask


def _reference_size(frame_bgr: np.ndarray) -> np.ndarray:
    height, width = frame_bgr.shape[:2]
    if (width, height) == REFERENCE_SIZE:
        return frame_bgr
    return cv2.resize(frame_bgr, REFERENCE_SIZE, interpolation=cv2.INTER_LINEAR)


def build_digit_model(samples_dir: Path, out: Path = DIGITS_MODEL, features: Features = number_features) -> int:
    """Labeled crops in samples_dir/<number>/*.png -> the model file. Returns how many
    samples it holds."""
    samples, digits = [], []
    for folder in sorted(path for path in samples_dir.iterdir() if path.is_dir()):
        for path in sorted(folder.glob("*.png")):
            vector = features(cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_COLOR))
            if vector is not None:
                samples.append(vector)
                digits.append(int(folder.name))
    np.savez_compressed(out, samples=np.array(samples, np.float16), digits=np.array(digits, np.int8))
    return len(samples)


def main() -> None:
    parser = argparse.ArgumentParser(description="Construye los modelos de números de las insignias y de los líderes.")
    parser.add_argument("insignias", type=Path, help="Carpeta con una subcarpeta por número de recortes de insignias.")
    parser.add_argument("lideres", type=Path, help="Carpeta con una subcarpeta por número de escudos de líder.")
    args = parser.parse_args()
    print(f"{build_digit_model(args.insignias)} muestras en {DIGITS_MODEL}")
    print(f"{build_digit_model(args.lideres, LEADER_MODEL, leader_features)} muestras en {LEADER_MODEL}")


if __name__ == "__main__":
    main()
